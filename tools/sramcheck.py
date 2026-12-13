#!/usr/bin/env python3
"""Verify Tom GPU and Jerry DSP binaries fit within their SRAM code budgets."""
import argparse
import sys
from pathlib import Path


def parse_int(val: str) -> int:
    return int(val, 0)


def check_binary(name: str, path: Path, base: int, limit_end: int) -> bool:
    if not path.exists():
        print(f"ERROR: {name} binary not found: {path}", file=sys.stderr)
        return False
    size = path.stat().st_size
    max_bytes = limit_end - base
    end = base + size
    headroom = max_bytes - size
    status = "OK" if size <= max_bytes else "OVERFLOW"
    print(
        f"{name:<10} {path.name:<22} ${base:06X}..${end:06X} "
        f"({size:5d} / {max_bytes:5d} bytes, headroom={headroom:+5d}) [{status}]"
    )
    if size > max_bytes:
        print(
            f"ERROR: {name} binary overflows SRAM limit ${limit_end:06X} by {-headroom} bytes!",
            file=sys.stderr,
        )
        return False
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gpu", type=Path, help="Path to Tom GPU binary")
    ap.add_argument("--gpu-base", type=parse_int, default=0xF03000, help="GPU SRAM base (default: 0xF03000)")
    ap.add_argument("--gpu-limit", type=parse_int, default=0xF03F00, help="GPU SRAM code ceiling (default: 0xF03F00)")
    ap.add_argument("--dsp", type=Path, help="Path to Jerry DSP binary")
    ap.add_argument("--dsp-base", type=parse_int, default=0xF1B000, help="DSP SRAM base (default: 0xF1B000)")
    ap.add_argument("--dsp-limit", type=parse_int, default=0xF1C780, help="DSP SRAM code ceiling (default: 0xF1C780)")
    args = ap.parse_args()

    if not args.gpu and not args.dsp:
        ap.error("Provide at least one of --gpu or --dsp")

    ok = True
    if args.gpu:
        ok &= check_binary("Tom GPU", args.gpu, args.gpu_base, args.gpu_limit)
    if args.dsp:
        ok &= check_binary("Jerry DSP", args.dsp, args.dsp_base, args.dsp_limit)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
