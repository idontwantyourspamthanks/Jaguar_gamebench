#!/usr/bin/env python3
"""Headless BigPEmu harness for Atari Jaguar testing and verification.

Runs BigPEmu's native Linux binary on an isolated Xvfb display with `-localdata`
inside a temporary `/tmp/jagrun-*` directory so parallel runs never collide and
the user's `~/.bigpemu_userdata/` is never modified.

Library use:
    from jagharness import BigPEmu
    with BigPEmu(rom="build/game.j64", audio_out="out.wav") as jag:
        jag.wait(3.0)
        jag.shot("title.png")
        jag.key("Return", hold_s=0.15)
        jag.wait(2.0)
        jag.shot("ingame.png")

CLI use:
    python3 tools/jagharness.py shot --rom game.j64 --wait 4 --out shot.png
    python3 tools/jagharness.py audio --rom game.j64 --wait 6 --out audio.wav
    python3 tools/jagharness.py sweep --rom game.j64 --wait 4 --duration 3 --fps 8 --keys Up --out-dir frames/
"""
from __future__ import annotations

import argparse
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

FLATPAK_ACTIVE = Path.home() / ".local/share/flatpak/app/com.richwhitehouse.BigPEmu/x86_64/stable/active/files"
FLATPAK_SYS_ACTIVE = Path("/var/lib/flatpak/app/com.richwhitehouse.BigPEmu/x86_64/stable/active/files")


def find_bigpemu_files() -> tuple[Path, Path | None]:
    """Locate the native `bigpemu` binary and optional `lib` directory."""
    env_bin = os.environ.get("BIGPEMU_BIN")
    if env_bin:
        p = Path(env_bin).resolve()
        if p.is_file():
            lib = p.parent.parent / "lib"
            return p, lib if lib.is_dir() else None

    for base in (FLATPAK_ACTIVE, FLATPAK_SYS_ACTIVE):
        b = base / "bin" / "bigpemu"
        if b.is_file():
            lib = base / "lib"
            return b, lib if lib.is_dir() else None

    which_bin = shutil.which("bigpemu")
    if which_bin:
        p = Path(which_bin).resolve()
        return p, None

    raise FileNotFoundError(
        "BigPEmu binary not found. Install com.richwhitehouse.BigPEmu or set BIGPEMU_BIN."
    )


def _pick_free_display() -> str:
    """Pick an unused Xvfb display number in :120..:199."""
    candidates = list(range(120, 200))
    random.shuffle(candidates)
    for n in candidates:
        if not Path(f"/tmp/.X{n}-lock").exists():
            return f":{n}"
    return f":{random.randint(200, 299)}"


def _raw_to_wav(raw_path: Path, wav_path: Path, rate: int = 48000, channels: int = 2) -> None:
    """Wrap raw signed 16-bit little-endian PCM into a standard WAV file."""
    data = raw_path.read_bytes()
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(data)


JAG_BTN = {
    "PAUSE": 1 << 0,
    "A": 1 << 1,
    "UP": 1 << 2,
    "DOWN": 1 << 3,
    "LEFT": 1 << 4,
    "RIGHT": 1 << 5,
    "B": 1 << 6,
    "STAR": 1 << 7,
    "7": 1 << 8,
    "4": 1 << 9,
    "1": 1 << 10,
    "C": 1 << 11,
    "0": 1 << 12,
    "8": 1 << 13,
    "5": 1 << 14,
    "2": 1 << 15,
    "OPTION": 1 << 16,
    "HASH": 1 << 17,
    "9": 1 << 18,
    "6": 1 << 19,
    "3": 1 << 20,
}


class BigPEmu:
    """Managed headless BigPEmu instance on a private Xvfb display."""

    def __init__(
        self,
        rom: str | Path,
        audio_out: str | Path | None = None,
        resolution: str = "800x600x24",
        extra_args: list[str] | None = None,
        keep_scratch: bool = False,
        vm_script: str | Path | None = None,
        vm_out_dir: str | Path | None = None,
        vm_dump_frame: int = 0,
        vm_dump_addr: int = 0,
        vm_dump_size: int = 0,
        vm_watch_range: tuple[int, int] = (0, 0),
        vm_bps: list[int] | None = None,
        vm_inputs: list[tuple[int, int, int]] | None = None,
    ) -> None:
        self.rom = Path(rom).resolve()
        if not self.rom.is_file():
            raise FileNotFoundError(f"ROM not found: {self.rom}")
        self.audio_out = Path(audio_out).resolve() if audio_out else None
        self.resolution = resolution
        self.extra_args = list(extra_args or [])
        self.keep_scratch = keep_scratch
        self.vm_script = Path(vm_script).resolve() if vm_script else None
        self.vm_out_dir = Path(vm_out_dir).resolve() if vm_out_dir else None
        self.vm_dump_frame = vm_dump_frame
        self.vm_dump_addr = vm_dump_addr
        self.vm_dump_size = vm_dump_size
        self.vm_watch_range = vm_watch_range
        self.vm_bps = list(vm_bps or [])
        self.vm_inputs = list(vm_inputs or [])

        self._scratch: Path | None = None
        self._raw_audio: Path | None = None
        self._display: str | None = None
        self._xvfb: subprocess.Popen[bytes] | None = None
        self._proc: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> "BigPEmu":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def start(self) -> None:
        bpe_bin, lib_dir = find_bigpemu_files()
        bpe_dir = bpe_bin.parent

        self._scratch = Path(tempfile.mkdtemp(prefix="jagrun-"))
        # Copy executable so /proc/self/exe resolves inside scratch for -localdata isolation.
        local_bin = self._scratch / "bigpemu"
        shutil.copy2(bpe_bin, local_bin)
        local_bin.chmod(0o755)
        for sub in ("Data", "Strings", "plugins"):
            src = bpe_dir / sub
            if src.exists():
                (self._scratch / sub).symlink_to(src)

        self._display = _pick_free_display()
        self._xvfb = subprocess.Popen(
            ["Xvfb", self._display, "-screen", "0", self.resolution, "+extension", "GLX", "+render", "-noreset"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        time.sleep(0.6)

        env = os.environ.copy()
        env["DISPLAY"] = self._display
        env["WAYLAND_DISPLAY"] = ""
        env.pop("XAUTHORITY", None)
        env["SDL_VIDEODRIVER"] = "x11"
        env["LIBGL_ALWAYS_SOFTWARE"] = "1"
        if lib_dir:
            env["LD_LIBRARY_PATH"] = f"{lib_dir}:{env.get('LD_LIBRARY_PATH', '')}"

        if self.audio_out:
            self.audio_out.parent.mkdir(parents=True, exist_ok=True)
            self._raw_audio = self._scratch / "audio.raw"
            env["SDL_AUDIODRIVER"] = "disk"
            env["SDL_DISKAUDIOFILE"] = str(self._raw_audio)
        else:
            env["SDL_AUDIODRIVER"] = "dummy"

        launch_rom = self.rom
        if self.vm_script is not None or self.vm_out_dir is not None:
            default_vm = Path(__file__).resolve().parent / "bin" / "jagharness_vm.bigpcvm"
            vm_src = self.vm_script or default_vm
            if not vm_src.is_file():
                raise FileNotFoundError(
                    f"Compiled VM script not found: {vm_src}. "
                    "Compile tools/jagharness_vm.c once with Windows BigPEmu (or Wine) "
                    "and place jagharness_vm.bigpcvm in tools/bin/."
                )
            launch_rom = self._scratch / f"target{self.rom.suffix}"
            launch_rom.symlink_to(self.rom)
            shutil.copy2(vm_src, self._scratch / "target.bigpcvm")
            userdata = self._scratch / "bigpemu_userdata" / "ScriptData"
            userdata.mkdir(parents=True, exist_ok=True)
            lines = []
            if self.vm_dump_frame > 0 or self.vm_dump_size > 0:
                lines.append(f"dump {self.vm_dump_frame} {self.vm_dump_addr:x} {self.vm_dump_size:x}")
            w0, w1 = self.vm_watch_range
            if w1 > w0:
                lines.append(f"watch {w0:x} {w1:x}")
            for bp in self.vm_bps:
                lines.append(f"bp {bp:x}")
            for f0, f1, mask in self.vm_inputs:
                lines.append(f"input {f0} {f1} {mask:x}")
            (userdata / "jagharness_cmd.txt").write_text("\n".join(lines) + "\n")

        cmd = [str(local_bin), str(launch_rom), "-localdata", *self.extra_args]
        self._proc = subprocess.Popen(
            cmd,
            cwd=self._scratch,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    def wait(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)

    def shot(self, out_png: str | Path) -> Path:
        if not self._display:
            raise RuntimeError("BigPEmu is not running")
        out = Path(out_png)
        out.parent.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env["DISPLAY"] = self._display
        p1 = subprocess.Popen(["xwd", "-root", "-silent"], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        p2 = subprocess.run(["convert", "xwd:-", str(out)], stdin=p1.stdout, check=True, stderr=subprocess.DEVNULL)
        p1.wait(timeout=5)
        if p2.returncode != 0:
            raise RuntimeError(f"Failed to capture screenshot to {out}")
        return out

    def key(self, keysym: str, hold_s: float = 0.12) -> None:
        self.key_down(keysym)
        time.sleep(hold_s)
        self.key_up(keysym)

    def key_down(self, keysym: str) -> None:
        if not self._display:
            raise RuntimeError("BigPEmu is not running")
        env = os.environ.copy()
        env["DISPLAY"] = self._display
        subprocess.run(["xdotool", "keydown", keysym], env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def key_up(self, keysym: str) -> None:
        if not self._display:
            raise RuntimeError("BigPEmu is not running")
        env = os.environ.copy()
        env["DISPLAY"] = self._display
        subprocess.run(["xdotool", "keyup", keysym], env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def sweep(
        self,
        out_dir: str | Path,
        duration_s: float = 3.0,
        fps: float = 8.0,
        keys: list[str] | None = None,
    ) -> list[Path]:
        """Hold optional keys while capturing sequential PNG frames at `fps`."""
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        held = list(keys or [])
        for k in held:
            self.key_down(k)
        frames: list[Path] = []
        try:
            interval = 1.0 / max(fps, 0.5)
            n_frames = max(1, int(round(duration_s * fps)))
            t0 = time.monotonic()
            for idx in range(n_frames):
                target = t0 + idx * interval
                now = time.monotonic()
                if target > now:
                    time.sleep(target - now)
                fp = out / f"frame_{idx:04d}.png"
                self.shot(fp)
                frames.append(fp)
        finally:
            for k in held:
                try:
                    self.key_up(k)
                except Exception:
                    pass
        return frames

    def close(self) -> None:
        if self._proc is not None:
            try:
                os.killpg(os.getpgid(self._proc.pid), signal.SIGTERM)
                self._proc.wait(timeout=1.5)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(os.getpgid(self._proc.pid), signal.SIGKILL)
                    self._proc.wait(timeout=2.0)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    pass
            self._proc = None

        if self._xvfb is not None:
            try:
                os.killpg(os.getpgid(self._xvfb.pid), signal.SIGKILL)
                self._xvfb.wait(timeout=2.0)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                pass
            self._xvfb = None

        if self.audio_out and self._raw_audio and self._raw_audio.exists():
            if self.audio_out.suffix.lower() == ".wav":
                _raw_to_wav(self._raw_audio, self.audio_out)
            else:
                shutil.copy2(self._raw_audio, self.audio_out)

        if self.vm_out_dir and self._scratch:
            userdata = self._scratch / "bigpemu_userdata" / "ScriptData"
            self.vm_out_dir.mkdir(parents=True, exist_ok=True)
            for fname in ("jagharness_regs.txt", "jagharness_dram.bin", "jagharness_rw.log", "jagharness_prof.txt"):
                src = userdata / fname
                if src.exists():
                    shutil.copy2(src, self.vm_out_dir / fname)

        if self._scratch and not self.keep_scratch:
            shutil.rmtree(self._scratch, ignore_errors=True)
        self._scratch = None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_shot = sub.add_parser("shot", help="Boot ROM, wait, capture PNG screenshot")
    p_shot.add_argument("--rom", required=True, type=Path)
    p_shot.add_argument("--wait", type=float, default=4.0)
    p_shot.add_argument("--out", required=True, type=Path)

    p_aud = sub.add_parser("audio", help="Boot ROM, wait, capture audio via SDL_AUDIODRIVER=disk")
    p_aud.add_argument("--rom", required=True, type=Path)
    p_aud.add_argument("--wait", type=float, default=6.0)
    p_aud.add_argument("--out", required=True, type=Path)

    p_swp = sub.add_parser("sweep", help="Boot ROM, wait, hold keys and capture frame sequence")
    p_swp.add_argument("--rom", required=True, type=Path)
    p_swp.add_argument("--wait", type=float, default=4.0)
    p_swp.add_argument("--duration", type=float, default=3.0)
    p_swp.add_argument("--fps", type=float, default=8.0)
    p_swp.add_argument("--keys", default="", help="Comma-separated xdotool keysyms to hold during sweep")
    p_swp.add_argument("--out-dir", required=True, type=Path)

    args = ap.parse_args()

    if args.cmd == "shot":
        with BigPEmu(args.rom) as jag:
            jag.wait(args.wait)
            jag.shot(args.out)
        print(f"Captured {args.out}")
        return 0

    if args.cmd == "audio":
        with BigPEmu(args.rom, audio_out=args.out) as jag:
            jag.wait(args.wait)
        print(f"Captured audio -> {args.out}")
        return 0

    if args.cmd == "sweep":
        keys = [k.strip() for k in args.keys.split(",") if k.strip()]
        with BigPEmu(args.rom) as jag:
            jag.wait(args.wait)
            frames = jag.sweep(args.out_dir, duration_s=args.duration, fps=args.fps, keys=keys)
        print(f"Captured {len(frames)} frames -> {args.out_dir}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
