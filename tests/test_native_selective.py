from __future__ import annotations

import numpy as np

import batsplot as bp
from batsplot.readers.native import _BinaryCursor
from tests.tdv112_fixture import write_fequad_fixture


def test_selective_read_only_loads_requested_block(tmp_path, monkeypatch):
    path = write_fequad_fixture(tmp_path / "quad.plt")
    loaded_counts = []
    original = _BinaryCursor.read_array

    def tracked(self, dtype, count, context):
        loaded_counts.append((count, context))
        return original(self, dtype, count, context)

    monkeypatch.setattr(_BinaryCursor, "read_array", tracked)
    data = bp.read(
        path,
        backend="native",
        variables=["density"],
        include_connectivity=False,
        section=None,
        cache=False,
    )

    assert data.variables == ("density",)
    assert loaded_counts == [(1, "zone 0 variable 2 data")]


def test_cache_preserves_native_connectivity_dtype(tmp_path):
    path = write_fequad_fixture(tmp_path / "quad.plt")
    cache_dir = tmp_path / "cache"

    first = bp.read(path, backend="native", cache=True, cache_dir=cache_dir, section=None)
    second = bp.read(path, backend="native", cache=True, cache_dir=cache_dir, section=None)

    assert first.zone().connectivity.dtype == np.dtype("int32")
    assert second.zone().connectivity.dtype == np.dtype("int32")
