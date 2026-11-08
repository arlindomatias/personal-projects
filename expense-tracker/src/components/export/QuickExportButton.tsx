"use client";

import { useToast } from "@/context/ToastContext";
import type { Expense, SortKey } from "@/lib/types";

interface Props {
  expenses: Expense[];
  /** Label used in the filename / report subtitle. */
  label?: string;
  /** Keep the caller's row order (e.g. the Expenses page's current sort). */
  sort?: SortKey;
  children?: React.ReactNode;
  className?: string;
}

/**
 * The one-click path (from v1): exports exactly the given rows as a plain CSV
 * ledger (Date, Category, Amount, Description), with no dialog.
 */
export default function QuickExportButton({ expenses, label = "All time", sort = "date-desc", children, className = "btn-secondary" }: Props) {
  const { toast } = useToast();
  const onClick = async () => {
    if (!expenses.length) return toast("Nothing to export", { kind: "error" });
    try {
      // Loaded on demand so pages showing this button don't ship the export engine.
      const [{ FORMAT_META, fileName, toCSV, triggerDownload }, { ledgerFromRows }] = await Promise.all([
        import("@/lib/export/render"),
        import("@/lib/export/templates"),
      ]);
      const report = ledgerFromRows(expenses, label, sort);
      const name = fileName(report, "csv", `expenses-${new Date().toISOString().slice(0, 10)}`);
      triggerDownload(new Blob([toCSV(report)], { type: FORMAT_META.csv.mime }), name);
      toast(`Exported ${expenses.length.toLocaleString("en-US")} expense${expenses.length === 1 ? "" : "s"} to ${name}`);
    } catch {
      toast("Export failed. Please try again.", { kind: "error" });
    }
  };
  return (
    <button onClick={onClick} disabled={!expenses.length} className={className}>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
        <path d="M12 3v12m0 0-4-4m4 4 4-4M4 21h16" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      {children ?? "Export CSV"}
    </button>
  );
}
