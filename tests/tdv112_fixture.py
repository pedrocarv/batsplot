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
