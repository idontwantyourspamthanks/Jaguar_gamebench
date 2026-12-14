#!/usr/bin/env bash
set -euo pipefail

GAME_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ROM="$GAME_DIR/build/goal.j64"

usage() {
    cat <<EOF
Usage: $(basename "$0") [-b|--build] [bigpemu args...]

Launch goal in BigPEmu for interactive testing.
  -b, --build   Run tools/build.py before launching BigPEmu
  -h, --help    Show this help message
EOF
}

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

if [[ -n "${BIGPEMU_BIN:-}" && -x "$BIGPEMU_BIN" ]]; then
    LIB_DIR="$(cd "$(dirname "$BIGPEMU_BIN")/.." && pwd)/lib"
    [[ -d "$LIB_DIR" ]] && export LD_LIBRARY_PATH="$LIB_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    exec "$BIGPEMU_BIN" "$ROM" "${PASS_ARGS[@]}"
fi

for base in \
    "$HOME/.local/share/flatpak/app/com.richwhitehouse.BigPEmu/x86_64/stable/active/files" \
    "/var/lib/flatpak/app/com.richwhitehouse.BigPEmu/x86_64/stable/active/files"; do
    if [[ -x "$base/bin/bigpemu" ]]; then
        [[ -d "$base/lib" ]] && export LD_LIBRARY_PATH="$base/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
        exec "$base/bin/bigpemu" "$ROM" "${PASS_ARGS[@]}"
    fi
done

if command -v bigpemu >/dev/null 2>&1; then
    exec bigpemu "$ROM" "${PASS_ARGS[@]}"
fi

if command -v flatpak >/dev/null 2>&1; then
    exec flatpak run com.richwhitehouse.BigPEmu "$ROM" "${PASS_ARGS[@]}"
fi

echo "ERROR: BigPEmu not found. Install com.richwhitehouse.BigPEmu or set BIGPEMU_BIN." >&2
exit 1
