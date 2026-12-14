#!/usr/bin/env python3
"""Static Jaguar hardware-rule scanner for 68000 / GPU / DSP assembly sources.

Flags patterns known to break on real Atari Jaguar hardware (see AGENTS.md and
.omp/skills/jag-hardware-rules/SKILL.md):
  - Blitter BUSHI usage (starves Object Processor)
  - 68000 clr.l or pre-decrement move.l targeting GPU/DSP SRAM ($F03/$F1B/$F1C)
  - RISC store to G_FLAGS/D_FLAGS without 2 following nops
  - Consecutive RISC div instructions (HWBugs.pdf erratum)
  - RISC loadb/loadw/storeb/storew (warn if near local SRAM usage)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SOURCE_EXTS = {".s", ".inc", ".asm", ".src", ".68k", ".gpu", ".dsp"}

RE_COMMENT = re.compile(r"(?:;|\*).*$")
RE_BUSHI = re.compile(r"\b(?:B_BUSHI|BUSHI)\b", re.IGNORECASE)
RE_SRAM_ADDR = re.compile(r"\$(?:00)?(?:F0[23]|F1[ABC])[0-9A-F]{3}\b", re.IGNORECASE)
RE_CLR_L = re.compile(r"\bclr\.l\b", re.IGNORECASE)
RE_PREDEC_MOVEL = re.compile(r"\bmove\.l\b.*,-\s*\(a[0-7]\)", re.IGNORECASE)
RE_FLAGS_STORE = re.compile(r"\bstore\b.*\b(?:G_FLAGS|D_FLAGS)\b|\bmove[il]?\b.*\b(?:G_FLAGS|D_FLAGS)\b", re.IGNORECASE)
RE_RISC_DIV = re.compile(r"^\s*div\s+r\d+\s*,\s*r\d+", re.IGNORECASE)
RE_RISC_BYTE_WORD = re.compile(r"^\s*(?:loadb|loadw|storeb|storew)\b", re.IGNORECASE)
RE_DMAEN = re.compile(r"\bDMAEN\b", re.IGNORECASE)


def strip_comment(line: str) -> str:
    s = line.strip()
    if s.startswith("*") or s.startswith(";"):
        return ""
    return RE_COMMENT.sub("", line).strip()


def scan_file(path: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    lines = path.read_text(errors="replace").splitlines()
    code_lines = [(i + 1, strip_comment(line)) for i, line in enumerate(lines)]

    prev_div_line: int | None = None
    for idx, (lineno, code) in enumerate(code_lines):
        if not code:
            continue

        is_def = bool(re.match(r"^[A-Za-z_.$][\w.$]*\s+(?:EQU|=|equ)\b", code))

        if not is_def and RE_BUSHI.search(code):
            errors.append(f"{path}:{lineno}: BUSHI usage starves the Object Processor: {code}")

        if RE_SRAM_ADDR.search(code) and (RE_CLR_L.search(code) or RE_PREDEC_MOVEL.search(code)):
            errors.append(f"{path}:{lineno}: 68000 clr.l / -(aN) move.l corrupts GPU/DSP SRAM word order: {code}")

        if not is_def and RE_DMAEN.search(code):
            warnings.append(f"{path}:{lineno}: DMAEN reference (ensure DMAEN=0 per HWBugs.pdf): {code}")

        if RE_RISC_BYTE_WORD.search(code):
            warnings.append(f"{path}:{lineno}: byte/word RISC transfer (unsafe in local SRAM): {code}")

        if RE_RISC_DIV.search(code):
            if prev_div_line is not None and lineno - prev_div_line <= 2:
                errors.append(f"{path}:{lineno}: consecutive RISC div instructions (HWBugs.pdf): {code}")
            prev_div_line = lineno
        else:
            prev_div_line = None

        if re.search(r"^\s*store\s+r\d+\s*,\s*\(r\d+\)", code, re.IGNORECASE) and ("G_FLAGS" in code or "D_FLAGS" in code):
            # Look ahead 2 non-empty code lines for nops.
            next_codes = [c for _, c in code_lines[idx + 1 :] if c][:2]
            if len(next_codes) < 2 or not all(re.match(r"^nop\b", c, re.IGNORECASE) for c in next_codes):
                warnings.append(f"{path}:{lineno}: store to G_FLAGS/D_FLAGS should be followed by 2 nops")

    return errors, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="+", type=Path, help="Files or directories to scan")
    ap.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    args = ap.parse_args()

    files: list[Path] = []
    for p in args.paths:
        if p.is_dir():
            files.extend(sorted(f for f in p.rglob("*") if f.suffix.lower() in SOURCE_EXTS))
        elif p.is_file():
            files.append(p)

    all_errors: list[str] = []
    all_warnings: list[str] = []
    for f in files:
        e, w = scan_file(f)
        all_errors.extend(e)
        all_warnings.extend(w)

    for w in all_warnings:
        print(f"WARN:  {w}", file=sys.stderr)
    for e in all_errors:
        print(f"ERROR: {e}", file=sys.stderr)

    print(f"Scanned {len(files)} file(s): {len(all_errors)} error(s), {len(all_warnings)} warning(s)")
    if all_errors or (args.strict and all_warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
