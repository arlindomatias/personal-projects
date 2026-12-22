#!/usr/bin/env python3
"""
Extract the text and the images of every PDF in the current directory.

For each "<name>.pdf" a folder "<name>/" is created next to it, containing:
    <name>.docx    only the text, as continuous margin-to-margin paragraphs
    <name>.pdf     the same text with the same standardized formatting
    images/        every embedded image, at its original resolution
    removed.txt    (only with --save-removed) each line dropped by the cleaning, with the reason

Cleaning (on by default; --raw turns it off) drops:
    - running headers and footers: lines in the top/bottom margin band that repeat on many pages
    - page numbers ("3", "Page 3 of 10", "pág. 3", "iv") in the top/bottom margin band
    - rotated text and text in the side margins (journal stamps, line numbers, watermarks)
    - text drawn on top of images or inside vector figures/ruled tables (axis labels, annotations,
      table cells; --keep-figure-text keeps it)
    - text blocks without a single letter (stray numbers, symbols, table debris)
    - with --drop-small: characters much smaller than the body text
      (superscript citation marks, footnotes, figure labels)

The text is rebuilt into paragraphs: lines are joined, end-of-line hyphenation is undone,
two-column pages are read column by column, paragraphs broken by a column or page break are merged
and headings are recognized by their font size/weight. Bold/italic inside paragraphs is not kept.

Limits: scanned PDFs have no text layer (no OCR is done; the images are still saved); charts drawn
as vectors are not images and are not saved; tables without ruling lines come out as plain text.
Requires PyMuPDF >= 1.24.

Requirements:
    pip install pymupdf python-docx

Usage:
    python pdf_extract.py                       # every PDF in the current directory
    python pdf_extract.py a.pdf b.pdf           # only these files
    python pdf_extract.py --raw                 # keep all text (no cleaning)
    python pdf_extract.py --drop-small --save-removed
"""

import argparse
import html
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

# ---------------------------------------------------------------- output formatting (edit here)
FONT = "Times New Roman"
FONT_SIZE = 12  # pt, body text
HEADING_SIZES = {1: 16, 2: 14, 3: 12}  # pt
LINE_SPACING = 1.5
SPACE_AFTER = 6  # pt, after each paragraph
MARGIN_CM = 2.5  # all four page margins (A4)

# ---------------------------------------------------------------- text cleaning
CHAR_FIXES = str.maketrans({
    "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",
    "ﬅ": "st", "ﬆ": "st",
    "­": "",  # soft hyphen
    "​": "", "﻿": "",  # zero-width characters
    " ": " ", " ": " ", " ": " ", "\t": " ",
})
PAGE_NUMBER = re.compile(
    r"^(?:(?:page|p[aá]g(?:ina)?|p)\.?\s*)?(?:\d{1,4}|[ivxlcdm]{1,7})(?:\s*(?:of|de|/|\|)\s*\d{1,4})?$",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"[.!?:;…\"”’)\]]$")
HAS_LETTER = re.compile(r"[^\W\d_]")


@dataclass
class Span:
    text: str
    size: float
    bold: bool


@dataclass
class Line:
    spans: list
    bbox: pymupdf.Rect
    horizontal: bool

    @property
    def text(self) -> str:
        return clean_spaces("".join(s.text for s in self.spans))


@dataclass
class Block:
    lines: list
    page: int
    column: int = 0

    @property
    def bbox(self) -> pymupdf.Rect:
        r = pymupdf.Rect(self.lines[0].bbox)
        for line in self.lines[1:]:
            r |= line.bbox
        return r


@dataclass
class Paragraph:
    text: str
    level: int  # 0 = body text, 1-3 = heading
    size: float
    page: int
    bottom: float = 0.0
    column: int = 0


@dataclass
class Report:
    removed: list = field(default_factory=list)  # (page, reason, text)

    def drop(self, page: int, reason: str, text: str) -> None:
        if text.strip():
            self.removed.append((page, reason, text.strip()))


def clean_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(CHAR_FIXES))


def join_text(a: str, b: str) -> str:
    """Join two pieces of a paragraph, undoing end-of-line hyphenation."""
    a, b = a.rstrip(), b.lstrip()
    if not a or not b:
        return a + b
    if re.search(r"[^\W\d_]-$", a) and b[0].islower():
        return a[:-1] + b  # "exam-" + "ple" -> "example"
    if a.endswith(("-", "/")) and not a.endswith(" -"):
        return a + b  # "long-" + "Term", "and/" + "or"
    return a + " " + b


# ---------------------------------------------------------------- reading the PDF
def read_pages(doc: pymupdf.Document, keep_figure_text: bool) -> list:
    """Return, per page, the text blocks (with geometry and font information) and the image areas."""
    flags = pymupdf.TEXT_PRESERVE_WHITESPACE | pymupdf.TEXT_MEDIABOX_CLIP
    pages = []
    for pno, page in enumerate(doc, 1):
        blocks = []
        for b in page.get_text("dict", flags=flags)["blocks"]:
            if b.get("type") != 0:
                continue
            lines = []
            for ln in b["lines"]:
                spans = [Span(s["text"], s["size"], bool(s["flags"] & 16) or "bold" in s["font"].lower())
                         for s in ln["spans"]]
                if "".join(s.text for s in spans).strip():
                    lines.append(Line(spans, pymupdf.Rect(ln["bbox"]), abs(ln["dir"][1]) < 0.1))
            if lines:
                blocks.append(Block(lines, pno))
        # image areas, ignoring full-page backgrounds (scans with a text layer, decorative pages)
        page_area = page.rect.get_area()
        images = []
        for img in page.get_images(full=True):
            try:
                rects = page.get_image_rects(img[0])
            except Exception:
                continue
            images += [r for r in rects if 0 < r.get_area() < 0.5 * page_area]
        # vector figures (charts, diagrams): clusters of drawings
        figures = []
        if keep_figure_text is False:
            try:
                figures = [r for r in page.cluster_drawings()
                           if r.width > 20 and r.height > 20 and r.get_area() < 0.5 * page_area]
            except Exception:
                pass
        pages.append({"rect": page.rect, "blocks": blocks, "images": images, "figures": figures})
    return pages


def body_font_size(pages: list) -> float:
    sizes = Counter()
    for p in pages:
        for b in p["blocks"]:
            for ln in b.lines:
                for s in ln.spans:
                    sizes[round(s.size, 1)] += len(s.text)
    return sizes.most_common(1)[0][0] if sizes else FONT_SIZE


def repeated_margin_lines(pages: list, margin: float, ratio: float) -> set:
    """Normalized texts of lines that sit in the top/bottom band on many pages (running headers/footers)."""
    seen = defaultdict(set)
    for pno, p in enumerate(pages):
        h = p["rect"].height
        for b in p["blocks"]:
            for ln in b.lines:
                if ln.bbox.y1 <= h * margin or ln.bbox.y0 >= h * (1 - margin):
                    seen[margin_key(ln.text)].add(pno)
    needed = max(2, round(ratio * len(pages)))
    return {k for k, v in seen.items() if k and len(v) >= needed}


def margin_key(text: str) -> str:
    return re.sub(r"\d+", "#", text.lower()).strip()


def clean_page(page: dict, args, body: float, repeated: set, report: Report) -> list:
    """Drop the irrelevant lines/spans of a page; return the remaining blocks."""
    rect = page["rect"]
    w, h = rect.width, rect.height
    kept_blocks = []
    for block in page["blocks"]:
        kept = []
        for ln in block.lines:
            text = ln.text.strip()
            in_band = ln.bbox.y1 <= h * args.margin or ln.bbox.y0 >= h * (1 - args.margin)
            center = (ln.bbox.tl + ln.bbox.br) / 2
            if not ln.horizontal:
                reason = "rotated text"
            elif ln.bbox.x1 <= w * args.side_margin or ln.bbox.x0 >= w * (1 - args.side_margin):
                reason = "side margin"
            elif in_band and PAGE_NUMBER.match(text):
                reason = "page number"
            elif in_band and margin_key(text) in repeated:
                reason = "header/footer"
            elif any(center in r for r in page["images"]):
                reason = "text on image"
            elif any(center in r for r in page["figures"]):
                reason = "text on vector figure/table"
            else:
                reason = None
            if reason:
                report.drop(block.page, reason, text)
                continue
            if args.drop_small:
                is_small = [s.size < body * args.small_ratio and s.text.strip() != "" for s in ln.spans]
                for s, small in zip(ln.spans, is_small):
                    if small:
                        report.drop(block.page, "small text", s.text)
                ln.spans = [s for s, small in zip(ln.spans, is_small) if not small]
                if not ln.text.strip():
                    continue
            kept.append(ln)
        if not kept:
            continue
        text = " ".join(ln.text for ln in kept)
        if not HAS_LETTER.search(text) and not re.search(r"[^\W_][.;]$", text.rstrip()):
            report.drop(block.page, "no letters", text)
            continue
        block.lines = kept
        kept_blocks.append(block)
    return kept_blocks


def reading_order(blocks: list, width: float) -> list:
    """Sort blocks top to bottom; on two-column parts of the page, the left column first."""
    mid, tol = width / 2, width * 0.02

    def column(b: Block) -> int:
        r = b.bbox
        if r.x1 <= mid + tol:
            return 0
        if r.x0 >= mid - tol:
            return 1
        return -1  # spans both columns

    ordered, band = [], []
    for b in sorted(blocks, key=lambda b: (round(b.bbox.y0), b.bbox.x0)):
        b.column = column(b)
        if b.column == -1:
            ordered += sorted(band, key=lambda x: (x.column, x.bbox.y0))
            band = []
            ordered.append(b)
        else:
            band.append(b)
    return ordered + sorted(band, key=lambda x: (x.column, x.bbox.y0))


def block_to_paragraph(block: Block, body: float) -> Paragraph:
    text = ""
    for ln in block.lines:
        text = join_text(text, ln.text)
    text = text.strip()
    chars = [(s.size, s.bold, len(s.text)) for ln in block.lines for s in ln.spans]
    total = sum(n for _, _, n in chars) or 1
    size = sum(sz * n for sz, _, n in chars) / total
    bold = sum(n for _, b, n in chars if b) / total
    level = 0
    if len(text) <= 200 and HAS_LETTER.search(text):
        if size >= body * 1.5:
            level = 1
        elif size >= body * 1.15:
            level = 2
        elif bold > 0.9 and len(text) <= 120 and not text.endswith("."):
            level = 3
    return Paragraph(text, level, size, block.page, block.bbox.y1, block.column)


def merge_paragraphs(paragraphs: list, lookback: int = 6) -> list:
    """Merge body paragraphs that were split by a line, column or page break, or by a figure placed
    in the middle of them (a paragraph starting in lowercase continues the last unfinished one)."""
    merged = []
    for p in paragraphs:
        target = None
        if p.level == 0 and merged:
            prev = merged[-1]
            if prev.level == 0 and not SENTENCE_END.search(prev.text) and abs(prev.size - p.size) < 0.6:
                if p.text[:1].islower() or (p.page == prev.page and p.column == prev.column):
                    target = prev
            if target is None and p.text[:1].islower():
                for q in reversed(merged[-lookback:]):
                    if q.level == 0 and not SENTENCE_END.search(q.text) and abs(q.size - p.size) < 0.6:
                        target = q
                        break
        if target:
            target.text = join_text(target.text, p.text)
            target.page, target.column = p.page, p.column
        else:
            merged.append(p)
    return merged


def extract_paragraphs(doc: pymupdf.Document, args, report: Report) -> list:
    pages = read_pages(doc, args.raw or args.keep_figure_text)
    body = body_font_size(pages)
    repeated = set() if args.raw else repeated_margin_lines(pages, args.margin, args.repeat_ratio)
    paragraphs = []
    for page in pages:
        blocks = page["blocks"] if args.raw else clean_page(page, args, body, repeated, report)
        for block in reading_order(blocks, page["rect"].width):
            p = block_to_paragraph(block, body)
            if p.text:
                paragraphs.append(p)
    return merge_paragraphs(paragraphs)


# ---------------------------------------------------------------- images
def save_images(doc: pymupdf.Document, out_dir: Path, min_px: int) -> int:
    """Save each embedded image once, in its original pixel size. JPEG/PNG are copied byte for byte;
    other encodings (JPEG 2000, JBIG2, ...) and images with transparency are written as lossless PNG."""
    seen, saved = set(), 0
    for pno, page in enumerate(doc, 1):
        n = 0
        for img in page.get_images(full=True):
            xref, smask, width, height = img[0], img[1], img[2], img[3]
            if xref in seen or min(width, height) < min_px:
                continue
            seen.add(xref)
            try:
                data, ext = image_bytes(doc, xref, smask)
            except Exception as e:
                print(f"    could not extract image xref {xref} on page {pno}: {e}", file=sys.stderr)
                continue
            n += 1
            out_dir.mkdir(exist_ok=True)
            (out_dir / f"page{pno:03d}_img{n:02d}.{ext}").write_bytes(data)
            saved += 1
    return saved


def image_bytes(doc: pymupdf.Document, xref: int, smask: int) -> tuple:
    info = doc.extract_image(xref)
    if not smask and info["ext"] in ("jpeg", "jpg", "png"):
        return info["image"], "jpg" if info["ext"] == "jpeg" else info["ext"]
    pix = pymupdf.Pixmap(doc, xref)
    if pix.colorspace and pix.colorspace.n > 3:  # CMYK -> RGB (PNG has no CMYK)
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    if smask:
        try:
            pix = pymupdf.Pixmap(pix, pymupdf.Pixmap(doc, smask))  # add the transparency mask
        except Exception:
            pass
    return pix.tobytes("png"), "png"


# ---------------------------------------------------------------- writing DOCX
def set_style_font(style, size: float, bold: bool = False) -> None:
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = False
    style.font.color.rgb = RGBColor(0, 0, 0)
    rfonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rfonts.attrib.pop(qn(attr), None)  # theme fonts would override FONT
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), FONT)


def write_docx(paragraphs: list, path: Path, title: str) -> None:
    doc = Document()
    doc.core_properties.title = title
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Cm(MARGIN_CM))

    normal = doc.styles["Normal"]
    set_style_font(normal, FONT_SIZE)
    fmt = normal.paragraph_format
    fmt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    fmt.line_spacing = LINE_SPACING
    fmt.space_before, fmt.space_after = Pt(0), Pt(SPACE_AFTER)
    for level, size in HEADING_SIZES.items():
        style = doc.styles[f"Heading {level}"]
        set_style_font(style, size, bold=True)
        style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(SPACE_AFTER)
        style.paragraph_format.line_spacing = 1.15

    for p in paragraphs:
        if p.level:
            doc.add_heading(p.text, level=p.level)
        else:
            doc.add_paragraph(p.text)
    doc.save(path)


# ---------------------------------------------------------------- writing PDF
def font_css() -> tuple:
    """@font-face rules + archive for FONT, found with fontconfig; MuPDF's built-in serif otherwise."""
    if not shutil.which("fc-match"):
        return "", None, "serif"
    faces, dirs = [], set()
    for weight, style, fc_style in (("normal", "normal", "Regular"), ("bold", "normal", "Bold"),
                                    ("normal", "italic", "Italic"), ("bold", "italic", "Bold Italic")):
        try:
            file = subprocess.run(["fc-match", "--format=%{file}", f"{FONT}:style={fc_style}"],
                                  capture_output=True, text=True, check=True).stdout.strip()
        except subprocess.CalledProcessError:
            return "", None, "serif"
        if not file:
            return "", None, "serif"
        dirs.add(str(Path(file).parent))
        faces.append(f"@font-face {{font-family: BodyFont; src: url({Path(file).name}); "
                     f"font-weight: {weight}; font-style: {style};}}")
    archive = pymupdf.Archive()
    for d in dirs:
        archive.add(d)
    return "\n".join(faces), archive, "BodyFont"


def write_pdf(paragraphs: list, path: Path, title: str) -> None:
    faces, archive, family = font_css()
    css = f"""{faces}
    body {{font-family: {family}; font-size: {FONT_SIZE}pt; line-height: {LINE_SPACING};}}
    p {{text-align: justify; margin: 0 0 {SPACE_AFTER}pt 0;}}
    h1, h2, h3 {{font-family: {family}; font-weight: bold; text-align: left; line-height: 1.15;
                 margin: 12pt 0 {SPACE_AFTER}pt 0;}}
    h1 {{font-size: {HEADING_SIZES[1]}pt;}} h2 {{font-size: {HEADING_SIZES[2]}pt;}}
    h3 {{font-size: {HEADING_SIZES[3]}pt;}}
    """
    body = "\n".join(f"<h{p.level}>{html.escape(p.text)}</h{p.level}>" if p.level
                     else f"<p>{html.escape(p.text)}</p>" for p in paragraphs)
    story = pymupdf.Story(html=f"<body>{body}</body>", user_css=css, archive=archive)
    page = pymupdf.paper_rect("a4")
    m = MARGIN_CM / 2.54 * 72
    where = page + (m, m, -m, -m)
    writer = pymupdf.DocumentWriter(str(path))
    more = True
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()
    with pymupdf.open(path) as out:  # set the title in the metadata
        out.set_metadata({"title": title})
        out.saveIncr()


# ---------------------------------------------------------------- main
def process(pdf: Path, args) -> None:
    out_dir = pdf.parent / pdf.stem
    print(f"{pdf.name}")
    try:
        doc = pymupdf.open(pdf)
    except Exception as e:
        print(f"  skipped: cannot open ({e})", file=sys.stderr)
        return
    with doc:
        if doc.needs_pass and not doc.authenticate(""):
            print("  skipped: password protected", file=sys.stderr)
            return
        out_dir.mkdir(exist_ok=True)
        n_pages = doc.page_count
        report = Report()
        paragraphs = extract_paragraphs(doc, args, report)
        words = sum(len(p.text.split()) for p in paragraphs)
        if words < 20 * n_pages:
            print(f"  warning: little text ({words} words in {n_pages} pages); "
                  "a scanned PDF needs OCR first", file=sys.stderr)
        write_docx(paragraphs, out_dir / f"{pdf.stem}.docx", pdf.stem)
        write_pdf(paragraphs, out_dir / f"{pdf.stem}.pdf", pdf.stem)
        n_images = save_images(doc, out_dir / "images", args.min_image_px)

    print(f"  {n_pages} pages -> {len(paragraphs)} paragraphs, {words} words, {n_images} images")
    if report.removed:
        counts = Counter(reason for _, reason, _ in report.removed)
        print("  removed: " + ", ".join(f"{n} {r}" for r, n in counts.most_common()))
    if args.save_removed:
        lines = [f"page {p}\t{reason}\t{text}" for p, reason, text in report.removed]
        (out_dir / "removed.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pdfs", nargs="*", type=Path, help="PDF files (default: every *.pdf in the current directory)")
    parser.add_argument("--raw", action="store_true", help="keep all text: no header/footer/margin cleaning")
    parser.add_argument("--margin", type=float, default=0.10,
                        help="height fraction of the top/bottom band searched for headers, footers and page numbers (default 0.10)")
    parser.add_argument("--side-margin", type=float, default=0.06,
                        help="width fraction of the left/right band whose text is dropped (default 0.06)")
    parser.add_argument("--repeat-ratio", type=float, default=0.3,
                        help="a line in the top/bottom band is a header/footer if it repeats on at least this fraction of pages (default 0.3)")
    parser.add_argument("--keep-figure-text", action="store_true",
                        help="keep the text that lies inside vector figures and ruled tables (dropped by default)")
    parser.add_argument("--drop-small", action="store_true",
                        help="also drop characters much smaller than the body text (superscripts, footnotes)")
    parser.add_argument("--small-ratio", type=float, default=0.8,
                        help="with --drop-small: size below this fraction of the body font size is dropped (default 0.8)")
    parser.add_argument("--min-image-px", type=int, default=32,
                        help="skip images whose width or height is below this many pixels (default 32; 0 keeps all)")
    parser.add_argument("--save-removed", action="store_true", help="write removed.txt with every dropped line")
    args = parser.parse_args()

    pdfs = args.pdfs or sorted(p for p in Path.cwd().iterdir() if p.is_file() and p.suffix.lower() == ".pdf")
    if not pdfs:
        sys.exit("No PDF files in the current directory.")
    for pdf in pdfs:
        process(pdf, args)


if __name__ == "__main__":
    main()
