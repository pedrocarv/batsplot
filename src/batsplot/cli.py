"""Command-line interface for batsplot."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from batsplot.catalog import open_run
from batsplot.io import inspect, read
from batsplot.styles import FieldlineStyle, PlotStyle
from batsplot._version import __version__


def _zone(value: str) -> int | str:
    try:
        return int(value)
    except ValueError:
        return value


def _add_read_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--zone", type=_zone, default=0, help="zero-based zone index or name")
    parser.add_argument(
        "--backend",
        choices=("auto", "native", "tecplot-batch", "pytecplot", "subprocess"),
        default="auto",
        help="reader backend (auto uses the native TDV112 reader)",
    )
    parser.add_argument("--cache-dir", type=Path, default=Path(".batsplot-cache"))
    parser.add_argument("--no-cache", action="store_true", help="disable the conversion cache")
    parser.add_argument("--refresh", action="store_true", help="rebuild cached data")


def _add_plot_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--scale", choices=("auto", "linear", "log"), default="auto")
    parser.add_argument("--cmap", default="turbo")
    parser.add_argument("--limits", nargs=2, type=float, metavar=("MIN", "MAX"), default=(-20, 20))
    parser.add_argument("--no-limits", action="store_true")
    parser.add_argument("--fieldlines", action="store_true")
    parser.add_argument("--fieldline-count", type=int)
    parser.add_argument("--fieldline-grid-size", type=int, default=600)
    parser.add_argument(
        "--fieldline-interpolation",
        choices=("linear", "cubic"),
        default="linear",
    )
    parser.add_argument("--fieldline-smoothing", type=int, default=2)
    parser.add_argument("--fieldline-step", type=float)
    parser.add_argument("--fieldline-max-length", type=float)
    parser.add_argument("--dpi", type=int, default=300)


def _read_options(arguments: argparse.Namespace) -> dict[str, object]:
    return {
        "zone": arguments.zone,
        "backend": arguments.backend,
        "cache": not arguments.no_cache,
        "cache_dir": arguments.cache_dir,
        "refresh": arguments.refresh,
    }


def _styles(arguments: argparse.Namespace) -> tuple[PlotStyle, FieldlineStyle]:
    limits = None if arguments.no_limits else tuple(arguments.limits)
    return (
        PlotStyle(cmap=arguments.cmap, scale=arguments.scale, limits=limits),
        FieldlineStyle(
            grid_size=arguments.fieldline_grid_size,
            interpolation=arguments.fieldline_interpolation,
            smoothing=arguments.fieldline_smoothing,
            seed_count=arguments.fieldline_count,
            integration_step=arguments.fieldline_step,
            max_length=arguments.fieldline_max_length,
        ),
    )


def _command_inspect(arguments: argparse.Namespace) -> int:
    info = inspect(arguments.input)
    if arguments.json:
        print(
            json.dumps(
                {
                    "title": info.title,
                    "variables": list(info.variables),
                    "units": info.units,
                    "zones": [
                        {
                            "index": zone.index,
                            "name": zone.name,
                            "num_points": zone.num_points,
                            "num_elements": zone.num_elements,
                            "zone_type": zone.zone_type,
                            "value_locations": list(zone.value_locations),
                        }
                        for zone in info.zones
                    ],
                },
                indent=2,
            )
        )
        return 0
    print(info.title)
    print(f"Zones: {len(info.zones)} | Variables: {len(info.variables)}")
    for zone in info.zones:
        print(
            f"  [{zone.index}] {zone.name}: {zone.zone_type}, "
            f"{zone.num_points} points, {zone.num_elements} elements"
        )
        if zone.value_locations:
            counts = {
                location: zone.value_locations.count(location)
                for location in sorted(set(zone.value_locations))
            }
            print(
                "      values: "
                + ", ".join(f"{count} {location}" for location, count in counts.items())
            )
    print("Variables:")
    for index, name in enumerate(info.variables):
        unit = info.units.get(name)
        print(f"  [{index}] {name}" + (f" ({unit})" if unit else ""))
    return 0


def _command_inventory(arguments: argparse.Namespace) -> int:
    inventory = open_run(arguments.directory, recursive=arguments.recursive).inventory()
    if arguments.json:
        print(json.dumps(inventory, indent=2))
        return 0
    if not inventory:
        print("No matching .plt files found")
        return 0
    print(f"{'Section':<18} {'Var ID':>8} {'Files':>8}")
    for item in inventory:
        print(f"{item['section']:<18} {item['var_id']:>8} {item['count']:>8}")
    return 0


def _command_plot(arguments: argparse.Namespace) -> int:
    from batsplot.plotting import plot, save_figure

    data = read(
        arguments.input,
        variables=[arguments.variable],
        include_field=arguments.fieldlines,
        **_read_options(arguments),
    )
    plot_style, fieldline_style = _styles(arguments)
    figure, _ = plot(
        data,
        arguments.variable,
        style=plot_style,
        fieldlines=arguments.fieldlines,
        fieldline_style=fieldline_style,
    )
    destination = save_figure(figure, arguments.output, dpi=arguments.dpi, close=True)
    print(destination)
    return 0


def _command_species(arguments: argparse.Namespace) -> int:
    from batsplot.plotting import plot_species, save_figure

    variables = [
        f"{quantity}.{species}"
        for quantity in arguments.quantities
        for species in arguments.species
    ]
    data = read(
        arguments.input,
        variables=variables,
        include_field=arguments.fieldlines,
        **_read_options(arguments),
    )
    plot_style, fieldline_style = _styles(arguments)
    figure, _ = plot_species(
        data,
        species=arguments.species,
        quantities=arguments.quantities,
        shared_colorbars=not arguments.individual_colorbars,
        fieldlines=arguments.fieldlines,
        style=plot_style,
        fieldline_style=fieldline_style,
    )
    destination = save_figure(figure, arguments.output, dpi=arguments.dpi, close=True)
    print(destination)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="batsplot",
        description="Read and plot BATS-R-US Tecplot output",
    )
    parser.add_argument("--version", action="version", version=f"batsplot {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    inspect_parser = commands.add_parser("inspect", help="show file metadata without loading data")
    inspect_parser.add_argument("input", type=Path)
    inspect_parser.add_argument("--json", action="store_true")
    inspect_parser.set_defaults(handler=_command_inspect)

    inventory_parser = commands.add_parser("inventory", help="summarize a run directory")
    inventory_parser.add_argument("directory", type=Path)
    inventory_parser.add_argument("--recursive", action="store_true")
    inventory_parser.add_argument("--json", action="store_true")
    inventory_parser.set_defaults(handler=_command_inventory)

    plot_parser = commands.add_parser("plot", help="plot one scalar variable")
    plot_parser.add_argument("input", type=Path)
    plot_parser.add_argument("variable")
    _add_read_options(plot_parser)
    _add_plot_options(plot_parser)
    plot_parser.set_defaults(handler=_command_plot)

    species_parser = commands.add_parser("species", help="plot density and pressure by species")
    species_parser.add_argument("input", type=Path)
    species_parser.add_argument("--species", nargs="+", default=["H+", "N+", "O+"])
    species_parser.add_argument("--quantities", nargs="+", default=["density", "pressure"])
    species_parser.add_argument("--individual-colorbars", action="store_true")
    _add_read_options(species_parser)
    _add_plot_options(species_parser)
    species_parser.set_defaults(handler=_command_species)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    try:
        return int(arguments.handler(arguments))
    except (FileNotFoundError, ImportError, IndexError, KeyError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"batsplot: error: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
