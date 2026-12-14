---
name: jag-bigpemu-harness
description: How to run headless BigPEmu tests, capture audio/screenshots/sweeps, and use .bigpcvm VM scripts in ~/Code/jaguar-gamebench.
---

# BigPEmu Headless Harness (`tools/jagharness.py`)

## Overview

`tools/jagharness.py` runs BigPEmu's native Linux binary (auto-located from the `com.richwhitehouse.BigPEmu` Flatpak or `$BIGPEMU_BIN`) on a private `Xvfb` display with `-localdata` inside an isolated `/tmp/jagrun-*` scratch directory.

## CLI Commands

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

## VM Script Mode (`jagharness_vm.bigpcvm`)

When `tools/bin/jagharness_vm.bigpcvm` is present (recompiled via `python3 tools/compile_vm.py` using Proton + `tmp/BigPEmu_v*.zip`), `BigPEmu(...)` supports frame-exact inspection and input replay:

```python
from jagharness import BigPEmu, JAG_BTN

with BigPEmu(
    rom="build/game.j64",
    vm_out_dir="work/vm_out",
    vm_dump_frame=20,
    vm_dump_addr=0x004000,
    vm_dump_size=256,
    vm_watch_range=(0xF02100, 0xF02200),
    vm_bps=[0x1A013E],
    vm_inputs=[(5, 18, JAG_BTN["UP"] | JAG_BTN["C"])],
) as jag:
    jag.wait(3.0)
```

Outputs written to `vm_out_dir`:
- `jagharness_regs.txt` — 68k (`PC`, `D0..D7`, `A0..A7`), GPU `PC`, and DSP `PC` at `vm_dump_frame`
- `jagharness_dram.bin` — raw DRAM slice from `vm_dump_addr`
- `jagharness_rw.log` — hardware R/W watchpoint hits (`bigpemu_jag_set_rw_handler`)
- `jagharness_prof.txt` — frame count, exec time, NTSC flag, `inputs_applied`, and `bp_0x...` hit counts

## Linux BigPEmu Gotchas

1. **Flatpak `/tmp` is read-only**: `com.richwhitehouse.BigPEmu` has `filesystems=home;host:ro;`, so running the native binary directly outside Flatpak in `/tmp/jagrun-*` with `-localdata` is cleaner and keeps `~/.bigpemu_userdata/` untouched.
2. **Never set `SDL_DISKAUDIODELAY=0`**: setting it to `0` causes SDL2's disk audio driver to spin without pacing (~300 MB/s). Leave `SDL_DISKAUDIODELAY` unset so capture runs at 1x real-time.
3. **Linux `BigPCC` `.c` -> `.bigpcvm` compilation bug**: BigPEmu v1.221's embedded `tcc` on Linux fails to link `bigpcrt.a` with host `crti.o`/`libc`. Use `python3 tools/compile_vm.py` (Proton + Windows BigPEmu) whenever `tools/jagharness_vm.c` is modified.
4. **Clean shutdown**: BigPEmu is launched in its own session (`start_new_session=True`) and torn down via `SIGTERM` then `SIGKILL` on its process group.
