import { CATEGORIES, type Expense } from "./types";

const KEY = "expense-tracker:v1";

function isExpense(x: unknown): x is Expense {
  if (!x || typeof x !== "object") return false;
  const e = x as Record<string, unknown>;
  return (
    typeof e.id === "string" &&
    typeof e.date === "string" &&
    /^\d{4}-\d{2}-\d{2}$/.test(e.date) &&
    typeof e.amount === "number" &&
    Number.isFinite(e.amount) &&
    typeof e.description === "string" &&
    (CATEGORIES as readonly string[]).includes(e.category as string)
  );
}

export function loadExpenses(): Expense[] {
  const raw = window.localStorage.getItem(KEY);
  if (!raw) return [];
  const parsed: unknown = JSON.parse(raw);
  if (!Array.isArray(parsed)) throw new Error("Stored data is not a list");
  return parsed.filter(isExpense).map((e) => ({
    ...e,
    createdAt: e.createdAt ?? new Date().toISOString(),
    updatedAt: e.updatedAt ?? e.createdAt ?? new Date().toISOString(),
  }));
}

export function saveExpenses(expenses: Expense[]) {
  window.localStorage.setItem(KEY, JSON.stringify(expenses));
}

export const STORAGE_KEY = KEY;
