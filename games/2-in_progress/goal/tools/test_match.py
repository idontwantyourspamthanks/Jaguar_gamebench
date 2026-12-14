#!/usr/bin/env python3
"""Automated Goal! Jaguar match & active-SFX verification harness."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from jagharness import BigPEmu, JAG_BTN  # noqa: E402


def build_match_inputs() -> list[tuple[int, int, int]]:
    """Return frame-accurate JagPad inputs from boot through kickoff."""
    return [
        (360, 370, JAG_BTN["B"]),                          # skip DINI/title -> Language Select
        (680, 715, JAG_BTN["LEFT"] | JAG_BTN["UP"]),       # clamp to top-left on Language Select
        (718, 734, JAG_BTN["RIGHT"] | JAG_BTN["DOWN"]),    # onto ENGLISH center
        (745, 755, JAG_BTN["B"]),                          # click ENGLISH -> Main Menu
        (830, 855, JAG_BTN["DOWN"]),                       # onto SINGLE MATCH
        (870, 880, JAG_BTN["B"]),                          # click SINGLE MATCH -> Single Match setup
        (1050, 1090, JAG_BTN["DOWN"]),                     # straight down onto PLAY center
        (1110, 1120, JAG_BTN["B"]),                        # click PLAY -> Toss / Continue (Screen 4)
        (1200, 1225, JAG_BTN["RIGHT"]),                    # move right from PLAY onto CONTINUE
        (1235, 1245, JAG_BTN["B"]),                        # click CONTINUE -> PRESS FIRE TO START (Screen 5)
        (1320, 1520, JAG_BTN["B"]),                        # HOLD Fire B for 200 frames (~3.3s) to start match!
        (1600, 1640, JAG_BTN["RIGHT"]),                    # kickoff movement on live pitch
        (1645, 1655, JAG_BTN["B"]),                        # kick/pass
        (1670, 1710, JAG_BTN["UP"] | JAG_BTN["RIGHT"]),    # move
        (1715, 1725, JAG_BTN["B"]),                        # kick/pass
    ]


def dump_dram_mailbox(bin_path: Path, base_addr: int = 0x50C0) -> None:
    """Print big-endian 32-bit words from the captured DRAM mailbox."""
    if not bin_path.is_file():
        print(f"Missing DRAM dump: {bin_path}")
        return
    data = bin_path.read_bytes()
    print("=== DRAM Mailbox ($50C0..$50FF) ===")
    for i in range(0, len(data), 16):
        chunk = data[i : i + 16]
        words = " ".join(
            f"{int.from_bytes(chunk[j : j + 4], 'big'):08X}"
            for j in range(0, len(chunk), 4)
        )
        print(f"${base_addr + i:04X}: {words}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Boot Goal! into a live match and verify active DSP SFX.")
    parser.add_argument(
        "--rom",
        default=str(REPO_ROOT / "games/2-in_progress/goal/build/goal.j64"),
        help="Path to goal.j64 ROM",
    )
    parser.add_argument(
        "--out-dir",
        default=str(REPO_ROOT / "games/2-in_progress/goal/work/test_out"),
        help="Output directory for screenshots, VM dumps, and audio WAV",
    )
    parser.add_argument(
        "--wait",
        type=float,
        default=64.0,
        help="Total wait time in seconds before capturing match_pitch.png (default: 64.0)",
    )
    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="Skip SDL_AUDIODRIVER=disk audio capture and jag_audio_check.py",
    )
    args = parser.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    audio_wav = None if args.no_audio else out_dir / "audio_sfx.wav"

    mid_wait = min(46.0, max(0.0, args.wait - 1.0))
    rem_wait = max(0.0, args.wait - mid_wait)

    with BigPEmu(
        rom=args.rom,
        audio_out=audio_wav,
        vm_out_dir=out_dir,
        vm_dump_frame=1760,
        vm_dump_addr=0x50C0,
        vm_dump_size=0x40,
        vm_inputs=build_match_inputs(),
    ) as jag:
        if mid_wait > 0:
            jag.wait(mid_wait)
            jag.shot(out_dir / "screen5_hold.png")
        jag.wait(rem_wait)
        jag.shot(out_dir / "match_pitch.png")

    regs_path = out_dir / "jagharness_regs.txt"
    if regs_path.is_file():
        print("=== Registers ===")
        print(regs_path.read_text().strip())
    else:
        print(f"Missing register dump: {regs_path}")

    dump_dram_mailbox(out_dir / "jagharness_dram.bin")

    if args.no_audio or audio_wav is None:
        return 0

    chk = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools/jag_audio_check.py"), str(audio_wav), "--json"],
        capture_output=True,
        text=True,
    )
    print("=== Audio Gate ===")
    print(chk.stdout.strip())
    if chk.stderr.strip():
        print(chk.stderr.strip(), file=sys.stderr)
    return chk.returncode


if __name__ == "__main__":
    raise SystemExit(main())
