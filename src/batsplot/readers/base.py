"""Reader backend interface."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, Sequence

from batsplot.config import Config
from batsplot.model import Dataset


class ReaderBackend(Protocol):
    def read(
        self,
        path: Path,
        *,
        zone: int | str | None,
        variables: Sequence[str] | None,
        include_connectivity: bool,
        config: Config,
        section: str | None,
    ) -> Dataset: ...
