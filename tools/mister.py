#!/usr/bin/env python3
"""Deploy, boot (.mgl), and capture screenshots from a MiSTerFPGA Jaguar box over SSH."""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = REPO_ROOT / "local_mister.json"


def load_config(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing MiSTer config: {path}\n"
            f"Copy {REPO_ROOT / 'local_mister.json.example'} to {DEFAULT_CONFIG} and edit it."
        )
    return json.loads(path.read_text())


def ssh_target(cfg: dict) -> str:
    return f"{cfg.get('user', 'root')}@{cfg['host']}"


def ssh_cmd(cfg: dict, remote_cmd: str, stdin_bytes: bytes | None = None, capture: bool = False) -> subprocess.CompletedProcess:
    cmd = [
        "ssh",
        "-o", "ConnectTimeout=5",
        "-o", "StrictHostKeyChecking=no",
        "-o", "BatchMode=yes",
        ssh_target(cfg),
        remote_cmd,
    ]
    return subprocess.run(cmd, input=stdin_bytes, capture_output=capture, check=True)


def mgl_rel_path(rom_dir: str, rom_name: str) -> str:
    full = f"{rom_dir.rstrip('/')}/{rom_name}"
    if full.startswith("/media/fat/"):
        return full[len("/media/fat/") :]
    return full.lstrip("/")


def cmd_deploy(cfg: dict, rom: Path, name: str, write_mgl: bool = True) -> None:
    if not rom.is_file():
        raise FileNotFoundError(f"ROM not found: {rom}")
    rom_dir = cfg["rom_dir"].rstrip("/")
    remote_rom = f"{rom_dir}/{rom.name}"
    remote_script = f"mkdir -p {shlex.quote(rom_dir)} && cat > {shlex.quote(remote_rom)} && sync"
    if write_mgl:
        mgl_dir = cfg.get("mgl_dir", "/media/fat/_Console").rstrip("/")
        mgl_path = f"{mgl_dir}/{name}.mgl"
        rel = mgl_rel_path(rom_dir, rom.name)
        mgl_xml = (
            "<mistergamedescription>\n"
            f"\t<rbf>{cfg.get('rbf', '_Console/Jaguar')}</rbf>\n"
            f"\t<file delay=\"{cfg.get('delay', 2)}\" type=\"f\" index=\"{cfg.get('index', 1)}\" path=\"{rel}\"/>\n"
            "</mistergamedescription>\n"
        )
        remote_script += f" && cat > {shlex.quote(mgl_path)} << 'EOF'\n{mgl_xml}EOF"
    ssh_cmd(cfg, remote_script, stdin_bytes=rom.read_bytes())
    print(f"Deployed {rom.name} -> {ssh_target(cfg)}:{remote_rom}")
    if write_mgl:
        print(f"Updated MGL -> {mgl_dir}/{name}.mgl")


def cmd_boot(cfg: dict, name: str, wait_s: float) -> None:
    mgl_path = f"{cfg.get('mgl_dir', '/media/fat/_Console').rstrip('/')}/{name}.mgl"
    remote = f"echo {shlex.quote('load_core ' + mgl_path)} > /dev/MiSTer_cmd"
    if wait_s > 0:
        remote += f" && sleep {wait_s:g}"
    ssh_cmd(cfg, remote)
    print(f"Booted {mgl_path}" + (f" (waited {wait_s:g}s)" if wait_s > 0 else ""))


def cmd_shot(cfg: dict, out_path: Path) -> None:
    shots_dir = cfg.get("screenshots_dir", "/media/fat/screenshots/Jaguar").rstrip("/")
    remote = (
        "echo screenshot > /dev/MiSTer_cmd && sleep 1 && "
        f"LATEST=$(ls -t {shlex.quote(shots_dir)}/*.png | head -n 1) && "
        "echo \"LATEST=$LATEST\" >&2 && cat \"$LATEST\""
    )
    res = ssh_cmd(cfg, remote, capture=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(res.stdout)
    if res.stderr:
        for line in res.stderr.decode(errors="replace").splitlines():
            if line.startswith("LATEST="):
                print(line)
    print(f"Saved {out_path} ({len(res.stdout)} bytes)")


def main() -> int:
    parser = argparse.ArgumentParser(description="MiSTerFPGA Jaguar deploy, boot, and screenshot helper.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Path to local_mister.json")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_dep = sub.add_parser("deploy", help="Stream ROM over SSH and write .mgl")
    p_dep.add_argument("rom", type=Path)
    p_dep.add_argument("--name", help="MGL basename (default: ROM stem capitalized)")
    p_dep.add_argument("--no-mgl", action="store_true", help="Skip writing .mgl file")

    p_boot = sub.add_parser("boot", help="Launch .mgl via /dev/MiSTer_cmd")
    p_boot.add_argument("--name", required=True, help="MGL basename")
    p_boot.add_argument("--wait", type=float, default=0.0, help="Seconds to wait after load_core")

    p_shot = sub.add_parser("shot", help="Trigger screenshot and download latest PNG")
    p_shot.add_argument("--out", type=Path, default=Path("mister_shot.png"))

    p_run = sub.add_parser("run", help="Deploy ROM, boot .mgl, wait, and optionally capture screenshot")
    p_run.add_argument("rom", type=Path)
    p_run.add_argument("--name", help="MGL basename (default: ROM stem capitalized)")
    p_run.add_argument("--wait", type=float, default=20.0, help="Seconds to wait after boot (default: 20)")
    p_run.add_argument("--out", type=Path, help="Optional output PNG path")

    args = parser.parse_args()
    cfg = load_config(args.config)

    if args.cmd == "deploy":
        name = args.name or args.rom.stem.capitalize()
        cmd_deploy(cfg, args.rom, name, write_mgl=not args.no_mgl)
    elif args.cmd == "boot":
        cmd_boot(cfg, args.name, args.wait)
    elif args.cmd == "shot":
        cmd_shot(cfg, args.out)
    elif args.cmd == "run":
        name = args.name or args.rom.stem.capitalize()
        cmd_deploy(cfg, args.rom, name, write_mgl=True)
        cmd_boot(cfg, name, args.wait)
        if args.out is not None:
            cmd_shot(cfg, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
