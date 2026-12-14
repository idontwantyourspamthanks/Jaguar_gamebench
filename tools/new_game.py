#!/usr/bin/env python3
"""Scaffold a new Atari Jaguar game project under games/2-in_progress/<slug>/."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent

BUILD_TEMPLATE = '''#!/usr/bin/env python3
"""Build & verify {slug} Atari Jaguar ROM."""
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
    # run([RMAC, "-fb", f"-i{{SRC_DIR}}", "-o", str(WORK_DIR / "main.o"), str(SRC_DIR / "main.s")])
    # run([RLN, "-n", "-a", "802000", "x", "x", "-o", str(WORK_DIR / "main.bin"), str(WORK_DIR / "main.o")])
    # run([sys.executable, str(TOOLS / "jagrom.py"), "pack", str(WORK_DIR / "main.bin"), "--out", str(BUILD_DIR / "{slug}.j64")])
    # run([sys.executable, str(TOOLS / "sramcheck.py"), "--gpu", str(WORK_DIR / "gpu.bin"), "--dsp", str(WORK_DIR / "dsp.bin")])
    print("Scaffold build script ready; wire your .s targets in tools/build.py.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

MAIN_S_TEMPLATE = '''\t; {slug} - Atari Jaguar starter 68000 entry ($802000)
\t; Remember: JOYSTICK ($F14000) bit 8 = 1 unmutes audio on real hardware.
\t.68000
\t.text
start:
\tbra.s\tstart
'''

RUN_JAG_TEMPLATE = '''#!/usr/bin/env bash
set -euo pipefail

GAME_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ROM="$GAME_DIR/build/{slug}.j64"

usage() {{
    cat <<EOF
Usage: $(basename "$0") [-b|--build] [bigpemu args...]

Launch {slug} in BigPEmu for interactive testing.
  -b, --build   Run tools/build.py before launching BigPEmu
  -h, --help    Show this help message
EOF
}}

DO_BUILD=0
PASS_ARGS=()
for arg in "$@"; do
    case "$arg" in
        -b|--build) DO_BUILD=1 ;;
        -h|--help) usage; exit 0 ;;
        *) PASS_ARGS+=("$arg") ;;
    esac
done

if [[ "$DO_BUILD" -eq 1 || ! -f "$ROM" ]]; then
    python3 "$GAME_DIR/tools/build.py"
fi

if [[ -n "${{BIGPEMU_BIN:-}}" && -x "$BIGPEMU_BIN" ]]; then
    LIB_DIR="$(cd "$(dirname "$BIGPEMU_BIN")/.." && pwd)/lib"
    [[ -d "$LIB_DIR" ]] && export LD_LIBRARY_PATH="$LIB_DIR${{LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}}"
    exec "$BIGPEMU_BIN" "$ROM" "${{PASS_ARGS[@]}}"
fi

for base in \\
    "$HOME/.local/share/flatpak/app/com.richwhitehouse.BigPEmu/x86_64/stable/active/files" \\
    "/var/lib/flatpak/app/com.richwhitehouse.BigPEmu/x86_64/stable/active/files"; do
    if [[ -x "$base/bin/bigpemu" ]]; then
        [[ -d "$base/lib" ]] && export LD_LIBRARY_PATH="$base/lib${{LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}}"
        exec "$base/bin/bigpemu" "$ROM" "${{PASS_ARGS[@]}}"
    fi
done

if command -v bigpemu >/dev/null 2>&1; then
    exec bigpemu "$ROM" "${{PASS_ARGS[@]}}"
fi

if command -v flatpak >/dev/null 2>&1; then
    exec flatpak run com.richwhitehouse.BigPEmu "$ROM" "${{PASS_ARGS[@]}}"
fi

echo "ERROR: BigPEmu not found. Install com.richwhitehouse.BigPEmu or set BIGPEMU_BIN." >&2
exit 1
'''


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("slug", help="Game directory slug (lowercase, e.g. my-game)")
    args = ap.parse_args()

    slug = args.slug.strip().lower().replace(" ", "-")
    game_dir = BENCH / "games/2-in_progress" / slug
    if game_dir.exists():
        print(f"ERROR: Already exists: {game_dir}", file=sys.stderr)
        return 1

    for sub in ("src", "work", "build", "dist", "tools", "originals"):
        (game_dir / sub).mkdir(parents=True, exist_ok=True)

    build_py = game_dir / "tools/build.py"
    build_py.write_text(BUILD_TEMPLATE.format(slug=slug))
    build_py.chmod(0o755)
    run_sh = game_dir / "tools/run_jag.sh"
    run_sh.write_text(RUN_JAG_TEMPLATE.format(slug=slug))
    run_sh.chmod(0o755)
    (game_dir / "src/main.s").write_text(MAIN_S_TEMPLATE.format(slug=slug))
    print(f"Scaffolded {game_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
