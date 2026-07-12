"""Create a scalar density plot with magnetic field lines."""

from __future__ import annotations

import argparse
from pathlib import Path

import batsplot as bp


def input_path(value: str) -> Path:
    """Accept either a normal positional path or the convenient ``input=PATH`` form."""
    if value.startswith("input="):
        value = value.split("=", 1)[1]
    return Path(value).expanduser()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=input_path, help="BATS-R-US Tecplot file")
    parser.add_argument("--output", type=Path, default=Path("hydrogen-density.png"))
    parser.add_argument("--dpi", type=int, default=300)
    arguments = parser.parse_args()

    data = bp.read(
        arguments.input,
        variables=["density.H+"],
        include_field=True,
        cache=True,
    )

    figure, _ = bp.plot(
        data,
        "density.H+",
        style=bp.PlotStyle(scale="log", limits=(-20.0, 20.0)),
        fieldlines=True,
        fieldline_style=bp.FieldlineStyle(seed_count=200, alpha=0.45),
        title="H+ Mass Density",
        colorbar_label="Mass density [amu cm$^{-3}$]",
    )
    saved = bp.save_figure(figure, arguments.output, dpi=arguments.dpi)
    print(f"Saved {saved}")


if __name__ == "__main__":
    main()
