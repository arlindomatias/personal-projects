/**
 * Minimal, dependency-free PDF 1.4 writer for tabular reports.
 *
 * Uses the standard Helvetica fonts (no embedding needed), lays rows out
 * across as many US-Letter pages as required, repeats the table header on
 * every page, and stamps "Page x of y" footers.
 */

export interface PdfColumn {
  label: string;
  width: number;
  align?: "left" | "right";
}

export interface PdfReport {
  title: string;
  subtitle: string[];
  columns: PdfColumn[];
  rows: string[][];
  totals?: string[];
}

const PAGE_W = 612;
const PAGE_H = 792;
const MARGIN = 50;
const ROW_H = 18;
const FONT_SIZE = 9;
const CELL_PAD = 6;
const BRAND = "0.165 0.471 0.839";

// Helvetica advance widths (1/1000 em) for ASCII 32..126, from the standard AFM.
// prettier-ignore
const HELV = [
  278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,
  278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,
  611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,
  556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584,
];

function textWidth(s: string, size: number, bold = false): number {
  let w = 0;
  for (const ch of s) {
    const c = ch.charCodeAt(0);
    w += c >= 32 && c <= 126 ? HELV[c - 32] : 556;
  }
  return (w * size * (bold ? 1.06 : 1)) / 1000;
}

const UNICODE_FALLBACKS: Record<string, string> = {
  "‘": "'", "’": "'", "“": '"', "”": '"',
  "–": "-", "—": "-", "…": "...", " ": " ",
};

/** Map to the WinAnsi-safe subset of Latin-1 the standard fonts can render. */
function toPdfText(s: string): string {
  let out = "";
  for (const ch of s.replace(/[\r\n\t]+/g, " ")) {
    if (UNICODE_FALLBACKS[ch]) out += UNICODE_FALLBACKS[ch];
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

class Canvas {
  ops: string[] = [];
  text(s: string, x: number, y: number, size: number, opts: { bold?: boolean; color?: string } = {}) {
    this.ops.push(
      `BT ${opts.color ?? "0.12 0.16 0.23"} rg /${opts.bold ? "F2" : "F1"} ${size} Tf ${x.toFixed(2)} ${y.toFixed(2)} Td (${escapeLiteral(s)}) Tj ET`,
    );
  }
  rect(x: number, y: number, w: number, h: number, fill: string) {
    this.ops.push(`${fill} rg ${x} ${y} ${w} ${h} re f`);
  }
  line(x1: number, y1: number, x2: number, y2: number, stroke: string, width = 0.75) {
    this.ops.push(`${stroke} RG ${width} w ${x1} ${y1} m ${x2} ${y2} l S`);
  }
}

export function buildPdf(report: PdfReport): Uint8Array {
  const tableW = report.columns.reduce((s, c) => s + c.width, 0);
  const pages: Canvas[] = [];
  let page!: Canvas;
  let y = 0;

  const drawRow = (cells: string[], opts: { bold?: boolean; color?: string } = {}) => {
    let x = MARGIN;
    report.columns.forEach((col, i) => {
      const raw = fit(toPdfText(cells[i] ?? ""), col.width - CELL_PAD * 2, FONT_SIZE, opts.bold);
      const tx = col.align === "right" ? x + col.width - CELL_PAD - textWidth(raw, FONT_SIZE, opts.bold) : x + CELL_PAD;
      page.text(raw, tx, y + 6, FONT_SIZE, opts);
      x += col.width;
    });
  };

  const drawHeader = () => {
    y -= ROW_H;
    page.rect(MARGIN, y, tableW, ROW_H, BRAND);
    drawRow(report.columns.map((c) => c.label.toUpperCase()), { bold: true, color: "1 1 1" });
  };

  const newPage = () => {
    page = new Canvas();
    pages.push(page);
    y = PAGE_H - MARGIN;
    if (pages.length === 1) {
      page.text(toPdfText(report.title), MARGIN, y - 18, 20, { bold: true });
      y -= 26;
      for (const line of report.subtitle) {
        y -= 13;
        page.text(fit(toPdfText(line), tableW, 9), MARGIN, y, 9, { color: "0.39 0.45 0.55" });
      }
      y -= 16;
    }
    drawHeader();
  };

  newPage();
  report.rows.forEach((row, i) => {
    if (y - ROW_H < MARGIN + 20) newPage();
    y -= ROW_H;
    if (i % 2 === 1) page.rect(MARGIN, y, tableW, ROW_H, "0.965 0.973 0.984");
    drawRow(row);
  });

  if (report.rows.length === 0) {
    y -= ROW_H * 1.5;
    page.text("No records match the selected filters.", MARGIN + CELL_PAD, y + 6, FONT_SIZE, { color: "0.39 0.45 0.55" });
  }

  if (report.totals) {
    if (y - ROW_H < MARGIN + 20) newPage();
    y -= ROW_H;
    page.line(MARGIN, y + ROW_H, MARGIN + tableW, y + ROW_H, "0.2 0.25 0.33", 1);
    drawRow(report.totals, { bold: true });
  }

  pages.forEach((p, i) => {
    p.line(MARGIN, 36, PAGE_W - MARGIN, 36, "0.886 0.910 0.941", 0.5);
    p.text("Expense Tracker", MARGIN, 24, 8, { color: "0.58 0.64 0.72" });
    const label = `Page ${i + 1} of ${pages.length}`;
    p.text(label, PAGE_W - MARGIN - textWidth(label, 8), 24, 8, { color: "0.58 0.64 0.72" });
  });

  return serialize(pages, toPdfText(report.title));
}

function serialize(pages: Canvas[], title: string): Uint8Array {
  // Object ids: 1 catalog, 2 pages, 3-4 fonts, 5 info, then [page, content] pairs.
  const objects: string[] = [];
  const pageIds = pages.map((_, i) => 6 + i * 2);
  objects[1] = "<< /Type /Catalog /Pages 2 0 R >>";
  objects[2] = `<< /Type /Pages /Count ${pages.length} /Kids [${pageIds.map((id) => `${id} 0 R`).join(" ")}] >>`;
  objects[3] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>";
  objects[4] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>";
  objects[5] = `<< /Title (${escapeLiteral(title)}) /Producer (Expense Tracker) >>`;
  pages.forEach((p, i) => {
    const content = p.ops.join("\n");
    objects[pageIds[i]] =
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PAGE_W} ${PAGE_H}] ` +
      `/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${pageIds[i] + 1} 0 R >>`;
    objects[pageIds[i] + 1] = `<< /Length ${content.length} >>\nstream\n${content}\nendstream`;
  });

  // Every character is < 256, so string length == byte length for xref offsets.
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
