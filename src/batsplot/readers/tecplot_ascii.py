"""Parser for the Tecplot ASCII files emitted by the batch backend."""

from __future__ import annotations

from pathlib import Path
import re

import numpy as np

from batsplot.config import Config
from batsplot.model import Dataset, Zone
from batsplot.variables import unit_from_name


_NODES_PER_ELEMENT = {
    "FETRIANGLE": 3,
    "FEQUADRILATERAL": 4,
    "FETETRAHEDRON": 4,
    "FEBRICK": 8,
}


def _integer(header: str, name: str) -> int:
    match = re.search(rf"\b{name}\s*=\s*(\d+)", header, re.IGNORECASE)
    if match is None:
        raise ValueError(f"Tecplot ASCII header does not define {name}")
    return int(match.group(1))


def _cell_centered_variables(header: str) -> set[int]:
    """Return zero-based indices declared as cell-centered."""
    result: set[int] = set()
    for specification in re.findall(
        r"\[([^]]+)\]\s*=\s*CELLCENTERED", header, re.IGNORECASE
    ):
        for item in specification.split(","):
            item = item.strip()
            if "-" in item:
                start, end = (int(value) for value in item.split("-", 1))
                result.update(range(start - 1, end))
            else:
                result.add(int(item) - 1)
    return result


def read_tecplot_ascii(
    path: str | Path,
    *,
    source_path: str | Path,
    config: Config,
    section: str | None,
    include_connectivity: bool = True,
) -> Dataset:
    """Read one BLOCK-packed ordered or classic finite-element zone."""
    path = Path(path)
    header_bytes = bytearray()
    saw_data_types = False
    with path.open("rb") as stream:
        while True:
            line = stream.readline()
            if not line:
                raise ValueError("Tecplot ASCII zone contains no field data")
            header_bytes.extend(line)
            if b"DT=" in line:
                saw_data_types = True
            if saw_data_types and b")" in line:
                data_start = stream.tell()
                break
    header = header_bytes.decode("utf-8")
    zone_start = header.find("ZONE ")
    if zone_start < 0:
        raise ValueError("Tecplot ASCII output contains no zone")
    if not saw_data_types:
        raise ValueError("Tecplot ASCII zone has no DT declaration")

    title_match = re.search(r'^TITLE\s*=\s*"([^"]*)"', header, re.MULTILINE)
    variables_region = header[header.find("VARIABLES"):zone_start]
    variable_names = re.findall(r'"([^"]*)"', variables_region)
    if not variable_names:
        raise ValueError("Tecplot ASCII header contains no variables")
    zone_name_match = re.search(r'ZONE\s+T\s*=\s*"([^"]*)"', header, re.IGNORECASE)
    zone_name = zone_name_match.group(1) if zone_name_match else "Zone 1"
    packing_match = re.search(r"DATAPACKING\s*=\s*(\w+)", header, re.IGNORECASE)
    if packing_match is None or packing_match.group(1).upper() != "BLOCK":
        raise ValueError("Only BLOCK-packed Tecplot ASCII data is supported")

    nodes_match = re.search(r"\bNodes\s*=", header, re.IGNORECASE)
    if nodes_match:
        num_nodes = _integer(header, "Nodes")
        num_elements = _integer(header, "Elements")
        zone_type_match = re.search(r"ZONETYPE\s*=\s*(\w+)", header, re.IGNORECASE)
        if zone_type_match is None:
            raise ValueError("Finite-element zone has no ZONETYPE")
        zone_type = zone_type_match.group(1)
        dimensions = None
    else:
        dimensions = tuple(
            _integer(header, axis) for axis in ("I", "J", "K") if re.search(rf"\b{axis}\s*=", header)
        )
        if not dimensions:
            raise ValueError("Ordered Tecplot zone has no dimensions")
        num_nodes = int(np.prod(dimensions))
        cell_dimensions = tuple(max(size - 1, 1) for size in dimensions)
        num_elements = int(np.prod(cell_dimensions))
        zone_type = "Ordered"

    cell_centered = _cell_centered_variables(header)
    value_counts = [
        num_elements if index in cell_centered else num_nodes
        for index in range(len(variable_names))
    ]
    connectivity_count = 0
    nodes_per_element = None
    if dimensions is None:
        nodes_per_element = _NODES_PER_ELEMENT.get(zone_type.upper())
        if nodes_per_element is None:
            raise ValueError(f"Unsupported Tecplot finite-element zone type: {zone_type}")
        if include_connectivity:
            connectivity_count = num_elements * nodes_per_element
    expected_count = sum(value_counts) + connectivity_count
    with path.open("rb") as stream:
        stream.seek(data_start)
        numeric = np.fromfile(
            stream,
            dtype=float,
            count=expected_count + (1 if include_connectivity else 0),
            sep=" ",
        )
    if numeric.size < expected_count:
        raise ValueError(
            f"Tecplot ASCII data ended after {numeric.size} values; "
            f"expected {expected_count}"
        )
    if include_connectivity and numeric.size > expected_count:
        raise ValueError(
            f"Tecplot ASCII output has {numeric.size - expected_count} "
            "unexpected numeric values"
        )

    arrays: dict[str, np.ndarray] = {}
    original_names: dict[str, str] = {}
    units: dict[str, str] = {}
    value_locations: dict[str, str] = {}
    offset = 0
    for index, source_name in enumerate(variable_names):
        count = value_counts[index]
        end = offset + count
        if end > numeric.size:
            raise ValueError(f"Tecplot ASCII data ended while reading {source_name!r}")
        canonical = config.canonical_name(source_name)
        values = np.array(numeric[offset:end], copy=True)
        if dimensions is not None:
            shape = (
                tuple(max(size - 1, 1) for size in dimensions)
                if index in cell_centered
                else dimensions
            )
            values = values.reshape(shape, order="F")
        arrays[canonical] = values
        value_locations[canonical] = "cell" if index in cell_centered else "nodal"
        original_names[canonical] = source_name
        unit = unit_from_name(source_name)
        if unit is not None:
            units[canonical] = unit
        offset = end

    connectivity = None
    if dimensions is None and include_connectivity:
        assert nodes_per_element is not None
        end = offset + connectivity_count
        if end > numeric.size:
            raise ValueError("Tecplot ASCII data ended while reading connectivity")
        connectivity = numeric[offset:end].astype(np.int64).reshape(
            num_elements, nodes_per_element
        ) - 1
        offset = end

    if section is not None and section in config.sections:
        for source_name in config.section(section).flip:
            canonical = config.canonical_name(source_name)
            if canonical in arrays:
                arrays[canonical] = -arrays[canonical]

    return Dataset(
        path=Path(source_path),
        title=title_match.group(1) if title_match else Path(source_path).name,
        zones=(
            Zone(
                name=zone_name,
                arrays=arrays,
                connectivity=connectivity,
                dimensions=dimensions,
                zone_type=zone_type,
                original_names=original_names,
                units=units,
                value_locations=value_locations,
            ),
        ),
        section=section,
        metadata={"backend": "tecplot-batch"},
    )
