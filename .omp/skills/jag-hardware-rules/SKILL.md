---
name: jag-hardware-rules
description: Atari Jaguar hardware architecture rules, errata, RISC/Blitter/OP pitfalls, and BigPEmu vs. real-hardware leniencies. Read before writing any Tom GPU, Jerry DSP, Blitter, Object Processor, or 68000-to-RISC interface code.
---

# Atari Jaguar Hardware Rules

Evidence tags: `[TechRef]` (`jag_tech_ref_manual.pdf`), `[UndergroundDox]` (`underground dox/`), `[verified]` (observed on BigPEmu/hardware).

## 1. Memory & Local SRAM (Tom GPU `$F03000`, Jerry DSP `$F1B000`)

- **Local RAM is 32-bit transfers ONLY** `[TechRef]` `[verified]`:
  - Inside GPU (`$F03000..$F03FFF`, 4 KB) and DSP (`$F1B000..$F1CFFF`, 8 KB) local address space, **only 32-bit `load`/`store` transfers** are supported.
  - Using `loadb`/`loadw`/`storeb`/`storew` on internal GPU/DSP SRAM returns corrupted/wrong data. Keep lookup tables in internal SRAM as `dc.l` and read with `load`.
- **Never write GPU/DSP local SRAM from the 68000** `[verified]`:
  - The 68000 has a 16-bit external bus; `move.l` to `$F03xxx` or `$F1Cxxx` splits into two 16-bit cycles and corrupts internal SRAM.
  - Exchange parameters/flags between 68000 and RISCs in **DRAM** (32-bit aligned), or load RISC code via 64-bit phrase Blitter transfers `[TechRef]`.
- **Enforce hard SRAM memory-map ceilings** `[verified]`:
  - Always check `len(gpu_bin) <= GPU_CODE_LIMIT` and `len(dsp_bin) <= DSP_CODE_LIMIT` via `tools/sramcheck.py` in every build so code never silently grows into `SORT_BUF`, `MAT_Q14`, wake flags, or the interrupt stack.

## 2. Bus Priority & Co-Processor Contention

- **Bus priority order**: `Object Processor > DSP > GPU > Blitter > 68000` (except 68000 during IRQ, or Blitter with `BUSHI`) `[UndergroundDox]`.
- **Never use Blitter `BUSHI`** `[UndergroundDox]`: it starves the Object Processor and causes display glitches/tearing.
- **Zero DRAM idle polling**: halt Tom GPU (`G_CTRL = 0`) between batches and wake via Blitter/68000 `G_PC`/`G_CTRL`; poll an internal SRAM flag on Jerry DSP (`DSP_WAKE_FLAG`) rather than DRAM.
- **Object List tree**: use `BRANCH` objects to skip scanlines outside the active viewport and split dense vertical zones so the OP doesn't burn 10%+ of bus bandwidth scanning off-screen objects `[UndergroundDox]`.

## 3. GPU & DSP RISC Rules

- **Jump/branch delay slots**: every `jump` and `jr` executes the following instruction before branching. Never put a flag-modifying or dependent instruction in a delay slot unintentionally.
- **Short branch range**: `jr cc, label` has a `±15` word range (`-16..+15` instructions). Use `movei #label, rn; jump cc, (rn); nop` for longer branches.
- **Indexed addressing**: `load (r14+n)` / `store (r14+n)` only support `r14` and `r15` as base registers.
- **Interrupt register banks**: Jerry DSP `i2s_isr` runs on Bank 0 while main/xform code runs on Bank 1 (`REGPAGE = 1`); both banks must initialize their own `r31` stack pointer.

## 4. Audio (`JOYSTICK`, I2S `SCLK`/`SMODE`, Aliasing)

- **Audio unmute (`JOYSTICK` `$F14000` bit 8)**: on real hardware, bit 8 (`$0100`) must be set when polling `JOYSTICK` (`$81FE`, `$81FD`, etc.) or the audio DACs are muted.
- **Sample rate (`SCLK`)**: `Fs = 26,590,906 / (64 * (SCLK + 1))` (NTSC) / `26,593,900 / (64 * (SCLK + 1))` (PAL). Match timer/counter step increments to `SCLK` exactly.
- **Ultrasonic period aliasing**: when emulating PSG square waves (e.g., YM2149 `125 kHz / period`), periods `< 13` produce frequencies near or above Nyquist (`~10.4 kHz` at `SCLK=19`). Point-sampling them aliases into full-scale DC lockups or high-pitched screeching — mute ultrasonic tone-only channels and apply a 1-pole DC blocker before writing `LTXD`/`RTXD`.
- **Shadow register caching**: never cache host sound-chip registers for hundreds of samples (`~19 ms`); it misses envelope retriggers and creates periodic dropouts. Keep cache windows `<= ~1.5 ms` (`<= 32` samples at 20.8 kHz) or read directly when bus budget allows.

## 5. Official Errata (`docs/hwbugs.md` — `HWBugs.pdf`)

- **68000 `clr.l <ea>` and `move.l <ea>,-(an)` word-reversal (`[HWBugs]`)**: On `$F02000..$F07FFF` (GPU/Blitter) and `$F1A000..$F1F000` (DSP/audio), `clr.l` and `move.l <ea>,-(an)` write the two 16-bit halves in reversed order. Use `move.l #0, ...` (or better, let the GPU/DSP write its own local SRAM and transfer via Blitter).
- **DSP external write-after-read (`[HWBugs]`)**: The DSP must NOT perform an external `store` unless preceded by an external `load` that has completed (insert a dependent `or rX, rX` on the loaded register before `store`).
- **Scoreboarding gaps (`[HWBugs]`)**:
  - Indexed stores `store rX, (r14+n)` / `(r15+n)` are NOT scoreboarded on `rX` — insert `or rX, rX` before storing the result of a `div` or external `load`.
  - Destination-write-only instructions (`MTOI`, `NORMI`, `RESMAC`, `MOVE*`, `LOAD*`) do NOT scoreboard against an earlier write to the same register; read the register (`or rX, rX`) first if overwriting a `div`/`load` target.
- **Consecutive `div` bug (`[HWBugs]`)**: Two `div` instructions within 16 cycles where the second uses the first's quotient as an operand require an intervening read of the first quotient (`or rX, rX`).
- **`G_FLAGS` / `D_FLAGS` pipeline delay (`[HWBugs]`)**: Insert **two `nop` instructions** after `store` to `G_FLAGS` or `D_FLAGS` before relying on flag bits or register bank switches (`REGPAGE`).
- **`DMAEN` & `BUSHI` bans (`[HWBugs]`)**: Keep `D_FLAGS.DMAEN = 0` (else external load/store hangs DSP), `G_FLAGS.DMAEN = 0`, and `B_CMD.BUSHI = 0` (else OP line-buffer corruption / horizontal black stripes).
- **Never stop GPU/DSP externally (`[HWBugs]`)**: Never write `G_CTRL = 0` or `D_CTRL = 0` from the 68000; signal the RISC via a semaphore/interrupt so it halts itself.
- **GPU `G_HIDATA` clobbered (`[HWBugs]`)**: Any external GPU `load` (including inside a GPU interrupt) clobbers `G_HIDATA` (`$F02118`).
- **Tom GPU `loadp` / `storep` (`G_HIDATA`) on MiSTerFPGA / real hardware (`[verified]`)**: `loadp (Rn), Rd` is an asynchronous external read whose scoreboard tracks `Rd` and NOT `G_HIDATA` (`$F02118`), and MiSTerFPGA (`Jaguar_20260811.rbf`) exhibited severe vertical-column corruption with `loadp`/`storep` while BigPEmu masked it. Prefer standard 32-bit `load`/`store` for Tom GPU external transfers unless verified on MiSTerFPGA / real silicon.
- **DSP `MMULT` address limit (`[HWBugs]`)**: DSP matrix multiply (`G_MTXA`/`D_MTXA`) only addresses the **lower 4 KB** of DSP RAM (`$F1Bxxx`).
- **RISC jumps (`[HWBugs]`)**: `jr`/`jump` only execute reliably from internal GPU/DSP RAM.
- **Blitter errata (`[HWBugs]`)**:
  - `A2` Y-add control bit is ignored (`A1` controls both).
  - `SRCSHADE` requires `GOURZ` enabled (even without Z-buffer writes).
  - `A1_CLIP` clips on the right if `A1_CLIP` X is not phrase-aligned even when `A1_CLIP = 0` (keep `A1_CLIP = 0` when unused, and phrase-align sources with `DSTA2`).
  - Never combine `Z-buffer` with `ADDDSEL`/`SRCSHADE` in one pass; split into two blits.
  - Unaligned 2-bpp blits are unreliable (use 1-bpp).
- **Object Processor errata (`[HWBugs]`)**:
  - `RMW` objects can corrupt the last column of pixels if followed on the same scanlines by another bitmap object (pad transparent pixels or insert an always-false `BRANCH`).
  - `VSCALE` > `7.0` (`%111.00000`) fails; 24-bit `HSCALE != 1.0` distorts.
