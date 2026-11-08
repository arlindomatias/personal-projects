import { CATEGORIES, type ExpenseInput } from "./types";
import { todayISO } from "./format";

export interface ExpenseFormValues {
  date: string;
  amount: string;
  category: string;
  description: string;
}

export type ExpenseFormErrors = Partial<Record<keyof ExpenseFormValues, string>>;

export const MAX_AMOUNT = 1_000_000;
export const MAX_DESCRIPTION = 120;

export function validateExpense(v: ExpenseFormValues): { errors: ExpenseFormErrors; value?: ExpenseInput } {
  const errors: ExpenseFormErrors = {};

  if (!v.date) errors.date = "Pick a date.";
  else if (!/^\d{4}-\d{2}-\d{2}$/.test(v.date) || Number.isNaN(Date.parse(v.date))) errors.date = "Enter a valid date.";
  else if (v.date > todayISO()) errors.date = "Date can't be in the future.";
  else if (v.date < "1970-01-01") errors.date = "Date is too far in the past.";

  const amountStr = v.amount.trim().replace(/[$,\s]/g, "");
  const amount = Number(amountStr);
  if (!amountStr) errors.amount = "Enter an amount.";
  else if (!/^\d+(\.\d{1,2})?$/.test(amountStr) || !Number.isFinite(amount)) errors.amount = "Use a number with up to 2 decimals.";
  else if (amount <= 0) errors.amount = "Amount must be greater than $0.";
  else if (amount > MAX_AMOUNT) errors.amount = "Amount must be $1,000,000 or less.";

  if (!(CATEGORIES as readonly string[]).includes(v.category)) errors.category = "Choose a category.";

  const description = v.description.trim();
  if (!description) errors.description = "Add a short description.";
  else if (description.length > MAX_DESCRIPTION) errors.description = `Keep it under ${MAX_DESCRIPTION} characters.`;

  if (Object.keys(errors).length) return { errors };
  return {
    errors,
    value: { date: v.date, amount: Math.round(amount * 100) / 100, category: v.category as ExpenseInput["category"], description },
  };
}
