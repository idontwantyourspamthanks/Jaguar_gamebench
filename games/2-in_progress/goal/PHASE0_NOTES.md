# Goal! (Atari ST) — Phase 0 Analysis & Phase 1 Blueprint

## 1. Binary Layout & Memory Map

- **Source binary**: `work/st_files/PROG` from `Goal! (1993)(Virgin)(M6)[cr Cynix].st` (`157,782` bytes).
  - Cross-check vs `[cr Vectronix].st`: `GOAL.SFX`, `FONTS.DAT`, `RAMCLUMP.RCL`, `TITLE.RCL` are byte-for-byte identical; `PROG` differs in only `18` bytes (copy-protection crack patches).
- **TOS `.PRG` Header**:
  - `magic = $601A`, `text = 136,710 ($21606)`, `data = 21,044 ($5234)`, `bss = 31,822 ($7C4E)`, `sym = 0`, `flags = $0000000C`, `absflag = $4000`, **0-byte relocation table**.
- **Fixed Load Address**: `$000C4000` (loaded by `AUTO/B.PRG`).
  - `TEXT`: `$0C4000 .. $0E5605`
  - `DATA`: `$0E5606 .. $0EA839`
  - `BSS`:  `$0EA83A .. $0F2487` (must be zeroed before jumping to `$0C4000`)
  - `A5` global base: `$0ED604` (set at `TEXT+$000000: lea $ed604.l,a5`)
- **Jaguar 2 MB DRAM Map (`$000000..$1FFFFF`)**:
  - `$000000..$003FFF`: 68000 exception vectors (including `TRAP #1/#4/#13/#14` shims, VBL, Line-A `$A00C`)
  - `$004000..$0C3FFF`: Jaguar boot/shim code, stack, Object Processor list, double-buffered ST/CRY framebuffers, and embedded ROM file table
  - `$0C4000..$0F2487`: `PROG` (`TEXT` + `DATA` + `BSS`) — **zero relocation needed**
  - `$0F2500..$1FFFFF`: `Malloc` heap (~`1.05 MB` free for `RAMCLUMP.RCL`, `TITLE.RCL`, `GOAL.SFX`, `.IFF`, `.TMS`, etc.)

---

## 2. OS & Low-Memory Shim Table (`62` TRAPs + `Line-A`)

### `TRAP #1` (GEMDOS)
- `$00` `Pterm0`: halt/restart cleanly
- `$04` `Cconout` / `$07` `Crawcin` / `$0B` `Cconis`: console/keyboard polling (map to JagPad / stub)
- `$0E` `Dsetdrv`: return drive bitmap (`1` = A:)
- `$1A` `Fsetdta`: store DTA pointer in shim state
- `$20` `Super`: return `0` / supervisor stack (Jaguar 68000 already runs in supervisor mode)
- `$36` `Dfree`: return ample free space
- `$3C` `Fcreate` / `$40` `Fwrite` / `$41` `Fdelete`: in-RAM save/temp file stub (or return success/no-op)
- `$3D` `Fopen` / `$3E` `Fclose` / `$3F` `Fread` / `$42` `Fseek`: serve all `44` extracted `work/st_files/` assets directly from ROM (case-insensitive, strip `A:\` or `C:\` prefix)
- `$48` `Malloc` / `$49` `Mfree`: long-aligned heap allocator in `$0F2500..$1FFFFF` (handle `Malloc(-1)` = return largest free block)
- `$4E` `Fsfirst` / `$4F` `Fsnext`: match ROM file table & populate DTA (`$1A` size at `+26`, name at `+30`)

### `TRAP #14` (XBIOS)
- `$02` `Physbase`: return current active ST 4bpp framebuffer address
- `$04` `Getrez`: return `0` (ST Low 320×200)
- `$05` `Setscreen`: update logical/physical screen pointer (`d0`/OP display list)
- `$06` `Setpalette`: copy 16 ST `$0RGB` words to Jaguar 16-entry palette (CRY or 16-bit RGB)
- `$07` `Setcolor`: update single palette entry `idx` (`$0RGB`)
- `$0A` `Ikbdws` / `$19` `Ikbdws`: no-op (or acknowledge IKBD command)
- `$1A` `Jdisint`: disable Timer A/B interrupt in shim (e.g. `8` = Timer B, `13` = Timer A)
- `$1F` `Xbtimer`: install Timer A (`0`) or Timer B (`1`) vector & control/data
- `$22` `Kbdvbase`: return pointer to a 36-byte shim `KBDVECS` struct; game writes its joystick packet handler to `+$18` (`joyvec`)
- `$25` `Vsync`: wait for next Jaguar VBL tick
- `$26` `Supexec`: `jsr` directly to the passed callback (`4(sp)`), since 68000 is already in supervisor mode
- `$40` `Blitmode`: return `0` (no ST Blitter; prevents hardware blitter path)

### `TRAP #13` (BIOS), `TRAP #4`, `Line-A`, Low-Mem
- `TRAP #13` `$0B` `Kbshift`: return `0` (or JagPad modifier state)
- `TRAP #4` at `$000DB2`: single call after `$000DAE`; stub `rte`
- `Line-A $A00C` at `$01DB10`: hide mouse (`HIDEM`); stub `rte`
- Low-memory: `$0484.w` (`conterm`), `$0456.w` (`_vblqueue`, read twice — point to zeroed 8-long table in shim)

---

## 3. Video & Timer B Grass Stripes

- **Screen mode**: ST Low `320×200`, 4-bitplane interleaved (`160` bytes/scanline, `32,000` bytes/frame), `16` colors (`$FFFF8240..$FFFF825E`, 9-bit `$0RGB`).
- **Timer B raster splits**:
  - Match pitch (`$001B50..$001C20`): alternates color 0 (`$FF8240`) between `$0060` and `$0050` (mowed-grass stripes) using Timer B scanline counter (`$EA9CE`, `$EA9D2`, `$EA9E0`, `$EA9E1`).
  - Secondary Timer B (`$00A6CC..$00A764`): increments `$E7BDA` every `120` (`$78`) scanlines.
- **Phase 1 approach**: Convert 4bpp planar ST framebuffer -> 4bpp/8bpp chunky Jaguar framebuffer (via Tom `p2c` or 68k LUT in Phase 1, then Tom GPU/Blitter in Phase 3) and apply `$FF8240` palette + mowed-grass stripe palette or per-line OP/GPU palette update.

---

## 4. Input Mapping (`Kbdvbase` + `joyvec`)

- At `$007C46..$007CC2`, `PROG` calls `Kbdvbase` (`TRAP #14, $22`) and writes `$C4000+$7C7A` to `+$18(a0)` (`joyvec`).
- The game expects IKBD 3-byte joystick packets passed in `a0`:
  - `0(a0) == $FE` -> **Port 0**: `1(a0) & $0F` -> `$E7B32.w` (directions), bit 7 (`smi`) -> `$E7B34.w` (`-1` if fire pressed, `0` otherwise).
  - `0(a0) == $FF` -> **Port 1**: `2(a0) & $0F` -> `$E7B36.w` (directions), bit 7 (`smi`) -> `$E7B38.w` (`-1` if fire pressed, `0` otherwise).
- **Phase 1**: Read JagPad (`JOYSTICK` `$F14000`, keeping **bit 8 = 1** for real-hardware audio unmute) each VBL and invoke the installed `joyvec` callback with a synthetic `$FE`/`$FF` packet (plus map Pause/Option/B/C to menu keys if needed).

---

## 5. Audio Engine (`GOAL.SFX` + Timer A + YM2149)

- `GOAL.SFX` (`18,092` bytes on disk) is **compressed** and loaded by `$00EC10` (last 4 bytes BE = `20,608` bytes uncompressed; decompressor at `$00ED1A`).
- Once uncompressed, `$007660..$00768C` parses a 32-bit offset table (`$EACB8` base, `$EACBC` table) of sample headers:
  - `+1`: MFP Timer A data register (`$FFFA1F`)
  - `+3`: MFP Timer A control register (`$FFFA19`, prescaler)
  - `+4..+7`: 32-bit nibble count (`$EACC0`)
  - `+8..`: packed **4-bit nibble** PCM data, played at `2,457,600 / prescaler / data` Hz by writing nibbles to YM2149 register 9 (`$FF8800`/`$FF8802`).
- **Phase 2**: Implement Jerry DSP (`$F1B000`) mixer + PSG/nibble-PCM playback with `SCLK`/`SMODE`, DRAM shadow state, `tools/sramcheck.py`, and `SDL_AUDIODRIVER=disk` PCM gate.
