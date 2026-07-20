<p align="center">
  <img src="docs/images/branding/batsplot-logo-v3-domain.png"
       alt="batsplot logo: a BATS-R-US magnetosphere simulation domain in Python colors"
       width="760">
</p>

<h1 align="center">batsplot</h1>

<p align="center">
  <strong>Read, inspect, and visualize BATS-R-US Tecplot output directly in Python.</strong>
</p>

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Platforms" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20%7C%20macOS-0B2545">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-FFD343">
</p>

<p align="center">
  <a href="#installation">Installation</a> ·
  <a href="#make-your-first-plot">First plot</a> ·
  <a href="#python-quick-start">Python API</a> ·
  <a href="#three-dimensional-visualization">3-D visualization</a> ·
  <a href="#command-line-reference">Command line</a>
</p>

`batsplot` is a lightweight Python library and command-line tool for
BATS-R-US/SWMF Tecplot (`.plt`) files. It reads supported TDV112 data directly,
selects only the variables and zones you request, and returns ordinary NumPy
arrays for analysis or publication-ready visualization. Tecplot 360 and
PyTecplot are not required.

> **Looking for a desktop application?**
> [BATSView](https://github.com/pedrocarv/batsview) provides an interactive
> Windows, Linux, and macOS interface. `batsplot` is the Python library for
> scripts, notebooks, reproducible analysis, and automated figure generation.

## Why batsplot?

- Open supported binary `.plt` files without a Tecplot installation.
- Inspect metadata before loading large arrays.
- Read selected variables and zones instead of the complete file.
- Work with familiar names such as `density.H+`, `pressure.O+`, and
  `magnetic_field.x`.
- Plot 2-D finite-element cuts, magnetic field lines, species comparisons,
  3-D slices, isosurfaces, field lines, and volume renderings.
- Browse a simulation run by cut, timestep, and dump index.
- Cache normalized data in portable, versioned NPZ files.
- Use the same reader from Python, Jupyter, shell scripts, or batch jobs.

![BATS-R-US H+, N+, and O+ density and pressure panels](docs/images/species-panels.png)

## Requirements

- Python 3.10 or newer
- NumPy and Matplotlib, installed automatically
- PyVista/VTK only when using the optional 3-D features

The library is pure Python apart from its standard scientific dependencies and
works on Linux, Windows, and macOS.

## Installation

The project is currently installed directly from GitHub. Using a virtual
environment is recommended so batsplot and its dependencies remain isolated
from the system Python installation.

### Linux and macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install git+https://github.com/pedrocarv/batsplot.git
```

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install git+https://github.com/pedrocarv/batsplot.git
```

Confirm that the installation succeeded:

```bash
batsplot --version
batsplot --help
```

If the shell cannot find `batsplot`, use `python -m batsplot --help` from the
activated environment.

To enable interactive 3-D visualization, install the optional PyVista/VTK
dependencies instead of the base package:

```bash
python -m pip install "batsplot[visualization3d] @ git+https://github.com/pedrocarv/batsplot.git"
```

<details>
<summary><strong>Install a development checkout</strong></summary>

```bash
git clone https://github.com/pedrocarv/batsplot.git
cd batsplot
python -m pip install -e ".[dev]"
```

</details>

## Make your first plot

`batsplot` is a library rather than an application that must be launched. After
installation, either run the `batsplot` command or import `batsplot` in a
Python script or notebook.

Start by inspecting a file. This reads its title, zones, dimensions, and
variable names without loading the complete field data:

```bash
batsplot inspect /path/to/y=0_var_1_t00093000_n01033276.plt
```

Then render a scalar variable to PNG:

```bash
batsplot plot /path/to/y=0_var_1_t00093000_n01033276.plt "density.H+" \
  --scale log --fieldlines --fieldline-count 24 \
  --output hydrogen-density.png
```

Replace `density.H+` with a variable available in your file—for example,
`density`, `pressure`, or `pressure.O+`. The output path is printed when the
image has been saved.

To summarize every matching file in a BATS-R-US run directory:

```bash
batsplot inventory /path/to/run --recursive
```

## Python quick start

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

## Command-line reference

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

[species."He+"]
label = "He+"
mass_amu = 4.0
density = "Rho^Hep [amu/cm^3]"
pressure = "P^Hep [nPa]"
```

The built-in cut definitions preserve the source-file coordinates, including
the standard `+X` sunward convention. Add a `flip` list to a custom section
only when importing data written in another coordinate convention.

```python
config = bp.Config.from_toml("batsplot.toml")
data = bp.read("cut.plt", config=config, cache=True)
```

## Native reader

`backend="auto"` and `backend="native"` use batsplot's built-in TDV112 reader.
The reader seeks directly to requested variable blocks and can skip the element
connectivity when `include_connectivity=False`. It never silently falls back to
an external reader. Tecplot 360, PyTecplot, `pltview`, and Tecplot batch tools
are not used or required.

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
