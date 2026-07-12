"""Compose slices, an isosurface, and magnetic field lines in one scene."""

from __future__ import annotations

import argparse
from pathlib import Path

import batsplot as bp


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--level", type=float, default=20.0)
    parser.add_argument("--output", type=Path, default=Path("scene3d.png"))
    arguments = parser.parse_args()

    data = bp.read(
        arguments.input,
        variables=["density"],
        include_field=True,
        cache=True,
    )
    style = bp.Plot3DStyle(scale="log")
    scene = bp.plot_slices3d(
        data,
        "density",
        planes={"y": 0.0, "z": 0.0},
        opacity=0.65,
        style=style,
    )
    bp.plot_isosurface(
        data,
        "density",
        levels=[arguments.level],
        opacity=0.3,
        style=style,
        plotter=scene,
    )
    bp.plot_fieldlines3d(
        data,
        seed_count=64,
        seed_radius=2.5,
        tube_radius=0.03,
        style=style,
        plotter=scene,
    )
    scene.camera_position = [(45.0, 35.0, 30.0), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0)]
    scene.reset_camera_clipping_range()
    print(bp.save_scene(scene, arguments.output, close=True))


if __name__ == "__main__":
    main()
