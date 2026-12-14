#!/usr/bin/env python3
"""Scan an Atari ST or Amiga 68000 binary for all hardware register accesses.

Run before porting any 68000 game to Atari Jaguar so every video, audio, timer,
input, and DMA/FDC access (including pointer loads like `lea $ff8800,a0` and
short-word forms like `$8800.w`) is cataloged before patching.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import capstone

# (lo, hi, subsystem, note)
ST_REGIONS = [
    (0xFF8000, 0xFF800F, "MMU", "Memory/bus controller"),
    (0xFF8200, 0xFF820F, "SHIFTER_BASE", "Screen base / sync mode / STE line offset"),
    (0xFF8240, 0xFF825F, "SHIFTER_PAL", "ST/STE 16-colour palette"),
    (0xFF8260, 0xFF8267, "SHIFTER_MODE", "Resolution / STE hscroll / Falcon"),
    (0xFF8600, 0xFF860F, "FDC_DMA", "Floppy/ACSI DMA controller"),
    (0xFF8800, 0xFF88FF, "YM2149", "PSG sound + Port A/B (floppy/printer)"),
    (0xFF8900, 0xFF893F, "STE_DMA_SND", "STE/Falcon DMA sound / Microwire"),
    (0xFF8A00, 0xFF8A3F, "BLITTER", "ST Blitter"),
    (0xFFFA00, 0xFFFA3F, "MFP", "68901 MFP timers/IRQs"),
    (0xFFFC00, 0xFFFC07, "ACIA", "IKBD & MIDI ACIA"),
]

AMIGA_REGIONS = [
    (0xDFF000, 0xDFF1FE, "AMIGA_CUSTOM", "Agnus/Denise/Paula custom chip registers"),
    (0xBFE001, 0xBFEF01, "AMIGA_CIAA", "8520 CIA-A"),
    (0xBFD000, 0xBFDF00, "AMIGA_CIAB", "8520 CIA-B"),
]

RE_HEX = re.compile(r"\$([0-9a-fA-F]+)(?:\.(w|l))?")


def _parse_int(val: str) -> int:
    return int(val, 0)


def _classify(addr24: int, regions: list[tuple[int, int, str, str]]) -> tuple[str, str] | None:
    for lo, hi, sub, note in regions:
        if lo <= addr24 <= hi:
            return sub, note
    return None


def scan_binary(
    data: bytes,
    base_addr: int,
    start_addr: int,
    end_addr: int,
    platform: str,
) -> tuple[list[tuple[int, str, str, str, int]], Counter[str]]:
    regions = ST_REGIONS if platform == "st" else AMIGA_REGIONS
    md = capstone.Cs(capstone.CS_ARCH_M68K, capstone.CS_MODE_M68K_000)

    findings: list[tuple[int, str, str, str, int]] = []
    counts: Counter[str] = Counter()

    addr = start_addr
    while addr < end_addr:
        off = addr - base_addr
        if off < 0 or off >= len(data):
            break
        insns = list(md.disasm(data[off : off + 16], addr, count=1))
        if not insns:
            addr += 2
            continue
        ins = insns[0]
        text = f"{ins.mnemonic} {ins.op_str}".strip()
        for m in RE_HEX.finditer(ins.op_str):
            raw_val = int(m.group(1), 16)
            width = m.group(2)
            # Sign-extend .w absolute addressing on 68000 (e.g. $8800.w -> $FFFF8800 -> 24-bit $FF8800)
            if width == "w" and raw_val >= 0x8000:
                addr24 = 0xFF0000 | raw_val
            else:
                addr24 = raw_val & 0xFFFFFF
            hit = _classify(addr24, regions)
            if hit:
                sub, note = hit
                findings.append((ins.address, sub, text, note, addr24))
                counts[sub] += 1
        addr += ins.size

    return findings, counts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("binary", type=Path, help="Raw 68000 RAM dump or binary")
    ap.add_argument("--platform", choices=("st", "amiga"), default="st")
    ap.add_argument("--base", type=_parse_int, default=0x0, help="Load address of file offset 0 (default: 0x0)")
    ap.add_argument("--start", type=_parse_int, default=None, help="Scan start address (default: base)")
    ap.add_argument("--end", type=_parse_int, default=None, help="Scan end address (default: base + size)")
    ap.add_argument("--summary-only", action="store_true")
    args = ap.parse_args()

    data = args.binary.read_bytes()
    start = args.base if args.start is None else args.start
    end = (args.base + len(data)) if args.end is None else args.end

    findings, counts = scan_binary(data, args.base, start, end, args.platform)
    if not args.summary_only:
        for addr, sub, insn, note, reg in findings:
            print(f"${addr:06X}  {sub:<14} ${reg:06X}  {insn:<34} ; {note}")

    print(f"\nSummary ({args.platform.upper()}, ${start:06X}..${end:06X}): {len(findings)} access(es)")
    for sub, cnt in counts.most_common():
        print(f"  {sub:<16} {cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
