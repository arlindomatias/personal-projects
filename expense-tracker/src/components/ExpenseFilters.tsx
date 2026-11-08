"use client";

import { CATEGORIES, EMPTY_FILTERS, type Category, type ExpenseFilters as Filters, type SortKey } from "@/lib/types";
import { CATEGORY_META } from "@/lib/categories";
import { toISODate, todayISO } from "@/lib/format";

interface Props {
  filters: Filters;
  onChange: (f: Filters) => void;
  sort: SortKey;
  onSortChange: (s: SortKey) => void;
}

type Preset = { id: string; label: string; range: () => [string, string] };

const PRESETS: Preset[] = [
  {
    id: "month",
    label: "This month",
    range: () => {
      const n = new Date();
      return [toISODate(new Date(n.getFullYear(), n.getMonth(), 1)), todayISO()];
    },
  },
  {
    id: "last-month",
    label: "Last month",
    range: () => {
      const n = new Date();
      return [toISODate(new Date(n.getFullYear(), n.getMonth() - 1, 1)), toISODate(new Date(n.getFullYear(), n.getMonth(), 0))];
    },
  },
  {
    id: "30d",
    label: "Last 30 days",
    range: () => {
      const d = new Date();
      d.setDate(d.getDate() - 29);
      return [toISODate(d), todayISO()];
    },
  },
  {
    id: "year",
    label: "This year",
    range: () => [`${new Date().getFullYear()}-01-01`, todayISO()],
  },
];

export default function ExpenseFilters({ filters, onChange, sort, onSortChange }: Props) {
  const toggleCategory = (c: Category) =>
    onChange({
      ...filters,
      categories: filters.categories.includes(c) ? filters.categories.filter((x) => x !== c) : [...filters.categories, c],
    });

  const activePreset = PRESETS.find((p) => {
    const [from, to] = p.range();
    return from === filters.from && to === filters.to;
  })?.id;

  const hasFilters =
    filters.search || filters.categories.length || filters.from || filters.to;
  const rangeInvalid = filters.from && filters.to && filters.from > filters.to;

  return (
    <div className="card space-y-4 p-4 sm:p-5">
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <svg className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
            <circle cx="11" cy="11" r="7" />
            <path d="m20 20-3.5-3.5" strokeLinecap="round" />
          </svg>
          <input
            type="search"
            value={filters.search}
            onChange={(e) => onChange({ ...filters, search: e.target.value })}
            placeholder="Search description, category or amount…"
            aria-label="Search expenses"
            className="input pl-9"
          />
        </div>
        <select
          value={sort}
          onChange={(e) => onSortChange(e.target.value as SortKey)}
          aria-label="Sort expenses"
          className="input sm:w-48"
        >
          <option value="date-desc">Newest first</option>
          <option value="date-asc">Oldest first</option>
          <option value="amount-desc">Highest amount</option>
          <option value="amount-asc">Lowest amount</option>
        </select>
      </div>

      <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Date presets">
          <PresetButton active={!filters.from && !filters.to} onClick={() => onChange({ ...filters, from: "", to: "" })}>
            All time
          </PresetButton>
          {PRESETS.map((p) => (
            <PresetButton
              key={p.id}
              active={activePreset === p.id}
              onClick={() => {
                const [from, to] = p.range();
                onChange({ ...filters, from, to });
              }}
            >
              {p.label}
            </PresetButton>
          ))}
        </div>
        <div className="flex items-end gap-2 lg:ml-auto">
          <label className="flex-1 text-xs font-medium text-slate-500">
            From
            <input
              type="date"
              value={filters.from}
              max={filters.to || undefined}
              onChange={(e) => onChange({ ...filters, from: e.target.value })}
              className={`input mt-1 ${rangeInvalid ? "input-error" : ""}`}
            />
          </label>
          <label className="flex-1 text-xs font-medium text-slate-500">
            To
            <input
              type="date"
              value={filters.to}
              min={filters.from || undefined}
              onChange={(e) => onChange({ ...filters, to: e.target.value })}
              className={`input mt-1 ${rangeInvalid ? "input-error" : ""}`}
            />
          </label>
        </div>
      </div>
      {rangeInvalid && (
        <p role="alert" className="text-sm text-red-600">
          “From” date is after “To” date — no expenses can match.
        </p>
      )}

      <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filter by category">
        {CATEGORIES.map((c) => {
          const on = filters.categories.includes(c);
          return (
            <button
              key={c}
              onClick={() => toggleCategory(c)}
              aria-pressed={on}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm transition ${
                on ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
              }`}
            >
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: CATEGORY_META[c].color }} aria-hidden />
              {c}
            </button>
          );
        })}
        {hasFilters ? (
          <button onClick={() => onChange(EMPTY_FILTERS)} className="ml-1 text-sm font-medium text-brand-600 hover:underline">
            Clear filters
          </button>
        ) : null}
      </div>
    </div>
  );
}

function PresetButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      onClick={onClick}
      aria-pressed={active}
      className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
        active ? "bg-brand-50 text-brand-700 ring-1 ring-brand-500/40" : "text-slate-600 hover:bg-slate-100"
      }`}
    >
      {children}
    </button>
  );
}
