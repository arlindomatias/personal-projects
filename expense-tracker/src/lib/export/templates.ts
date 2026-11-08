import { sortExpenses, sum } from "../analytics";
import { formatCurrency, formatDate, formatMonth, monthKey } from "../format";
import { CATEGORIES, type Category, type Expense, type SortKey } from "../types";
import { applyScope, describeCategories, periodRange } from "./scope";
import type { ExportScope, PeriodId, Report, TemplateId } from "./types";

export interface TemplateDef {
  id: TemplateId;
  name: string;
  icon: string;
  tagline: string;
  audience: string;
  defaultPeriod: PeriodId;
  /** Whether rows can be re-ordered by the user (row-level tables only). */
  sortable: boolean;
  /** Whether the template contains free-text descriptions (redaction applies). */
  hasDescriptions: boolean;
  build: (expenses: Expense[], periodLabel: string, scope: ExportScope) => Omit<Report, "scopeNote">;
}

const pct = (part: number, whole: number) => (whole ? `${((part / whole) * 100).toFixed(1)}%` : "0.0%");
const plural = (n: number, w: string) => `${n.toLocaleString("en-US")} ${w}${n === 1 ? "" : "s"}`;
const describe = (e: Expense, redact?: boolean) => (redact ? "[hidden]" : e.description || "-");

/** Single pass grouping (O(n)). */
function groupBy<K extends string>(expenses: Expense[], key: (e: Expense) => K) {
  const map = new Map<K, Expense[]>();
  for (const e of expenses) {
    const k = key(e);
    const list = map.get(k);
    if (list) list.push(e);
    else map.set(k, [e]);
  }
  return map;
}

function byCategory(expenses: Expense[]) {
  const groups = groupBy<Category>(expenses, (e) => e.category);
  return CATEGORIES.filter((c) => groups.has(c)).map((c) => ({ category: c, items: groups.get(c)!, total: sum(groups.get(c)!) }));
}

export const TEMPLATES: TemplateDef[] = [
  {
    id: "monthly",
    name: "Monthly Summary",
    icon: "📅",
    tagline: "Month-by-month totals, trends and top categories.",
    audience: "For you, a partner, or a household budget review",
    defaultPeriod: "this-year",
    sortable: false,
    hasDescriptions: false,
    build(expenses, label) {
      const groups = groupBy(expenses, (e) => monthKey(e.date));
      const months = [...groups.keys()].sort();
      const totals = months.map((k) => sum(groups.get(k)!));
      const rows = months.map((k, i) => {
        const items = groups.get(k)!;
        const prev = i > 0 ? totals[i - 1] : null;
        const top = byCategory(items).sort((a, b) => b.total - a.total)[0];
        const delta = prev ? `${totals[i] >= prev ? "+" : ""}${(((totals[i] - prev) / prev) * 100).toFixed(0)}%` : "-";
        return [formatMonth(k, "long"), String(items.length), formatCurrency(totals[i]), delta, top?.category ?? "-"];
      });
      const total = sum(expenses);
      const peakIdx = totals.indexOf(Math.max(...totals));
      const biggest = expenses.reduce<Expense | undefined>((b, e) => (!b || e.amount > b.amount ? e : b), undefined);
      return {
        template: "monthly",
        title: "Monthly Summary",
        subtitle: label,
        recordCount: expenses.length,
        highlights: [
          { label: "Total spent", value: formatCurrency(total) },
          { label: "Monthly average", value: formatCurrency(months.length ? total / months.length : 0) },
          { label: "Highest month", value: peakIdx >= 0 ? formatMonth(months[peakIdx], "long") : "-" },
          { label: "Largest expense", value: biggest ? formatCurrency(biggest.amount) : "-" },
        ],
        tables: [
          {
            heading: "By month",
            columns: ["Month", "Expenses", "Total", "vs. previous", "Top category"],
            numeric: [1, 2, 3],
            rows,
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
    sortable: false,
    hasDescriptions: true,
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
          { heading: "Itemised expenses", columns: ["Date", "Category", "Description", "Amount"], numeric: [3], rows: itemised },
        ],
        notes: ["Spendwise doesn't know which of these expenses are tax-deductible. Review them with a tax professional before filing."],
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
    sortable: false,
    hasDescriptions: false,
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
              formatCurrency(g.items.reduce((m, e) => Math.max(m, e.amount), 0)),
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
    sortable: true,
    hasDescriptions: true,
    build(expenses, label, { redact, sort }) {
      const rows = sortExpenses(expenses, sort ?? "date-desc");
      const total = sum(rows);
      const dates = rows.map((e) => e.date).sort();
      return {
        template: "ledger",
        title: "Expense Ledger",
        subtitle: label,
        recordCount: rows.length,
        redacted: redact,
        highlights: [
          { label: "Records", value: rows.length.toLocaleString("en-US") },
          { label: "Total", value: formatCurrency(total) },
          { label: "Date span", value: dates.length ? `${formatDate(dates[0])} – ${formatDate(dates[dates.length - 1])}` : "-" },
        ],
        tables: [
          {
            heading: "Expenses",
            // Same column order as the original one-click CSV export; ISO dates and plain numbers stay machine-readable.
            columns: ["Date", "Category", "Amount", "Description"],
            numeric: [2],
            rows: rows.map((e) => [e.date, e.category, e.amount.toFixed(2), describe(e, redact)]),
            footer: ["Total", "", total.toFixed(2), plural(rows.length, "record")],
          },
        ],
      };
    },
  },
];

export const TEMPLATE_BY_ID = Object.fromEntries(TEMPLATES.map((t) => [t.id, t])) as Record<TemplateId, TemplateDef>;

export function buildReport(all: Expense[], template: TemplateId, scope: ExportScope, now = new Date()): Report {
  const def = TEMPLATE_BY_ID[template];
  const effective = { ...scope, redact: def.hasDescriptions && scope.redact };
  const report = def.build(applyScope(all, effective, now), periodRange(effective, now).label, effective);
  return { ...report, scopeNote: describeCategories(effective) };
}

/** Build a ledger straight from a pre-filtered list (used by the Expenses page's "export what I see"). */
export function ledgerFromRows(rows: Expense[], label: string, sort: SortKey = "date-desc"): Report {
  return { ...TEMPLATE_BY_ID.ledger.build(rows, label, { period: "all", sort }), scopeNote: "" };
}
