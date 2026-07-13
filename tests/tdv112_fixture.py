"""Small TDV112 fixture writer used only by the reader tests."""

from __future__ import annotations

from pathlib import Path
import struct


def write_metadata_fixture(path: Path, *, endian: str = "<") -> Path:
    def i32(value: int) -> bytes:
        return struct.pack(endian + "i", value)

    def f32(value: float) -> bytes:
        return struct.pack(endian + "f", value)

    def f64(value: float) -> bytes:
        return struct.pack(endian + "d", value)

    def string(value: str) -> bytes:
        return b"".join(i32(byte) for byte in value.encode()) + i32(0)

    payload = bytearray(b"#!TDV112")
    payload += i32(1)
    payload += i32(0)
    payload += string("Synthetic BATS data")
    payload += i32(3)
    payload += string("X [R]") + string("Y [R]") + string("Rho [amu/cm^3]")
    payload += f32(299.0)
    payload += string("cut")
    payload += i32(-1) + i32(-1) + f64(0.0) + i32(-1)
    payload += i32(3)
    payload += i32(1) + i32(0) + i32(0) + i32(1)
    payload += i32(0) + i32(0)
    payload += i32(4) + i32(1)
    payload += i32(0) + i32(0) + i32(0)
    payload += i32(0)
    payload += f32(357.0)
    path.write_bytes(payload)
    return path


def write_fequad_fixture(path: Path, *, endian: str = "<") -> Path:
    write_metadata_fixture(path, endian=endian)
    payload = bytearray(path.read_bytes())

    def pack(code: str, *values) -> bytes:
        return struct.pack(endian + code * len(values), *values)

    payload += pack("f", 299.0)
    payload += pack("i", 1, 2, 3)
    payload += pack("i", 0)
    payload += pack("i", 0)
    payload += pack("i", -1)
    payload += pack("d", 0.0, 1.0, 10.0, 13.0, 7.0, 7.0)
    payload += pack("f", 0.0, 1.0, 1.0, 0.0)
    payload += pack("d", 10.0, 10.0, 13.0, 13.0)
    payload += pack("i", 7)
    payload += pack("i", 0, 1, 2, 3)
    path.write_bytes(payload)
    return path


def write_febrick_fixture(path: Path, *, endian: str = "<") -> Path:
    def pack(code: str, *values) -> bytes:
        return struct.pack(endian + code * len(values), *values)

    def string(value: str) -> bytes:
        return b"".join(pack("i", byte) for byte in value.encode()) + pack("i", 0)

    variables = ("X [R]", "Y [R]", "Z [R]", "Rho [amu/cm^3]")
    payload = bytearray(b"#!TDV112")
    payload += pack("i", 1, 0)
    payload += string("Synthetic 3D BATS data")
    payload += pack("i", len(variables))
    for variable in variables:
        payload += string(variable)
    payload += pack("f", 299.0)
    payload += string("volume")
    payload += pack("i", -1, -1) + pack("d", 0.0) + pack("i", -1, 5, 0, 0, 0)
    payload += pack("i", 8, 1, 0, 0, 0, 0)
    payload += pack("f", 357.0)

    arrays = (
        (0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0),
        (0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0),
        (0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0),
        (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0),
    )
    payload += pack("f", 299.0)
    payload += pack("i", 1, 1, 1, 1, 0, 0, -1)
    for values in arrays:
        payload += pack("d", min(values), max(values))
    for values in arrays:
        payload += pack("f", *values)
    payload += pack("i", *range(8))
    path.write_bytes(payload)
    return path


def write_shared_fequad_fixture(path: Path, *, endian: str = "<") -> Path:
    def pack(code: str, *values) -> bytes:
        return struct.pack(endian + code * len(values), *values)

    def string(value: str) -> bytes:
        return b"".join(pack("i", byte) for byte in value.encode()) + pack("i", 0)

    variables = ("X [R]", "Rho [amu/cm^3]")
    payload = bytearray(b"#!TDV112")
    payload += pack("i", 1, 0) + string("Shared BATS data") + pack("i", 2)
    for variable in variables:
        payload += string(variable)
    for name in ("first", "second"):
        payload += pack("f", 299.0) + string(name)
        payload += pack("i", -1, -1) + pack("d", 0.0)
        payload += pack("i", -1, 3, 0, 0, 0, 4, 1, 0, 0, 0, 0)
    payload += pack("f", 357.0)

    payload += pack("f", 299.0) + pack("i", 1, 1, 0, 0, -1)
    payload += pack("d", 0.0, 1.0, 1.0, 4.0)
    payload += pack("f", 0.0, 1.0, 1.0, 0.0, 1.0, 2.0, 3.0, 4.0)
    payload += pack("i", 0, 1, 2, 3)

    payload += pack("f", 299.0) + pack("i", 1, 1)
    payload += pack("i", 1, 0, 1)
    payload += pack("i", 1, 0, -1)
    payload += pack("i", 0)
    path.write_bytes(payload)
    return path
