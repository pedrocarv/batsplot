#!/usr/bin/env python3
"""Memory-bounded native-versus-Tecplot equivalence validation."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np

import batsplot as bp


def _same_array(native: np.ndarray, legacy: np.ndarray) -> bool:
    converted = np.asarray(legacy).astype(native.dtype, copy=False)
    if np.issubdtype(native.dtype, np.floating):
        return np.array_equal(native, converted, equal_nan=True)
    return np.array_equal(native, converted)


def _compare_zone_metadata(native, legacy) -> None:
    if native.name != legacy.name:
        raise AssertionError(f"zone name differs: {native.name!r} != {legacy.name!r}")
    if native.zone_type != legacy.zone_type:
        raise AssertionError(
            f"zone type differs: {native.zone_type!r} != {legacy.zone_type!r}"
        )
    if native.dimensions != legacy.dimensions:
        raise AssertionError(
            f"zone dimensions differ: {native.dimensions!r} != {legacy.dimensions!r}"
        )


def compare_file(path: Path, legacy_backend: str) -> None:
    info = bp.inspect(path)
    print(f"{path.name}: {len(info.variables)} variables, {len(info.zones)} zones")
    for source_name in info.variables:
        native = bp.read(
            path,
            backend="native",
            zone=None,
            variables=[source_name],
            include_connectivity=False,
            cache=False,
        )
        legacy = bp.read(
            path,
            backend=legacy_backend,
            zone=None,
            variables=[source_name],
            include_connectivity=False,
            cache=False,
        )
        if native.title != legacy.title:
            raise AssertionError(f"dataset title differs for {source_name!r}")
        if len(native.zones) != len(legacy.zones):
            raise AssertionError(f"zone count differs for {source_name!r}")
        for native_zone, legacy_zone in zip(native.zones, legacy.zones, strict=True):
            _compare_zone_metadata(native_zone, legacy_zone)
            if native_zone.variables != legacy_zone.variables:
                raise AssertionError(
                    f"variable names differ for {source_name!r}: "
                    f"{native_zone.variables!r} != {legacy_zone.variables!r}"
                )
            for name in native_zone.variables:
                if native_zone.original_names[name] != legacy_zone.original_names[name]:
                    raise AssertionError(f"source name differs for {name!r}")
                if native_zone.units.get(name) != legacy_zone.units.get(name):
                    raise AssertionError(f"unit differs for {name!r}")
                if native_zone.location(name) != legacy_zone.location(name):
                    raise AssertionError(f"value location differs for {name!r}")
                if native_zone[name].shape != legacy_zone[name].shape:
                    raise AssertionError(f"shape differs for {name!r}")
                if not _same_array(native_zone[name], legacy_zone[name]):
                    raise AssertionError(f"values differ for {name!r}")
        print(f"  array {source_name!r}: equivalent")
        del native, legacy

    native = bp.read(
        path,
        backend="native",
        zone=None,
        variables=[],
        include_connectivity=True,
        cache=False,
    )
    legacy = bp.read(
        path,
        backend=legacy_backend,
        zone=None,
        variables=[],
        include_connectivity=True,
        cache=False,
    )
    for native_zone, legacy_zone in zip(native.zones, legacy.zones, strict=True):
        _compare_zone_metadata(native_zone, legacy_zone)
        if native_zone.connectivity is None or legacy_zone.connectivity is None:
            raise AssertionError("a backend omitted requested connectivity")
        if not _same_array(native_zone.connectivity, legacy_zone.connectivity):
            raise AssertionError(f"connectivity differs in zone {native_zone.name!r}")
    print("  connectivity: equivalent")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument(
        "--legacy-backend",
        choices=("tecplot-batch", "pytecplot", "subprocess"),
        default="tecplot-batch",
    )
    arguments = parser.parse_args()
    for path in arguments.inputs:
        compare_file(path, arguments.legacy_backend)
    print("All native-reader equivalence checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
