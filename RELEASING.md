# Releasing batsplot

The package version lives only in `src/batsplot/_version.py`. Release tags use
the matching `vX.Y.Z` form.

## Release checklist

1. Move relevant entries from `Unreleased` in `CHANGELOG.md` into a dated
   version section.
2. Set `__version__` in `src/batsplot/_version.py` and confirm it matches the
   changelog heading.
3. Confirm the working tree is clean and the intended branch is up to date.
4. Run the critical local checks:

   ```bash
   python -m compileall -q src
   PYTHONPATH=src python -c "import batsplot; print(batsplot.__version__)"
   PYTHONPATH=src python -m batsplot --version
   python -m build
   python -m twine check dist/*
   ```

   Install the `build` and `twine` tools only in a release environment if they
   are not already available.
5. Inspect the wheel contents and install the wheel in a clean environment for
   one import and CLI smoke check.
6. Commit the release changes, create an annotated `vX.Y.Z` tag, and push the
   commit and tag.
7. Create the GitHub release from the matching changelog section.
8. Publish the already-verified artifacts to PyPI only when explicitly desired.
9. Start the next `Unreleased` section if the release process changed it.

Do not include representative `.plt` data, generated plots, local caches, or
Tecplot installation files in release artifacts.
