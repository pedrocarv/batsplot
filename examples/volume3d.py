"""Render a bounded-memory scalar volume from a 3-D BATS-R-US file."""

from __future__ import annotations

import argparse
from pathlib import Path

import batsplot as bp


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--resolution", type=int, default=192)
    parser.add_argument("--extent", type=float, default=30.0)
    parser.add_argument("--threshold", type=float, default=6.0)
    parser.add_argument("--output", type=Path, default=Path("volume3d.png"))
    arguments = parser.parse_args()

    data = bp.read(arguments.input, variables=["density"], cache=True)
    scene = bp.plot_volume(
        data,
        "density",
        resolution=arguments.resolution,
        bounds=(-arguments.extent, arguments.extent) * 3,
        opacity="sigmoid",
        threshold=arguments.threshold,
        style=bp.Plot3DStyle(scale="log", background="black", foreground="white"),
    )
    print(bp.save_scene(scene, arguments.output, close=True))


if __name__ == "__main__":
    main()
