"use client";

import { useState, type FormEvent } from "react";
import { CATEGORIES, type Expense, type ExpenseInput } from "@/lib/types";
import { CATEGORY_META } from "@/lib/categories";
import { todayISO } from "@/lib/format";
import { MAX_DESCRIPTION, validateExpense, type ExpenseFormErrors, type ExpenseFormValues } from "@/lib/validation";

interface Props {
  initial?: Expense | null;
  onSubmit: (value: ExpenseInput) => void | Promise<void>;
  onCancel: () => void;
}

export default function ExpenseForm({ initial, onSubmit, onCancel }: Props) {
  const [values, setValues] = useState<ExpenseFormValues>({
    date: initial?.date ?? todayISO(),
    amount: initial ? initial.amount.toFixed(2) : "",
    category: initial?.category ?? "",
    description: initial?.description ?? "",
  });
  const [errors, setErrors] = useState<ExpenseFormErrors>({});
  const [touched, setTouched] = useState<Partial<Record<keyof ExpenseFormValues, boolean>>>({});
  const [submitting, setSubmitting] = useState(false);

  const set = (field: keyof ExpenseFormValues, value: string) => {
    const next = { ...values, [field]: value };
    setValues(next);
    if (touched[field] || errors[field]) setErrors(validateExpense(next).errors);
  };
  const blur = (field: keyof ExpenseFormValues) => {
    setTouched((t) => ({ ...t, [field]: true }));
    setErrors(validateExpense(values).errors);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const { errors, value } = validateExpense(values);
    setErrors(errors);
    setTouched({ date: true, amount: true, category: true, description: true });
    if (!value) {
      const first = (Object.keys(errors) as (keyof ExpenseFormValues)[])[0];
      document.getElementById(`expense-${first}`)?.focus();
      return;
    }
    setSubmitting(true);
    try {
      await onSubmit(value);
    } finally {
      setSubmitting(false);
    }
  };

  const err = (f: keyof ExpenseFormValues) => (touched[f] ? errors[f] : undefined);

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-5">
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <Field label="Amount" htmlFor="expense-amount" error={err("amount")}>
          <div className="relative">
            <span className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-slate-400">$</span>
            <input
              id="expense-amount"
              inputMode="decimal"
              autoComplete="off"
              placeholder="0.00"
              autoFocus
              value={values.amount}
              onChange={(e) => set("amount", e.target.value)}
              onBlur={() => {
                blur("amount");
                const n = Number(values.amount.replace(/[$,\s]/g, ""));
                if (values.amount && Number.isFinite(n) && n > 0) setValues((v) => ({ ...v, amount: n.toFixed(2) }));
              }}
              aria-invalid={!!err("amount")}
              aria-describedby={err("amount") ? "expense-amount-error" : undefined}
              className={`input pl-7 tabular-nums ${err("amount") ? "input-error" : ""}`}
            />
          </div>
        </Field>

        <Field label="Date" htmlFor="expense-date" error={err("date")}>
          <input
            id="expense-date"
            type="date"
            max={todayISO()}
            value={values.date}
            onChange={(e) => set("date", e.target.value)}
            onBlur={() => blur("date")}
            aria-invalid={!!err("date")}
            aria-describedby={err("date") ? "expense-date-error" : undefined}
            className={`input ${err("date") ? "input-error" : ""}`}
          />
        </Field>
      </div>

      <fieldset>
        <legend className="mb-1.5 block text-sm font-medium text-slate-700">Category</legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3" role="radiogroup" aria-describedby={err("category") ? "expense-category-error" : undefined}>
          {CATEGORIES.map((c, i) => {
            const selected = values.category === c;
            return (
              <label
                key={c}
                className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm transition focus-within:ring-2 focus-within:ring-brand-500 ${
                  selected ? "border-brand-500 bg-brand-50 font-medium text-slate-900" : "border-slate-200 text-slate-700 hover:border-slate-300 hover:bg-slate-50"
                }`}
              >
                <input
                  type="radio"
                  name="category"
                  value={c}
                  id={i === 0 ? "expense-category" : undefined}
                  checked={selected}
                  onChange={() => {
                    setTouched((t) => ({ ...t, category: true }));
                    set("category", c);
                  }}
                  className="sr-only"
                />
                <span aria-hidden>{CATEGORY_META[c].icon}</span>
                {c}
              </label>
            );
          })}
        </div>
        {err("category") && <ErrorText id="expense-category-error">{err("category")}</ErrorText>}
      </fieldset>

      <Field
        label="Description"
        htmlFor="expense-description"
        error={err("description")}
        hint={`${values.description.trim().length}/${MAX_DESCRIPTION}`}
      >
        <input
          id="expense-description"
          placeholder="e.g. Weekly groceries"
          maxLength={MAX_DESCRIPTION + 20}
          value={values.description}
          onChange={(e) => set("description", e.target.value)}
          onBlur={() => blur("description")}
          aria-invalid={!!err("description")}
          aria-describedby={err("description") ? "expense-description-error" : undefined}
          className={`input ${err("description") ? "input-error" : ""}`}
        />
      </Field>

      <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
        <button type="button" onClick={onCancel} className="btn-secondary">
          Cancel
        </button>
        <button type="submit" disabled={submitting} className="btn-primary">
          {submitting && <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" aria-hidden />}
          {initial ? "Save changes" : "Add expense"}
        </button>
      </div>
    </form>
  );
}

function Field({
  label,
  htmlFor,
  error,
  hint,
  children,
}: {
  label: string;
  htmlFor: string;
  error?: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between">
        <label htmlFor={htmlFor} className="text-sm font-medium text-slate-700">
          {label}
        </label>
        {hint && <span className="text-xs tabular-nums text-slate-400">{hint}</span>}
      </div>
      {children}
      {error && <ErrorText id={`${htmlFor}-error`}>{error}</ErrorText>}
    </div>
  );
}

function ErrorText({ id, children }: { id: string; children: React.ReactNode }) {
  return (
    <p id={id} role="alert" className="mt-1.5 flex items-center gap-1 text-sm text-red-600">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
        <path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm1 15h-2v-2h2v2Zm0-4h-2V7h2v6Z" />
      </svg>
      {children}
    </p>
  );
}
