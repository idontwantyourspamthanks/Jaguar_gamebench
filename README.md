# Atari Jaguar Gamebench

Structured porting, enhancement, and hardware-verification workspace for Atari Jaguar titles.

## Layout

- `games/1-queue/` — candidate titles for porting/enhancement
- `games/2-in_progress/` — active ports and builds
- `games/3-done/` — verified builds awaiting final release packaging
- `games/4-released/` — released ROMs/CDs
- `docs/` — converted Jaguar SDK, hardware, and Underground Dox Markdown references ([docs/README.md](docs/README.md))
- `tools/` — verification, build, and harness utilities:
  - `jagharness.py` — headless BigPEmu runner (`shot`, `audio`, `sweep`, plus `.bigpcvm` VM mode)
  - `jagharness_vm.c` / `compile_vm.py` — BigPEmu VM module (68k/GPU/DSP regs, DRAM dump, HW watchpoints, BP profiler, frame-exact JagPad input replay)
  - `jag_audio_check.py` — deterministic PCM/WAV dropout, clipping, DC, and ultrasonic aliasing gate
  - `jag_visual_sweep.py` — frame-sweep flash/dropout detector and A/B pixel diff
  - `jag_hwscan.py` — static 68000/RISC Jaguar hardware-rule scanner
  - `sramcheck.py` — Tom GPU / Jerry DSP SRAM budget & overlap validator
  - `jagrom.py` — `.j64`/`.jag` ROM header inspection, packing, and 1/2/4/6 MB padding
  - `m68k_port_scan.py` — pre-port ST/Amiga 68000 hardware-register access scanner
  - `new_game.py` — scaffold a new project under `games/2-in_progress/<slug>/`
  - `tools/bin/` — shared git-ignored binaries (`rmac`, `rln`, `jagharness_vm.bigpcvm`)
- `.omp/skills/` — `jag-hardware-rules`, `jag-port-method`, `jag-bigpemu-harness`, `jag-prerelease-check`
- `reference/` — local copyrighted PDFs (git-ignored)
- `AGENTS.md` — mandatory Jaguar hardware & verification gates
