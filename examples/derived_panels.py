"""Plot backend-independent derived quantities alongside loaded variables."""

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
    parser.add_argument("--output", type=Path, default=Path("derived-panels.png"))
    parser.add_argument("--dpi", type=int, default=300)
    arguments = parser.parse_args()

    species = ("H+", "N+", "O+")
    data = bp.read(
        arguments.input,
        variables=[f"density.{name}" for name in species],
        include_field=True,
        cache=True,
    )
    for name in species:
        data = bp.derive_number_density(data, name)
    data = bp.derive_vector_magnitude(
        data,
        "magnetic_field.in_plane_magnitude",
        ("magnetic_field.x", "magnetic_field.z"),
    )

    number_densities = [f"number_density.{name}" for name in species]
    variables = [*number_densities, "magnetic_field.in_plane_magnitude"]
    figure, _ = bp.plot_variables(
        data,
        variables,
        columns=2,
        style=bp.PlotStyle(scale="log", limits=(-20, 20)),
        fieldlines=True,
        norm_groups={name: "ion number density" for name in number_densities},
        group_labels={"ion number density": "Number density [cm$^{-3}$]"},
        colorbar_labels={"magnetic_field.in_plane_magnitude": "|B| [nT]"},
        shared_colorbars=True,
        titles={
            **{
                f"number_density.{name}": f"{name} Number Density"
                for name in species
            },
            "magnetic_field.in_plane_magnitude": "In-plane |B|",
        },
    )
    saved = bp.save_figure(figure, arguments.output, dpi=arguments.dpi)
    print(f"Saved {saved}")


if __name__ == "__main__":
    main()
