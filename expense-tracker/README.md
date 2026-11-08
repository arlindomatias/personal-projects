# Spendwise — Expense Tracker

A personal expense tracker built with **Next.js 14 (App Router)**, **TypeScript** and **Tailwind CSS**.
Data is stored in your browser's `localStorage` (key `expense-tracker:v1`); nothing leaves your machine.

## Run it

```bash
npm install
npm run dev          # http://localhost:3000  (development)
# or
npm run build && npm start   # production build
```

Other scripts: `npm run lint`, `npm run typecheck`, `npm test` (Vitest unit tests for the export engine). Requires Node 18.17+.

## Features

- **Dashboard** — total spend, this month (with % change vs last month), daily average, top category;
  6-month spending chart and per-category breakdown (hover/focus for details, "View as table" for an accessible table); 5 most recent expenses.
- **Add / edit** — modal form (opens from the header on any page) with inline validation: amount > 0, ≤ $1,000,000, max 2 decimals
  (accepts `$1,200.50`); date required and not in the future (native date picker); category required; description 1–120 chars.
- **Expenses list** — search (description, category, amount), category chips (multi-select), date presets
  (this month, last month, last 30 days, this year) or a custom from/to range, 4 sort orders, running total of the filtered results, paginated "Show more".
- **Delete** — confirmation dialog plus an **Undo** toast.
- **Quick CSV export** — one click on the dashboard (everything) or the Expenses page (*currently filtered* list, in its current sort order).
  Columns: Date, Category, Amount, Description. UTF-8 with BOM for Excel; protected against spreadsheet formula injection.
- **Share & Export hub** (`/exports`), described below.
- **Sample data** — "Load sample data" on the empty state adds ~6 months of realistic expenses for exploring.
- **Clear all** — removes all data (with confirmation).
- Loading skeletons, toasts for every action, recovery screen if stored data is corrupted, multi-tab sync, responsive layout (table on desktop, cards on mobile), keyboard- and screen-reader-friendly dialogs.

## Data export

The **Share & Export** hub (navbar → *Share & Export*) builds a report and sends it somewhere, with a live preview:

| Step | Options |
|---|---|
| Template | **Monthly Summary**, **Tax Report** (itemised + category subtotals), **Category Analysis**, **Full Ledger** |
| Scope | Period presets (this/last month, last 90 days, this/last year, all time) or a **custom date range**; category filter; row order (ledger); *hide descriptions* |
| Destination | **This device** (download), **Share link**, **Email** (drafts in your mail app) |
| Format | **PDF** (paginated, built-in writer, no library), **CSV**, **JSON**, **Markdown**, **Web page** |

Also included:
- **Copy MD / Copy grid**: put the report on the clipboard for Notion/Slack or Sheets/Excel.
- **Automations**: daily, weekly or monthly exports, with recipes. They run while the app is open; missed runs catch up on the next visit.
- **Activity**: history of every export with retry, plus a SHA-256 fingerprint of each file (when Web Crypto is available).
- **Backup status**: the navbar pill compares your last *full backup* (unfiltered Full Ledger export) with later edits and deletions.

**Share links** need no server. The report is compressed into the URL fragment (`/share#r=…`), which browsers never send to a server.
Consequences worth knowing:
- A link can't be revoked; treat it like a file you've sent.
- Expiry only tells the viewer page to stop showing the snapshot. It is not access control.
- Large reports (e.g. a full multi-year ledger) are too long for a QR code. The UI says so.

**Simulated integrations.** Google Sheets/Drive, Dropbox, OneDrive, Notion and Slack exist as UI mock-ups (mock OAuth, fake upload
steps, "DEMO" badges). They need a backend before they can be real, so they're **hidden by default**. To preview them:

```bash
NEXT_PUBLIC_SIMULATED_INTEGRATIONS=true npm run dev
```

## Project structure

```
src/
  app/            layout, providers, dashboard (page.tsx), expenses/page.tsx, error & 404 pages
  components/     Navbar, ExpenseForm/Modal, ExpenseList, ExpenseFilters, SummaryCards, charts, dialogs
  app/exports/    Share & Export hub;  app/share/  read-only share-link viewer
  components/export/  composer, scope controls, dialogs (share, email, schedule, Sheets, connect), hub panels, job tray, sync pill
  context/        ExpenseContext (useReducer + localStorage), ExportContext (job engine, scheduler, history), UIContext, ToastContext
  lib/            types, validation, analytics, storage, formatting, sample data
  lib/export/     pure export engine: scope → templates → Report → renderers (CSV/JSON/MD/HTML/PDF), share codec, schedules
                  (+ __tests__/ — Vitest)
```
