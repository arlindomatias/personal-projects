import { filterExpenses, sortExpenses, sum } from "../analytics";
import { formatDate, toISODate } from "../format";
import { CATEGORIES, type Category, type Expense, type SortKey } from "../types";
import type { ExportOptions } from "./types";

export function selectForExport(expenses: Expense[], o: Pick<ExportOptions, "from" | "to" | "categories" | "sort">) {
  return sortExpenses(filterExpenses(expenses, { search: "", from: o.from, to: o.to, categories: o.categories }), o.sort);
}

export interface SelectionSummary {
  count: number;
  total: number;
  first: string | null;
  last: string | null;
  byCategory: { category: Category; count: number; total: number }[];
}

export function summarize(expenses: Expense[]): SelectionSummary {
  let first: string | null = null;
  let last: string | null = null;
  const map = new Map<Category, Expense[]>();
  for (const e of expenses) {
    if (!first || e.date < first) first = e.date;
    if (!last || e.date > last) last = e.date;
    map.set(e.category, [...(map.get(e.category) ?? []), e]);
  }
  return {
    count: expenses.length,
    total: sum(expenses),
    first,
    last,
    byCategory: CATEGORIES.filter((c) => map.has(c)).map((c) => ({
      category: c,
      count: map.get(c)!.length,
      total: sum(map.get(c)!),
    })),
  };
}

/** Human-readable one-liner of the active filters, used in report headers. */
export function describeSelection(o: Pick<ExportOptions, "from" | "to" | "categories">): string {
  const range =
    o.from && o.to
      ? `${formatDate(o.from)} - ${formatDate(o.to)}`
      : o.from
        ? `From ${formatDate(o.from)}`
        : o.to
          ? `Through ${formatDate(o.to)}`
          : "All dates";
  const cats =
    o.categories.length === 0 || o.categories.length === CATEGORIES.length
      ? "All categories"
      : o.categories.join(", ");
  return `${range}  |  ${cats}`;
}

/** Strip characters that are illegal or awkward in filenames across OSes. */
export function sanitizeFilename(name: string): string {
  return name
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[<>:"/\\|?*\u0000-\u001f]+/g, "-")
    .replace(/\s+/g, "-")
    .replace(/-{2,}/g, "-")
    .replace(/^[-.]+|[-.]+$/g, "")
    .slice(0, 120);
}

export interface DatePreset {
  id: string;
  label: string;
  range: (today: Date) => { from: string; to: string };
}

export const DATE_PRESETS: DatePreset[] = [
  { id: "all", label: "All time", range: () => ({ from: "", to: "" }) },
  {
    id: "month",
    label: "This month",
    range: (t) => ({ from: toISODate(new Date(t.getFullYear(), t.getMonth(), 1)), to: toISODate(t) }),
  },
  {
    id: "last-month",
    label: "Last month",
    range: (t) => ({
      from: toISODate(new Date(t.getFullYear(), t.getMonth() - 1, 1)),
      to: toISODate(new Date(t.getFullYear(), t.getMonth(), 0)),
    }),
  },
  {
    id: "90d",
    label: "Last 90 days",
    range: (t) => ({ from: toISODate(new Date(t.getFullYear(), t.getMonth(), t.getDate() - 89)), to: toISODate(t) }),
  },
  {
    id: "ytd",
    label: "Year to date",
    range: (t) => ({ from: toISODate(new Date(t.getFullYear(), 0, 1)), to: toISODate(t) }),
  },
];

export const SORT_LABELS: Record<SortKey, string> = {
  "date-desc": "Newest first",
  "date-asc": "Oldest first",
  "amount-desc": "Highest amount",
  "amount-asc": "Lowest amount",
};
