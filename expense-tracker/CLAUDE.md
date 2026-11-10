# CLAUDE.md: Spendwise (expense tracker)

A personal expense tracker that runs entirely in the browser: Next.js 14 (App Router), React 18, TypeScript (strict), Tailwind 3.
**There is no backend, database, API route or auth.** Everything is kept in `localStorage`. Treat that as a product decision, not a gap to fill.

> **Repo layout gotcha:** the git root is the parent folder `~/github/private`, which holds unrelated R, Python and LaTeX work.
> This app lives in `expense-tracker/`. Run every npm command from here, and keep commits scoped to `expense-tracker/` paths
> (check `git status` before you `git add`; never use `git add -A` from the repo root).

## Commands

```bash
npm run dev         # http://localhost:3000
npm run typecheck   # tsc --noEmit
npm run lint        # next lint (next/core-web-vitals)
npm test            # vitest run (export engine only, ~3 s, 37 tests)
npm run test:watch
npm run build       # also reports per-route bundle sizes; check these after touching imports
NEXT_PUBLIC_SIMULATED_INTEGRATIONS=true npm run dev   # show the mock cloud integrations
```

**Definition of done** for any change: `npm run typecheck && npm run lint && npm test` all pass.
If you touched imports, providers or the export engine, also run `npm run build`. Node 18.17+ is required.
There is no vitest config: tests run in the default Node environment with **no DOM** and no `@/` alias resolution.
Inside `src/lib`, import with relative paths so the tests can load the code.

## Architecture

```
src/app/            routes: / (dashboard), /expenses, /exports (Share & Export hub), /share (share-link viewer), error, 404
  layout.tsx        server component: metadata, font, <Providers>, <Navbar>
  providers.tsx     Toast → Expense → Export → UI (order matters: each uses the ones above it) + <JobTray>
src/context/        ExpenseContext (useReducer + persistence), ExportContext (job engine, scheduler, history, shares),
                    UIContext (global expense modal), ToastContext
src/components/     app UI; components/export/ = hub UI (composer, dialogs, panels, tray, sync pill, primitives.tsx)
src/lib/            pure domain code: types, validation, analytics, format, storage, categories, sampleData
src/lib/export/     pure export engine (no React):
                    scope → templates → Report → render (CSV/TSV/JSON/MD/HTML) | pdf | share codec ; schedule ; destinations
                    __tests__/ (Vitest + fixtures.ts with a fixed NOW)
```

Layering rule: **`src/lib/**` must stay free of React and DOM APIs at import time**, so it can be unit-tested and tree-shaken.
Browser-only helpers such as `triggerDownload` and `crypto.subtle` may exist there, but they must only run when called, never on import.
Business logic goes in `lib`. Contexts orchestrate and persist. Components should stay thin.

### Export engine: the central abstraction
Every export, whatever its template, format or destination, takes the same path:
`ExportScope` (period/categories/sort/redact) → `applyScope` → `buildReport(template)` → **`Report`** (title, highlights, tables of *pre-formatted strings*) → renderer.
- To add a **format**, add it to `FormatId`, add an entry in `FORMAT_META`, and add a renderer that takes a `Report`. Then allow it in the relevant `destinations.ts` entries.
- To add a **template**, add it to `TemplateId`, add an entry in `TEMPLATES` (`templates.ts`), and add it to the `TEMPLATE_IDS` allow-list in `share.ts`; otherwise share links using it will be rejected.
- There is **one CSV serializer** (`render.ts` `toCSV`/`csvCell`). The quick export (`QuickExportButton`, which uses `ledgerFromRows`) and the hub both use it. Don't add another one.
- The Full Ledger CSV is a plain table (header row plus one row per expense) so it re-imports cleanly. The other templates get a title block and totals.
- The engine is **lazy-loaded** (`loadEngine()` in `ExportContext`, dynamic `import()` in `QuickExportButton`), which keeps the dashboard first-load JS around 109 kB.
  Never import `render`, `pdf`, `share` or `templates` statically from a page, provider or Navbar. Importing types and the small modules (`scope`, `schedule`, `destinations`, `features`) is fine.

## Invariants: don't break these

**Data model** (`lib/types.ts`)
- `Expense.date` is a **calendar date string `YYYY-MM-DD` with no time zone**. Compare dates as strings. Parse them with `parseISODate` and serialise with `toISODate`/`todayISO` (`lib/format.ts`).
  **Never** use `new Date("2026-11-08")` or `toISOString().slice(0,10)`, which are off by one day in UTC− zones (the user is in UTC−3).
- Amounts are USD numbers rounded to 2 decimals (`Math.round(x*100)/100`; see `sum`, `validateExpense`). Display them with `formatCurrency`. Don't hand-roll `$` formatting.
- `CATEGORIES` is a closed `as const` tuple. Adding a category touches `types.ts`, `lib/categories.ts` (colours/labels), and possibly the sample data and tests.
- Validation rules (`lib/validation.ts`): amount > 0 and ≤ 1,000,000 with at most 2 decimals (accepts `$1,200.50`); date required, not in the future and ≥ 1970; description 1–120 characters after trim. The README documents these, so update it if you change them.
- Reuse the `Intl.*Format` instances defined at module level. Creating a formatter per call made a 10k-row report go from about 20 ms to 1.6 s.

**Persistence** (`localStorage`)
| Key | Owner | Notes |
|---|---|---|
| `expense-tracker:v1` | `lib/storage.ts` | The expenses array. Shape-validated on load; corrupt JSON shows the `LoadError` recovery screen. |
| `spendwise:last-change` | `ExpenseContext` | Time of the last add/edit/delete/clear (deletions leave no `updatedAt`). Drives the backup status. |
| `spendwise:export:{history,schedules,shares,connections}` | `ExportContext` (`useStoredList`) | Validated on read; history is capped at 100 and shares at 30. |
- **The stored shape is a compatibility contract with users' existing data.** Don't rename keys or change field meanings in place.
  If a breaking change is unavoidable, add a migration in `loadExpenses` or bump the key (for example `:v2`) and migrate from `:v1`.
- Read storage **only after mount** (inside `useEffect`) so the server-rendered markup matches the first client render. Every read must tolerate missing, partial or garbage data. Wrap every write in `try/catch` and show a toast when it fails (the quota may be full or storage disabled). Don't let it throw.
- Multi-tab sync listens for `storage` events on keys starting with `expense-tracker`. Keep that prefix for anything that should sync expenses.
- The `hydrated` ref in `ExpenseContext` stops the initial load from being written back and from bumping `lastChangeAt`. Preserve that when you edit the persistence effects.

**Security and untrusted input**
- **Share links**: the report is compressed (deflate-raw, base64url) into the URL **fragment** `/share#r=…` (prefix `z` = compressed, `j` = plain JSON). Fragments never reach a server.
  The payload is **untrusted input**: `decodeShare` validates every field (`isReport`) before anything is rendered. Any new `Report` field must be added to that validation.
- Share links **cannot be revoked**, and `expiresAt` is enforced only by the viewer page, so it is not access control. The UI says this explicitly. Never word copy to suggest links are private, revocable or locked.
- CSV cells pass through `csvCell` (formula-injection guard for `= + - @ \t \r`; signed numbers such as `-12%` are left as they are) and the file starts with a BOM. The HTML renderer escapes every interpolated value with `escapeHtml`. Markdown escapes `|` and link syntax.
  `fixtures.ts` deliberately contains `=HYPERLINK`, `<script>` and `[link](javascript:…)` descriptions. Keep them, and extend them when you add a renderer.
- Never use `dangerouslySetInnerHTML` or `eval`, and never interpolate user text into HTML, PDF or Markdown without escaping it.
- The PDF writer escapes `\ ( )` in literal strings. Filenames go through `sanitizeFilename`.

**PDF writer** (`lib/export/pdf.ts`): hand-written PDF 1.4 with no dependencies
- The xref byte offsets are computed by hand, which is only correct because every emitted character is < 256 (string length = byte length). Text outside WinAnsi is replaced with `?` **before** layout. Don't remove that step.
- After any change, run `pdf.test.ts` (it checks xref offsets, stream `/Length`s and pagination). Ideally also open a large export in a real viewer.
- If full Unicode is ever needed, replace the module behind `reportToPdf` (pdf-lib or jsPDF) rather than patching the writer for it.

**Simulated integrations**
- Sheets/Drive, Dropbox, OneDrive, Notion and Slack are **mock-ups** (fake OAuth and upload steps, `simulated: true`, "DEMO" badges), hidden unless `NEXT_PUBLIC_SIMULATED_INTEGRATIONS=true` (`lib/export/features.ts`).
  Keep them clearly labelled as demos. Artificial delays are **only** allowed for simulated destinations; real exports must not have a minimum spinner time.
  Making one real requires a backend. Raise that with the user rather than faking it.
- The real destinations are `download`, `link` and `email`. Email opens a `mailto:` draft in the user's mail app; long links fall back to the clipboard.

**Exports, jobs and schedules**
- A job is `queued → running → succeeded | failed`. Every run is recorded in history, with retry. The SHA-256 fingerprint is **optional**: exports must succeed when `crypto.subtle` is missing (http or old browsers).
- Schedules always use a **relative** period (never `custom`), so the period is recalculated at run time. They run only while the app is open, and missed runs catch up on the next visit (`isDue`). Monthly `monthday` is clamped to the length of the month.
- "Keep in sync" (Sheets) **upserts** by target. Don't create duplicate schedules.
- A *backup* (`isBackup`) means a successful, unfiltered, unredacted `ledger` over `all` time to a backup destination. The navbar `SyncPill` compares it with `lastChangeAt`.
- A category filter can't be emptied by deselecting the last category. An empty list or the full list both mean "all" (`isAllCategories`).

## Conventions

- `"use client"` on pages, contexts and interactive components. `layout.tsx` stays a server component.
- Use `@/…` imports in `app/`, `components/` and `context/`, and relative imports inside `lib/` (see Commands).
- Contexts expose a `useX()` hook that throws outside its provider. Wrap callbacks in `useCallback` and the value in `useMemo`. Use refs for "latest value" access inside stable callbacks (as `expensesRef` and `onError` do).
- Discriminated unions and `Record<Id, …>` registries are preferred to string switches spread around the code. No `any`. Export types from `types.ts` files.
- Styling: Tailwind utilities plus the shared classes in `globals.css` (`btn-primary`, `btn-secondary`, etc.) and the `brand-*` palette in `tailwind.config.ts`. No CSS-in-JS and no new UI libraries.
- **Dependencies:** the runtime has only `next`, `react`, `react-dom` and `qrcode-generator`. Adding a runtime dependency needs a stated reason and a bundle-size check. Prefer small pure code in `lib/`.
- User feedback: every user action gets a toast (`useToast`). Destructive actions get a `ConfirmDialog`, and also an Undo toast where possible (delete has one).
- Every list or page handles its loading (`Skeleton`), empty (`EmptyState`) and error (`LoadError`) states from `components/States.tsx`.
- **Accessibility is a requirement, not polish.** Dialogs use `Modal` (focus trap, Esc, scroll lock, focus restore). Tabs support arrow keys and use `aria-controls`/`aria-selected`. Charts have a "View as table" alternative. Inputs show errors through `aria-invalid` plus a `role="alert"` message. Every control must be usable with the keyboard.
- Responsive layout: a table on desktop and cards on mobile (`ExpenseList`). Check both when you change list UI.
- Complexity: avoid O(n²) work in templates and analytics (group with a single `Map` pass). `templates.test.ts` asserts that a 10k-row report takes well under a second.
- Comments explain *why* (see the headers of `share.ts` and `pdf.ts`). Don't add comments that restate the code.

## Testing

- Tests live in `src/lib/export/__tests__/` and use `fixtures.ts`. **Always pass the fixed `NOW`** (Sun 8 Nov 2026, 12:00 local) to any function that takes `now`. Never rely on the real clock.
- Functions that depend on time take a `now = new Date()` parameter. Keep that pattern so they stay testable.
- New engine code (scope, template, renderer, codec, schedule maths) gets tests. Bug fixes get a regression test.
- UI and contexts have no automated tests. Check UI changes in the browser: `npm run dev`, use "Load sample data" on the empty state, and exercise the change, including keyboard and mobile widths.

## Docs and history

- `README.md` is the user-facing feature list. Keep it accurate when behaviour changes (validation limits, formats, templates, flags).
- `code-analysis.md` is the review of the three export prototypes (branches `feature-data-export-v1/v2/v3`) that were merged into the current design on `feature-data-export-final`. Read it for the reasoning behind decisions and for known trade-offs. It is a historical record: don't update it to reflect new code.
- Commit messages follow the style of `40bf50d`: an imperative summary, then a body grouped by what and why. Don't commit or push unless asked.
