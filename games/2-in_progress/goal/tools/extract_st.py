#!/usr/bin/env python3
"""Extract Atari ST FAT12 files from Goal! disk image and cross-check dumps."""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

GAME_DIR = Path(__file__).resolve().parent.parent
ST_CYNIX = GAME_DIR / "alt/atariST/Goal! (1993)(Virgin)(M6)[cr Cynix].st"
ST_VECT = GAME_DIR / "alt/atariST/Goal! (1993)(Virgin)(M6)[cr Vectronix].st"
OUT_DIR = GAME_DIR / "work/st_files"


class Fat12Image:
    def __init__(self, path: Path) -> None:
        self.data = path.read_bytes()
        (
            self.bps,
            self.spc,
            self.res,
            self.nfats,
            self.ndirs,
        ) = struct.unpack_from("<HBHBH", self.data, 11)
        self.spf = struct.unpack_from("<H", self.data, 22)[0]
        self.fat_off = self.res * self.bps
        self.root_off = (self.res + self.nfats * self.spf) * self.bps
        self.data_off = self.root_off + self.ndirs * 32

    def _next_cluster(self, c: int) -> int:
        off = self.fat_off + (c * 3) // 2
        val = struct.unpack_from("<H", self.data, off)[0]
        return (val >> 4) if (c & 1) else (val & 0xFFF)

    def read_chain(self, clust: int, size: int | None = None) -> bytes:
        out = bytearray()
        c = clust
        while 2 <= c < 0xFF8:
            pos = self.data_off + (c - 2) * self.spc * self.bps
            out.extend(self.data[pos : pos + self.spc * self.bps])
            if size is not None and len(out) >= size:
                break
            c = self._next_cluster(c)
        return bytes(out[:size] if size is not None else out)

    def iter_dir(self, buf: bytes) -> list[tuple[str, int, int, int]]:
        entries: list[tuple[str, int, int, int]] = []
        for i in range(0, len(buf), 32):
            ent = buf[i : i + 32]
            if len(ent) < 32 or ent[0] == 0:
                break
            if ent[0] in (0xE5, 0x2E):
                continue
            attr = ent[11]
            if attr & 0x08:  # volume label
                continue
            name = ent[0:8].decode("latin1").rstrip(" \x00")
            ext = ent[8:11].decode("latin1").rstrip(" \x00")
            fname = f"{name}.{ext}" if ext else name
            clust = struct.unpack_from("<H", ent, 26)[0]
            size = struct.unpack_from("<I", ent, 28)[0]
            entries.append((fname, attr, clust, size))
        return entries

    def extract_all(self, out_dir: Path) -> dict[str, bytes]:
        files: dict[str, bytes] = {}
        root_buf = self.data[self.root_off : self.data_off]
        for fname, attr, clust, size in self.iter_dir(root_buf):
            if attr & 0x10:
                sub_buf = self.read_chain(clust)
                sub_dir = out_dir / fname
                sub_dir.mkdir(parents=True, exist_ok=True)
                for sname, sattr, sclust, ssize in self.iter_dir(sub_buf):
                    if sattr & 0x10:
                        continue
                    content = self.read_chain(sclust, ssize)
                    (sub_dir / sname).write_bytes(content)
                    files[f"{fname}/{sname}"] = content
            else:
                content = self.read_chain(clust, size)
                (out_dir / fname).write_bytes(content)
                files[fname] = content
        return files


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cynix = Fat12Image(ST_CYNIX)
    files = cynix.extract_all(OUT_DIR)
    print(f"Extracted {len(files)} files from {ST_CYNIX.name} -> {OUT_DIR}")

    # Cross-check key files against Vectronix dump
    vect = Fat12Image(ST_VECT)
    vect_root = {
        fname: vect.read_chain(clust, size)
        for fname, attr, clust, size in vect.iter_dir(
            vect.data[vect.root_off : vect.data_off]
        )
        if not (attr & 0x10)
    }

    print("\nCross-check [cr Cynix] vs [cr Vectronix]:")
    for key in ("PROG", "GOAL.SFX", "FONTS.DAT", "RAMCLUMP.RCL", "TITLE.RCL"):
        c_bytes = files.get(key)
        v_bytes = vect_root.get(key)
        if c_bytes is None or v_bytes is None:
            print(f"  {key:14s}: MISSING")
            continue
        match = "MATCH" if c_bytes == v_bytes else "DIFF"
        print(
            f"  {key:14s}: {match:5s}  cynix={len(c_bytes):6d} ({sha256(c_bytes)})  "
            f"vect={len(v_bytes):6d} ({sha256(v_bytes)})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
