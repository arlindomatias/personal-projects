import { sortExpenses, sum } from "../analytics";
import { formatCurrency, formatDate, formatMonth, monthKey, toISODate } from "../format";
import { CATEGORIES, type Expense } from "../types";
import type { PeriodId, Report, TemplateId } from "./types";

// ------------------------------------------------------------------ periods

export const PERIODS: { id: PeriodId; label: string }[] = [
  { id: "this-month", label: "This month" },
  { id: "last-month", label: "Last month" },
  { id: "this-year", label: "This year" },
  { id: "last-year", label: "Last year" },
  { id: "all", label: "All time" },
];

export function periodRange(id: PeriodId, now = new Date()): { from: string; to: string; label: string } {
  const y = now.getFullYear();
  const m = now.getMonth();
  switch (id) {
    case "this-month":
      return { from: toISODate(new Date(y, m, 1)), to: toISODate(new Date(y, m + 1, 0)), label: formatMonth(toISODate(now).slice(0, 7), "long") };
    case "last-month": {
      const start = new Date(y, m - 1, 1);
      return { from: toISODate(start), to: toISODate(new Date(y, m, 0)), label: formatMonth(toISODate(start).slice(0, 7), "long") };
    }
    case "this-year":
      return { from: `${y}-01-01`, to: `${y}-12-31`, label: String(y) };
    case "last-year":
      return { from: `${y - 1}-01-01`, to: `${y - 1}-12-31`, label: String(y - 1) };
    case "all":
      return { from: "", to: "", label: "All time" };
  }
}

export function inPeriod(expenses: Expense[], id: PeriodId, now = new Date()) {
  const { from, to } = periodRange(id, now);
  return expenses.filter((e) => (!from || e.date >= from) && (!to || e.date <= to));
}

// ------------------------------------------------------------------ templates

export interface TemplateDef {
  id: TemplateId;
  name: string;
  icon: string;
  tagline: string;
  audience: string;
  defaultPeriod: PeriodId;
  build: (expenses: Expense[], periodLabel: string, opts: { redact?: boolean }) => Report;
}

const pct = (part: number, whole: number) => (whole ? `${((part / whole) * 100).toFixed(1)}%` : "0.0%");
const plural = (n: number, w: string) => `${n.toLocaleString("en-US")} ${w}${n === 1 ? "" : "s"}`;

function byCategory(expenses: Expense[]) {
  return CATEGORIES.map((c) => {
    const items = expenses.filter((e) => e.category === c);
    return { category: c, items, total: sum(items) };
  }).filter((g) => g.items.length);
}

const describe = (e: Expense, redact?: boolean) => (redact ? "[hidden]" : e.description || "-");

export const TEMPLATES: TemplateDef[] = [
  {
    id: "monthly",
    name: "Monthly Summary",
    icon: "📅",
    tagline: "Month-by-month totals, trends and top categories.",
    audience: "For you, a partner, or a household budget review",
    defaultPeriod: "this-year",
    build(expenses, label) {
      const months = [...new Set(expenses.map((e) => monthKey(e.date)))].sort();
      const rows = months.map((k, i) => {
        const items = expenses.filter((e) => monthKey(e.date) === k);
        const total = sum(items);
        const prev = i > 0 ? sum(expenses.filter((e) => monthKey(e.date) === months[i - 1])) : null;
        const top = byCategory(items).sort((a, b) => b.total - a.total)[0];
        const delta = prev ? `${total >= prev ? "+" : ""}${(((total - prev) / prev) * 100).toFixed(0)}%` : "-";
        return { k, total, row: [formatMonth(k, "long"), String(items.length), formatCurrency(total), delta, top?.category ?? "-"] };
      });
      const total = sum(expenses);
      const peak = [...rows].sort((a, b) => b.total - a.total)[0];
      const biggest = [...expenses].sort((a, b) => b.amount - a.amount)[0];
      return {
        template: "monthly",
        title: "Monthly Summary",
        subtitle: label,
        recordCount: expenses.length,
        highlights: [
          { label: "Total spent", value: formatCurrency(total) },
          { label: "Monthly average", value: formatCurrency(months.length ? total / months.length : 0) },
          { label: "Highest month", value: peak ? formatMonth(peak.k, "long") : "-" },
          { label: "Largest expense", value: biggest ? formatCurrency(biggest.amount) : "-" },
        ],
        tables: [
          {
            heading: "By month",
            columns: ["Month", "Expenses", "Total", "vs. previous", "Top category"],
            numeric: [1, 2, 3],
            rows: rows.map((r) => r.row),
            footer: ["Total", String(expenses.length), formatCurrency(total), "", ""],
          },
        ],
      };
    },
  },
  {
    id: "tax",
    name: "Tax Report",
    icon: "🧾",
    tagline: "Itemised by category with subtotals, ready for your accountant.",
    audience: "For an accountant or tax software",
    defaultPeriod: "last-year",
    build(expenses, label, { redact }) {
      const groups = byCategory(expenses);
      const total = sum(expenses);
      const itemised = groups.flatMap((g) =>
        sortExpenses(g.items, "date-asc").map((e) => [formatDate(e.date), g.category, describe(e, redact), formatCurrency(e.amount)]),
      );
      return {
        template: "tax",
        title: "Tax Report",
        subtitle: `Tax period: ${label}`,
        recordCount: expenses.length,
        redacted: redact,
        highlights: [
          { label: "Total expenses", value: formatCurrency(total) },
          { label: "Line items", value: expenses.length.toLocaleString("en-US") },
          { label: "Categories", value: String(groups.length) },
        ],
        tables: [
          {
            heading: "Summary by category",
            columns: ["Category", "Items", "Subtotal", "Share"],
            numeric: [1, 2, 3],
            rows: groups.map((g) => [g.category, String(g.items.length), formatCurrency(g.total), pct(g.total, total)]),
            footer: ["Total", String(expenses.length), formatCurrency(total), "100.0%"],
          },
          {
            heading: "Itemised expenses",
            columns: ["Date", "Category", "Description", "Amount"],
            numeric: [3],
            rows: itemised,
          },
        ],
        notes: [
          "Spendwise doesn't know which of these expenses are tax-deductible. Review them with a tax professional before filing.",
        ],
      };
    },
  },
  {
    id: "category",
    name: "Category Analysis",
    icon: "📊",
    tagline: "Where the money goes: share, averages and outliers per category.",
    audience: "For spotting habits and setting budgets",
    defaultPeriod: "this-year",
    build(expenses, label) {
      const groups = byCategory(expenses).sort((a, b) => b.total - a.total);
      const total = sum(expenses);
      const top = groups[0];
      return {
        template: "category",
        title: "Category Analysis",
        subtitle: label,
        recordCount: expenses.length,
        highlights: [
          { label: "Top category", value: top ? `${top.category} (${pct(top.total, total)})` : "-" },
          { label: "Categories used", value: `${groups.length} of ${CATEGORIES.length}` },
          { label: "Average expense", value: formatCurrency(expenses.length ? total / expenses.length : 0) },
        ],
        tables: [
          {
            heading: "Categories ranked by spend",
            columns: ["Category", "Items", "Total", "Share", "Average", "Largest"],
            numeric: [1, 2, 3, 4, 5],
            rows: groups.map((g) => [
              g.category,
              String(g.items.length),
              formatCurrency(g.total),
              pct(g.total, total),
              formatCurrency(g.total / g.items.length),
              formatCurrency(Math.max(...g.items.map((e) => e.amount))),
            ]),
            footer: ["Total", String(expenses.length), formatCurrency(total), "100.0%", "", ""],
          },
        ],
      };
    },
  },
  {
    id: "ledger",
    name: "Full Ledger",
    icon: "📒",
    tagline: "Every expense, one row each. The raw data, for backups and analysis.",
    audience: "For backups, spreadsheets and your own scripts",
    defaultPeriod: "all",
    build(expenses, label, { redact }) {
      const rows = sortExpenses(expenses, "date-desc");
      const total = sum(rows);
      return {
        template: "ledger",
        title: "Expense Ledger",
        subtitle: label,
        recordCount: rows.length,
        redacted: redact,
        highlights: [
          { label: "Records", value: rows.length.toLocaleString("en-US") },
          { label: "Total", value: formatCurrency(total) },
          {
            label: "Date span",
            value: rows.length ? `${formatDate(rows[rows.length - 1].date)} - ${formatDate(rows[0].date)}` : "-",
          },
        ],
        tables: [
          {
            heading: "Expenses",
            columns: ["Date", "Category", "Amount", "Description"],
            numeric: [2],
            // ISO dates and plain numbers keep the ledger machine-readable.
            rows: rows.map((e) => [e.date, e.category, e.amount.toFixed(2), describe(e, redact)]),
            footer: ["Total", "", total.toFixed(2), plural(rows.length, "record")],
          },
        ],
      };
    },
  },
];

export const TEMPLATE_BY_ID = Object.fromEntries(TEMPLATES.map((t) => [t.id, t])) as Record<TemplateId, TemplateDef>;

export function buildReport(all: Expense[], template: TemplateId, period: PeriodId, opts: { redact?: boolean } = {}, now = new Date()) {
  const def = TEMPLATE_BY_ID[template];
  return def.build(inPeriod(all, period, now), periodRange(period, now).label, opts);
}
