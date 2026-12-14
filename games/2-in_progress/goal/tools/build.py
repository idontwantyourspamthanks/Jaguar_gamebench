#!/usr/bin/env python3
"""Build & verify goal Atari Jaguar ROM."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

GAME_DIR = Path(__file__).resolve().parent.parent
BENCH = GAME_DIR.parent.parent.parent
TOOLS = BENCH / "tools"
TOOLS_BIN = TOOLS / "bin"

RMAC = str(TOOLS_BIN / "rmac")
RLN = str(TOOLS_BIN / "rln")

SRC_DIR = GAME_DIR / "src"
WORK_DIR = GAME_DIR / "work"
BUILD_DIR = GAME_DIR / "build"


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, cwd=GAME_DIR, check=True)


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Patch PROG, pack ROM filesystem, & pack Amiga pitch
    run([sys.executable, str(GAME_DIR / "tools/pack_romfs.py")])
    run([sys.executable, str(GAME_DIR / "tools/pack_amiga_pitch.py")])

    # 2. Static hardware-rule scan
    run([sys.executable, str(TOOLS / "jag_hwscan.py"), str(SRC_DIR)])

    # 3. Assemble & link Tom GPU p2c ($F03000) and Jerry DSP SFX ($F1B000) + SRAM gate
    run([RMAC, "-fb", f"-i{SRC_DIR}", "-o", str(WORK_DIR / "gpu_p2c.o"), str(SRC_DIR / "gpu_p2c.s")])
    run([RLN, "-n", "-a", "f03000", "x", "x", "-o", str(WORK_DIR / "gpu_p2c.bin"), str(WORK_DIR / "gpu_p2c.o")])
    run([RMAC, "-fb", f"-i{SRC_DIR}", "-o", str(WORK_DIR / "dsp_sfx.o"), str(SRC_DIR / "dsp_sfx.s")])
    run([RLN, "-n", "-a", "f1b000", "x", "x", "-o", str(WORK_DIR / "dsp_sfx.bin"), str(WORK_DIR / "dsp_sfx.o")])
    run([
        sys.executable,
        str(TOOLS / "sramcheck.py"),
        "--gpu", str(WORK_DIR / "gpu_p2c.bin"),
        "--dsp", str(WORK_DIR / "dsp_sfx.bin"),
    ])

    # 4. Assemble & link 68000 binary at $802000
    run([RMAC, "-fb", f"-i{SRC_DIR}", "-o", str(WORK_DIR / "main.o"), str(SRC_DIR / "main.s")])
    run([RLN, "-n", "-a", "802000", "x", "x", "-o", str(WORK_DIR / "main.bin"), str(WORK_DIR / "main.o")])

    # 5. Pack 2 MB .j64 ROM & inspect
    rom_out = BUILD_DIR / "goal.j64"
    run([sys.executable, str(TOOLS / "jagrom.py"), "pack", str(WORK_DIR / "main.bin"), "--out", str(rom_out), "--size-mb", "2"])
    run([sys.executable, str(TOOLS / "jagrom.py"), "info", str(rom_out)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
