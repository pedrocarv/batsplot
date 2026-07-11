# batsplot

`batsplot` is a small Python library for discovering, reading, and plotting
BATS-R-US Tecplot (`.plt`) output. Its public data objects do not depend on
Tecplot, keeping analysis and plotting code simple after a file has been read.

## Status

This is an early implementation. File catalogs, the normalized data model,
Tecplot batch conversion, in-process and subprocess PyTecplot readers, portable
NPZ caching, scalar cut plots, field-line overlays, species panels, and scalar
series export are in place.

## Installation

For development:

```bash
python -m pip install -e .
```

Reading binary Tecplot files requires a working Tecplot 360 installation. On
macOS, `batsplot` automatically discovers Tecplot's batch executable and
`pltview`; this path does not require PyTecplot to share an architecture with the
main Python environment.

## Quick start

```python
import batsplot as bp

run = bp.open_run("../Runs/0.5/IO2")
file = run.select(section="y=0", time_step=0)

data = bp.read(file)
style = bp.PlotStyle(scale="log", limits=(-20, 20))
fieldlines = bp.FieldlineStyle(seed_count=24)
fig, ax = bp.plot(
    data,
    "density.H+",
    style=style,
    fieldlines=True,
    fieldline_style=fieldlines,
)
```

Inspect a file without converting its field data:

```python
info = bp.inspect(file)
print(info.title)
print(info.variables)
print(info.units)
print(info.zones)
```

Plot the standard species comparison:

```python
fig, axes = bp.plot_species(
    data,
    species=["H+", "N+", "O+"],
    quantities=["density", "pressure"],
    shared_colorbars=True,
    fieldlines=True,
    style=bp.PlotStyle(scale="log"),
)
bp.save_figure(fig, "species-panels.png")
```

Load only the variables needed for that figure:

```python
variables = [
    "density.H+", "pressure.H+",
    "density.N+", "pressure.N+",
    "density.O+", "pressure.O+",
    "X [R]", "Z [R]",
]
data = bp.read(file, variables=variables)
```

Cut coordinates are added automatically when a variable filter is supplied. Use
`include_field=True` to also load the configured in-plane magnetic field:

```python
data = bp.read(file, variables=["density.H+"], include_field=True)
```

Density panels convert the stored mass density from `amu/cm^3` to number density
in `cm^-3` using the configured ion mass. Pressure remains in nPa. When shared
colorbars are enabled, all species in a quantity row use exactly the same norm.

The runnable version of this workflow is in
[`examples/species_panels.py`](examples/species_panels.py).

## Portable cache

Enable the versioned NPZ cache for repeated reads:

```python
data = bp.read(file, cache=True)
```

The default cache directory is `.batsplot-cache`. It can be changed per call:

```python
data = bp.read(file, cache=True, cache_dir="/path/to/cache")
```

Cache keys include the source file size and modification time, selected zone and
variables, and the active configuration. Use `refresh=True` to force conversion.

Datasets can also be saved and loaded directly:

```python
bp.save_dataset(data, "cut-data.npz")
data = bp.load_dataset("cut-data.npz")
```

## Tecplot reader backends

The default `backend="auto"` prefers Tecplot's batch converter when it is
available. It loads only the requested zone and variables, writes a temporary
BLOCK-packed ASCII file, parses it into NumPy arrays, and removes the temporary
file. This avoids Python and NumPy architecture conflicts.

For a nonstandard Tecplot installation, configure the tools explicitly:

```python
data = bp.read(
    file,
    backend="tecplot-batch",
    batch_executable="/path/to/tec360",
    pltview_executable="/path/to/pltview",
)
```

The equivalent environment variables are `BATSPLOT_TECPLOT_BATCH` and
`BATSPLOT_PLTVIEW`.

### Isolated PyTecplot runtime

If PyTecplot only works in Tecplot's bundled Python environment, keep the main
analysis process independent and select the subprocess backend:

```python
data = bp.read(
    file,
    backend="subprocess",
    subprocess_python="/path/to/tecplot/python",
    subprocess_environment={"DYLD_LIBRARY_PATH": "/path/to/tecplot/libraries"},
    cache=True,
)
```

Set `BATSPLOT_TECPLOT_PYTHON` to make `backend="auto"` choose that interpreter
when no batch installation is discovered. The direct in-process backend remains
available as `backend="pytecplot"`.

## Plot series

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

## Command line

Installing the project exposes a `batsplot` command. The same interface is
available without installation as `python -m batsplot` when `src` is on
`PYTHONPATH`.

Inspect a file without loading its arrays:

```bash
batsplot inspect cut.plt
batsplot inspect cut.plt --json
```

Summarize the files in a run directory:

```bash
batsplot inventory ../Runs/0.5/IO2
```

Plot one scalar variable:

```bash
batsplot plot cut.plt 'density.H+' \
  --fieldlines --scale log -o plots/hydrogen-density.png
```

Create the standard species comparison:

```bash
batsplot species cut.plt \
  --fieldlines --fieldline-count 24 --scale log \
  -o plots/species-panels.png
```

CLI reads use the portable cache by default. Add `--no-cache` to disable it or
`--refresh` to rebuild it.

## Design principles

- Tecplot is imported lazily and isolated behind a reader backend.
- Returned datasets contain NumPy arrays, not live Tecplot objects.
- Cached datasets use versioned NPZ/JSON data and never pickle.
- Friendly aliases such as `density.H+` retain their original source names.
- File naming, species, cut coordinates, and transformations are configurable.
- Plot functions accept existing Matplotlib axes and return their artists' figure
  and axes.

## Configuration

Start with the built-in configuration:

```python
config = bp.Config.default()
```

Or load overrides from TOML:

```python
config = bp.Config.from_toml("batsplot.toml")
data = bp.read(file, config=config)
```

Example section override:

```toml
[sections."y=0"]
coordinates = ["X [R]", "Z [R]"]
labels = ["X [R]", "Z [R]"]
field = ["B_x [nT]", "B_z [nT]"]
flip = ["X [R]", "B_x [nT]"]
```
