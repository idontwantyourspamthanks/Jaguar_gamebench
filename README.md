# jaguar-gamebench

Atari Jaguar game porting, enhancement, and verification bench — modeled on `AtariST/gamebench` and `Amiga/gamebench`.

## Layout

- `AGENTS.md` — Mandatory Jaguar hardware rules and verification gates.
- `.omp/skills/` — Reusable hardware, harness, and porting method skills (`jag-hardware-rules`, `jag-port-method`).
- `tools/` — Build-time and verification tooling (`sramcheck.py`, plus upcoming BigPEmu harness, audio/pixel A/B gates, and binary hardware scanner).
- `docs/` — Curated Markdown reference documentation converted from `reference/`.
- `games/` — Per-game workspaces organized by status:
  - `1-queue/`
  - `2-in_progress/`
  - `3-done/`
  - `4-released/`
- `dist/` — Release/launcher helpers.
- `reference/` — Local (git-ignored) Atari Jaguar technical PDFs and manuals.

## Toolchain

- **Assembler / Linker**: `rmac` / `rln`
- **Emulator**: BigPEmu (driven headlessly via private Xvfb, scripted JagPad input, screenshot capture, and `SDL_AUDIODRIVER=disk` PCM capture)
- **Verification**:
  - `python3 tools/sramcheck.py` — Hard GPU/DSP SRAM budget & collision check
  - Upcoming: `tools/jagharness.py`, `tools/jagscan.py`, and audio/visual A/B gates
