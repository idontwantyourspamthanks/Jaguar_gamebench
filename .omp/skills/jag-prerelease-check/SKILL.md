---
name: jag-prerelease-check
description: Mandatory pre-release hardware, visual, and audio verification checklist before packaging or releasing any Atari Jaguar ROM (.j64/.jag/.cd).
---

# Atari Jaguar Pre-Release Verification Checklist

Run **every** applicable check below before declaring any Jaguar port, patch, or release ready.

## 1. Build & Static Hardware Gates

1. **SRAM Layout (`tools/sramcheck.py`)**
   - Verify Tom GPU (`$F03000..$F03FFF`, 4 KB) and Jerry DSP (`$F1B000..$F1CFFF`, 8 KB) binaries fit under their code ceilings with zero overlap against SRAM data buffers or interrupt stacks.
2. **Static Hardware Scan (`tools/jag_hwscan.py`)**
   - Run `python3 tools/jag_hwscan.py <src_dir>` and resolve all errors (`BUSHI`, 68000 `clr.l`/`move.l -(aN)` to SRAM, consecutive RISC `div`, missing `G_FLAGS`/`D_FLAGS` `nop`s).
3. **ROM Header & Padding (`tools/jagrom.py`)**
   - Run `python3 tools/jagrom.py info <rom.j64>` to confirm standard ROM size (1, 2, 4, or 6 MB), `0xFF` padding, valid `$800400` bus width, and `$800404` entry point.

## 2. Automated Emulation Gates (BigPEmu)

1. **Audio Gate (`tools/jagharness.py audio` + `tools/jag_audio_check.py`)**
   - Capture raw PCM via `SDL_AUDIODRIVER=disk` (never judge audio without capturing it).
   - Verify non-silence during gameplay, zero buffer-reload dropouts (`dropouts=0`), no clipping, low DC offset, and no ultrasonic aliasing.
   - Verify clean silence when sound/engine stops.
2. **Scripted Movement-Sweep Visual Gate (`tools/jagharness.py sweep` + `tools/jag_visual_sweep.py`)**
   - Sweep across near-plane (`z <= 0`) crossings, doorways, interiors, roads, and screen edges.
   - Verify zero single-frame colour flashes, zero frame dropouts, and compare against ground-truth reference output (pure 68k baseline or original ST/Amiga frames).

## 3. Real-Hardware Leniency Checklist (Skunkboard / Jaguar GameDrive)

BigPEmu is more forgiving than real Jaguar silicon on several points — verify all of these explicitly in code:
- [ ] **`JOYSTICK` (`$F14000`) bit 8 = 1** (audio unmute; real hardware mutes DACs if bit 8 is 0).
- [ ] **No 68000 writes to GPU/DSP local SRAM** (`$F03000..$F03FFF` / `$F1B000..$F1CFFF`); all 68k<->RISC parameter/state exchange goes through long-aligned **DRAM**.
- [ ] **No `loadb`/`loadw`/`storeb`/`storew` in GPU/DSP local SRAM**.
- [ ] **No Blitter `BUSHI`** (starves the Object Processor on real hardware).
- [ ] **No DRAM busy-polling from idle RISC** (`G_CTRL = 0` when Tom is idle; Jerry polls internal SRAM `DSP_WAKE_FLAG`).
- [ ] **`DMAEN = 0`** in `G_FLAGS` / `D_FLAGS` (per `HWBugs.pdf`).
- [ ] **Explicit DRAM clearing** of BSS/buffers at boot (real DRAM powers up with garbage, unlike zeroed emulator RAM).
- [ ] **Title screen credit**: discreet `enhanced by dad_prg vX.Y` present on ported/enhanced releases.

## 4. MiSTerFPGA Real-Hardware Verification (`tools/mister.py`)

When a MiSTerFPGA box is configured in git-ignored `local_mister.json` (see `local_mister.json.example`):
1. **Deploy & Boot**: `python3 tools/mister.py run <rom.j64> --name <Name> --wait 20 --out work/mister_shot.png`
   - Streams the ROM over SSH (`cat > ... && sync`, avoiding `scp` stalls), writes `/media/fat/_Console/<Name>.mgl` (`delay="2" type="f" index="1"`), boots via `/dev/MiSTer_cmd`, and grabs a real FPGA HDMI screenshot.
2. **Inspect**: View `work/mister_shot.png` directly to catch FPGA/silicon-only issues that BigPEmu masks (e.g., `loadp`/`storep`/`G_HIDATA` hazards, stale Blitter step registers, uninitialized DRAM).
