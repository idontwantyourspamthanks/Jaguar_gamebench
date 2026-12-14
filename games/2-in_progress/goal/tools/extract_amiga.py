#!/usr/bin/env python3
"""Extract Amiga FORM/ILBM graphics and scan IMP!/SFX markers from Goal! ADFs."""

from __future__ import annotations

import json
import struct
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

GAME_DIR = Path(__file__).resolve().parents[1]
AMIGA_DIR = GAME_DIR / "alt" / "amiga"
OUT_DIR = GAME_DIR / "work" / "amiga_assets"
RAW_DIR = OUT_DIR / "raw"


def unpack_byterun1(data: bytes, expected_len: int) -> bytes:
    """Decompress IFF ILBM ByteRun1 RLE stream."""
    out = bytearray()
    i = 0
    n = len(data)
    while i < n and len(out) < expected_len:
        b = struct.unpack_from("b", data, i)[0]
        i += 1
        if 0 <= b <= 127:
            cnt = b + 1
            out.extend(data[i : i + cnt])
            i += cnt
        elif -127 <= b <= -1:
            cnt = -b + 1
            if i < n:
                out.extend(bytes([data[i]]) * cnt)
                i += 1
        # b == -128 is NOP
    return bytes(out[:expected_len])


def decode_ilbm(chunk: bytes) -> dict | None:
    """Parse FORM/ILBM chunk into metadata + decoded indexed pixels + RGB palette."""
    if len(chunk) < 12 or chunk[:4] != b"FORM" or chunk[8:12] != b"ILBM":
        return None
    pos = 12
    bmhd = None
    cmap = None
    camg = None
    body = None
    while pos + 8 <= len(chunk):
        cid = chunk[pos : pos + 4]
        csz = struct.unpack_from(">I", chunk, pos + 4)[0]
        cdata = chunk[pos + 8 : pos + 8 + csz]
        if cid == b"BMHD" and len(cdata) >= 20:
            w, h, x, y, nplanes, masking, compression, _pad, transp, xa, ya, pw, ph = struct.unpack_from(
                ">HHhhBBBBHBBhh", cdata, 0
            )
            bmhd = {
                "w": w,
                "h": h,
                "nplanes": nplanes,
                "masking": masking,
                "compression": compression,
                "transp": transp,
            }
        elif cid == b"CMAP":
            cmap = cdata
        elif cid == b"CAMG" and len(cdata) >= 4:
            camg = struct.unpack_from(">I", cdata, 0)[0]
        elif cid == b"BODY":
            body = cdata
        pos += 8 + csz + (csz & 1)

    if bmhd is None or body is None:
        return None

    w, h, nplanes = bmhd["w"], bmhd["h"], bmhd["nplanes"]
    row_bytes = ((w + 15) // 16) * 2
    total_planes = nplanes + (1 if bmhd["masking"] == 1 else 0)
    expected = h * total_planes * row_bytes
    raw_planes = unpack_byterun1(body, expected) if bmhd["compression"] == 1 else body[:expected]
    if len(raw_planes) < expected:
        raw_planes = raw_planes.ljust(expected, b"\x00")

    pixels = bytearray(w * h)
    for y in range(h):
        row_off = y * total_planes * row_bytes
        for p in range(nplanes):
            poff = row_off + p * row_bytes
            bit_val = 1 << p
            for bx in range(row_bytes):
                b = raw_planes[poff + bx]
                if not b:
                    continue
                x0 = bx * 8
                for bit in range(8):
                    if b & (0x80 >> bit):
                        px = x0 + bit
                        if px < w:
                            pixels[y * w + px] |= bit_val

    palette: list[int] = []
    if cmap:
        palette = list(cmap[: 256 * 3])
    while len(palette) < 256 * 3:
        palette.append(0)

    return {
        "bmhd": bmhd,
        "camg": camg,
        "palette_colors": (len(cmap) // 3) if cmap else 0,
        "palette": palette,
        "pixels": bytes(pixels),
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    adfs = sorted(AMIGA_DIR.glob("*.adf"))
    manifest: list[dict] = []
    dims: dict[tuple[int, int, int], int] = {}

    for disk_num, adf in enumerate(adfs, start=1):
        data = adf.read_bytes()
        idx = 0
        ilbm_idx = 0
        while True:
            idx = data.find(b"FORM", idx)
            if idx < 0 or idx + 12 > len(data):
                break
            sz = struct.unpack_from(">I", data, idx + 4)[0]
            sub = data[idx + 8 : idx + 12]
            if sub == b"ILBM" and 12 <= sz <= 200000 and idx + 8 + sz <= len(data):
                chunk = data[idx : idx + 8 + sz]
                decoded = decode_ilbm(chunk)
                if decoded is not None:
                    bmhd = decoded["bmhd"]
                    w, h, d = bmhd["w"], bmhd["h"], bmhd["nplanes"]
                    stem = f"disk{disk_num}_ilbm_{ilbm_idx:02d}_{w}x{h}_{d}bpp"
                    (RAW_DIR / f"{stem}.iff").write_bytes(chunk)
                    if Image is not None:
                        img = Image.frombytes("P", (w, h), decoded["pixels"])
                        img.putpalette(decoded["palette"])
                        img.save(OUT_DIR / f"{stem}.png")
                    dims[(w, h, d)] = dims.get((w, h, d), 0) + 1
                    manifest.append(
                        {
                            "disk": disk_num,
                            "adf": adf.name,
                            "index": ilbm_idx,
                            "offset": f"0x{idx:06X}",
                            "size": 8 + sz,
                            "width": w,
                            "height": h,
                            "depth": d,
                            "compression": bmhd["compression"],
                            "masking": bmhd["masking"],
                            "palette_colors": decoded["palette_colors"],
                            "camg": f"0x{decoded['camg']:08X}" if decoded["camg"] is not None else None,
                            "file": f"{stem}.png" if Image is not None else f"raw/{stem}.iff",
                        }
                    )
                    ilbm_idx += 1
                idx += 8 + sz
            else:
                idx += 4

        print(f"Disk {disk_num} ({adf.name}): extracted {ilbm_idx} ILBMs")
        for tag in (b"IMP!", b"SFX"):
            pos = 0
            hits = []
            while True:
                pos = data.find(tag, pos)
                if pos < 0:
                    break
                hits.append((pos, data[pos : pos + 16].hex()))
                pos += 4
            if hits:
                print(f"  {tag.decode('ascii')} markers ({len(hits)}): " + ", ".join(f"0x{p:06X} ({h})" for p, h in hits))

    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Total ILBMs extracted: {len(manifest)} -> {OUT_DIR / 'manifest.json'}")
    print("Dimensions summary:")
    for (w, h, d), cnt in sorted(dims.items()):
        print(f"  {w:3d}x{h:3d} {d}bpp : {cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
