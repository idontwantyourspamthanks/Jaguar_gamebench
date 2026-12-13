# Jaguar Reference Documentation (Markdown)

Curated, searchable Markdown conversions of the Atari Jaguar technical manuals and errata stored locally in `../reference/` (which is git-ignored).

## Converted Reference Docs

| File | Source | Lines | Size |
|---|---|---:|---:|
| [hwbugs.md](hwbugs.md) | `HWBugs.pdf` (6p, OCR via `marker-pdf`) | 177 | 12 KB |
| [techref.md](techref.md) | `TechRef.pdf` (31p, OCR via `marker-pdf`) | 919 | 87 KB |
| [techover.md](techover.md) | `TechOver.pdf` (15p, OCR via `marker-pdf`) | 269 | 34 KB |
| [appendix.md](appendix.md) | `Appendix.pdf` (22p, OCR via `marker-pdf`) | 584 | 60 KB |
| [qsound.md](qsound.md) | `QSound.pdf` (8p, OCR via `marker-pdf`) | 199 | 21 KB |
| [softref_v8.md](softref_v8.md) | `jag_tech_ref_manual.pdf` / `JAG_V8.PDF` (141p, text) | 7,524 | 449 KB |
| [68000um.md](68000um.md) | `68000UM.pdf` (184p, text) | 10,236 | 491 KB |
| `underground/` | 20 HTML files from `underground dox/` | — | ~290 KB |

## Regeneration

- Text PDFs & HTML: `python3 tools/convert_text_docs.py`
- Scanned PDFs: `.venv/bin/marker_single <pdf> --output_dir /tmp/marker_out --disable_image_extraction --mode fast`
