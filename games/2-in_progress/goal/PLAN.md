# Goal! — Atari Jaguar Porting Plan

## Strategy

1. **Start with the Atari ST version (`Goal! (1993)(Virgin)(M6)[cr Cynix].st`)**:
   - The ST disk is a standard FAT12 image containing an unpacked TOS executable (`PROG`, 157,782 bytes: 136,710 text / 21,044 data / 31,822 BSS) and individual named data files (`GOAL.SFX`, `FONTS.DAT`, `S1A.IFF`–`S6B.IFF`, `KEEPER.IFF`, `BALL.IFF`, `TINY*.IFF`, `*.TMS`, `TEXT.*`, `RAMCLUMP.RCL`, `TITLE.RCL`).
   - Software-blitted 4-bitplane graphics and a minimal hardware surface (`TRAP #1`/`#14`, `$FF8240` palette, `$FF8800`/`$FF8802` YM2149 PSG, MFP Timer A/B) allow us to bring up a playable 68000 Jaguar baseline rapidly without re-implementing Amiga OCS/ECS custom chips (Copper, Blitter BOBs, Paula DMA, non-DOS trackloader).
2. **Get Jerry DSP audio working early with the mandatory PCM gate**.
3. **Profile 68000 frame time**: if needed to stay comfortably under 1 VBL (50/60 Hz), offload blitting/clearing/`p2c` to Tom GPU + Blitter.
4. **Upgrade with Amiga assets & Jaguar extended resolution**:
   - The Amiga `.adf` images contain 62 uncompressed `FORM`/`ILBM` graphics and `SFX` data. Once the ST-based Jaguar engine and DSP audio are rock-solid, extract Amiga art/palettes and Paula PCM samples to upgrade visuals and sound, and explore extended Jaguar resolution if comfortably under 1 VBL.

---

## Mandatory Jaguar Hardware & Verification Gates (`AGENTS.md`)

All applicable gates must pass before reporting any build, optimization, or fix as working:

1. **32-bit-only GPU/DSP Local RAM**:
   - Never write to GPU (`$F03000..$F03FFF`) or DSP (`$F1B000..$F1CFFF`) local SRAM from the 68000; exchange parameters/state in **DRAM** (long-aligned).
   - Never use `loadb`/`loadw`/`storeb`/`storew` on GPU/DSP local SRAM; only 32-bit `load`/`store` transfers.
2. **Hard SRAM Layout Gate (`tools/sramcheck.py`)**:
   - Every build script must invoke `python3 tools/sramcheck.py` to assert GPU (4 KB) and DSP (8 KB) binaries do not exceed code ceilings or overlap SRAM buffers.
3. **Bus Priority & Idle Polling Discipline**:
   - Never use Blitter `BUSHI`.
   - Never busy-poll DRAM from idle Tom GPU or Jerry DSP (halt Tom with `G_CTRL = 0`; poll internal SRAM `DSP_WAKE_FLAG` on Jerry).
4. **Ground-Truth Visual Gate (Scripted Movement Sweeps)**:
   - Compare A/B screenshots against ground truth (Hatari / Phase 1 pure-68000 Jaguar baseline) across scripted gameplay/movement sweeps via `tools/jag_visual_sweep.py`.
5. **Mandatory Audio Gate (`SDL_AUDIODRIVER=disk`)**:
   - Capture raw PCM from BigPEmu (`jagharness.py audio`) and inspect directly with `tools/jag_audio_check.py` against the Hatari reference WAV (spectrum, DC offset, zero periodic dropouts, clean silence on stop).
6. **Full Hardware-Access Scan**:
   - Scan the entire binary (`tools/m68k_port_scan.py` + disassembly) for all hardware register accesses, TRAPs, and interrupt vectors before patching.
7. **Real-Hardware Checklist**:
   - `JOYSTICK` (`$F14000`) bit 8 = `1` audio unmute, DRAM refresh, uninitialized RAM cleared, 68000/RISC bus contention, and discreet `enhanced by dad_prg vX.Y` credit on the title screen.

---

## Phased Plan

### Phase 0 — Extraction, Full Hardware Scan & Ground-Truth Reference
- Extract all ST files from `[cr Cynix].st` into `work/st_files/` and cross-check hashes against `[cr Vectronix].st`.
- Inspect `PROG` TOS header, relocation table, entry point, all `TRAP` calls (`#1` GEMDOS, `#13` BIOS, `#14` XBIOS, `#4`), low-memory/exception vector accesses, and every hardware register access (`tools/m68k_port_scan.py`).
- Analyze YM2149 + MFP Timer A/B (`GOAL.SFX` format and raster splits).
- Verify Hatari headless screenshot & WAV capture for ground-truth reference sweeps.

### Phase 1 — Pure 68000 ST Baseline on Jaguar
- Build a minimal TOS/GEMDOS/XBIOS shim serving all game files from ROM (`work/st_files/`).
- Map ST 4-bitplane framebuffer + `$FF8240` palette (and any Timer B raster split) to Jaguar Object Processor + Tom `p2c`.
- Map JagPad controls to ST joystick/keyboard state (preserving `JOYSTICK` `$F14000` bit 8 audio unmute).
- Verify visual parity against Hatari ground-truth sweeps via `tools/jag_visual_sweep.py`.

### Phase 2 — Jerry DSP Audio + Mandatory PCM Gate
- Implement Jerry DSP (`$F1B000`) synthesis/mixing (YM2149 PSG + `GOAL.SFX` sample playback) with `SCLK`/`SMODE` configured and DRAM shadow state.
- Run `tools/sramcheck.py` on every build.
- Capture BigPEmu PCM (`SDL_AUDIODRIVER=disk`) across boot, menu, match SFX, and silence, and verify with `tools/jag_audio_check.py` against Hatari reference WAV.

### Phase 3 — Performance Audit & Tom GPU/Blitter Offload
- Profile 68000 frame time on Jaguar via BigPEmu VM (`tools/jagharness.py`).
- If not comfortably under 1 VBL (50/60 Hz), offload ST software blitting, clearing, and `p2c` to Tom GPU (`$F03000`) + Blitter (chunked spans, **no `BUSHI`**), keeping Phase 1 visual parity (`0 px` diff).

### Phase 4 — Amiga Graphics/Audio Upgrade & Extended Resolution
- Extract Amiga `FORM`/`ILBM` graphics/palettes and Paula audio samples from the `.adf` images.
- Upgrade the Jaguar renderer (higher-color palettes/art) and DSP audio mixer (Amiga PCM SFX).
- If comfortably under 1 VBL, widen/extend the pitch viewport using Jaguar's higher horizontal/vertical resolution.

### Phase 5 — Polish & Real-Hardware Checklist
- Map non-joystick in-match controls to Jaguar keypad/buttons (ref: LemonAmiga Goal! manual — `X` toggle scanner size, `C` swap scanner position, `D` toggle scanner on/off, `V` show/hide player numbers; verify which keys ST `PROG` supports).
- Add discreet `enhanced by dad_prg vX.Y` credit on the title screen.
- Run full `jag-prerelease-check` (real-hardware checklist, 32-bit-only SRAM, `JOYSTICK` bit 8, zero `BUSHI`, `sramcheck.py`, audio & visual sweep gates).
