"""Native reader for classic Tecplot TDV112 binary files."""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import struct
from typing import BinaryIO

from batsplot.readers.metadata import FileInfo, ZoneInfo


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
