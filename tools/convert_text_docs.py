#!/usr/bin/env python3
"""Convert text-embedded PDFs and Underground Dox HTML files in reference/ to Markdown."""
import html
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "reference"
DOCS = ROOT / "docs"


class HtmlToMdParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.in_pre = False
        self.skip_depth = 0
        self.in_li = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in ("script", "style"):
            self.skip_depth += 1
        elif t == "pre":
            self.in_pre = True
            self.out.append("\n```\n")
        elif t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(t[1])
            self.out.append(f"\n{'#' * level} ")
        elif t == "li":
            self.in_li = True
            self.out.append("\n- ")
        elif t in ("p", "br", "tr"):
            self.out.append("\n")
        elif t == "hr":
            self.out.append("\n---\n")
        elif t in ("td", "th") and not self.in_pre:
            self.out.append(" | ")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style") and self.skip_depth > 0:
            self.skip_depth -= 1
        elif t == "pre":
            self.in_pre = False
            self.out.append("\n```\n")
        elif t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.out.append("\n")
        elif t == "li":
            self.in_li = False

    def handle_data(self, data: str) -> None:
        if self.skip_depth > 0:
            return
        if self.in_pre:
            self.out.append(data)
        else:
            collapsed = re.sub(r"[ \t\r\n]+", " ", data)
            self.out.append(collapsed)

    def get_markdown(self) -> str:
        text = "".join(self.out)
        text = html.unescape(text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip() + "\n"


def convert_text_pdf(pdf_path: Path, out_md: Path, title: str) -> None:
    res = subprocess.run(
        ["pdftotext", "-layout", str(pdf_path), "-"],
        check=True,
        capture_output=True,
        text=True,
        errors="replace",
    )
    pages = res.stdout.split("\x0c")
    parts = [f"# {title}\n"]
    for idx, page in enumerate(pages, 1):
        cleaned = "\n".join(line.rstrip() for line in page.splitlines()).strip()
        if not cleaned:
            continue
        parts.append(f"<!-- Page {idx} -->\n\n```text\n{cleaned}\n```\n")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n---\n\n".join(parts), encoding="utf-8")
    print(f"Wrote {out_md} ({len(pages)} pages, {out_md.stat().st_size} bytes)")


def convert_html_dir(src_dir: Path, dst_dir: Path) -> None:
    dst_dir.mkdir(parents=True, exist_ok=True)
    for html_file in sorted(src_dir.glob("*.html")):
        parser = HtmlToMdParser()
        parser.feed(html_file.read_text(encoding="utf-8", errors="replace"))
        md_path = dst_dir / f"{html_file.stem}.md"
        md_path.write_text(parser.get_markdown(), encoding="utf-8")
        print(f"Wrote {md_path} ({md_path.stat().st_size} bytes)")


def main() -> None:
    convert_text_pdf(
        REF / "jag_tech_ref_manual.pdf",
        DOCS / "softref_v8.md",
        "Atari Jaguar Software Reference Manual v8",
    )
    convert_text_pdf(
        REF / "jaguar_dev_manual/68000/68000UM.pdf",
        DOCS / "68000um.md",
        "Motorola M68000 User's Manual",
    )
    convert_html_dir(
        REF / "jaguar_dev_manual/undergrounddoc/underground dox",
        DOCS / "underground",
    )


if __name__ == "__main__":
    main()
