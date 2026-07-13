# Changelog

All notable changes to batsplot will be documented in this file. This project
follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Native NumPy-based TDV112 metadata and FEQuad/FEBrick data reading, including
  selective variables, shared data, and zero-copy connectivity skipping.
- Optional PyVista/VTK visualization of 3-D FEBrick datasets.
- Axis-aligned and oblique Matplotlib slices extracted from 3-D meshes.
- Composable orthogonal slices, isosurfaces, RK45 magnetic field lines, and
  bounded-memory volume rendering with interactive and PNG output.
- Added a memory-isolated static 3-D gallery notebook for large meshes.
- Executed Jupyter walkthrough with widget-controlled interactive 3-D scenes.

### Removed

- Tecplot 360, PyTecplot, `pltview`, batch-conversion, and subprocess reader
  dependencies after exact equivalence validation on the representative files.

## [0.1.0] - 2026-07-11

### Added

- Read BATS-R-US Tecplot files through PyTecplot, an isolated Python runtime,
  or Tecplot 360 batch conversion.
- Inspect files and discover standard BATS-R-US output in run directories.
- Portable, versioned NPZ caching of normalized datasets.
- Scalar, field-line, species-panel, and batch-series plotting APIs.
- Command-line commands for inspection, inventory, scalar plots, and species
  plots.
- Configurable species, cut-plane, and plotting conventions.
- Validated `y=0` and `z=0` quadrilateral cuts plus 3-D brick field reads.
- Nodal and cell-centered value-location metadata, ordered-grid handling, and
  multi-zone batch reads.
- Generic single-fluid aliases and memory-reduced 3-D reads without connectivity.
- Reused triangulation and field interpolation across multi-panel figures.
- Derived number-density/vector-magnitude helpers and arbitrary variable grids.

[Unreleased]: https://github.com/pedrocarv/batsplot/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/pedrocarv/batsplot/releases/tag/v0.1.0
