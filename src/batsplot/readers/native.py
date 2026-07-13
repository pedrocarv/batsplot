"""Native reader for classic Tecplot TDV112 binary files."""

from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import struct
from typing import BinaryIO, Sequence

import numpy as np

from batsplot.config import Config
from batsplot.model import Dataset, Zone
from batsplot.readers.metadata import FileInfo, ZoneInfo
from batsplot.variables import unit_from_name


_MAGIC = b"#!TDV112"
_ZONE_MARKER = 299.0
_HEADER_END_MARKER = 357.0
_MAX_COUNT = 1_000_000_000
_MAX_STRING_LENGTH = 1_000_000

_ZONE_TYPES = {
    0: "Ordered",
    1: "LineSeg",
    2: "Triangle",
    3: "Quad",
    4: "Tetrahedron",
    5: "Brick",
    6: "Polygon",
    7: "Polyhedron",
}
_DATA_TYPES = {
    1: np.dtype("f4"),
    2: np.dtype("f8"),
    3: np.dtype("i4"),
    4: np.dtype("i2"),
    5: np.dtype("u1"),
}
_NODES_PER_ELEMENT = {1: 2, 2: 3, 3: 4, 4: 4, 5: 8}
_DATASET_ZONE_TYPES = {3: "FEQuadrilateral", 5: "FEBrick"}


class NativePltError(ValueError):
    """Raised when a TDV112 file is malformed or unsupported."""


class _BinaryCursor:
    def __init__(self, stream: BinaryIO, path: Path) -> None:
        self.stream = stream
        self.path = path
        self.endian = "<"

    def tell(self) -> int:
        return self.stream.tell()

    def _error(self, message: str, *, offset: int | None = None) -> NativePltError:
        position = self.tell() if offset is None else offset
        return NativePltError(f"{self.path}: byte {position}: {message}")

    def read_exact(self, size: int, context: str) -> bytes:
        offset = self.tell()
        value = self.stream.read(size)
        if len(value) != size:
            raise self._error(
                f"file ended while reading {context}; expected {size} bytes, got {len(value)}",
                offset=offset,
            )
        return value

    def read_i32(self, context: str) -> int:
        return struct.unpack(self.endian + "i", self.read_exact(4, context))[0]

    def read_f32(self, context: str) -> float:
        return struct.unpack(self.endian + "f", self.read_exact(4, context))[0]

    def read_f64(self, context: str) -> float:
        return struct.unpack(self.endian + "d", self.read_exact(8, context))[0]

    def read_count(self, context: str, *, maximum: int = _MAX_COUNT) -> int:
        offset = self.tell()
        value = self.read_i32(context)
        if value < 0 or value > maximum:
            raise self._error(
                f"unreasonable {context} {value}; expected 0..{maximum}", offset=offset
            )
        return value

    def read_string(self, context: str) -> str:
        values = bytearray()
        for _ in range(_MAX_STRING_LENGTH):
            offset = self.tell()
            codepoint = self.read_i32(context)
            if codepoint == 0:
                try:
                    return values.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise self._error(f"invalid UTF-8 in {context}", offset=offset) from exc
            if not 0 <= codepoint <= 255:
                raise self._error(
                    f"unsupported code point {codepoint} in {context}", offset=offset
                )
            values.append(codepoint)
        raise self._error(f"{context} exceeds {_MAX_STRING_LENGTH} characters")

    def read_array(self, dtype: np.dtype, count: int, context: str) -> np.ndarray:
        offset = self.tell()
        file_dtype = dtype.newbyteorder(self.endian)
        values = np.fromfile(self.stream, dtype=file_dtype, count=count)
        if values.size != count:
            raise self._error(
                f"file ended while reading {context}; expected {count} values, "
                f"got {values.size}",
                offset=offset,
            )
        return values.astype(dtype.newbyteorder("="), copy=False)

    def skip_bytes(self, size: int, context: str) -> None:
        offset = self.tell()
        destination = offset + size
        if destination > os.fstat(self.stream.fileno()).st_size:
            raise self._error(
                f"file ended while skipping {context}; expected {size} bytes",
                offset=offset,
            )
        self.stream.seek(destination)


@dataclass(frozen=True, slots=True)
class _ZoneHeader:
    index: int
    name: str
    zone_type_code: int
    zone_type: str
    num_points: int
    num_elements: int
    dimensions: tuple[int, ...] | None
    value_locations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _FileHeader:
    title: str
    variables: tuple[str, ...]
    zones: tuple[_ZoneHeader, ...]
    file_type: int
    endian: str
    data_offset: int

    def public_info(self) -> FileInfo:
        return FileInfo(
            title=self.title,
            variables=self.variables,
            zones=tuple(
                ZoneInfo(
                    index=zone.index,
                    name=zone.name,
                    num_points=zone.num_points,
                    num_elements=zone.num_elements,
                    zone_type=zone.zone_type,
                    value_locations=zone.value_locations,
                )
                for zone in self.zones
            ),
        )


@dataclass(frozen=True, slots=True)
class _VariableLayout:
    dtype: np.dtype
    count: int
    passive: bool
    sharing_source: int
    offset: int | None


@dataclass(frozen=True, slots=True)
class _ZoneDataLayout:
    variables: tuple[_VariableLayout, ...]
    connectivity_source: int
    connectivity_offset: int | None
    connectivity_count: int
    nodes_per_element: int


def _marker_is(value: float, expected: float) -> bool:
    return math.isclose(value, expected, rel_tol=0.0, abs_tol=1.0e-5)


def _read_auxiliary_pair(cursor: _BinaryCursor, context: str) -> None:
    cursor.read_string(f"{context} name")
    value_format = cursor.read_i32(f"{context} value format")
    if value_format != 0:
        raise cursor._error(f"unsupported {context} value format {value_format}")
    cursor.read_string(f"{context} value")


def _read_zone_header(
    cursor: _BinaryCursor, *, index: int, num_variables: int
) -> _ZoneHeader:
    name = cursor.read_string(f"zone {index} name")
    cursor.read_i32(f"zone {index} parent")
    cursor.read_i32(f"zone {index} strand ID")
    cursor.read_f64(f"zone {index} solution time")
    cursor.read_i32(f"zone {index} color")
    zone_type_code = cursor.read_i32(f"zone {index} type")
    try:
        zone_type = _ZONE_TYPES[zone_type_code]
    except KeyError as exc:
        raise cursor._error(f"unsupported zone type code {zone_type_code}") from exc

    specify_locations = cursor.read_i32(f"zone {index} variable-location flag")
    if specify_locations not in {0, 1}:
        raise cursor._error(
            f"invalid zone {index} variable-location flag {specify_locations}"
        )
    if specify_locations:
        locations_raw = tuple(
            cursor.read_i32(f"zone {index} variable {variable} location")
            for variable in range(num_variables)
        )
        if any(value not in {0, 1} for value in locations_raw):
            raise cursor._error(f"zone {index} contains an invalid variable location")
        value_locations = tuple(
            "nodal" if value == 0 else "cell" for value in locations_raw
        )
    else:
        value_locations = ("nodal",) * num_variables

    raw_face_neighbors = cursor.read_i32(f"zone {index} raw-face-neighbor flag")
    misc_face_neighbors = cursor.read_count(f"zone {index} miscellaneous face neighbors")
    if misc_face_neighbors:
        cursor.read_i32(f"zone {index} face-neighbor mode")
        if zone_type_code != 0:
            cursor.read_i32(f"zone {index} complete-face-neighbor flag")

    if zone_type_code == 0:
        dimensions = tuple(
            cursor.read_count(f"zone {index} {axis} dimension") for axis in "IJK"
        )
        num_points = math.prod(dimensions)
        num_elements = math.prod(max(size - 1, 1) for size in dimensions)
    else:
        dimensions = None
        num_points = cursor.read_count(f"zone {index} point count")
        if zone_type_code in {6, 7}:
            cursor.read_count(f"zone {index} face count")
            cursor.read_count(f"zone {index} face-node count")
            cursor.read_count(f"zone {index} boundary-face count")
            cursor.read_count(f"zone {index} boundary-connection count")
        num_elements = cursor.read_count(f"zone {index} element count")
        for axis in "IJK":
            cursor.read_i32(f"zone {index} {axis}-cell dimension")

    while True:
        has_auxiliary = cursor.read_i32(f"zone {index} auxiliary-data flag")
        if has_auxiliary == 0:
            break
        if has_auxiliary != 1:
            raise cursor._error(
                f"invalid zone {index} auxiliary-data flag {has_auxiliary}"
            )
        _read_auxiliary_pair(cursor, f"zone {index} auxiliary data")

    if raw_face_neighbors not in {0, 1}:
        raise cursor._error(
            f"invalid zone {index} raw-face-neighbor flag {raw_face_neighbors}"
        )
    if raw_face_neighbors or misc_face_neighbors:
        raise cursor._error(
            f"zone {index} uses face-neighbor payloads, which are not supported"
        )
    return _ZoneHeader(
        index=index,
        name=name,
        zone_type_code=zone_type_code,
        zone_type=zone_type,
        num_points=num_points,
        num_elements=num_elements,
        dimensions=dimensions,
        value_locations=value_locations,
    )


def _parse_header(stream: BinaryIO, path: Path) -> _FileHeader:
    cursor = _BinaryCursor(stream, path)
    magic = cursor.read_exact(8, "TDV112 magic")
    if magic != _MAGIC:
        version = magic.decode("ascii", errors="replace")
        raise cursor._error(
            f"unsupported Tecplot binary signature {version!r}; expected '#!TDV112'",
            offset=0,
        )
    byte_order = cursor.read_exact(4, "byte-order marker")
    if struct.unpack("<i", byte_order)[0] == 1:
        cursor.endian = "<"
    elif struct.unpack(">i", byte_order)[0] == 1:
        cursor.endian = ">"
    else:
        raise cursor._error("invalid byte-order marker", offset=8)

    file_type = cursor.read_i32("file type")
    if file_type not in {0, 1, 2}:
        raise cursor._error(f"unsupported file type {file_type}")
    title = cursor.read_string("dataset title")
    num_variables = cursor.read_count("variable count", maximum=1_000_000)
    variables = tuple(
        cursor.read_string(f"variable {index} name") for index in range(num_variables)
    )

    zones: list[_ZoneHeader] = []
    while True:
        marker_offset = cursor.tell()
        marker = cursor.read_f32("header record marker")
        if _marker_is(marker, _HEADER_END_MARKER):
            break
        if _marker_is(marker, _ZONE_MARKER):
            zones.append(
                _read_zone_header(cursor, index=len(zones), num_variables=num_variables)
            )
            continue
        if _marker_is(marker, 599.0):
            count = cursor.read_count("custom-label count", maximum=1_000_000)
            for index in range(count):
                cursor.read_string(f"custom label {index}")
            continue
        if _marker_is(marker, 699.0):
            cursor.read_string("user record")
            continue
        if _marker_is(marker, 799.0):
            _read_auxiliary_pair(cursor, "dataset auxiliary data")
            continue
        if _marker_is(marker, 899.0):
            variable = cursor.read_i32("variable auxiliary-data index")
            if not 0 <= variable < num_variables:
                raise cursor._error(f"invalid auxiliary-data variable index {variable}")
            _read_auxiliary_pair(cursor, "variable auxiliary data")
            continue
        if _marker_is(marker, 399.0) or _marker_is(marker, 499.0):
            raise cursor._error(
                "geometry and text header records are not supported", offset=marker_offset
            )
        raise cursor._error(
            f"unknown TDV112 header marker {marker!r}", offset=marker_offset
        )

    return _FileHeader(
        title=title,
        variables=variables,
        zones=tuple(zones),
        file_type=file_type,
        endian=cursor.endian,
        data_offset=cursor.tell(),
    )


def inspect_native(path: str | Path) -> FileInfo:
    """Inspect a TDV112 file without loading its field arrays."""
    path = Path(path)
    with path.open("rb") as stream:
        return _parse_header(stream, path).public_info()


def _selected_zone_indices(
    zones: tuple[_ZoneHeader, ...], selector: int | str | None
) -> set[int]:
    if selector is None:
        return set(range(len(zones)))
    if isinstance(selector, int):
        if selector < 0 or selector >= len(zones):
            raise IndexError(f"Zone index {selector} is outside 0..{len(zones) - 1}")
        return {selector}
    for zone in zones:
        if zone.name == selector:
            return {zone.index}
    raise KeyError(f"Zone {selector!r} not found")


def _read_data_header(
    cursor: _BinaryCursor, header: _FileHeader, zone: _ZoneHeader
) -> tuple[tuple[np.dtype, ...], tuple[bool, ...], tuple[int, ...], int]:
    marker_offset = cursor.tell()
    marker = cursor.read_f32(f"zone {zone.index} data marker")
    if not _marker_is(marker, _ZONE_MARKER):
        raise cursor._error(
            f"invalid zone-data marker {marker!r}; expected {_ZONE_MARKER}",
            offset=marker_offset,
        )
    data_types: list[np.dtype] = []
    for variable in range(len(header.variables)):
        code = cursor.read_i32(f"zone {zone.index} variable {variable} data type")
        if code == 6:
            raise cursor._error("bit-packed TDV112 variables are not supported")
        try:
            data_types.append(_DATA_TYPES[code])
        except KeyError as exc:
            raise cursor._error(f"unsupported TDV112 data type code {code}") from exc

    has_passive = cursor.read_i32(f"zone {zone.index} passive-variable flag")
    if has_passive not in {0, 1}:
        raise cursor._error(f"invalid passive-variable flag {has_passive}")
    if has_passive:
        passive_raw = tuple(
            cursor.read_i32(f"zone {zone.index} variable {index} passive flag")
            for index in range(len(header.variables))
        )
        if any(value not in {0, 1} for value in passive_raw):
            raise cursor._error(f"zone {zone.index} contains an invalid passive flag")
        passive = tuple(bool(value) for value in passive_raw)
    else:
        passive = (False,) * len(header.variables)

    has_sharing = cursor.read_i32(f"zone {zone.index} variable-sharing flag")
    if has_sharing not in {0, 1}:
        raise cursor._error(f"invalid variable-sharing flag {has_sharing}")
    sharing = (
        tuple(
            cursor.read_i32(f"zone {zone.index} variable {index} sharing source")
            for index in range(len(header.variables))
        )
        if has_sharing
        else (-1,) * len(header.variables)
    )
    connectivity_sharing = cursor.read_i32(
        f"zone {zone.index} connectivity-sharing source"
    )
    for index, source in enumerate(sharing):
        if source >= zone.index or source < -1:
            raise cursor._error(
                f"zone {zone.index} variable {index} has invalid sharing source {source}"
            )
    if connectivity_sharing >= zone.index or connectivity_sharing < -1:
        raise cursor._error(
            f"zone {zone.index} has invalid connectivity-sharing source "
            f"{connectivity_sharing}"
        )
    for index, (is_passive, source) in enumerate(zip(passive, sharing, strict=True)):
        if is_passive and source != -1:
            raise cursor._error(
                f"zone {zone.index} variable {index} is both passive and shared"
            )
        if not is_passive and source == -1:
            cursor.read_f64(f"zone {zone.index} variable {index} minimum")
            cursor.read_f64(f"zone {zone.index} variable {index} maximum")
    return tuple(data_types), passive, sharing, connectivity_sharing


def _build_data_directory(
    stream: BinaryIO, path: Path, header: _FileHeader
) -> tuple[_ZoneDataLayout, ...]:
    stream.seek(header.data_offset)
    cursor = _BinaryCursor(stream, path)
    cursor.endian = header.endian
    layouts: list[_ZoneDataLayout] = []
    for zone in header.zones:
        if zone.zone_type_code not in {3, 5}:
            raise NativePltError(
                f"{path}: zone {zone.index} is {zone.zone_type}; native reading "
                "currently supports FEQuad and FEBrick only"
            )
        data_types, passive, sharing, connectivity_sharing = _read_data_header(
            cursor, header, zone
        )
        variable_layouts: list[_VariableLayout] = []
        for index, dtype in enumerate(data_types):
            count = (
                zone.num_points
                if zone.value_locations[index] == "nodal"
                else zone.num_elements
            )
            offset = None
            if not passive[index] and sharing[index] == -1:
                offset = cursor.tell()
                cursor.skip_bytes(
                    count * dtype.itemsize,
                    f"zone {zone.index} variable {index} data",
                )
            variable_layouts.append(
                _VariableLayout(
                    dtype=dtype,
                    count=count,
                    passive=passive[index],
                    sharing_source=sharing[index],
                    offset=offset,
                )
            )

        nodes_per_element = _NODES_PER_ELEMENT[zone.zone_type_code]
        connectivity_count = zone.num_elements * nodes_per_element
        connectivity_offset = None
        if connectivity_sharing == -1:
            connectivity_offset = cursor.tell()
            cursor.skip_bytes(
                connectivity_count * np.dtype("i4").itemsize,
                f"zone {zone.index} connectivity",
            )
        layouts.append(
            _ZoneDataLayout(
                variables=tuple(variable_layouts),
                connectivity_source=connectivity_sharing,
                connectivity_offset=connectivity_offset,
                connectivity_count=connectivity_count,
                nodes_per_element=nodes_per_element,
            )
        )
    return tuple(layouts)


class NativePltBackend:
    """Read supported TDV112 finite-element data without Tecplot."""

    def read(
        self,
        path: Path,
        *,
        zone: int | str | None,
        variables: Sequence[str] | None,
        include_connectivity: bool,
        config: Config,
        section: str | None,
    ) -> Dataset:
        with path.open("rb") as stream:
            header = _parse_header(stream, path)
            if header.file_type != 0:
                raise NativePltError(
                    f"{path}: only full TDV112 grid-and-solution files are supported"
                )
            selected_indices = _selected_zone_indices(header.zones, zone)
            requested_sources = (
                None if variables is None else {config.source_name(name) for name in variables}
            )
            if requested_sources is not None:
                missing = requested_sources - set(header.variables)
                if missing:
                    available = ", ".join(header.variables)
                    raise KeyError(
                        f"Variables not found: {', '.join(sorted(missing))}. "
                        f"Available source names: {available}"
                    )

            layouts = _build_data_directory(stream, path, header)
            cursor = _BinaryCursor(stream, path)
            cursor.endian = header.endian
            variable_cache: dict[tuple[int, int], np.ndarray] = {}
            connectivity_cache: dict[int, np.ndarray] = {}

            def load_variable(zone_index: int, variable_index: int) -> np.ndarray:
                key = (zone_index, variable_index)
                if key in variable_cache:
                    return variable_cache[key]
                layout = layouts[zone_index].variables[variable_index]
                if layout.passive:
                    raise ValueError(
                        f"Variable {header.variables[variable_index]!r} is passive in "
                        f"zone {header.zones[zone_index].name!r} and has no values"
                    )
                if layout.sharing_source != -1:
                    values = load_variable(layout.sharing_source, variable_index)
                    if values.size != layout.count:
                        raise NativePltError(
                            f"{path}: shared variable {variable_index} has incompatible "
                            f"sizes in zones {layout.sharing_source} and {zone_index}"
                        )
                else:
                    assert layout.offset is not None
                    stream.seek(layout.offset)
                    values = cursor.read_array(
                        layout.dtype,
                        layout.count,
                        f"zone {zone_index} variable {variable_index} data",
                    )
                variable_cache[key] = values
                return values

            def load_connectivity(zone_index: int) -> np.ndarray:
                if zone_index in connectivity_cache:
                    return connectivity_cache[zone_index]
                layout = layouts[zone_index]
                if layout.connectivity_source != -1:
                    connectivity = load_connectivity(layout.connectivity_source)
                    if connectivity.size != layout.connectivity_count:
                        raise NativePltError(
                            f"{path}: shared connectivity has incompatible sizes in zones "
                            f"{layout.connectivity_source} and {zone_index}"
                        )
                else:
                    assert layout.connectivity_offset is not None
                    stream.seek(layout.connectivity_offset)
                    connectivity = cursor.read_array(
                        np.dtype("i4"),
                        layout.connectivity_count,
                        f"zone {zone_index} connectivity",
                    ).reshape(
                        header.zones[zone_index].num_elements,
                        layout.nodes_per_element,
                    )
                connectivity_cache[zone_index] = connectivity
                return connectivity

            result_zones: list[Zone] = []
            for zone_header in header.zones:
                if zone_header.index not in selected_indices:
                    continue
                arrays: dict[str, np.ndarray] = {}
                original_names: dict[str, str] = {}
                units: dict[str, str] = {}
                value_locations: dict[str, str] = {}
                for index, source_name in enumerate(header.variables):
                    if requested_sources is not None and source_name not in requested_sources:
                        continue
                    if layouts[zone_header.index].variables[index].passive:
                        if requested_sources is not None:
                            raise ValueError(
                                f"Variable {source_name!r} is passive in zone "
                                f"{zone_header.name!r} and has no values"
                            )
                        continue
                    values = load_variable(zone_header.index, index)
                    canonical = config.canonical_name(source_name)
                    arrays[canonical] = values
                    original_names[canonical] = source_name
                    value_locations[canonical] = zone_header.value_locations[index]
                    unit = unit_from_name(source_name)
                    if unit is not None:
                        units[canonical] = unit

                if section is not None and section in config.sections:
                    for source_name in config.section(section).flip:
                        canonical = config.canonical_name(source_name)
                        if canonical in arrays:
                            arrays[canonical] = -arrays[canonical]
                result_zones.append(
                    Zone(
                        name=zone_header.name,
                        arrays=arrays,
                        connectivity=(
                            load_connectivity(zone_header.index)
                            if include_connectivity
                            else None
                        ),
                        dimensions=zone_header.dimensions,
                        zone_type=_DATASET_ZONE_TYPES[zone_header.zone_type_code],
                        original_names=original_names,
                        units=units,
                        value_locations=value_locations,
                    )
                )

        return Dataset(
            path=path,
            title=header.title,
            zones=tuple(result_zones),
            section=section,
            metadata={"backend": "native", "format": "TDV112"},
        )
