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


def parse_amiga_dir(data: bytes) -> list[tuple[str, int, int]]:
    """Parse custom 16-byte directory entries at offset 0x0400."""
    entries: list[tuple[str, int, int]] = []
    pos = 0x0400
    while pos + 16 <= len(data) and data[pos] != 0:
        entry = data[pos : pos + 16]
        name = entry[:12].split(b"\x00")[0].decode("ascii", errors="replace")
        unit, sz = struct.unpack_from(">HH", entry, 12)
        entries.append((name, unit * 32, sz))
        pos += 16
    return entries


def decode_pit(pit_bytes: bytes):
    """Decode an Amiga .pit pitch file into a full paletted PIL Image."""
    if Image is None:
        return None
    map_w, map_h = struct.unpack_from(">HH", pit_bytes, 0x1A)
    map_bytes = map_w * map_h * 2
    tilemap = struct.unpack_from(f">{map_w * map_h}H", pit_bytes, 0x1E)

    tiles: list[bytes] = []
    palette = None
    pos = 0x1E + map_bytes
    while pos + 12 <= len(pit_bytes):
        if pit_bytes[pos : pos + 4] == b"FORM" and pit_bytes[pos + 8 : pos + 12] == b"ILBM":
            sz = struct.unpack_from(">I", pit_bytes, pos + 4)[0]
            chunk = pit_bytes[pos : pos + 8 + sz]
            dec = decode_ilbm(chunk)
            if dec is not None:
                if palette is None:
                    palette = dec["palette"]
                w, h = dec["bmhd"]["w"], dec["bmhd"]["h"]
                pix = dec["pixels"]
                cols, rows = w // 16, h // 16
                for ty in range(rows):
                    for tx in range(cols):
                        tile = bytearray(16 * 16)
                        for py in range(16):
                            src_off = (ty * 16 + py) * w + tx * 16
                            tile[py * 16 : py * 16 + 16] = pix[src_off : src_off + 16]
                        tiles.append(bytes(tile))
            pos += 8 + sz
        else:
            pos += 2

    if not tiles or palette is None:
        return None

    full_w, full_h = map_w * 16, map_h * 16
    full_pix = bytearray(full_w * full_h)
    blank = bytes(256)
    for my in range(map_h):
        for mx in range(map_w):
            tidx = tilemap[my * map_w + mx]
            tile = tiles[tidx] if tidx < len(tiles) else blank
            for py in range(16):
                dst_off = (my * 16 + py) * full_w + mx * 16
                full_pix[dst_off : dst_off + 16] = tile[py * 16 : py * 16 + 16]

    img = Image.frombytes("P", (full_w, full_h), bytes(full_pix))
    img.putpalette(palette)
    return img, map_w, map_h, len(tiles)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    adfs = sorted(AMIGA_DIR.glob("*.adf"))
    manifest: list[dict] = []
    dims: dict[tuple[int, int, int], int] = {}

    for disk_num, adf in enumerate(adfs, start=1):
        data = adf.read_bytes()
        dir_entries = parse_amiga_dir(data)
        print(f"Disk {disk_num} ({adf.name}): {len(dir_entries)} directory entries")
        if disk_num == 1:
            sfx_dir = OUT_DIR / "sfx"
            sfx_dir.mkdir(parents=True, exist_ok=True)
            abs_files = [(n, o, s) for (n, o, s) in dir_entries if n.lower().endswith(".abs")]
            print(f"  Extracting {len(abs_files)} .abs SFX:")
            for name, off, sz in abs_files:
                (sfx_dir / name).write_bytes(data[off : off + sz])
                print(f"    {name:14s} {sz:5d} bytes (off=0x{off:06X})")
        elif disk_num == 2:
            pit_dir = OUT_DIR / "pitches"
            pit_dir.mkdir(parents=True, exist_ok=True)
            wanted = {"vnorm1.pit", "vwet1.pit", "vmuddy1.pit", "vwembl1.pit"}
            for name, off, sz in dir_entries:
                if name.lower() in wanted:
                    pit_bytes = data[off : off + sz]
                    (pit_dir / name).write_bytes(pit_bytes)
                    print(f"  Extracted {name:14s} {sz:5d} bytes (off=0x{off:06X})")
                    if name.lower() == "vnorm1.pit":
                        res = decode_pit(pit_bytes)
                        if res is not None:
                            full_img, mw, mh, ntiles = res
                            preview = full_img.resize((mw * 8, mh * 8), Image.NEAREST)
                            preview.save(OUT_DIR / "vnorm1_preview.png")
                            crop = full_img.crop((520, 708, 840, 908))
                            crop.save(OUT_DIR / "vnorm1_center_crop.png")
                            print(f"    Decoded vnorm1.pit: {mw}x{mh} tiles ({ntiles} unique) -> vnorm1_preview.png & vnorm1_center_crop.png")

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
