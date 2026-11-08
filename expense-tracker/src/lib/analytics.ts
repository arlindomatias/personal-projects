import { CATEGORIES, type Category, type Expense, type ExpenseFilters, type SortKey } from "./types";
import { monthKey, todayISO } from "./format";

export function filterExpenses(expenses: Expense[], f: ExpenseFilters): Expense[] {
  const q = f.search.trim().toLowerCase();
  return expenses.filter((e) => {
    if (f.categories.length && !f.categories.includes(e.category)) return false;
    if (f.from && e.date < f.from) return false;
    if (f.to && e.date > f.to) return false;
    if (q) {
      const hay = `${e.description} ${e.category} ${e.amount.toFixed(2)}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

export function sortExpenses(expenses: Expense[], sort: SortKey): Expense[] {
  const out = [...expenses];
  const byDate = (a: Expense, b: Expense) =>
    a.date === b.date ? a.createdAt.localeCompare(b.createdAt) : a.date.localeCompare(b.date);
  switch (sort) {
    case "date-asc":
      return out.sort(byDate);
    case "date-desc":
      return out.sort((a, b) => byDate(b, a));
    case "amount-asc":
      return out.sort((a, b) => a.amount - b.amount);
    case "amount-desc":
      return out.sort((a, b) => b.amount - a.amount);
  }
}

export const sum = (xs: Expense[]) => Math.round(xs.reduce((s, e) => s + e.amount, 0) * 100) / 100;

export function totalsByCategory(expenses: Expense[]) {
  const totals = Object.fromEntries(CATEGORIES.map((c) => [c, 0])) as Record<Category, number>;
  const counts = Object.fromEntries(CATEGORIES.map((c) => [c, 0])) as Record<Category, number>;
  for (const e of expenses) {
    totals[e.category] += e.amount;
    counts[e.category] += 1;
  }
  const grand = sum(expenses);
  return CATEGORIES.map((category) => ({
    category,
    total: Math.round(totals[category] * 100) / 100,
    count: counts[category],
    share: grand > 0 ? totals[category] / grand : 0,
  }));
}

/** Last `n` months (including the current one), oldest first, zero-filled. */
export function monthlyTotals(expenses: Expense[], n = 6) {
  const now = new Date();
  const keys: string[] = [];
  for (let i = n - 1; i >= 0; i--) {
    const d = new Date(now.getFullYear(), now.getMonth() - i, 1);
    keys.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
  }
  const map = new Map(keys.map((k) => [k, { total: 0, count: 0 }]));
  for (const e of expenses) {
    const m = map.get(monthKey(e.date));
    if (m) {
      m.total += e.amount;
      m.count += 1;
    }
  }
  return keys.map((key) => ({ key, total: Math.round(map.get(key)!.total * 100) / 100, count: map.get(key)!.count }));
}

export function dashboardStats(expenses: Expense[]) {
  const thisMonth = monthKey(todayISO());
  const now = new Date();
  const prev = new Date(now.getFullYear(), now.getMonth() - 1, 1);
  const lastMonth = `${prev.getFullYear()}-${String(prev.getMonth() + 1).padStart(2, "0")}`;

  const monthExpenses = expenses.filter((e) => monthKey(e.date) === thisMonth);
  const lastMonthExpenses = expenses.filter((e) => monthKey(e.date) === lastMonth);
  const monthTotal = sum(monthExpenses);
  const lastMonthTotal = sum(lastMonthExpenses);

  const byCat = totalsByCategory(monthExpenses.length ? monthExpenses : expenses)
    .filter((c) => c.total > 0)
    .sort((a, b) => b.total - a.total);

  const daysElapsed = now.getDate();

  return {
    total: sum(expenses),
    count: expenses.length,
    monthTotal,
    monthCount: monthExpenses.length,
    lastMonthTotal,
    monthChange: lastMonthTotal > 0 ? (monthTotal - lastMonthTotal) / lastMonthTotal : null,
    dailyAverage: monthTotal / daysElapsed,
    topCategory: byCat[0] ?? null,
    topCategoryScope: monthExpenses.length ? "this month" : "all time",
  };
}
