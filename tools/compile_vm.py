#!/usr/bin/env python3
"""Compile a BigPEmu C script (.c) into .bigpcvm using Windows BigPEmu under Proton.

Requires:
  - tmp/BigPEmu_v*.zip (Windows BigPEmu archive)
  - Proton 10.0 (or $PROTON_WINE64)
  - Xvfb
"""
from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
DEFAULT_WINE64 = Path.home() / ".steam/debian-installation/steamapps/common/Proton 10.0/files/bin/wine64"


def find_zip(explicit: Path | None) -> Path:
    if explicit:
        return explicit.resolve()
    zips = sorted((BENCH / "tmp").glob("BigPEmu*.zip"))
    if not zips:
        raise FileNotFoundError(f"No BigPEmu*.zip found in {BENCH / 'tmp'}")
    return zips[-1]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", type=Path, default=BENCH / "tools/jagharness_vm.c")
    ap.add_argument("--out", type=Path, default=BENCH / "tools/bin/jagharness_vm.bigpcvm")
    ap.add_argument("--zip", type=Path, default=None, help="Path to Windows BigPEmu zip")
    ap.add_argument("--rom", type=Path, default=None, help="Optional .j64 ROM (defaults to a minimal dummy ROM)")
    ap.add_argument("--timeout", type=float, default=20.0)
    args = ap.parse_args()

    wine64 = Path(os.environ.get("PROTON_WINE64", str(DEFAULT_WINE64)))
    if not wine64.is_file():
        print(f"ERROR: wine64 not found: {wine64}", file=sys.stderr)
        return 1

    bpe_zip = find_zip(args.zip)
    src_c = args.src.resolve()
    if not src_c.is_file():
        print(f"ERROR: Script source not found: {src_c}", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="bpe_compile_") as tmp_str:
        tmp = Path(tmp_str)
        bpe_dir = tmp / "bpe"
        prefix_dir = tmp / "prefix"
        bpe_dir.mkdir()
        prefix_dir.mkdir()

        with zipfile.ZipFile(bpe_zip) as zf:
            zf.extractall(bpe_dir)

        scripts_dir = bpe_dir / "Scripts"
        scripts_dir.mkdir(exist_ok=True)
        shutil.copy2(src_c, scripts_dir / src_c.name)

        if args.rom and args.rom.is_file():
            rom_path = args.rom.resolve()
        else:
            rom_path = tmp / "dummy.j64"
            rom_path.write_bytes(b"\xff" * 0x20000)

        target = scripts_dir / f"{src_c.stem}.bigpcvm"

        display = f":{os.getpid() % 90 + 105}"
        xvfb = subprocess.Popen(
            ["Xvfb", display, "-screen", "0", "800x600x24", "+extension", "GLX", "+render", "-noreset"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        time.sleep(0.7)

        env = os.environ.copy()
        env["DISPLAY"] = display
        env["WAYLAND_DISPLAY"] = ""
        env.pop("XAUTHORITY", None)
        env["WINEPREFIX"] = str(prefix_dir)
        env["WINEDEBUG"] = "-all"
        env["SDL_AUDIODRIVER"] = "dummy"

        p = subprocess.Popen(
            [str(wine64), str(bpe_dir / "BigPEmu.exe"), str(rom_path), "-devmode", "-localdata", "-conout"],
            cwd=bpe_dir,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

        compiled = False
        last_sz = -1
        t0 = time.monotonic()
        try:
            while time.monotonic() - t0 < args.timeout:
                if target.exists():
                    sz = target.stat().st_size
                    if sz > 0 and sz == last_sz:
                        compiled = True
                        break
                    last_sz = sz
                time.sleep(0.5)
        finally:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, _ = p.communicate(timeout=3)
            try:
                os.killpg(os.getpgid(xvfb.pid), signal.SIGKILL)
            except ProcessLookupError:
                pass
            xvfb.wait(timeout=3)

        if not compiled:
            print(out.decode(errors="replace"), file=sys.stderr)
            print("ERROR: Failed to compile .bigpcvm within timeout", file=sys.stderr)
            return 1

        args.out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, args.out)
        print(f"Compiled {src_c.name} -> {args.out} ({args.out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
