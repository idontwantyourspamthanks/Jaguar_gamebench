---
name: jag-port-method
description: Phased methodology for porting and accelerating 68000 games (Atari ST / Amiga) on the Atari Jaguar. Covers binary hardware scanning, pure-68k baseline, Tom GPU/Blitter rasterization, Jerry DSP audio with PCM verification, co-processor 3D offload, and movement-sweep A/B gates.
---

# Atari Jaguar Porting & Acceleration Method

## Phase 0: Hardware Scan & Ground-Truth Reference
1. **Full hardware-access scan**: disassemble/scan the entire source binary for *every* hardware register access (video, sound/YM/Paula, blitter, timers/MFP/CIA, vectors, joy/mouse/keyboard) — including non-immediate/indexed loops (e.g., 13-register sound loaders/silencers).
2. **Capture ground-truth reference**: record reference screenshots (including **movement sweeps** through doorways, interiors, roads, and near-plane crossings) and reference WAV audio from the original platform (e.g., Hatari / Amiga).

## Phase 1: Pure 68000 Baseline (Correctness First)
1. Boot the 68000 game logic cleanly in Jaguar DRAM with a simple Object Processor display list + `tom_p2c` (or planar-to-chunky/CRY conversion).
2. Map JagPad controls (`JOYSTICK` with bit 8 audio unmute preserved).
3. Verify the pure 68000 baseline against the original platform across the movement sweep — this becomes the **ground-truth Jaguar baseline** for all later offload stages.

## Phase 2: Jerry DSP Audio + Mandatory PCM Gate
1. Implement audio synthesis/mixing on Jerry DSP (`$F1B000`) with `SCLK`/`SMODE` configured and shadow registers in DRAM.
2. Run `tools/sramcheck.py` on every build.
3. **Audio Gate**: capture raw PCM via BigPEmu `SDL_AUDIODRIVER=disk` across boot, active SFX/music, engine/flight, and silence/exit. Inspect waveform, DC offset, spectrum, zero-gap check, and compare directly against the reference WAV.

## Phase 3: Tom GPU / Blitter Graphics Offload
1. Offload polygon/line/blit rasterization to Tom GPU (`$F03000`) + Blitter (chunked spans, **no `BUSHI`**).
2. Decouple Tom rasterization (Frame N-1) from 68000 simulation (Frame N) with double-buffered display lists and framebuffers.
3. **Visual Gate**: run the scripted **movement sweep** and compare pixel-for-pixel against the Phase 1 68000 baseline (not against self-updated goldens).

## Phase 4: Tom/Jerry 3D Transform & Culling Offload
1. Write a **10-line Python/unit equivalence test** for every reimplemented math/clipping/culling routine before hooking it (verify exact outcode bitmasks, sentinel values like vertex-0 = `$00`, `z <= 0` clamping, and edge-on signed-area tolerance).
2. Any optimization that skips data (e.g., float stores) or culls geometry must pass the **full movement sweep** with `0 px` diff against the ground-truth baseline.

## Phase 5: Packaging & Real-Hardware Checklist
1. Verify `enhanced by dad_prg vX.Y` credit on the title screen.
2. Check all `jag-hardware-rules` real-hardware items (32-bit-only SRAM, `JOYSTICK` bit 8, uninitialized RAM, no `BUSHI`, `sramcheck.py` passing).
