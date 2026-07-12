"""Create the standard BATS-R-US density and pressure comparison figure."""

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
    parser.add_argument("--output", type=Path, default=Path("species-panels.png"))
    parser.add_argument("--dpi", type=int, default=300)
    arguments = parser.parse_args()

    info = bp.inspect(arguments.input)
    print(f"{info.title}: {len(info.variables)} variables, {len(info.zones)} zone(s)")

    species = ("H+", "N+", "O+")
    variables = [
        f"{quantity}.{name}"
        for quantity in ("density", "pressure")
        for name in species
    ]
    data = bp.read(
        arguments.input,
        variables=variables,
        include_field=True,
        cache=True,
    )
    plot_style = bp.PlotStyle(scale="log", limits=(-20.0, 20.0))
    fieldline_style = bp.FieldlineStyle(seed_count=24, alpha=0.45)
    figure, _ = bp.plot_species(
        data,
        species=species,
        quantities=("density", "pressure"),
        shared_colorbars=True,
        fieldlines=True,
        style=plot_style,
        fieldline_style=fieldline_style,
    )
    saved = bp.save_figure(figure, arguments.output, dpi=arguments.dpi)
    print(f"Saved {saved}")


if __name__ == "__main__":
    main()
