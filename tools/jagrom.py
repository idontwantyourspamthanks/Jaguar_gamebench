#!/usr/bin/env python3
"""Atari Jaguar ROM packaging, padding, and header inspection tool.

Supports:
  - `info <rom>` : Inspect ROM size, cartridge header ($800400/$800404), and flash-cart readiness.
  - `pack <bin>` : Package a raw 68k payload with a Jaguar cartridge header and 0xFF padding.
  - `pad <rom>`  : Pad an existing .j64/.jag ROM to 1, 2, 4, or 6 MB (with 0xFF).
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

VALID_SIZES_MB = (1, 2, 4, 6)
BUS_FLAGS = {
    8: 0x00000000,
    16: 0x02020202,
    32: 0x04040404,
}


def _parse_int(val: str) -> int:
    return int(val, 0)


def inspect_rom(path: Path) -> int:
    data = path.read_bytes()
    size = len(data)
    mb = size / (1024 * 1024)
    print(f"File:        {path}")
    print(f"Size:        {size} bytes ({mb:.3f} MB)")

    if size >= 0x2000:
        bus_cfg = struct.unpack_from(">I", data, 0x400)[0]
        entry = struct.unpack_from(">I", data, 0x404)[0]
        header_type = "Custom/Universal" if data[:4] != b"\xff\xff\xff\xff" else "Blank/Uninitialized"
        print(f"Boot Stub:   {header_type} ($800000..$8003FF)")
        print(f"Bus Width:   0x{bus_cfg:08X} ($800400)")
        print(f"Entry Point: ${entry:08X} ($800404)")
    else:
        print("WARNING: File smaller than 8 KB ($2000); missing standard Jaguar ROM header.")

    warnings: list[str] = []
    if size not in tuple(m * 1024 * 1024 for m in VALID_SIZES_MB):
        warnings.append(f"Non-standard ROM size ({size} bytes); flash carts expect 1, 2, 4, or 6 MB.")
    if size >= 0x408:
        entry = struct.unpack_from(">I", data, 0x404)[0]
        if not (0x800000 <= entry <= 0xE00000 or 0x000400 <= entry <= 0x200000):
            warnings.append(f"Unusual entry point ${entry:08X} at $800404.")
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    return 0


def pad_rom(src: Path, dst: Path, size_mb: int) -> None:
    if size_mb not in VALID_SIZES_MB:
        raise ValueError(f"size-mb must be one of {VALID_SIZES_MB}")
    target = size_mb * 1024 * 1024
    data = src.read_bytes()
    if len(data) > target:
        raise ValueError(f"Input ({len(data)} bytes) exceeds target {size_mb} MB ({target} bytes)")
    out = data + b"\xff" * (target - len(data))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(out)
    print(f"Wrote {dst} ({len(out)} bytes, {size_mb} MB)")


def pack_rom(
    payload: Path,
    out_path: Path,
    boot_stub: Path | None,
    entry: int,
    size_mb: int,
    bus_bits: int,
) -> None:
    if size_mb not in VALID_SIZES_MB:
        raise ValueError(f"size-mb must be one of {VALID_SIZES_MB}")
    if bus_bits not in BUS_FLAGS:
        raise ValueError(f"bus must be one of {tuple(BUS_FLAGS)}")

    hdr = bytearray(b"\xff" * 0x2000)
    if boot_stub is not None:
        stub = boot_stub.read_bytes()
        if len(stub) > 0x400:
            raise ValueError(f"Boot stub exceeds 1024 bytes ($400): {len(stub)}")
        hdr[: len(stub)] = stub
    struct.pack_into(">I", hdr, 0x400, BUS_FLAGS[bus_bits])
    struct.pack_into(">I", hdr, 0x404, entry)

    body = payload.read_bytes()
    target = size_mb * 1024 * 1024
    if 0x2000 + len(body) > target:
        raise ValueError(f"Header + payload ({0x2000 + len(body)} bytes) exceeds {size_mb} MB")

    rom = bytes(hdr) + body + b"\xff" * (target - 0x2000 - len(body))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(rom)
    print(f"Packed {out_path} ({len(rom)} bytes, {size_mb} MB, entry=${entry:08X}, bus={bus_bits}-bit)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_info = sub.add_parser("info", help="Inspect a .j64/.jag ROM")
    p_info.add_argument("rom", type=Path)

    p_pad = sub.add_parser("pad", help="Pad ROM to 1/2/4/6 MB with 0xFF")
    p_pad.add_argument("rom", type=Path)
    p_pad.add_argument("--size-mb", type=int, default=2, choices=VALID_SIZES_MB)
    p_pad.add_argument("--out", type=Path, default=None)

    p_pack = sub.add_parser("pack", help="Pack payload binary into a .j64 ROM")
    p_pack.add_argument("payload", type=Path)
    p_pack.add_argument("--out", required=True, type=Path)
    p_pack.add_argument("--boot", type=Path, default=None, help="Optional <=1KB boot stub for $800000")
    p_pack.add_argument("--entry", type=_parse_int, default=0x802000, help="Entry address at $800404 (default: 0x802000)")
    p_pack.add_argument("--size-mb", type=int, default=2, choices=VALID_SIZES_MB)
    p_pack.add_argument("--bus", type=int, default=32, choices=(8, 16, 32))

    args = ap.parse_args()
    if args.cmd == "info":
        return inspect_rom(args.rom)
    if args.cmd == "pad":
        pad_rom(args.rom, args.out or args.rom, args.size_mb)
        return 0
    if args.cmd == "pack":
        pack_rom(args.payload, args.out, args.boot, args.entry, args.size_mb, args.bus)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
