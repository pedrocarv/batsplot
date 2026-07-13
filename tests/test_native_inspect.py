from __future__ import annotations

import pytest

import batsplot as bp
from batsplot.readers.native import NativePltError
from tests.tdv112_fixture import write_metadata_fixture


@pytest.mark.parametrize("endian", ["<", ">"])
def test_native_inspection(tmp_path, endian):
    path = write_metadata_fixture(tmp_path / "fixture.plt", endian=endian)

    info = bp.inspect(path)

    assert info.title == "Synthetic BATS data"
    assert info.variables == ("X [R]", "Y [R]", "Rho [amu/cm^3]")
    assert info.units == {"X [R]": "R", "Y [R]": "R", "Rho [amu/cm^3]": "amu/cm^3"}
    assert len(info.zones) == 1
    assert info.zones[0].zone_type == "Quad"
    assert info.zones[0].num_points == 4
    assert info.zones[0].num_elements == 1
    assert info.zones[0].value_locations == ("nodal", "nodal", "cell")


def test_native_inspection_rejects_bad_magic(tmp_path):
    path = tmp_path / "bad.plt"
    path.write_bytes(b"not-a-plt")

    with pytest.raises(NativePltError, match="expected '#!TDV112'"):
        bp.inspect(path)


def test_native_inspection_reports_truncation(tmp_path):
    path = write_metadata_fixture(tmp_path / "truncated.plt")
    path.write_bytes(path.read_bytes()[:-2])

    with pytest.raises(NativePltError, match="file ended while reading"):
        bp.inspect(path)
