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
) -> Dataset:
    """Read one BLOCK-packed ordered or classic finite-element zone."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    zone_start = text.find("ZONE ")
    if zone_start < 0:
        raise ValueError("Tecplot ASCII output contains no zone")
    second_zone = text.find("\nZONE ", zone_start + 1)
    if second_zone >= 0:
        raise ValueError("The batch converter must export exactly one zone")

    data_type_start = text.find("DT=", zone_start)
    if data_type_start < 0:
        raise ValueError("Tecplot ASCII zone has no DT declaration")
    data_type_end = text.find(")", data_type_start)
    if data_type_end < 0:
        raise ValueError("Tecplot ASCII zone has an incomplete DT declaration")
    data_start = text.find("\n", data_type_end)
    if data_start < 0:
        raise ValueError("Tecplot ASCII zone contains no field data")
    data_start += 1
    header = text[:data_start]
    numeric = np.fromstring(text[data_start:], sep=" ")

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
        num_elements = 0
        zone_type = "Ordered"

    cell_centered = _cell_centered_variables(header)
    arrays: dict[str, np.ndarray] = {}
    original_names: dict[str, str] = {}
    units: dict[str, str] = {}
    offset = 0
    for index, source_name in enumerate(variable_names):
        count = num_elements if index in cell_centered else num_nodes
        end = offset + count
        if end > numeric.size:
            raise ValueError(f"Tecplot ASCII data ended while reading {source_name!r}")
        canonical = config.canonical_name(source_name)
        values = np.array(numeric[offset:end], copy=True)
        if dimensions is not None and index not in cell_centered:
            values = values.reshape(dimensions, order="F")
        arrays[canonical] = values
        original_names[canonical] = source_name
        unit = unit_from_name(source_name)
        if unit is not None:
            units[canonical] = unit
        offset = end

    connectivity = None
    if dimensions is None:
        nodes_per_element = _NODES_PER_ELEMENT.get(zone_type.upper())
        if nodes_per_element is None:
            raise ValueError(f"Unsupported Tecplot finite-element zone type: {zone_type}")
        connectivity_count = num_elements * nodes_per_element
        end = offset + connectivity_count
        if end > numeric.size:
            raise ValueError("Tecplot ASCII data ended while reading connectivity")
        connectivity = numeric[offset:end].astype(np.int64).reshape(
            num_elements, nodes_per_element
        ) - 1
        offset = end
    if offset != numeric.size:
        raise ValueError(
            f"Tecplot ASCII output has {numeric.size - offset} unexpected numeric values"
        )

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
            ),
        ),
        section=section,
        metadata={"backend": "tecplot-batch"},
    )
