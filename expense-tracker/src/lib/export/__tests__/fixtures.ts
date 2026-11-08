import type { Category, Expense } from "../../types";

let n = 0;
export function exp(date: string, category: Category, amount: number, description = "", updatedAt = "2026-01-01T00:00:00.000Z"): Expense {
  n++;
  return { id: `e${n}`, date, category, amount, description, createdAt: `2026-01-01T00:00:${String(n % 60).padStart(2, "0")}.000Z`, updatedAt };
}

/** Fixed "now" so relative periods are deterministic: Sun 8 Nov 2026, 12:00 local. */
export const NOW = new Date(2026, 10, 8, 12, 0, 0);

export const SAMPLE: Expense[] = [
  exp("2026-11-02", "Food", 12.5, 'Lunch, with "friends"'),
  exp("2026-11-05", "Bills", 99, "=HYPERLINK(evil)"),
  exp("2026-10-15", "Shopping", 250, "Shoes"),
  exp("2026-10-01", "Food", 40, "Groceries | weekly"),
  exp("2026-09-20", "Transportation", 30, "Train [link](javascript:alert(1))"),
  exp("2026-03-03", "Entertainment", 18, "Cinema <script>x</script>"),
  exp("2025-12-24", "Other", 75, "Gift"),
  exp("2025-06-10", "Bills", 120, "Electricity"),
];
