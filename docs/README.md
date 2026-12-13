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
| [madmac.md](madmac.md) | `Madmac.pdf` (39p, OCR via `marker-pdf`) | 1,292 | 110 KB |
| [aln.md](aln.md) | `ALN.pdf` (11p, OCR via `marker-pdf`) | 262 | 40 KB |
| [librarys.md](librarys.md) | `librarys.pdf` (65p, OCR via `marker-pdf`) | 1,936 | 192 KB |
| [workshop.md](workshop.md) | `Workshop.pdf` (22p, OCR via `marker-pdf`) | 650 | 47 KB |
| [tools.md](tools.md) | `Tools.pdf` (21p, OCR via `marker-pdf`) | 605 | 86 KB |
| [samples.md](samples.md) | `Samples.pdf` (13p, OCR via `marker-pdf`) | 241 | 19 KB |
| [gstarted.md](gstarted.md) | `GStarted.pdf` (8p, OCR via `marker-pdf`) | 192 | 19 KB |
| [index.md](index.md) | `Index.pdf` (16p, OCR via `marker-pdf`) | 268 | 12 KB |
| [debugger.md](debugger.md) | `Debugger.pdf` (84p, OCR via `marker-pdf`) | 1,842 | 150 KB |
| [cdrom.md](cdrom.md) | `CD-ROM.pdf` (39p, OCR via `marker-pdf`) | 1,030 | 153 KB |
| [cinepak.md](cinepak.md) | `Cinepak.pdf` (37p, OCR via `marker-pdf`) | 959 | 115 KB |
| [vmodem.md](vmodem.md) | `VModem.pdf` (22p, OCR via `marker-pdf`) | 697 | 49 KB |
| [softref_legacy.md](softref_legacy.md) | `SoftRef.pdf` (103p, OCR via `marker-pdf`) | 2,653 | 439 KB |
| `underground/` | 20 HTML files from `underground dox/` | — | ~290 KB |

## Regeneration

- Text PDFs & HTML: `python3 tools/convert_text_docs.py`
- Scanned PDFs: `.venv/bin/marker_single <pdf> --output_dir /tmp/marker_out --disable_image_extraction --mode fast`
