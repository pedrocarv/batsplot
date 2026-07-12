"""Render three orthogonal slices through a 3-D BATS-R-US file."""

from __future__ import annotations

import argparse
from pathlib import Path

import batsplot as bp


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("slices3d.png"))
    arguments = parser.parse_args()

    data = bp.read(arguments.input, variables=["density"], cache=True)
    scene = bp.plot_slices3d(
        data,
        "density",
        planes={"x": 0.0, "y": 0.0, "z": 0.0},
        style=bp.Plot3DStyle(scale="log"),
    )
    print(bp.save_scene(scene, arguments.output, close=True))


if __name__ == "__main__":
    main()
