#!/usr/bin/env python3
"""Patch ST hardware accesses in PROG and pack st_files/ into romfs.bin."""
from __future__ import annotations

import struct
from pathlib import Path

GAME_DIR = Path(__file__).resolve().parent.parent
ST_FILES = GAME_DIR / "work/st_files"
WORK_DIR = GAME_DIR / "work"

TEXT_LEN = 136710
DATA_LEN = 21044

# 24-bit ($00FFxxxx) and 32-bit ($FFFFxxxx) ST hardware register addresses in TEXT
_RAW_PATCHES = {
    0xFF8240: 0x00005000,  # ST_PAL_SHADOW (32 bytes)
    0xFFFA21: 0x00005040,  # MFP_TBDR_SHADOW
    0xFFFA1B: 0x00005042,  # MFP_TBCR_SHADOW
    0xFFFA1F: 0x00005044,  # MFP_TADR_SHADOW
    0xFFFA19: 0x00005046,  # MFP_TACR_SHADOW
    0xFFFA07: 0x00005048,  # MFP_IRQ_SHADOW
    0xFFFA0B: 0x00005048,
    0xFFFA0F: 0x00005048,
    0xFFFA13: 0x00005048,
    0xFF8800: 0x00005060,  # YM_SEL_SHADOW
    0xFF8802: 0x00005062,  # YM_DAT_SHADOW
}
HW_PATCHES = {}
for k, v in _RAW_PATCHES.items():
    HW_PATCHES[k] = v
    HW_PATCHES[0xFF000000 | k] = v

# Short-word `bclr.b #0, $fa0f.w` (08B8 0000 FA0F) -> 3x NOP (4E71 4E71 4E71)
BCLR_FA0F_OFFSETS = (0x001C1A, 0x00A75E)
BCLR_FA0F_BYTES = bytes.fromhex("08B80000FA0F")
NOP3_BYTES = bytes.fromhex("4E714E714E71")

# Dynamic title-music driver calls (kickoff.pc from RAMCLUMP.RCL):
# init ($1c(a2)) -> trap #5; nop (patch $00FF8800/$00FF8802 -> MAIL_YM_REGS, start synth)
# stop ($28(a2)) -> trap #6; nop (stop synth, clear MAIL_YM_REGS)
# vbl tick ($000B34 = jsr $20(a2)) is left untouched.
MUSIC_CALL_PATCHES = (
    (0x000AB6, bytes.fromhex("4EAA001C"), bytes.fromhex("4E454E71")),
    (0x000ADE, bytes.fromhex("4EAA0028"), bytes.fromhex("4E464E71")),
)

# Timer B raster wait ($001AE0..$001B06) -> XBIOS Vsync ($25) + bra.s $001B08
TIMERB_WAIT_OFF = 0x001AE0
TIMERB_WAIT_OLD = bytes.fromhex("40E746FC2700282DD3D0")
TIMERB_WAIT_NEW = bytes.fromhex("3F3C00254E4E548F601E")


def patch_prog() -> bytes:
    prog = (ST_FILES / "PROG").read_bytes()
    assert prog[:2] == b"\x60\x1a", "Not a TOS PRG"
    body = bytearray(prog[28 : 28 + TEXT_LEN + DATA_LEN])

    # Patch 32-bit ST hardware register addresses in TEXT
    repl_count = 0
    for off in range(0, TEXT_LEN - 3, 2):
        val = struct.unpack_from(">I", body, off)[0]
        if val in HW_PATCHES:
            struct.pack_into(">I", body, off, HW_PATCHES[val])
            repl_count += 1

    # Patch the two `bclr.b #0, $fa0f.w` instructions
    for off in BCLR_FA0F_OFFSETS:
        actual = bytes(body[off : off + 6])
        assert actual == BCLR_FA0F_BYTES, (
            f"Unexpected bytes at TEXT+${off:06X}: {actual.hex()} != {BCLR_FA0F_BYTES.hex()}"
        )
        body[off : off + 6] = NOP3_BYTES

    # Hook dynamic title-music init/stop calls (leaving VBL tick untouched)
    for off, expected, replacement in MUSIC_CALL_PATCHES:
        actual = bytes(body[off : off + 4])
        assert actual == expected, (
            f"Unexpected bytes at TEXT+${off:06X}: {actual.hex()} != {expected.hex()}"
        )
        body[off : off + 4] = replacement

    # Replace Timer B raster wait with XBIOS Vsync ($25) + bra.s $1B08
    actual_tb = bytes(body[TIMERB_WAIT_OFF : TIMERB_WAIT_OFF + 10])
    assert actual_tb == TIMERB_WAIT_OLD, (
        f"Unexpected bytes at TEXT+${TIMERB_WAIT_OFF:06X}: {actual_tb.hex()} != {TIMERB_WAIT_OLD.hex()}"
    )
    body[TIMERB_WAIT_OFF : TIMERB_WAIT_OFF + 10] = TIMERB_WAIT_NEW

    out = WORK_DIR / "prog_image.bin"
    out.write_bytes(body)
    print(
        f"Wrote {out} ({len(body)} bytes): patched {repl_count} 32-bit HW refs + "
        f"{len(BCLR_FA0F_OFFSETS)} short-word MFP bclr"
    )
    return bytes(body)


def pack_romfs() -> None:
    files = sorted(p for p in ST_FILES.iterdir() if p.is_file())
    n = len(files)
    header_size = 4 + n * 32
    header = bytearray(header_size)
    struct.pack_into(">I", header, 0, n)

    payload = bytearray()
    cur_off = header_size
    for idx, p in enumerate(files):
        raw = p.read_bytes()
        name_bytes = p.name.upper().encode("ascii")
        assert len(name_bytes) < 16, f"Filename too long: {p.name}"
        ent_off = 4 + idx * 32
        header[ent_off : ent_off + len(name_bytes)] = name_bytes
        struct.pack_into(">II", header, ent_off + 16, cur_off, len(raw))

        payload.extend(raw)
        pad = (-len(raw)) & 3
        if pad:
            payload.extend(b"\x00" * pad)
        cur_off += len(raw) + pad

    romfs = bytes(header) + bytes(payload)
    out = WORK_DIR / "romfs.bin"
    out.write_bytes(romfs)
    print(f"Wrote {out} ({len(romfs)} bytes, {n} files)")


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    patch_prog()
    pack_romfs()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
