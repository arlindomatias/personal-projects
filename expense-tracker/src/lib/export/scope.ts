import { filterExpenses } from "../analytics";
import { formatDate, formatMonth, toISODate } from "../format";
import { CATEGORIES, type Expense, type SortKey } from "../types";
import type { ExportScope, PeriodId } from "./types";

export const PERIODS: { id: PeriodId; label: string }[] = [
  { id: "this-month", label: "This month" },
  { id: "last-month", label: "Last month" },
  { id: "last-90-days", label: "Last 90 days" },
  { id: "this-year", label: "This year" },
  { id: "last-year", label: "Last year" },
  { id: "all", label: "All time" },
  { id: "custom", label: "Custom range" },
];

export const SORT_LABELS: Record<SortKey, string> = {
  "date-desc": "Newest first",
  "date-asc": "Oldest first",
  "amount-desc": "Highest amount",
  "amount-asc": "Lowest amount",
};

/** Resolve a scope's period to concrete dates ("" = open-ended) plus a human label. */
export function periodRange(scope: Pick<ExportScope, "period" | "from" | "to">, now = new Date()): { from: string; to: string; label: string } {
  const y = now.getFullYear();
  const m = now.getMonth();
  switch (scope.period) {
    case "this-month":
      return { from: toISODate(new Date(y, m, 1)), to: toISODate(new Date(y, m + 1, 0)), label: formatMonth(toISODate(now).slice(0, 7), "long") };
    case "last-month": {
      const start = new Date(y, m - 1, 1);
      return { from: toISODate(start), to: toISODate(new Date(y, m, 0)), label: formatMonth(toISODate(start).slice(0, 7), "long") };
    }
    case "last-90-days":
      return { from: toISODate(new Date(y, m, now.getDate() - 89)), to: toISODate(now), label: "Last 90 days" };
    case "this-year":
      return { from: `${y}-01-01`, to: `${y}-12-31`, label: String(y) };
    case "last-year":
      return { from: `${y - 1}-01-01`, to: `${y - 1}-12-31`, label: String(y - 1) };
    case "all":
      return { from: "", to: "", label: "All time" };
    case "custom": {
      const from = scope.from ?? "";
      const to = scope.to ?? "";
      const label =
        from && to ? `${formatDate(from)} – ${formatDate(to)}` : from ? `From ${formatDate(from)}` : to ? `Through ${formatDate(to)}` : "All time";
      return { from, to, label };
    }
  }
}

/** Validation error for a scope, or null if it's usable. */
export function scopeError(scope: ExportScope): string | null {
  if (scope.period === "custom" && scope.from && scope.to && scope.from > scope.to) return "Start date must be on or before the end date.";
  return null;
}

export const isAllCategories = (categories?: readonly string[]) => !categories?.length || categories.length >= CATEGORIES.length;

export function applyScope(expenses: Expense[], scope: ExportScope, now = new Date()): Expense[] {
  const { from, to } = periodRange(scope, now);
  return filterExpenses(expenses, { search: "", from, to, categories: isAllCategories(scope.categories) ? [] : scope.categories! });
}

/** e.g. "Food, Bills" — empty when every category is included. */
export function describeCategories(scope: ExportScope): string {
  return isAllCategories(scope.categories) ? "" : CATEGORIES.filter((c) => scope.categories!.includes(c)).join(", ");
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
