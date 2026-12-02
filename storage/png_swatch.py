"""Tiny PNG encoder used by stub workers. Output is a flat test swatch, not a skin."""

from __future__ import annotations

import struct
import zlib


def solid_png(width: int = 8, height: int = 8, rgb: tuple[int, int, int] = (255, 0, 128)) -> bytes:
    if not (1 <= width <= 64 and 1 <= height <= 64):
        raise ValueError("test swatch dimensions are limited")

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
