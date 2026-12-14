#!/usr/bin/env python3
"""Pack Amiga vnorm1/vnorm2/hnorm1/hnorm2 .pit files into Jaguar-ready .bin blobs."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

GAME_DIR = Path(__file__).resolve().parent.parent
TOOLS_DIR = GAME_DIR / "tools"
AMIGA_DIR = GAME_DIR / "alt" / "amiga"
WORK_DIR = GAME_DIR / "work"

sys.path.insert(0, str(TOOLS_DIR))
from extract_amiga import decode_ilbm, parse_amiga_dir  # noqa: E402


def rgb888_to_jag_rgb16(r: int, g: int, b: int) -> int:
    """Convert 8-bit RGB to Jaguar RGB16 (RRRRRBBBBBGGGGGG)."""
    return ((r & 0xF8) << 8) | ((b & 0xF8) << 3) | (g >> 2)


def pack_pit(pit: bytes, out_path: Path) -> None:
    """Decode one Amiga .pit and write phrase-aligned CLUT + tilemap + 8bpp tiles."""
    map_w, map_h = struct.unpack_from(">HH", pit, 0x1A)
    map_bytes = map_w * map_h * 2
    tilemap_raw = pit[0x1E : 0x1E + map_bytes]
    tilemap_pad = (-len(tilemap_raw)) & 7
    tilemap_buf = tilemap_raw + b"\x00" * tilemap_pad

    tiles_buf = bytearray()
    clut_words: list[int] | None = None
    pos = 0x1E + map_bytes
    while pos + 12 <= len(pit):
        if pit[pos : pos + 4] == b"FORM" and pit[pos + 8 : pos + 12] == b"ILBM":
            sz = struct.unpack_from(">I", pit, pos + 4)[0]
            chunk = pit[pos : pos + 8 + sz]
            dec = decode_ilbm(chunk)
            if dec is not None:
                if clut_words is None:
                    pal = dec["palette"]
                    clut_words = [
                        rgb888_to_jag_rgb16(pal[i * 3], pal[i * 3 + 1], pal[i * 3 + 2])
                        for i in range(8)
                    ]
                w, h = dec["bmhd"]["w"], dec["bmhd"]["h"]
                pix = dec["pixels"]
                cols, rows = w // 16, h // 16
                for ty in range(rows):
                    for tx in range(cols):
                        for py in range(16):
                            src_off = (ty * 16 + py) * w + tx * 16
                            # Offset color indices by +16 so pitch uses CLUT[16..23]
                            tiles_buf.extend((p + 16) & 0xFF for p in pix[src_off : src_off + 16])
            pos += 8 + sz
        else:
            pos += 2

    if clut_words is None or len(tiles_buf) == 0:
        raise RuntimeError(f"Failed to decode {out_path.name} tilesets")

    tilemap_off = 32
    tiles_off = tilemap_off + len(tilemap_buf)
    header = struct.pack(">8H4I", *clut_words, map_w, map_h, tilemap_off, tiles_off)
    out = header + tilemap_buf + bytes(tiles_buf)
    out_path.write_bytes(out)
    print(
        f"Packed {out_path.name}: {len(out)} bytes "
        f"(map={map_w}x{map_h} stride={map_w*2} @ +{tilemap_off}, tiles={len(tiles_buf)//256} @ +{tiles_off})"
    )


def main() -> int:
    adfs = sorted(AMIGA_DIR.glob("*.adf"))
    if len(adfs) < 2:
        raise FileNotFoundError(f"Expected 2 Amiga .adf files in {AMIGA_DIR}")
    d2 = adfs[1].read_bytes()
    entries = {n.lower(): (o, s) for n, o, s in parse_amiga_dir(d2)}

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    for pit_name, out_name in (
        ("vnorm1.pit", "amiga_vnorm1.bin"),
        ("vnorm2.pit", "amiga_vnorm2.bin"),
        ("hnorm1.pit", "amiga_hnorm1.bin"),
        ("hnorm2.pit", "amiga_hnorm2.bin"),
    ):
        off, sz = entries[pit_name]
        pack_pit(d2[off : off + sz], WORK_DIR / out_name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
