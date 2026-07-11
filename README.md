# batsplot

`batsplot` makes BATS-R-US Tecplot (`.plt`) output easy to inspect, read, and
plot from Python or the command line.

![BATS-R-US H+, N+, and O+ density and pressure panels](docs/images/species-panels.png)

## What it does

- Finds and filters BATS-R-US output files by cut, time step, and dump index.
- Reads selected variables and zones instead of loading everything.
- Exposes ordinary NumPy arrays—no Tecplot objects leak into analysis code.
- Provides friendly names such as `density.H+` and `pressure.O+`.
- Plots finite-element cuts, logarithmic scalar fields, magnetic field lines,
  reference bodies, and multi-species comparisons.
- Caches converted data in portable, versioned NPZ files.
- Includes both a Python API and a `batsplot` command-line program.

## Requirements

- Python 3.10 or newer
- NumPy and Matplotlib
- Tecplot 360 for the first read of a binary `.plt` file

On macOS, `batsplot` automatically discovers Tecplot 360 and its `pltview`
utility. Once a file has been cached, subsequent reads use the NPZ cache and do
not launch Tecplot again.

## Installation

The project is currently installed directly from GitHub:

```bash
python -m pip install git+https://github.com/pedrocarv/batsplot.git
```

For development:

```bash
git clone https://github.com/pedrocarv/batsplot.git
cd batsplot
python -m pip install -e .
```

Confirm the command is available:

```bash
batsplot --version
```

## Quick start

### 1. Inspect a file

Inspection reads metadata without converting the field arrays:

```python
import batsplot as bp

info = bp.inspect("y=0_var_1_t00093000_n01033276.plt")
print(info.title)
print(info.variables)
print(info.units)
print(info.zones)
```

The command-line equivalent is:

```bash
batsplot inspect y=0_var_1_t00093000_n01033276.plt
```

### 2. Read only what you need

```python
data = bp.read(
    "y=0_var_1_t00093000_n01033276.plt",
    variables=["density.H+"],
    include_field=True,
    cache=True,
)

print(data.variables)
print(data.zone()["density.H+"])
print(data.zone().units["density.H+"])
```

Coordinate variables are included automatically. `include_field=True` also
loads the two magnetic-field components appropriate for the selected cut.

### 3. Make a plot

```python
style = bp.PlotStyle(
    scale="log",
    limits=(-20, 20),
    cmap="turbo",
)

fieldlines = bp.FieldlineStyle(
    seed_count=24,
    alpha=0.45,
)

figure, ax = bp.plot(
    data,
    "density.H+",
    style=style,
    fieldlines=True,
    fieldline_style=fieldlines,
    title="H+ Mass Density",
    colorbar_label="Mass density [amu cm$^{-3}$]",
)

bp.save_figure(figure, "hydrogen-density.png")
```

![Hydrogen mass-density cut with magnetic field lines](docs/images/hydrogen-density.png)

The complete runnable script is
[`examples/scalar_plot.py`](examples/scalar_plot.py).

## Species density and pressure panels

`plot_species` converts the stored mass densities from `amu/cm^3` to number
densities in `cm^-3` using the configured ion masses. Pressure remains in nPa.

```python
species = ["H+", "N+", "O+"]
variables = [
    f"{quantity}.{name}"
    for quantity in ("density", "pressure")
    for name in species
]

data = bp.read(
    "cut.plt",
    variables=variables,
    include_field=True,
    cache=True,
)

figure, axes = bp.plot_species(
    data,
    species=species,
    quantities=["density", "pressure"],
    shared_colorbars=True,
    fieldlines=True,
    style=bp.PlotStyle(scale="log", limits=(-20, 20)),
    fieldline_style=bp.FieldlineStyle(seed_count=24),
)

bp.save_figure(figure, "species-panels.png")
```

![Shared-scale species density and pressure comparison](docs/images/species-panels.png)

Shared colorbars give every species in a row exactly the same normalization,
making cross-species comparisons meaningful. See
[`examples/species_panels.py`](examples/species_panels.py) for the runnable
version.

## Command-line examples

Inspect a file or emit machine-readable JSON:

```bash
batsplot inspect cut.plt
batsplot inspect cut.plt --json
```

Summarize a run directory:

```bash
batsplot inventory ../Runs/0.5/IO2
```

Plot one variable:

```bash
batsplot plot cut.plt 'density.H+' \
  --fieldlines --fieldline-count 24 --scale log \
  -o plots/hydrogen-density.png
```

Create the standard species comparison:

```bash
batsplot species cut.plt \
  --fieldlines --fieldline-count 24 --scale log \
  -o plots/species-panels.png
```

CLI reads use the cache by default. Add `--no-cache` to disable it or
`--refresh` to rebuild it.

## Working with a run directory

File names following the BATS-R-US convention can be searched as a catalog:

```python
run = bp.open_run("../Runs/0.5/IO2")

print(run.inventory())
print(run.times(section="y=0"))

file = run.select(section="y=0", time_step=93000)
data = bp.read(file, variables=["pressure.O+"], cache=True)
```

Create the same scalar plot for a series of files:

```python
saved = bp.plot_series(
    run,
    "density.H+",
    "plots/y0",
    section="y=0",
    read_options={"cache": True},
    plot_options={"scale": "log", "fieldlines": True},
)
```

## Friendly variable names

The default configuration provides these aliases:

| batsplot name | Tecplot variable | Plot interpretation |
|---|---|---|
| `density.H+` | `Rho^Hp [amu/cm^3]` | H+ mass density |
| `density.N+` | `Rho^Np [amu/cm^3]` | N+ mass density |
| `density.O+` | `Rho^Op [amu/cm^3]` | O+ mass density |
| `pressure.H+` | `P^Hp [nPa]` | H+ pressure |
| `pressure.N+` | `P^Np [nPa]` | N+ pressure |
| `pressure.O+` | `P^Op [nPa]` | O+ pressure |

All original variable names and inferred units remain available through
`zone.original_names` and `zone.units`.

## Cache behavior

```python
data = bp.read("cut.plt", cache=True)
```

The default cache directory is `.batsplot-cache`. Cache keys include:

- Source path, size, and modification time
- Selected zone and variables
- Active species and cut configuration
- Cache schema version

Force conversion again with `refresh=True`, or choose another location with
`cache_dir="/path/to/cache"`.

Normalized datasets can also be saved explicitly:

```python
bp.save_dataset(data, "cut-data.npz")
data = bp.load_dataset("cut-data.npz")
```

## Configuring species and cut planes

Built-in defaults cover H+, N+, O+, `y=0`, and `z=0` cuts:

```python
config = bp.Config.default()
```

Override or extend them with TOML:

```toml
[sections."y=0"]
coordinates = ["X [R]", "Z [R]"]
labels = ["X [R]", "Z [R]"]
field = ["B_x [nT]", "B_z [nT]"]
flip = ["X [R]", "B_x [nT]"]

[species."He+"]
label = "He+"
mass_amu = 4.0
density = "Rho^Hep [amu/cm^3]"
pressure = "P^Hep [nPa]"
```

```python
config = bp.Config.from_toml("batsplot.toml")
data = bp.read("cut.plt", config=config, cache=True)
```

## Tecplot backends

`backend="auto"` prefers Tecplot 360's batch converter. It exports only the
requested zone and variables to a temporary BLOCK-packed ASCII file, converts
that data to NumPy arrays, and removes the temporary file.

For a nonstandard installation:

```python
data = bp.read(
    "cut.plt",
    backend="tecplot-batch",
    batch_executable="/path/to/tec360",
    pltview_executable="/path/to/pltview",
)
```

The same paths can be provided through `BATSPLOT_TECPLOT_BATCH` and
`BATSPLOT_PLTVIEW`. Direct and isolated PyTecplot backends are also available as
`backend="pytecplot"` and `backend="subprocess"`.

## Current scope

The current release is focused on classic Tecplot finite-element cut files. The
provided `y=0` quadrilateral sample is used for critical visual validation.
Support for additional ordered, 3-D, and multi-zone BATS-R-US outputs will be
expanded as representative files become available.

The sample `.plt` data are intentionally not stored in Git. The images above
were generated from a local BATS-R-US output file and are included only as usage
examples.

## License

MIT
