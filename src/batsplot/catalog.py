"""Discover and select BATS-R-US plot files."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterator


DEFAULT_FILENAME_PATTERN = re.compile(
    r"(?P<section>.+?)_var_(?P<var_id>\d+)_t(?P<time_step>\d+)_n(?P<dump_index>\d+)\.plt$"
)


@dataclass(frozen=True, slots=True)
class PlotFile:
    path: Path
    section: str
    var_id: int
    time_step: int
    dump_index: int


def parse_filename(path: str | Path, pattern: re.Pattern[str] = DEFAULT_FILENAME_PATTERN) -> PlotFile:
    """Parse the standard BATS-R-US Tecplot filename convention."""
    path = Path(path)
    match = pattern.fullmatch(path.name)
    if match is None:
        raise ValueError(f"Unrecognized BATS-R-US plot filename: {path.name}")
    fields = match.groupdict()
    return PlotFile(
        path=path,
        section=fields["section"].strip("_"),
        var_id=int(fields["var_id"]),
        time_step=int(fields["time_step"]),
        dump_index=int(fields["dump_index"]),
    )


class RunCatalog:
    """A searchable collection of plot files in one output directory."""

    def __init__(
        self,
        directory: str | Path,
        *,
        pattern: re.Pattern[str] = DEFAULT_FILENAME_PATTERN,
        recursive: bool = False,
    ) -> None:
        self.directory = Path(directory)
        self.pattern = pattern
        self.recursive = recursive

    def _iter_paths(self) -> Iterator[Path]:
        glob = self.directory.rglob if self.recursive else self.directory.glob
        yield from glob("*.plt")

    def files(
        self,
        *,
        section: str | None = None,
        var_id: int | None = None,
        time_step: int | None = None,
        dump_index: int | None = None,
    ) -> list[PlotFile]:
        records: list[PlotFile] = []
        for path in self._iter_paths():
            try:
                record = parse_filename(path, self.pattern)
            except ValueError:
                continue
            if section is not None and record.section != section:
                continue
            if var_id is not None and record.var_id != var_id:
                continue
            if time_step is not None and record.time_step != time_step:
                continue
            if dump_index is not None and record.dump_index != dump_index:
                continue
            records.append(record)
        return sorted(
            records,
            key=lambda item: (item.section, item.var_id, item.time_step, item.dump_index),
        )

    def select(self, *, match_index: int = 0, **filters: object) -> PlotFile:
        matches = self.files(**filters)
        if not matches:
            description = ", ".join(f"{key}={value!r}" for key, value in filters.items())
            raise FileNotFoundError(f"No .plt files matched: {description or 'no filters'}")
        try:
            return matches[match_index]
        except IndexError as exc:
            raise IndexError(
                f"match_index={match_index} requested, but only {len(matches)} file(s) matched"
            ) from exc

    def times(self, **filters: object) -> list[int]:
        return sorted({record.time_step for record in self.files(**filters)})

    def inventory(self) -> list[dict[str, int | str]]:
        counts = Counter((record.section, record.var_id) for record in self.files())
        return [
            {"section": section, "var_id": var_id, "count": count}
            for (section, var_id), count in sorted(counts.items())
        ]


def open_run(directory: str | Path, **kwargs: object) -> RunCatalog:
    """Open a directory as a searchable BATS-R-US run catalog."""
    return RunCatalog(directory, **kwargs)

