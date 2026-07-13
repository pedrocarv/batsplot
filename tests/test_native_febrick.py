from __future__ import annotations

import numpy as np

import batsplot as bp
from batsplot.visualization3d import _build_mesh
from tests.tdv112_fixture import write_febrick_fixture


def test_native_reads_febrick_and_builds_mesh(tmp_path):
    path = write_febrick_fixture(tmp_path / "brick.plt")

    data = bp.read(path, backend="native", section="3d", cache=False)
    zone = data.zone()

    assert zone.zone_type == "FEBrick"
    assert zone.spatial_dimension == 3
    assert zone.connectivity.dtype == np.dtype("int32")
    np.testing.assert_array_equal(zone.connectivity, [np.arange(8)])
    assert np.isfinite(zone["density"]).all()

    mesh = _build_mesh(data)
    assert mesh.n_points == 8
    assert mesh.n_cells == 1
    assert mesh.bounds == (0.0, 1.0, 0.0, 1.0, 0.0, 1.0)
