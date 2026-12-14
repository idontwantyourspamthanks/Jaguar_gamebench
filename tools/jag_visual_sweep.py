#!/usr/bin/env python3
"""Visual sweep verifier for sequential Atari Jaguar screenshot captures.

Detects:
  - Single-frame colour flashes (frame i diverges strongly from both i-1 and i+1
    while i-1 and i+1 remain close)
  - Sudden frame dropouts (near-black or uniform solid-colour frames)
  - Optional A/B pixel comparison against a ground-truth reference directory
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image


def load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.int16)


def check_sequence(
    frames: list[Path],
    ref_dir: Path | None = None,
    diff_dir: Path | None = None,
    flash_thresh: float = 18.0,
    max_diff_pct: float = 0.5,
) -> dict:
    imgs = [load_rgb(p) for p in frames]
    flashes: list[dict] = []
    dropouts: list[str] = []
    ref_mismatches: list[dict] = []

    for i, img in enumerate(imgs):
        std = float(np.std(img))
        mean = float(np.mean(img))
        if std < 2.0 or mean < 2.0:
            dropouts.append(frames[i].name)

    for i in range(1, len(imgs) - 1):
        prev_im, cur_im, next_im = imgs[i - 1], imgs[i], imgs[i + 1]
        if prev_im.shape != cur_im.shape or next_im.shape != cur_im.shape:
            continue
        d_prev = float(np.mean(np.abs(cur_im - prev_im)))
        d_next = float(np.mean(np.abs(cur_im - next_im)))
        d_span = float(np.mean(np.abs(next_im - prev_im)))
        if d_prev > flash_thresh and d_next > flash_thresh and d_span < (min(d_prev, d_next) * 0.45):
            flashes.append({
                "frame": frames[i].name,
                "d_prev": round(d_prev, 2),
                "d_next": round(d_next, 2),
                "d_span": round(d_span, 2),
            })

    if ref_dir is not None:
        if diff_dir is not None:
            diff_dir.mkdir(parents=True, exist_ok=True)
        for i, fp in enumerate(frames):
            ref_fp = ref_dir / fp.name
            if not ref_fp.exists():
                ref_mismatches.append({"frame": fp.name, "error": "missing_reference"})
                continue
            ref_im = load_rgb(ref_fp)
            cur_im = imgs[i]
            if ref_im.shape != cur_im.shape:
                ref_mismatches.append({"frame": fp.name, "error": "shape_mismatch"})
                continue
            neq = np.any(cur_im != ref_im, axis=2)
            diff_pct = 100.0 * float(np.mean(neq))
            if diff_pct > max_diff_pct:
                ref_mismatches.append({"frame": fp.name, "diff_pct": round(diff_pct, 3)})
                if diff_dir is not None:
                    vis = (cur_im // 2).astype(np.uint8)
                    vis[neq] = np.array([255, 0, 255], dtype=np.uint8)
                    Image.fromarray(vis).save(diff_dir / fp.name)

    passed = (len(flashes) == 0) and (len(dropouts) == 0) and (len(ref_mismatches) == 0)
    return {
        "pass": passed,
        "frame_count": len(frames),
        "flashes": flashes,
        "dropouts": dropouts,
        "ref_mismatches": ref_mismatches,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("frames_dir", type=Path, help="Directory of sequential PNG frames")
    ap.add_argument("--ref-dir", type=Path, default=None, help="Optional ground-truth reference PNG directory")
    ap.add_argument("--diff-dir", type=Path, default=None, help="Optional output dir for magenta diff PNGs")
    ap.add_argument("--flash-thresh", type=float, default=18.0)
    ap.add_argument("--max-diff-pct", type=float, default=0.5)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    frames = sorted(args.frames_dir.glob("*.png"))
    if not frames:
        print(f"ERROR: No PNG frames found in {args.frames_dir}", file=sys.stderr)
        return 1

    res = check_sequence(
        frames,
        ref_dir=args.ref_dir,
        diff_dir=args.diff_dir,
        flash_thresh=args.flash_thresh,
        max_diff_pct=args.max_diff_pct,
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        status = "PASS" if res["pass"] else "FAIL"
        print(f"[{status}] {res['frame_count']} frames: flashes={len(res['flashes'])} "
              f"dropouts={len(res['dropouts'])} ref_mismatches={len(res['ref_mismatches'])}")
        for f in res["flashes"]:
            print(f"  flash: {f}", file=sys.stderr)
        for d in res["dropouts"]:
            print(f"  dropout: {d}", file=sys.stderr)
        for m in res["ref_mismatches"]:
            print(f"  ref_mismatch: {m}", file=sys.stderr)
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
