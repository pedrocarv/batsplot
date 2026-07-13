from __future__ import annotations

import numpy as np

import batsplot as bp
from tests.tdv112_fixture import write_fequad_fixture, write_shared_fequad_fixture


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


def test_native_resolves_sharing_and_passive_variables(tmp_path):
    path = write_shared_fequad_fixture(tmp_path / "shared.plt")

    data = bp.read(path, backend="native", zone=None, section=None, cache=False)

    assert data.zones[0].variables == ("X [R]", "density")
    assert data.zones[1].variables == ("X [R]",)
    np.testing.assert_array_equal(data.zones[1]["X [R]"], data.zones[0]["X [R]"])
    np.testing.assert_array_equal(
        data.zones[1].connectivity, data.zones[0].connectivity
    )

    with np.testing.assert_raises_regex(ValueError, "is passive"):
        bp.read(
            path,
            backend="native",
            zone="second",
            variables=["density"],
            section=None,
            cache=False,
        )
