"use client";

import { useId, useMemo } from "react";
import { CATEGORY_META } from "@/lib/categories";
import { PERIODS, SORT_LABELS, applyScope, isAllCategories, scopeError } from "@/lib/export/scope";
import type { ExportScope, PeriodId } from "@/lib/export/types";
import { CATEGORIES, type Category, type Expense, type SortKey } from "@/lib/types";
import { Toggle } from "./primitives";

/** Period presets plus an optional custom date range. */
export function PeriodPicker({
  scope,
  onChange,
  allowCustom = true,
}: {
  scope: ExportScope;
  onChange: (s: Partial<ExportScope>) => void;
  allowCustom?: boolean;
}) {
  const fromId = useId();
  const toId = useId();
  const error = scopeError(scope);
  return (
    <div>
      <div className="flex flex-wrap gap-1.5">
        {PERIODS.filter((p) => allowCustom || p.id !== "custom").map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => onChange({ period: p.id as PeriodId })}
            aria-pressed={scope.period === p.id}
            className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
              scope.period === p.id ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            {p.label}
          </button>
        ))}
      </div>
      {scope.period === "custom" && (
        <div className="mt-3 grid grid-cols-2 gap-3">
          <div>
            <label htmlFor={fromId} className="mb-1 block text-xs text-slate-500">
              Start date
            </label>
            <input
              id={fromId}
              type="date"
              value={scope.from ?? ""}
              max={scope.to || undefined}
              onChange={(e) => onChange({ from: e.target.value })}
              className={`input ${error ? "input-error" : ""}`}
              aria-invalid={!!error}
            />
          </div>
          <div>
            <label htmlFor={toId} className="mb-1 block text-xs text-slate-500">
              End date
            </label>
            <input
              id={toId}
              type="date"
              value={scope.to ?? ""}
              min={scope.from || undefined}
              onChange={(e) => onChange({ to: e.target.value })}
              className={`input ${error ? "input-error" : ""}`}
              aria-invalid={!!error}
            />
          </div>
          {error && (
            <p role="alert" className="col-span-2 -mt-1 text-xs text-red-600">
              {error}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * Category toggles with a count per category for the chosen period.
 * The last selected category can't be switched off: an empty selection would
 * otherwise silently mean "all categories" (a bug in the v2 dialog).
 */
export function CategoryPicker({
  expenses,
  scope,
  onChange,
}: {
  expenses: Expense[];
  scope: ExportScope;
  onChange: (categories: Category[]) => void;
}) {
  const all = isAllCategories(scope.categories);
  const selected = all ? [...CATEGORIES] : scope.categories!;
  const counts = useMemo(() => {
    const c = Object.fromEntries(CATEGORIES.map((k) => [k, 0])) as Record<Category, number>;
    if (!scopeError(scope)) for (const e of applyScope(expenses, { ...scope, categories: [] })) c[e.category]++;
    return c;
    // Only the period matters for counts.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [expenses, scope.period, scope.from, scope.to]);

  const toggle = (c: Category) => {
    const next = selected.includes(c) ? selected.filter((x) => x !== c) : [...selected, c];
    if (next.length === 0) return;
    onChange(next.length === CATEGORIES.length ? [] : next);
  };

  return (
    <div>
      <div className="flex flex-wrap gap-2">
        {CATEGORIES.map((c) => {
          const on = selected.includes(c);
          const isLast = on && selected.length === 1;
          const meta = CATEGORY_META[c];
          return (
            <button
              key={c}
              type="button"
              aria-pressed={on}
              onClick={() => toggle(c)}
              aria-disabled={isLast}
              title={isLast ? "At least one category must stay selected" : undefined}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                on ? "text-slate-800" : "border-dashed border-slate-300 bg-white text-slate-400 line-through decoration-slate-300"
              } ${isLast ? "cursor-not-allowed" : ""}`}
              style={on ? { backgroundColor: meta.soft, borderColor: meta.color } : undefined}
            >
              <span aria-hidden>{meta.icon}</span>
              {c}
              <span className={`tabular-nums ${on ? "text-slate-500" : "text-slate-300"}`}>{counts[c]}</span>
            </button>
          );
        })}
      </div>
      <p className="mt-2 flex items-center gap-3 text-xs text-slate-500">
        {all ? "All categories included" : `${selected.length} of ${CATEGORIES.length} categories`}
        {!all && (
          <button type="button" onClick={() => onChange([])} className="font-medium text-brand-600 hover:underline">
            Select all
          </button>
        )}
      </p>
    </div>
  );
}

export function SortPicker({ value, onChange }: { value: SortKey; onChange: (s: SortKey) => void }) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs font-medium text-slate-600">
        Row order
      </label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value as SortKey)} className="input">
        {(Object.keys(SORT_LABELS) as SortKey[]).map((k) => (
          <option key={k} value={k}>
            {SORT_LABELS[k]}
          </option>
        ))}
      </select>
    </div>
  );
}

export function RedactToggle({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-3">
      <div>
        <p className="text-sm font-medium text-slate-800">Hide descriptions</p>
        <p className="text-xs text-slate-500">Keep dates, categories and amounts; replace descriptions with [hidden].</p>
      </div>
      <Toggle checked={value} onChange={onChange} label="Hide descriptions" />
    </div>
  );
}

export function FilenameInput({
  value,
  placeholder,
  extension,
  onChange,
}: {
  value: string;
  placeholder: string;
  extension: string;
  onChange: (v: string) => void;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs font-medium text-slate-600">
        Filename
      </label>
      <div className="flex rounded-lg shadow-sm">
        <input
          id={id}
          value={value}
          placeholder={placeholder}
          onChange={(e) => onChange(e.target.value)}
          spellCheck={false}
          className="input min-w-0 rounded-r-none shadow-none"
        />
        <span className="inline-flex items-center rounded-r-lg border border-l-0 border-slate-300 bg-slate-50 px-3 font-mono text-xs text-slate-500">
          .{extension}
        </span>
      </div>
    </div>
  );
}
