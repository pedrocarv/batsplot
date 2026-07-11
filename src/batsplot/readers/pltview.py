"""Metadata inspection through Tecplot's lightweight ``pltview`` utility."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

from batsplot.variables import unit_from_name


@dataclass(frozen=True, slots=True)
class ZoneInfo:
    index: int
    name: str
    num_points: int
    num_elements: int
    zone_type: str
    value_locations: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class FileInfo:
    title: str
    variables: tuple[str, ...]
    zones: tuple[ZoneInfo, ...]

    @property
    def units(self) -> dict[str, str]:
        """Units inferred from bracketed variable names."""
        return {
            name: unit
            for name in self.variables
            if (unit := unit_from_name(name)) is not None
        }


def inspect_plt(path: str | Path, executable: str | Path) -> FileInfo:
    """Return variables and zone sizes without loading field data."""
    path = Path(path)
    result = subprocess.run(
        [str(executable), "-all", "-locations", "-datatypes", str(path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "no diagnostic output"
        raise RuntimeError(f"pltview failed: {detail}")
    output = result.stdout
    title_match = re.search(r"^DataSetTitle:\s*(.+)$", output, re.MULTILINE)
    variables_match = re.search(r"^Var Names\s*:\s*(.+)$", output, re.MULTILINE)
    variables = (
        tuple(item.strip() for item in variables_match.group(1).split(","))
        if variables_match
        else ()
    )

    zones: list[ZoneInfo] = []
    table_match = re.search(
        r"^ZoneName.*?^[- ]+\n(?P<rows>.*?)(?:\n\n|\Z)",
        output,
        re.MULTILINE | re.DOTALL,
    )
    if table_match:
        row_pattern = re.compile(
            r"^(.+?)\s+(?:---|\d+)\s+(?:---|\d+)\s+(?:---|\d+)\s+"
            r"(\d+)\s+(\d+)\s+(?:---|\d+)\s+(?:---|\d+)\s+(\S+)\s*$"
        )
        for line in table_match.group("rows").splitlines():
            match = row_pattern.match(line)
            if match:
                zones.append(
                    ZoneInfo(
                        index=len(zones),
                        name=match.group(1).strip(),
                        num_points=int(match.group(2)),
                        num_elements=int(match.group(3)),
                        zone_type=match.group(4),
                    )
                )
    locations_match = re.search(
        r"\*\*\* Data Types, Var Locations, Passive Vars \*\*\*(?P<body>.*?)"
        r"(?:\*\*\* Sharing \*\*\*|\Z)",
        output,
        re.DOTALL,
    )
    if locations_match and variables:
        body = locations_match.group("body")
        enriched: list[ZoneInfo] = []
        for zone in zones:
            line_match = re.search(
                rf"^{re.escape(zone.name)}\s+(?P<values>.+(?:\n[ \t]+\S.*)*)$",
                body,
                re.MULTILINE,
            )
            tokens = (
                re.findall(r"[FDIL]([NC])[.*]", line_match.group("values"))
                if line_match
                else []
            )
            locations = tuple("nodal" if token == "N" else "cell" for token in tokens)
            enriched.append(
                ZoneInfo(
                    index=zone.index,
                    name=zone.name,
                    num_points=zone.num_points,
                    num_elements=zone.num_elements,
                    zone_type=zone.zone_type,
                    value_locations=locations if len(locations) == len(variables) else (),
                )
            )
        zones = enriched
    return FileInfo(
        title=title_match.group(1).strip() if title_match else path.name,
        variables=variables,
        zones=tuple(zones),
    )
