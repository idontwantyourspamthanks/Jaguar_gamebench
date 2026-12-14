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

    # 1. Static hardware-rule scan
    run([sys.executable, str(TOOLS / "jag_hwscan.py"), str(SRC_DIR)])

    # 2. Example assembly & link (customize for your project):
    # run([RMAC, "-fb", f"-i{SRC_DIR}", "-o", str(WORK_DIR / "main.o"), str(SRC_DIR / "main.s")])
    # run([RLN, "-n", "-a", "802000", "x", "x", "-o", str(WORK_DIR / "main.bin"), str(WORK_DIR / "main.o")])
    # run([sys.executable, str(TOOLS / "jagrom.py"), "pack", str(WORK_DIR / "main.bin"), "--out", str(BUILD_DIR / "goal.j64")])
    # run([sys.executable, str(TOOLS / "sramcheck.py"), "--gpu", str(WORK_DIR / "gpu.bin"), "--dsp", str(WORK_DIR / "dsp.bin")])
    print("Scaffold build script ready; wire your .s targets in tools/build.py.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
