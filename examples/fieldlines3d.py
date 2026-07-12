"""Render three-dimensional magnetic field lines."""

from __future__ import annotations

import argparse
from pathlib import Path

import batsplot as bp


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--seeds", type=int, default=64)
    parser.add_argument("--output", type=Path, default=Path("fieldlines3d.png"))
    arguments = parser.parse_args()

    data = bp.read(arguments.input, variables=[], include_field=True, cache=True)
    scene = bp.plot_fieldlines3d(
        data,
        seed_count=arguments.seeds,
        seed_radius=2.5,
        tube_radius=0.03,
    )
    print(bp.save_scene(scene, arguments.output, close=True))


if __name__ == "__main__":
    main()
