# batsplot

`batsplot` is a small Python library for discovering, reading, and plotting
BATS-R-US Tecplot (`.plt`) output. Its public data objects do not depend on
Tecplot, keeping analysis and plotting code simple after a file has been read.

## Status

This is an early implementation. File catalogs, the normalized data model, the
PyTecplot reader, scalar cut plots, and density/pressure species panels are in
place. A portable conversion cache and subprocess reader are planned next.

## Installation

For development:

```bash
python -m pip install -e .
```

Reading binary Tecplot files also requires PyTecplot and a working Tecplot 360
runtime. Tecplot may need Python to be launched through its `tec360-env` script.

## Quick start

```python
import batsplot as bp

run = bp.open_run("../Runs/0.5/IO2")
file = run.select(section="y=0", time_step=0)

data = bp.read(file)
fig, ax = bp.plot(data, "density.H+")
```

Plot the standard species comparison:

```python
fig, axes = bp.plot_species(
    data,
    species=["H+", "N+", "O+"],
    quantities=["density", "pressure"],
    scale="log",
)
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

## Design principles

- Tecplot is imported lazily and isolated behind a reader backend.
- Returned datasets contain NumPy arrays, not live Tecplot objects.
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

