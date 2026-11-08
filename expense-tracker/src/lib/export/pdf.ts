/**
 * Minimal, dependency-free PDF 1.4 writer for Spendwise reports.
 *
 * Lays out any `Report` (title, highlights, several tables, notes) across as
 * many US-Letter pages as needed: auto-sized columns, repeated table headers,
 * zebra rows, totals rows and "Page x of y" footers. Uses the 14 standard
 * Helvetica fonts, so nothing is embedded; text outside WinAnsi (emoji, CJK)
 * is replaced with "?". Swap this module for pdf-lib/jsPDF if full Unicode
 * is ever needed: only `reportToPdf` is used elsewhere.
 */
import type { Report, ReportTable } from "./types";

const PAGE_W = 612;
const PAGE_H = 792;
const MARGIN = 50;
const CONTENT_W = PAGE_W - MARGIN * 2;
const BOTTOM = MARGIN + 20;
const ROW_H = 18;
const FONT = 9;
const PAD = 6;
const BRAND = "0.165 0.471 0.839";
const INK = "0.12 0.16 0.23";
const MUTED = "0.39 0.45 0.55";

// Helvetica advance widths (1/1000 em) for ASCII 32..126, from the standard AFM.
// prettier-ignore
const HELV = [
  278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,
  278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,
  611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,
  556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584,
];

export function textWidth(s: string, size: number, bold = false): number {
  let w = 0;
  for (const ch of s) {
    const c = ch.charCodeAt(0);
    w += c >= 32 && c <= 126 ? HELV[c - 32] : 556;
  }
  // Helvetica-Bold is ~6% wider on average; close enough for alignment.
  return (w * size * (bold ? 1.06 : 1)) / 1000;
}

const FALLBACKS: Record<string, string> = {
  "‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", " ": " ",
};

/** Map to the WinAnsi-safe subset of Latin-1 the standard fonts can render. */
export function toPdfText(s: string): string {
  let out = "";
  for (const ch of s.replace(/[\r\n\t]+/g, " ")) {
    if (FALLBACKS[ch]) out += FALLBACKS[ch];
    else {
      const c = ch.charCodeAt(0);
      out += (c >= 32 && c <= 126) || (c >= 161 && c <= 255) ? ch : "?";
    }
  }
  return out;
}

const escapeLiteral = (s: string) => s.replace(/[\\()]/g, (m) => `\\${m}`);

function fit(s: string, maxWidth: number, size: number, bold = false): string {
  if (textWidth(s, size, bold) <= maxWidth) return s;
  let lo = 0;
  let hi = s.length;
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2);
    if (textWidth(s.slice(0, mid) + "...", size, bold) <= maxWidth) lo = mid;
    else hi = mid - 1;
  }
  return s.slice(0, lo).trimEnd() + "...";
}

/** Wrap text into lines no wider than `maxWidth`. */
function wrap(s: string, maxWidth: number, size: number): string[] {
  const lines: string[] = [];
  let line = "";
  for (const word of s.split(" ")) {
    const next = line ? `${line} ${word}` : word;
    if (textWidth(next, size) > maxWidth && line) {
      lines.push(line);
      line = word;
    } else line = next;
  }
  if (line) lines.push(line);
  return lines;
}

/** Size columns to their content (capped), then scale to the printable width. */
function columnWidths(t: ReportTable): number[] {
  const natural = t.columns.map((c, i) => {
    const cells = [c.toUpperCase(), ...t.rows.slice(0, 200).map((r) => r[i] ?? ""), ...(t.footer ? [t.footer[i] ?? ""] : [])];
    const widest = Math.max(...cells.map((v) => textWidth(toPdfText(v), FONT, true)));
    return Math.min(Math.max(widest + PAD * 2, 44), 280);
  });
  const total = natural.reduce((a, b) => a + b, 0);
  return natural.map((w) => (w * CONTENT_W) / total);
}

class Canvas {
  ops: string[] = [];
  text(s: string, x: number, y: number, size: number, opts: { bold?: boolean; color?: string } = {}) {
    this.ops.push(
      `BT ${opts.color ?? INK} rg /${opts.bold ? "F2" : "F1"} ${size} Tf ${x.toFixed(2)} ${y.toFixed(2)} Td (${escapeLiteral(s)}) Tj ET`,
    );
  }
  rect(x: number, y: number, w: number, h: number, fill: string) {
    this.ops.push(`${fill} rg ${x.toFixed(2)} ${y.toFixed(2)} ${w.toFixed(2)} ${h.toFixed(2)} re f`);
  }
  line(x1: number, y1: number, x2: number, y2: number, stroke: string, width = 0.75) {
    this.ops.push(`${stroke} RG ${width} w ${x1} ${y1} m ${x2} ${y2} l S`);
  }
}

export function reportToPdf(report: Report, generatedAt = new Date()): Uint8Array {
  const pages: Canvas[] = [];
  let page!: Canvas;
  let y = 0;
  const newPage = () => {
    page = new Canvas();
    pages.push(page);
    y = PAGE_H - MARGIN;
  };
  const ensure = (h: number, onBreak?: () => void) => {
    if (y - h < BOTTOM) {
      newPage();
      onBreak?.();
    }
  };

  // ---- title block
  newPage();
  page.text(toPdfText(report.title), MARGIN, y - 18, 20, { bold: true });
  y -= 34;
  const meta = [
    report.subtitle,
    report.scopeNote ? `Categories: ${report.scopeNote}` : "",
    report.redacted ? "Descriptions hidden" : "",
    `Generated ${generatedAt.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })}`,
  ].filter(Boolean);
  page.text(fit(toPdfText(meta.join("  |  ")), CONTENT_W, 9), MARGIN, y, 9, { color: MUTED });
  y -= 22;

  // ---- highlights as a row of boxes
  if (report.highlights.length) {
    const gap = 8;
    const w = (CONTENT_W - gap * (report.highlights.length - 1)) / report.highlights.length;
    report.highlights.forEach((h, i) => {
      const x = MARGIN + i * (w + gap);
      page.rect(x, y - 38, w, 38, "0.965 0.973 0.984");
      page.text(fit(toPdfText(h.label.toUpperCase()), w - 16, 7, true), x + 8, y - 13, 7, { bold: true, color: MUTED });
      page.text(fit(toPdfText(h.value), w - 16, 11, true), x + 8, y - 29, 11, { bold: true });
    });
    y -= 54;
  }

  // ---- tables
  for (const t of report.tables) {
    const widths = columnWidths(t);
    const drawRow = (cells: string[], opts: { bold?: boolean; color?: string } = {}) => {
      let x = MARGIN;
      widths.forEach((w, i) => {
        const raw = fit(toPdfText(cells[i] ?? ""), w - PAD * 2, FONT, opts.bold);
        const right = t.numeric?.includes(i);
        page.text(raw, right ? x + w - PAD - textWidth(raw, FONT, opts.bold) : x + PAD, y + 6, FONT, opts);
        x += w;
      });
    };
    const drawHeader = () => {
      y -= ROW_H;
      page.rect(MARGIN, y, CONTENT_W, ROW_H, BRAND);
      drawRow(t.columns.map((c) => c.toUpperCase()), { bold: true, color: "1 1 1" });
    };

    ensure(ROW_H * 3 + 20); // keep heading + header + first row together
    if (report.tables.length > 1) {
      page.text(toPdfText(t.heading), MARGIN, y - 12, 11, { bold: true });
      y -= 20;
    }
    drawHeader();
    if (!t.rows.length) {
      y -= ROW_H;
      page.text("No records match the selected filters.", MARGIN + PAD, y + 6, FONT, { color: MUTED });
    }
    t.rows.forEach((row, i) => {
      ensure(ROW_H, drawHeader);
      y -= ROW_H;
      if (i % 2 === 1) page.rect(MARGIN, y, CONTENT_W, ROW_H, "0.965 0.973 0.984");
      drawRow(row);
    });
    if (t.footer) {
      ensure(ROW_H, drawHeader);
      y -= ROW_H;
      page.line(MARGIN, y + ROW_H, MARGIN + CONTENT_W, y + ROW_H, "0.2 0.25 0.33", 1);
      drawRow(t.footer, { bold: true });
    }
    y -= 24;
  }

  // ---- notes
  for (const n of report.notes ?? []) {
    const lines = wrap(toPdfText(n), CONTENT_W - 20, 9);
    ensure(lines.length * 12 + 14);
    page.rect(MARGIN, y - lines.length * 12 - 8, 3, lines.length * 12 + 8, "0.929 0.631 0");
    lines.forEach((l, i) => page.text(l, MARGIN + 12, y - 13 - i * 12, 9));
    y -= lines.length * 12 + 20;
  }

  // ---- footers (second pass, now that the page count is known)
  pages.forEach((p, i) => {
    p.line(MARGIN, 36, PAGE_W - MARGIN, 36, "0.886 0.910 0.941", 0.5);
    p.text("Spendwise", MARGIN, 24, 8, { color: "0.58 0.64 0.72" });
    const label = `Page ${i + 1} of ${pages.length}`;
    p.text(label, PAGE_W - MARGIN - textWidth(label, 8), 24, 8, { color: "0.58 0.64 0.72" });
  });

  return serialize(pages, toPdfText(`${report.title} - ${report.subtitle}`));
}

function serialize(pages: Canvas[], title: string): Uint8Array {
  // Object ids: 1 catalog, 2 pages, 3-4 fonts, 5 info, then [page, content] pairs.
  const objects: string[] = [];
  const pageIds = pages.map((_, i) => 6 + i * 2);
  objects[1] = "<< /Type /Catalog /Pages 2 0 R >>";
  objects[2] = `<< /Type /Pages /Count ${pages.length} /Kids [${pageIds.map((id) => `${id} 0 R`).join(" ")}] >>`;
  objects[3] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>";
  objects[4] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>";
  objects[5] = `<< /Title (${escapeLiteral(title)}) /Producer (Spendwise) >>`;
  pages.forEach((p, i) => {
    const content = p.ops.join("\n");
    objects[pageIds[i]] =
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PAGE_W} ${PAGE_H}] ` +
      `/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${pageIds[i] + 1} 0 R >>`;
    objects[pageIds[i] + 1] = `<< /Length ${content.length} >>\nstream\n${content}\nendstream`;
  });

  // Every character is < 256 (enforced by toPdfText), so string length == byte length for xref offsets.
  let out = "%PDF-1.4\n%âãÏÓ\n";
  const offsets: number[] = [];
  for (let id = 1; id < objects.length; id++) {
    offsets[id] = out.length;
    out += `${id} 0 obj\n${objects[id]}\nendobj\n`;
  }
  const xref = out.length;
  out += `xref\n0 ${objects.length}\n0000000000 65535 f \n`;
  for (let id = 1; id < objects.length; id++) out += `${String(offsets[id]).padStart(10, "0")} 00000 n \n`;
  out += `trailer\n<< /Size ${objects.length} /Root 1 0 R /Info 5 0 R >>\nstartxref\n${xref}\n%%EOF\n`;

  const bytes = new Uint8Array(out.length);
  for (let i = 0; i < out.length; i++) bytes[i] = out.charCodeAt(i);
  return bytes;
}
