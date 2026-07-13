from __future__ import annotations

import numpy as np

import batsplot as bp
from tests.tdv112_fixture import write_fequad_fixture


def test_native_reads_fequad_values_and_connectivity(tmp_path):
    path = write_fequad_fixture(tmp_path / "quad.plt")

    data = bp.read(path, backend="native", section=None, cache=False)
    zone = data.zone()

    assert data.metadata == {"backend": "native", "format": "TDV112"}
    assert zone.zone_type == "FEQuadrilateral"
    assert zone["X [R]"].dtype == np.dtype("float32")
    assert zone["Y [R]"].dtype == np.dtype("float64")
    assert zone["density"].dtype == np.dtype("int32")
    np.testing.assert_array_equal(zone["density"], [7])
    np.testing.assert_array_equal(zone.connectivity, [[0, 1, 2, 3]])
    assert zone.connectivity.dtype == np.dtype("int32")
    assert zone.location("density") == "cell"
    assert zone.original_names["density"] == "Rho [amu/cm^3]"


def test_native_fequad_honors_requested_variables(tmp_path):
    path = write_fequad_fixture(tmp_path / "quad.plt")

    data = bp.read(
        path,
        backend="native",
        variables=["Rho [amu/cm^3]"],
        include_connectivity=False,
        section=None,
        cache=False,
    )

    assert data.variables == ("density",)
    assert data.zone().connectivity is None
