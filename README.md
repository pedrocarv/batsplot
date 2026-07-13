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

The built-in TDV112 reader opens supported binary `.plt` files directly. A
Tecplot installation is not required for normal use.

## Installation

The project is currently installed directly from GitHub:

```bash
python -m pip install git+https://github.com/pedrocarv/batsplot.git
```

Install the optional PyVista/VTK backend for three-dimensional visualization:

```bash
python -m pip install "batsplot[visualization3d] @ git+https://github.com/pedrocarv/batsplot.git"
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
    grid_size=600,
    interpolation="linear",
    smoothing=2,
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

```bash
python examples/scalar_plot.py /path/to/cut.plt
# The input=/path/to/cut.plt form is also accepted.
```

Seeded field lines use fourth-order Runge-Kutta integration on a lightly
smoothed vector grid, producing smooth paths without interpolation overshoot.
For faster exploratory plots, use
`FieldlineStyle(grid_size=400, smoothing=0)` instead. Advanced users can tune
`integration_step` and `max_length`; their defaults adapt to the plot domain.

## Three-dimensional visualization

The optional PyVista backend extracts publication-style planar cuts and builds
interactive 3-D scenes from finite-element brick files. Load only the scalar
fields you need, but retain connectivity. Add `include_field=True` when the
image needs magnetic field lines:

```python
data = bp.read(
    "3d__var_3_t00002500_n00055550.plt",
    variables=["density"],
    include_field=True,
    include_connectivity=True,
    cache=True,
)
```

Extract any axis-aligned plane as a normal Matplotlib figure:

```python
figure, ax = bp.plot_slice(
    data,
    "density",
    plane="z",
    value=0.0,
    fieldlines=True,
    style=bp.PlotStyle(scale="log", limits=(-20, 20)),
    fieldline_style=bp.FieldlineStyle(seed_count=24),
)
bp.save_figure(figure, "slice3d.png")
```

Use `origin=(x, y, z)` and `normal=(nx, ny, nz)` instead of `plane` and
`value` for an oblique cut.

![Planar density slice extracted from a 3-D file](docs/images/3d-slice.png)

The 3-D functions return a PyVista `Plotter`. They can create a scene or add a
layer to an existing one:

```python
style3d = bp.Plot3DStyle(scale="log", background="white")

scene = bp.plot_slices3d(
    data,
    "density",
    planes={"y": 0.0, "z": 0.0},
    opacity=0.65,
    style=style3d,
)
bp.plot_isosurface(
    data,
    "density",
    levels=[20.0],
    opacity=0.3,
    style=style3d,
    plotter=scene,
)
bp.plot_fieldlines3d(
    data,
    seed_count=64,
    seed_radius=2.5,
    tube_radius=0.03,
    style=style3d,
    plotter=scene,
)

bp.save_scene(scene, "scene3d.png")
# Or explore it interactively with scene.show().
```

![Composed slices, isosurface, and field lines](docs/images/3d-scene.png)

Volume rendering automatically resamples the unstructured grid onto an
aspect-preserving uniform grid. The default longest-axis resolution of 192
bounds memory use; use `bounds=(xmin, xmax, ymin, ymax, zmin, zmax)` to focus
on a smaller region. A physical `threshold` makes lower-valued background
plasma transparent:

```python
volume = bp.plot_volume(
    data,
    "density",
    resolution=192,
    bounds=(-30.0, 30.0, -30.0, 30.0, -30.0, 30.0),
    opacity="sigmoid",
    threshold=6.0,
    style=bp.Plot3DStyle(scale="log", background="black", foreground="white"),
)
bp.save_scene(volume, "volume3d.png")
```

![Bounded-memory density volume rendering](docs/images/3d-volume.png)

Runnable examples are provided in `examples/slice3d.py`, `slices3d.py`,
`isosurface3d.py`, `fieldlines3d.py`, `volume3d.py`, and `scene3d.py`.

For large 3-D files, use the static gallery notebook. Each PyVista render runs
in a separate subprocess, saves a PNG, and exits before the notebook displays
the result. This prevents a heavy VTK scene from taking down the notebook
kernel:

```bash
python -m pip install -e ".[notebook]"
jupyter lab notebooks/static_3d_gallery.ipynb
```

`notebooks/interactive_3d.ipynb` remains available for smaller meshes where
interactive rotation is worth the additional browser and kernel memory.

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

## Derived variables and custom panels

Derived quantities remain ordinary backend-independent arrays. Add number
density or a vector magnitude to an immutable dataset, then plot any mixture of
loaded and derived variables:

```python
data = bp.derive_number_density(data, "H+")
data = bp.derive_vector_magnitude(
    data,
    "magnetic_field.in_plane_magnitude",
    ["magnetic_field.x", "magnetic_field.z"],
)

figure, axes = bp.plot_variables(
    data,
    ["number_density.H+", "magnetic_field.in_plane_magnitude"],
    columns=2,
    fieldlines=True,
    style=bp.PlotStyle(scale="log"),
)
```

Assign variables to the same `norm_groups` value when their panels should use
an identical normalization; `shared_colorbars=True` then gives the group one
colorbar. See [`examples/derived_panels.py`](examples/derived_panels.py) for a
complete multi-species example.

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
| `density` | `Rho [amu/cm^3]` | Single-fluid mass density |
| `pressure` | `P [nPa]` | Single-fluid pressure |
| `velocity.x` | `U_x [km/s]` | X velocity component |
| `magnetic_field.x` | `B_x [nT]` | X magnetic-field component |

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

For large 3-D files, omit returned element connectivity when only field values
and metadata are needed:

```python
data = bp.read(
    "3d__var_3_t00002500_n00055550.plt",
    variables=["density"],
    include_connectivity=False,
    cache=True,
)
```

The batch parser then stops before the multi-million-element connectivity block,
substantially reducing conversion memory. Two-dimensional plotting requires
connectivity, so leave the default enabled for cut plots.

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

## Reader backends

`backend="auto"` and `backend="native"` use batsplot's built-in TDV112 reader.
The reader seeks directly to requested variable blocks and can skip the element
connectivity when `include_connectivity=False`. It never silently falls back to
an external reader.

Tecplot-dependent readers remain temporarily available as explicit compatibility
backends. They are deprecated and will be removed after representative-file
equivalence is confirmed. For a nonstandard Tecplot installation:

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
`BATSPLOT_PLTVIEW`. Direct and isolated PyTecplot backends are temporarily
available as `backend="pytecplot"` and `backend="subprocess"`; these are intended
only for validating native-reader compatibility.

Maintainers can perform the memory-bounded compatibility gate with:

```bash
python scripts/compare_native_readers.py y=0_file.plt z=0_file.plt 3d_file.plt
```

The command compares one variable at a time and checks connectivity separately,
so the representative 3-D file never requires two fully populated datasets in
memory simultaneously.

## Current scope

The current release supports `y=0` and `z=0` finite-element quadrilateral cuts
and single-zone FEBrick 3-D visualization. The reader preserves nodal versus
cell-centered locations, handles multiple zones and shared data, and can load
selected 3-D fields without retaining connectivity when visualization is not
needed. Ordered zones, three-dimensional CLI commands, and animation are not yet
part of the public interface.

The sample `.plt` data are intentionally not stored in Git. The images above
were generated from a local BATS-R-US output file and are included only as usage
examples.

## License

MIT
