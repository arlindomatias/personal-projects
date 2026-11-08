"use client";

import { useEffect, useId, useMemo, useState } from "react";
import Modal from "@/components/Modal";
import CategoryBadge from "@/components/CategoryBadge";
import { useToast } from "@/context/ToastContext";
import { CATEGORY_META } from "@/lib/categories";
import { formatCurrency, formatDate, todayISO } from "@/lib/format";
import { CATEGORIES, type Category, type Expense, type SortKey } from "@/lib/types";
import {
  DATE_PRESETS,
  FORMATS,
  SORT_LABELS,
  runExport,
  sanitizeFilename,
  selectForExport,
  summarize,
  type ExportFormat,
  type ExportOptions,
  type ExportResult,
} from "@/lib/export";

const PREVIEW_LIMIT = 50;
const MIN_WORKING_MS = 450; // keep the progress state perceptible for tiny exports

type Phase = { kind: "configure" } | { kind: "working" } | { kind: "done"; result: ExportResult };

interface Props {
  expenses: Expense[];
  onClose: () => void;
}

export default function ExportDialog({ expenses, onClose }: Props) {
  const { toast } = useToast();
  const [options, setOptions] = useState<ExportOptions>(() => ({
    format: "csv",
    from: "",
    to: "",
    categories: [],
    sort: "date-desc",
    filename: `expenses-${todayISO()}`,
  }));
  const [phase, setPhase] = useState<Phase>({ kind: "configure" });
  const set = <K extends keyof ExportOptions>(key: K, value: ExportOptions[K]) =>
    setOptions((o) => ({ ...o, [key]: value }));

  const rangeError = options.from && options.to && options.from > options.to ? "Start date must be on or before the end date." : null;
  const cleanName = sanitizeFilename(options.filename);
  const nameError = cleanName ? null : "Enter a filename.";

  const selected = useMemo(() => (rangeError ? [] : selectForExport(expenses, options)), [expenses, options, rangeError]);
  const summary = useMemo(() => summarize(selected), [selected]);

  // Per-category counts within the chosen date range, so chips show what each toggle contributes.
  const inRangeCounts = useMemo(() => {
    const counts = Object.fromEntries(CATEGORIES.map((c) => [c, 0])) as Record<Category, number>;
    if (!rangeError) for (const e of selectForExport(expenses, { ...options, categories: [] })) counts[e.category]++;
    return counts;
  }, [expenses, options, rangeError]);

  const canExport = phase.kind === "configure" && !rangeError && !nameError && selected.length > 0;

  const doExport = async () => {
    if (!canExport) return;
    setPhase({ kind: "working" });
    const started = performance.now();
    try {
      await new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0))); // let the spinner paint
      const result = runExport(expenses, options);
      const remaining = MIN_WORKING_MS - (performance.now() - started);
      if (remaining > 0) await new Promise((r) => setTimeout(r, remaining));
      setPhase({ kind: "done", result });
      toast(`Exported ${result.count} record${result.count === 1 ? "" : "s"} to ${result.filename}`);
    } catch (err) {
      console.error(err);
      setPhase({ kind: "configure" });
      toast("Export failed - please try again.", { kind: "error" });
    }
  };

  // Ctrl/Cmd + Enter exports from anywhere in the dialog.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        void doExport();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  });

  const closeIfIdle = () => phase.kind !== "working" && onClose();

  if (phase.kind === "done") {
    return (
      <Modal title="Export complete" onClose={onClose} size="sm">
        <SuccessPanel
          result={phase.result}
          onAgain={() => setPhase({ kind: "configure" })}
          onDone={onClose}
        />
      </Modal>
    );
  }

  const working = phase.kind === "working";

  return (
    <Modal
      title="Export data"
      description="Choose a format, narrow down what to include, and review it before downloading."
      onClose={closeIfIdle}
      size="xl"
    >
      <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        {/* ------------------------------------------------------ options */}
        <fieldset disabled={working} className="space-y-6 disabled:opacity-70">
          <FormatPicker value={options.format} onChange={(f) => set("format", f)} />
          <DateRange
            from={options.from}
            to={options.to}
            error={rangeError}
            onChange={(from, to) => setOptions((o) => ({ ...o, from, to }))}
          />
          <CategoryPicker value={options.categories} counts={inRangeCounts} onChange={(c) => set("categories", c)} />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
            <SortPicker value={options.sort} onChange={(s) => set("sort", s)} />
            <FilenameInput
              value={options.filename}
              extension={FORMATS[options.format].extension}
              error={nameError}
              sanitized={cleanName !== options.filename ? cleanName : null}
              onChange={(v) => set("filename", v)}
            />
          </div>
        </fieldset>

        {/* ------------------------------------------------------ summary + preview */}
        <div className="flex min-w-0 flex-col gap-4">
          <SummaryPanel summary={summary} format={options.format} />
          <PreviewTable rows={selected} />
        </div>
      </div>

      <div className="mt-6 flex flex-col-reverse gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:items-center sm:justify-between">
        <p className="hidden text-xs text-slate-400 sm:block">
          <kbd className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-sans">Ctrl</kbd> +{" "}
          <kbd className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-sans">Enter</kbd> to export
        </p>
        <div className="flex gap-2 sm:justify-end">
          <button onClick={closeIfIdle} disabled={working} className="btn-secondary flex-1 sm:flex-none">
            Cancel
          </button>
          <button onClick={doExport} disabled={!canExport} className="btn-primary min-w-[11rem] flex-1 sm:flex-none" aria-live="polite">
            {working ? (
              <>
                <Spinner /> Preparing {FORMATS[options.format].label}…
              </>
            ) : (
              <>
                <DownloadIcon /> Export {selected.length} record{selected.length === 1 ? "" : "s"}
              </>
            )}
          </button>
        </div>
      </div>
    </Modal>
  );
}

/* ====================================================================== pieces */

function SectionLabel({ children, htmlFor, aside }: { children: React.ReactNode; htmlFor?: string; aside?: React.ReactNode }) {
  const Tag = htmlFor ? "label" : "legend";
  return (
    <div className="mb-2 flex items-center justify-between">
      <Tag htmlFor={htmlFor} className="text-xs font-semibold uppercase tracking-wide text-slate-500">
        {children}
      </Tag>
      {aside}
    </div>
  );
}

const FORMAT_ICONS: Record<ExportFormat, string> = { csv: "▦", json: "{ }", pdf: "▤" };

function FormatPicker({ value, onChange }: { value: ExportFormat; onChange: (f: ExportFormat) => void }) {
  const name = useId();
  return (
    <fieldset>
      <SectionLabel>Format</SectionLabel>
      <div className="grid grid-cols-3 gap-2">
        {Object.values(FORMATS).map((f) => {
          const active = f.id === value;
          return (
            <label
              key={f.id}
              title={f.description}
              className={`relative flex cursor-pointer flex-col items-center gap-1 rounded-xl border px-2 py-3 text-center transition has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-brand-500 ${
                active ? "border-brand-500 bg-brand-50 text-brand-700" : "border-slate-200 text-slate-600 hover:border-slate-300 hover:bg-slate-50"
              }`}
            >
              <input type="radio" name={name} value={f.id} checked={active} onChange={() => onChange(f.id)} className="sr-only" />
              <span aria-hidden className="font-mono text-lg leading-none">
                {FORMAT_ICONS[f.id]}
              </span>
              <span className="text-sm font-semibold">{f.label}</span>
            </label>
          );
        })}
      </div>
      <p className="mt-2 text-xs text-slate-500">{FORMATS[value].description}</p>
    </fieldset>
  );
}

function DateRange({
  from,
  to,
  error,
  onChange,
}: {
  from: string;
  to: string;
  error: string | null;
  onChange: (from: string, to: string) => void;
}) {
  const fromId = useId();
  const toId = useId();
  const today = useMemo(() => new Date(), []);
  const activePreset = DATE_PRESETS.find((p) => {
    const r = p.range(today);
    return r.from === from && r.to === to;
  })?.id;

  return (
    <fieldset>
      <SectionLabel>Date range</SectionLabel>
      <div className="mb-3 flex flex-wrap gap-1.5">
        {DATE_PRESETS.map((p) => (
          <button
            key={p.id}
            type="button"
            aria-pressed={activePreset === p.id}
            onClick={() => {
              const r = p.range(today);
              onChange(r.from, r.to);
            }}
            className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
              activePreset === p.id
                ? "border-brand-500 bg-brand-500 text-white"
                : "border-slate-200 text-slate-600 hover:bg-slate-50"
            }`}
          >
            {p.label}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label htmlFor={fromId} className="mb-1 block text-xs text-slate-500">
            Start date
          </label>
          <input
            id={fromId}
            type="date"
            value={from}
            max={to || undefined}
            onChange={(e) => onChange(e.target.value, to)}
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
            value={to}
            min={from || undefined}
            onChange={(e) => onChange(from, e.target.value)}
            className={`input ${error ? "input-error" : ""}`}
            aria-invalid={!!error}
          />
        </div>
      </div>
      {error && (
        <p role="alert" className="mt-1.5 text-xs text-red-600">
          {error}
        </p>
      )}
    </fieldset>
  );
}

function CategoryPicker({
  value,
  counts,
  onChange,
}: {
  value: Category[];
  counts: Record<Category, number>;
  onChange: (c: Category[]) => void;
}) {
  const all = value.length === 0;
  const isOn = (c: Category) => all || value.includes(c);
  const toggle = (c: Category) => {
    const current = all ? [...CATEGORIES] : value;
    const next = current.includes(c) ? current.filter((x) => x !== c) : [...current, c];
    // Selecting every category collapses back to "all" so new categories stay included.
    onChange(next.length === CATEGORIES.length ? [] : next);
  };

  return (
    <fieldset>
      <SectionLabel
        aside={
          <button
            type="button"
            onClick={() => onChange([])}
            disabled={all}
            className="text-xs font-medium text-brand-600 hover:underline disabled:text-slate-300 disabled:no-underline"
          >
            Select all
          </button>
        }
      >
        Categories
      </SectionLabel>
      <div className="flex flex-wrap gap-2">
        {CATEGORIES.map((c) => {
          const on = isOn(c);
          const meta = CATEGORY_META[c];
          return (
            <button
              key={c}
              type="button"
              aria-pressed={on}
              onClick={() => toggle(c)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                on ? "border-transparent text-slate-800" : "border-dashed border-slate-300 bg-white text-slate-400 line-through decoration-slate-300"
              }`}
              style={on ? { backgroundColor: meta.soft, borderColor: meta.color } : undefined}
            >
              <span aria-hidden>{meta.icon}</span>
              {c}
              <span className={`tabular-nums ${on ? "text-slate-500" : "text-slate-300"}`}>{counts[c]}</span>
            </button>
          );
        })}
      </div>
      {!all && (
        <p className="mt-2 text-xs text-slate-500">
          {value.length} of {CATEGORIES.length} categories selected
        </p>
      )}
    </fieldset>
  );
}

function SortPicker({ value, onChange }: { value: SortKey; onChange: (s: SortKey) => void }) {
  const id = useId();
  return (
    <div>
      <SectionLabel htmlFor={id}>Sort order</SectionLabel>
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

function FilenameInput({
  value,
  extension,
  error,
  sanitized,
  onChange,
}: {
  value: string;
  extension: string;
  error: string | null;
  sanitized: string | null;
  onChange: (v: string) => void;
}) {
  const id = useId();
  return (
    <div>
      <SectionLabel htmlFor={id}>Filename</SectionLabel>
      <div className={`flex rounded-lg shadow-sm ${error ? "ring-1 ring-red-400" : ""}`}>
        <input
          id={id}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          spellCheck={false}
          aria-invalid={!!error}
          className="input min-w-0 rounded-r-none shadow-none"
        />
        <span className="inline-flex items-center rounded-r-lg border border-l-0 border-slate-300 bg-slate-50 px-3 font-mono text-xs text-slate-500">
          .{extension}
        </span>
      </div>
      {error ? (
        <p role="alert" className="mt-1.5 text-xs text-red-600">
          {error}
        </p>
      ) : (
        sanitized && (
          <p className="mt-1.5 truncate text-xs text-slate-500">
            Saved as <span className="font-mono">{sanitized}.{extension}</span>
          </p>
        )
      )}
    </div>
  );
}

function SummaryPanel({ summary, format }: { summary: ReturnType<typeof summarize>; format: ExportFormat }) {
  const max = Math.max(...summary.byCategory.map((c) => c.total), 1);
  return (
    <section aria-label="Export summary" className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
      <div className="grid grid-cols-2 gap-3">
        <Stat label="Records" value={summary.count.toLocaleString("en-US")} />
        <Stat label="Total" value={formatCurrency(summary.total)} />
      </div>
      <p className="mt-2 text-xs text-slate-500">
        {summary.first
          ? summary.first === summary.last
            ? `All on ${formatDate(summary.first)}`
            : `Spanning ${formatDate(summary.first)} – ${formatDate(summary.last!)}`
          : "Nothing selected"}
      </p>
      {summary.byCategory.length > 0 && (
        <div className="mt-4 space-y-1.5">
          {summary.byCategory.map((c) => (
            <div key={c.category} className="flex items-center gap-2 text-xs">
              <span className="w-28 shrink-0 truncate text-slate-600">
                {CATEGORY_META[c.category].icon} {c.category}
              </span>
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200">
                <div
                  className="h-full rounded-full transition-[width] duration-300"
                  style={{ width: `${(c.total / max) * 100}%`, backgroundColor: CATEGORY_META[c.category].color }}
                />
              </div>
              <span className="w-20 shrink-0 text-right tabular-nums text-slate-700">{formatCurrency(c.total)}</span>
            </div>
          ))}
        </div>
      )}
      <p className="sr-only" aria-live="polite">
        {summary.count} records totalling {formatCurrency(summary.total)} will be exported as {FORMATS[format].label}.
      </p>
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-0.5 truncate font-semibold tabular-nums text-slate-900 text-xl`} title={value}>
        {value}
      </p>
    </div>
  );
}

function PreviewTable({ rows }: { rows: Expense[] }) {
  const shown = rows.slice(0, PREVIEW_LIMIT);
  return (
    <section aria-label="Preview" className="flex min-h-0 flex-col overflow-hidden rounded-xl border border-slate-200">
      <div className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-2.5">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Preview</h3>
        <span className="text-xs text-slate-400">
          {rows.length > PREVIEW_LIMIT ? `First ${PREVIEW_LIMIT} of ${rows.length.toLocaleString("en-US")}` : `${rows.length} row${rows.length === 1 ? "" : "s"}`}
        </span>
      </div>
      {rows.length === 0 ? (
        <div className="flex h-64 flex-col items-center justify-center gap-1 px-6 text-center">
          <p className="text-sm font-medium text-slate-700">No matching records</p>
          <p className="text-xs text-slate-500">Widen the date range or include more categories.</p>
        </div>
      ) : (
        <div className="h-64 overflow-auto lg:h-[19rem]">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 z-10 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500 shadow-[0_1px_0_theme(colors.slate.200)]">
              <tr>
                <th className="px-4 py-2 font-semibold">Date</th>
                <th className="px-4 py-2 font-semibold">Category</th>
                <th className="px-4 py-2 text-right font-semibold">Amount</th>
                <th className="px-4 py-2 font-semibold">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((e) => (
                <tr key={e.id} className="hover:bg-slate-50/70">
                  <td className="whitespace-nowrap px-4 py-2 tabular-nums text-slate-600">{formatDate(e.date)}</td>
                  <td className="whitespace-nowrap px-4 py-2">
                    <CategoryBadge category={e.category} />
                  </td>
                  <td className="whitespace-nowrap px-4 py-2 text-right font-medium tabular-nums text-slate-900">{formatCurrency(e.amount)}</td>
                  <td className="max-w-[14rem] truncate px-4 py-2 text-slate-700" title={e.description}>
                    {e.description || <span className="text-slate-300">—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function SuccessPanel({ result, onAgain, onDone }: { result: ExportResult; onAgain: () => void; onDone: () => void }) {
  return (
    <div className="text-center">
      <div className="mx-auto flex h-14 w-14 animate-fade-in items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" aria-hidden>
          <path d="m5 12.5 4.5 4.5L19 7.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
      <p className="mt-4 text-sm text-slate-600">
        {result.count.toLocaleString("en-US")} record{result.count === 1 ? "" : "s"} saved to
      </p>
      <p className="mt-1 break-all font-mono text-sm font-medium text-slate-900">{result.filename}</p>
      <p className="mt-1 text-xs text-slate-400">{formatBytes(result.bytes)}</p>
      <div className="mt-6 flex gap-2">
        <button onClick={onAgain} className="btn-secondary flex-1">
          Export another
        </button>
        <button onClick={onDone} className="btn-primary flex-1" autoFocus>
          Done
        </button>
      </div>
    </div>
  );
}

const formatBytes = (n: number) => (n < 1024 ? `${n} B` : n < 1024 ** 2 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1024 ** 2).toFixed(1)} MB`);

function Spinner() {
  return (
    <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24" fill="none" aria-hidden>
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.3" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

function DownloadIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
      <path d="M12 3v12m0 0-4-4m4 4 4-4M4 21h16" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
