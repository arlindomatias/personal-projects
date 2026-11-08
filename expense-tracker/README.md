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

Other scripts: `npm run lint`, `npm run typecheck`. Requires Node 18.17+.

## Features

- **Dashboard** — total spend, this month (with % change vs last month), daily average, top category;
  6-month spending chart and per-category breakdown (hover/focus for details, "View as table" for an accessible table); 5 most recent expenses.
- **Add / edit** — modal form (opens from the header on any page) with inline validation: amount > 0, ≤ $1,000,000, max 2 decimals
  (accepts `$1,200.50`); date required and not in the future (native date picker); category required; description 1–120 chars.
- **Expenses list** — search (description, category, amount), category chips (multi-select), date presets
  (this month, last month, last 30 days, this year) or a custom from/to range, 4 sort orders, running total of the filtered results, paginated "Show more".
- **Delete** — confirmation dialog plus an **Undo** toast.
- **CSV export** — exports the *currently filtered* list (UTF-8 with BOM for Excel; protected against spreadsheet formula injection).
- **Sample data** — "Load sample data" on the empty state adds ~6 months of realistic expenses for exploring.
- **Clear all** — removes all data (with confirmation).
- Loading skeletons, toasts for every action, recovery screen if stored data is corrupted, multi-tab sync, responsive layout (table on desktop, cards on mobile), keyboard- and screen-reader-friendly dialogs.

## Project structure

```
src/
  app/            layout, providers, dashboard (page.tsx), expenses/page.tsx, error & 404 pages
  components/     Navbar, ExpenseForm/Modal, ExpenseList, ExpenseFilters, SummaryCards, charts, dialogs
  context/        ExpenseContext (useReducer + localStorage), UIContext (modals), ToastContext
  lib/            types, validation, analytics, CSV, storage, formatting, sample data
```
