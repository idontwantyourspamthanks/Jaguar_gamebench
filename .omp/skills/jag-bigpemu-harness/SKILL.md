---
name: jag-bigpemu-harness
description: How to run headless BigPEmu tests, capture audio/screenshots/sweeps, and use optional .bigpcvm VM scripts in ~/Code/jaguar-gamebench.
---

# BigPEmu Headless Harness (`tools/jagharness.py`)

## Overview

`tools/jagharness.py` runs BigPEmu's native Linux binary (auto-located from the `com.richwhitehouse.BigPEmu` Flatpak or `$BIGPEMU_BIN`) on a private `Xvfb` display with `-localdata` inside an isolated `/tmp/jagrun-*` scratch directory.

## Key Commands

```bash
# Single screenshot after N seconds
python3 tools/jagharness.py shot --rom build/game.j64 --wait 4 --out shot.png

# Raw 48 kHz stereo WAV capture (SDL_AUDIODRIVER=disk) + gate check
python3 tools/jagharness.py audio --rom build/game.j64 --wait 6 --out audio.wav
python3 tools/jag_audio_check.py audio.wav

# Scripted movement sweep + flash/dropout check
python3 tools/jagharness.py sweep --rom build/game.j64 --wait 4 --duration 3 --fps 8 --keys Up --out-dir frames/
python3 tools/jag_visual_sweep.py frames/
```

## Linux BigPEmu Gotchas

1. **Flatpak `/tmp` is read-only**: `com.richwhitehouse.BigPEmu` has `filesystems=home;host:ro;`, so running the native binary directly outside Flatpak in `/tmp/jagrun-*` with `-localdata` is cleaner and keeps `~/.bigpemu_userdata/` untouched.
2. **Never set `SDL_DISKAUDIODELAY=0`**: setting it to `0` causes SDL2's disk audio driver to spin without pacing (~300 MB/s). Leave `SDL_DISKAUDIODELAY` unset so capture runs at 1x real-time.
3. **Linux `BigPCC` `.c` -> `.bigpcvm` compilation bug**: BigPEmu v1.221's embedded `tcc` on Linux fails to link `bigpcrt.a` with host `crti.o`/`libc`. Pre-compiled `.bigpcvm` scripts run fine via the built-in VM interpreter; compile `tools/jagharness_vm.c` once on Windows/Wine BigPEmu into `tools/bin/jagharness_vm.bigpcvm` when live 68k/GPU/DSP register peeks or hardware watchpoints are needed.
4. **Clean shutdown**: BigPEmu is launched in its own session (`start_new_session=True`) and torn down via `SIGTERM` then `SIGKILL` on its process group.
