# Jaguar Gamebench Agent Guidelines

## Repository Rules

- Never modify anything under `originals/` or commit copyrighted ROMs/PDFs (`reference/` is git-ignored).
- Keep games in `games/2-in_progress/<slug>/` until the user explicitly declares them ready to promote to `games/3-done/<slug>/` or `games/4-released/<slug>/`.
- Always include a discreet `enhanced by dad_prg vX.Y` credit on the title screen so patched/ported releases are clearly distinguished from originals.

## Mandatory Jaguar Hardware & Verification Gates

Before reporting any Jaguar build, optimization, or bug fix as working, **all** applicable gates below must be run and observed directly:

1. **32-bit-only GPU/DSP Local RAM**:
   - Never write to GPU (`$F03000..$F03FFF`) or DSP (`$F1B000..$F1CFFF`) local SRAM from the 68000 (`move.l` splits into two 16-bit bus cycles and corrupts SRAM). Exchange parameters/state with the 68000 exclusively in **DRAM** (long-aligned).
   - Never use `loadb`/`loadw`/`storeb`/`storew` on GPU/DSP local SRAM; only 32-bit `load`/`store` transfers work reliably inside local RAM.
2. **Hard SRAM Layout Gate (`tools/sramcheck.py`)**:
   - Every build script must invoke `python3 tools/sramcheck.py` to assert that GPU (`$F03000`, 4 KB) and DSP (`$F1B000`, 8 KB) binaries do not exceed their code ceiling or overlap SRAM data buffers (`SORT_BUF`, `MAT_Q14`, wake flags, interrupt stack).
3. **Bus Priority & Idle Polling Discipline**:
   - Never use Blitter `BUSHI` (starves the Object Processor).
   - Never poll DRAM in a busy loop from idle Tom GPU or Jerry DSP. Halt Tom (`G_CTRL = 0`) when idle and poll internal SRAM on Jerry (`DSP_WAKE_FLAG`).
4. **Ground-Truth Visual Gate (Scripted Movement Sweeps)**:
   - Never rely solely on static screenshots or self-generated golden frames to claim visual correctness.
   - Compare A/B screenshots against a clean ground-truth reference (pure 68000 Jaguar baseline or original ST/Amiga output) across **scripted movement sweeps** (near-plane `z <= 0` crossings, doorways, interiors, roads, and off-screen edges).
5. **Mandatory Audio Gate (`SDL_AUDIODRIVER=disk`)**:
   - Never claim audio works without capturing raw PCM from BigPEmu (`SDL_AUDIODRIVER=disk`) and inspecting it directly (comparing against the original platform reference WAV, checking spectrum/DC offset, zero periodic dropouts, and clean silence on stop).
6. **Full Hardware-Access Scan (Ports/Patches)**:
   - Before porting or patching an ST/Amiga binary, scan the *entire* program for **all** hardware register accesses (including non-immediate/indexed loops such as register loaders/silencers) so no unpatched hardware writes remain.
7. **Real-Hardware Checklist**:
   - Account for BigPEmu leniencies vs. real Atari Jaguar hardware (Skunkboard/GameDrive): `JOYSTICK` (`$F14000`) bit 8 audio unmute, DRAM refresh, uninitialized RAM, and 68000/RISC bus contention.
