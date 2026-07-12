"""Tecplot 360 batch-mode conversion backend."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Sequence

from batsplot.config import Config
from batsplot.model import Dataset
from batsplot.readers.pltview import FileInfo, inspect_plt
from batsplot.readers.tecplot_ascii import read_tecplot_ascii


def _macro_string(value: str | Path) -> str:
    text = str(value)
    if '"' in text or "'" in text:
        raise ValueError("Tecplot batch paths cannot contain quote characters")
    return text


def discover_tecplot_batch() -> tuple[Path, Path] | None:
    """Find a batch executable and matching ``pltview`` utility."""
    configured = os.environ.get("BATSPLOT_TECPLOT_BATCH")
    candidates: list[Path] = []
    if configured:
        candidates.append(Path(configured).expanduser())
    command = shutil.which("tec360")
    if command:
        candidates.append(Path(command))
    applications = Path("/Applications")
    if applications.exists():
        candidates.extend(
            path
            for path in applications.glob(
                "Tecplot*/Tecplot*.app/Contents/MacOS/Tecplot*"
            )
            if path.is_file() and os.access(path, os.X_OK)
        )
    configured_pltview = os.environ.get("BATSPLOT_PLTVIEW")
    for executable in candidates:
        if not executable.exists():
            continue
        if configured_pltview:
            pltview = Path(configured_pltview).expanduser()
        elif ".app/Contents/MacOS" in str(executable):
            pltview = executable.parents[3] / "bin" / "pltview"
        else:
            located = shutil.which("pltview")
            if located is None:
                continue
            pltview = Path(located)
        if pltview.exists():
            return executable, pltview
    return None


class TecplotBatchBackend:
    """Use Tecplot 360 itself to convert one zone to temporary ASCII."""

    def __init__(self, executable: str | Path, *, pltview: str | Path) -> None:
        self.executable = Path(executable).expanduser()
        self.pltview = Path(pltview).expanduser()

    def _inspect(self, path: Path) -> FileInfo:
        if not self.pltview.exists():
            raise FileNotFoundError(f"Tecplot pltview executable was not found: {self.pltview}")
        return inspect_plt(path, self.pltview)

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
        if not self.executable.exists():
            raise FileNotFoundError(f"Tecplot batch executable was not found: {self.executable}")
        info = self._inspect(path)
        if not info.zones:
            raise ValueError(f"Tecplot reported no zones in {path}")
        if zone is None:
            zone_indices = list(range(len(info.zones)))
        elif isinstance(zone, int):
            zone_indices = [zone]
        else:
            matches = [item.index for item in info.zones if item.name == zone]
            if not matches:
                raise KeyError(f"Zone {zone!r} was not found")
            zone_indices = [matches[0]]
        for zone_index in zone_indices:
            if zone_index < 0 or zone_index >= len(info.zones):
                raise IndexError(
                    f"Zone index {zone_index} is outside 0..{len(info.zones) - 1}"
                )

        if variables is None:
            variable_indices = list(range(len(info.variables)))
        else:
            source_names = [config.source_name(name) for name in variables]
            missing = [name for name in source_names if name not in info.variables]
            if missing:
                raise KeyError(
                    f"Variables not found: {', '.join(missing)}. "
                    f"Available: {', '.join(info.variables)}"
                )
            variable_indices = [info.variables.index(name) for name in source_names]

        with tempfile.TemporaryDirectory(prefix="batsplot-batch-") as directory:
            directory_path = Path(directory)
            variable_list = ",".join(str(index + 1) for index in variable_indices)
            converted: list[Dataset] = []
            for zone_index in zone_indices:
                output = directory_path / f"converted-{zone_index}.dat"
                macro = directory_path / f"convert-{zone_index}.mcr"
                macro.write_text(
                    "\n".join(
                        [
                            "#!MC 1410",
                            f"$!ReadDataSet  '\"{_macro_string(path.resolve())}\"'",
                            "  ReadDataOption = New",
                            "  ResetStyle = No",
                            "  VarLoadMode = ByName",
                            "  AssignStrandIDs = Yes",
                            f'$!WriteDataSet  "{_macro_string(output)}"',
                            f"  ZoneList = [{zone_index + 1}]",
                            f"  VarList = [{variable_list}]",
                            "  IncludeText = No",
                            "  IncludeGeom = No",
                            "  IncludeCustomLabels = No",
                            "  IncludeDataShareLinkage = No",
                            "  Binary = No",
                            "  UsePointFormat = No",
                            "  Precision = 9",
                            "  TecplotVersionToWrite = TecplotCurrent",
                            "$!Quit",
                            "",
                        ]
                    ),
                    encoding="utf-8",
                )
                result = subprocess.run(
                    [str(self.executable), "-b", "-p", str(macro)],
                    capture_output=True,
                    text=True,
                    env=dict(os.environ),
                )
                if result.returncode != 0 or not output.exists():
                    detail = (
                        result.stderr.strip()
                        or result.stdout.strip()
                        or "no diagnostic output"
                    )
                    raise RuntimeError(f"Tecplot batch conversion failed: {detail}")
                converted.append(
                    read_tecplot_ascii(
                        output,
                        source_path=path,
                        config=config,
                        section=section,
                        include_connectivity=include_connectivity,
                    )
                )
            return Dataset(
                path=path,
                title=info.title,
                zones=tuple(zone for dataset in converted for zone in dataset.zones),
                section=section,
                metadata={"backend": "tecplot-batch"},
            )
