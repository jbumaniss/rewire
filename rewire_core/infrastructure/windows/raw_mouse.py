"""Decode RAWINPUT mouse reports without depending on the operating system."""
import struct


def decode_relative_mouse(report: bytes, header_size: int) -> tuple[int, int] | None:
    if header_size not in (16, 24):
        raise ValueError("Unsupported RAWINPUTHEADER size")
    if len(report) < header_size + 24:
        return None
    kind, size = struct.unpack_from("<II", report)
    if kind != 0 or size < header_size + 24 or size > len(report):
        return None
    flags, _, _, dx, dy = struct.unpack_from("<HxxIIii", report, header_size)
    if flags & 1 or (dx == 0 and dy == 0):
        return None
    return dx, dy
