"""Read Tecplot files through an isolated Python runtime."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Mapping, Sequence

from batsplot.cache import load_dataset
from batsplot.config import Config
from batsplot.model import Dataset


class TecplotSubprocessBackend:
    """Run PyTecplot in a separate interpreter and return normalized data."""

    def __init__(
        self,
        python_executable: str | Path,
        *,
        environment: Mapping[str, str] | None = None,
    ) -> None:
        self.python_executable = Path(python_executable).expanduser()
        self.environment = dict(environment or {})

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
        if not self.python_executable.exists():
            raise FileNotFoundError(
                f"Tecplot Python executable was not found: {self.python_executable}"
            )
        package_src = Path(__file__).resolve().parents[2]
        environment = dict(os.environ)
        environment.update(self.environment)
        existing_pythonpath = environment.get("PYTHONPATH")
        environment["PYTHONPATH"] = (
            f"{package_src}{os.pathsep}{existing_pythonpath}"
            if existing_pythonpath
            else str(package_src)
        )

        with tempfile.TemporaryDirectory(prefix="batsplot-") as directory:
            output = Path(directory) / "dataset.npz"
            command = [
                str(self.python_executable),
                "-m",
                "batsplot._export",
                "--input",
                str(path.resolve()),
                "--output",
                str(output),
                "--zone-json",
                json.dumps(zone),
                "--variables-json",
                json.dumps(list(variables) if variables is not None else None),
                "--config-json",
                json.dumps(config.to_mapping(), separators=(",", ":")),
            ]
            if not include_connectivity:
                command.append("--no-connectivity")
            if section is not None:
                command.extend(["--section", section])
            result = subprocess.run(command, capture_output=True, text=True, env=environment)
            if result.returncode != 0:
                detail = result.stderr.strip() or result.stdout.strip() or "no diagnostic output"
                raise RuntimeError(f"Tecplot subprocess failed: {detail}")
            dataset = load_dataset(output)
        return Dataset(
            path=dataset.path,
            title=dataset.title,
            zones=dataset.zones,
            section=dataset.section,
            metadata={**dataset.metadata, "backend": "subprocess"},
        )
