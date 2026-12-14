#!/usr/bin/env python3
"""Audio verification gate for Atari Jaguar PCM/WAV captures (SDL_AUDIODRIVER=disk).

Checks captured 16-bit PCM for:
  - Non-silence when sound is expected (or silence when silence is expected)
  - Hard clipping
  - Excessive DC offset
  - Periodic/buffer-reload dropouts (short silent holes inside active audio)
  - Sharp sample-to-sample clicks
  - Ultrasonic aliasing energy (>14 kHz vs 100 Hz..14 kHz)
"""
from __future__ import annotations

import argparse
import json
import sys
import wave
from pathlib import Path
import numpy as np


def load_pcm(path: Path, sample_rate: int, channels: int) -> tuple[np.ndarray, int]:
    """Load WAV or raw s16le PCM into float64 array shaped (N, channels) in [-1, 1]."""
    if path.suffix.lower() == ".wav":
        with wave.open(str(path), "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            if sw != 2:
                raise ValueError(f"Expected 16-bit WAV, got {sw * 8}-bit")
            raw = wf.readframes(wf.getnframes())
        arr = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
        return arr.reshape(-1, ch), sr

    raw = path.read_bytes()
    n_align = len(raw) - (len(raw) % (2 * channels))
    arr = np.frombuffer(raw[:n_align], dtype="<i2").astype(np.float64) / 32768.0
    return arr.reshape(-1, channels), sample_rate


def analyze_pcm(samples: np.ndarray, sr: int) -> dict[str, float | int]:
    """Compute acoustic and defect metrics on normalized [-1, 1] stereo/mono PCM."""
    if len(samples) == 0:
        return {
            "duration_s": 0.0,
            "rms_db": -120.0,
            "peak": 0.0,
            "dc_offset": 0.0,
            "clip_pct": 0.0,
            "dropout_count": 0,
            "click_count": 0,
            "ultrasonic_ratio": 0.0,
        }

    mono = samples.mean(axis=1)
    duration_s = len(mono) / sr
    rms = float(np.sqrt(np.mean(mono ** 2)))
    rms_db = 20.0 * float(np.log10(max(rms, 1e-9)))
    peak = float(np.max(np.abs(samples)))
    dc_offset = float(np.mean(mono))
    clip_pct = 100.0 * float(np.mean(np.abs(samples) >= (32760.0 / 32768.0)))

    # Detect 2 ms silent dropouts surrounded by active audio (> -35 dBFS).
    win = max(1, int(sr * 0.002))
    n_wins = len(mono) // win
    dropout_count = 0
    if n_wins >= 3:
        w_rms = np.sqrt(np.mean(mono[: n_wins * win].reshape(n_wins, win) ** 2, axis=1))
        active = w_rms > 0.018
        silent = w_rms < 0.001
        for i in range(1, n_wins - 1):
            if silent[i] and active[i - 1] and active[i + 1]:
                dropout_count += 1

    # Detect large single-sample discontinuities (> 0.65 jump) while signal is not near full-scale.
    diffs = np.abs(np.diff(mono))
    click_count = int(np.sum(diffs > 0.65))

    # Ultrasonic energy ratio (> 14 kHz vs 100 Hz..14 kHz).
    n_fft = min(len(mono), 65536)
    ultrasonic_ratio = 0.0
    if n_fft >= 1024 and sr >= 32000:
        seg = mono[:n_fft] - np.mean(mono[:n_fft])
        spec = np.abs(np.fft.rfft(seg * np.hanning(n_fft))) ** 2
        freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
        audible = float(np.sum(spec[(freqs >= 100.0) & (freqs <= 14000.0)]))
        ultra = float(np.sum(spec[freqs > 14000.0]))
        if audible > 1e-12:
            ultrasonic_ratio = ultra / audible

    return {
        "duration_s": round(duration_s, 3),
        "rms_db": round(rms_db, 2),
        "peak": round(peak, 4),
        "dc_offset": round(dc_offset, 5),
        "clip_pct": round(clip_pct, 4),
        "dropout_count": dropout_count,
        "click_count": click_count,
        "ultrasonic_ratio": round(ultrasonic_ratio, 4),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, help="Captured .wav or raw s16le PCM file")
    ap.add_argument("--rate", type=int, default=48000, help="Raw PCM sample rate (default: 48000)")
    ap.add_argument("--channels", type=int, default=2, help="Raw PCM channels (default: 2)")
    ap.add_argument("--expect-silence", action="store_true", help="Fail if audio is not silent (RMS > -55 dB)")
    ap.add_argument("--min-rms-db", type=float, default=-55.0, help="Min RMS dBFS when sound is expected")
    ap.add_argument("--max-clip-pct", type=float, default=0.5)
    ap.add_argument("--max-dc", type=float, default=0.05)
    ap.add_argument("--max-dropouts", type=int, default=0)
    ap.add_argument("--max-clicks", type=int, default=5)
    ap.add_argument("--max-ultrasonic", type=float, default=0.35)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    samples, sr = load_pcm(args.input, args.rate, args.channels)
    m = analyze_pcm(samples, sr)

    failures: list[str] = []
    if m["duration_s"] <= 0.05:
        failures.append(f"capture too short ({m['duration_s']}s)")
    if args.expect_silence:
        if m["rms_db"] > -55.0:
            failures.append(f"expected silence, got {m['rms_db']} dBFS")
    else:
        if m["rms_db"] < args.min_rms_db:
            failures.append(f"audio too quiet / silent ({m['rms_db']} dBFS < {args.min_rms_db})")
        if m["clip_pct"] > args.max_clip_pct:
            failures.append(f"clipping {m['clip_pct']}% > {args.max_clip_pct}%")
        if abs(m["dc_offset"]) > args.max_dc:
            failures.append(f"DC offset {m['dc_offset']} > {args.max_dc}")
        if m["dropout_count"] > args.max_dropouts:
            failures.append(f"buffer dropouts={m['dropout_count']} > {args.max_dropouts}")
        if m["click_count"] > args.max_clicks:
            failures.append(f"clicks={m['click_count']} > {args.max_clicks}")
        if m["ultrasonic_ratio"] > args.max_ultrasonic:
            failures.append(f"ultrasonic ratio={m['ultrasonic_ratio']} > {args.max_ultrasonic}")

    result = {"pass": len(failures) == 0, "metrics": m, "failures": failures}
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status = "PASS" if result["pass"] else "FAIL"
        print(f"[{status}] {args.input.name}: dur={m['duration_s']}s rms={m['rms_db']}dB peak={m['peak']} "
              f"dc={m['dc_offset']} clip={m['clip_pct']}% dropouts={m['dropout_count']} "
              f"clicks={m['click_count']} ultra={m['ultrasonic_ratio']}")
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
