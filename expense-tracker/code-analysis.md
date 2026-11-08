# Data Export: Code Analysis of Three Implementations

| | Branch | Commit | Approach |
|---|---|---|---|
| **v1** | `feature-data-export-v1` | `5235176` | One-click CSV download |
| **v2** | `feature-data-export-v2` | `fbf71ad` | Local power-user export dialog (CSV / JSON / PDF, filters, preview) |
| **v3** | `feature-data-export-v3` | `b57b7bb` | Cloud-style Export Hub (templates, share links, automations, simulated integrations) |

All three branches start from `main` (`0e093fd`) and are independent: none builds on another.

> **Method.** I checked out each branch, diffed it against `main`, read every changed file, ran `typecheck`, `lint` and
> `next build`, and confirmed each issue listed below in the source (file:line references are on that branch). The
> same assistant wrote all three versions, so this review deliberately looks for faults rather than restating what
> each version was meant to do. The test results come from throwaway Node scripts run during development. **No branch
> adds automated tests to the repo** (there is no `test` script in `package.json`).

---

## 0. Baseline: what `main` already provides

Several findings depend on the starting point, so here it is:

- **Stack:** Next.js 14 App Router, React 18, TypeScript, Tailwind. No runtime dependencies beyond React and Next.
- **Data:** expenses live in `localStorage` (`src/lib/storage.ts`) and reach components through `ExpenseContext`, a
  `useReducer` store. `Expense` = `{ id, date (YYYY-MM-DD), amount, category, description, createdAt, updatedAt }`.
- **Existing export:** `src/lib/csv.ts` already exports `expensesToCSV` and `downloadCSV`. It handles RFC 4180 quoting,
  formula-injection guarding and a UTF-8 BOM, and the **Expenses page** already uses it for an "Export CSV
  (filtered)" button.
- **Reusable UI:** `Modal` (focus trap, Esc to close, scroll lock), `ConfirmDialog`, `ToastContext`, `CategoryBadge`,
  plus `filterExpenses`, `sortExpenses` and `sum` in `src/lib/analytics.ts`.

---

## 1. Version 1: Simple CSV export

### Files

| File | Change |
|---|---|
| `src/app/page.tsx` | +13 / −3: adds an "Export Data" button to the dashboard header |
| `src/lib/csv.ts` | 2 lines: column order changed to `Date, Category, Amount, Description` |

**Total:** 2 files, +15 / −5. No new dependencies.

### Architecture
v1 adds almost nothing. It reuses the existing `downloadCSV()` helper and puts a button in the dashboard header:

```
DashboardPage ──onClick──▶ sortExpenses(expenses, "date-desc") ──▶ downloadCSV() ──▶ Blob ▸ <a download> ▸ click
```

### Key components
- **Dashboard button.** Disabled while `status !== "ready"` or when there are no expenses.
- **`csv.ts` (existing).** Handles serialisation, escaping and the download.

### Technical approach
- **File generation:** builds the CSV as a string, prepends `﻿` (the BOM, so Excel reads UTF-8 correctly), wraps
  it in a `Blob`, creates an object URL, clicks a temporary anchor, then revokes the URL after 1 s.
- **User interaction:** one click. There is no confirmation and no feedback beyond the browser's own download UI.
- **State:** none added. It reads `expenses` from context.

### Error handling and edge cases
- Empty or loading data → button disabled. ✅
- **No `try/catch` and no toast** (`page.tsx:28`). If `Blob` or `createObjectURL` throws, the click fails silently.
  The Expenses page's own export already does this properly (`try` + toast); v1 didn't copy that pattern. ⚠️
- **Side effect:** reordering the columns in the shared helper also changes the **Expenses page** export. That's
  consistent, but it's a behaviour change nobody asked for, and any user scripts that read the old column order will
  break. ⚠️

### Security
Inherited from `csv.ts`: cells starting with `= + - @ \t \r` get a `'` prefix, which stops spreadsheet formula
(CSV) injection. Quotes, commas and newlines are escaped. No new attack surface.

### Performance
O(n) sort plus serialisation on the main thread. Fine up to tens of thousands of rows. Dashboard bundle +0.4 kB
(5.33 → 5.75 kB).

### Complexity
Trivial. Cyclomatic complexity ≈ 1 in the new code.

### Extensibility and maintainability
Excellent for what it does, but there's nowhere to put more: adding a format or filters means building a v2-style
structure from scratch.

---

## 2. Version 2: Advanced local export dialog

### Files

| File | LOC | Role |
|---|---|---|
| `src/lib/export/types.ts` | 34 | `ExportFormat`, `ExportOptions`, `ExportPayload`, `FormatDefinition`, `EXPORT_COLUMNS` |
| `src/lib/export/selection.ts` | 107 | Filtering and sorting, `summarize()`, `describeSelection()`, `sanitizeFilename()`, date presets, sort labels |
| `src/lib/export/serializers.ts` | 71 | `toCSV`, `toJSON` (with metadata envelope), `toPDF` (adapter to the PDF writer) |
| `src/lib/export/pdf.ts` | 196 | **Hand-written PDF 1.4 writer** |
| `src/lib/export/index.ts` | 59 | `FORMATS` registry and `runExport()` (select → serialise → Blob → download) |
| `src/components/export/ExportDialog.tsx` | 565 | The whole UI: dialog plus 9 internal subcomponents |
| `src/components/Modal.tsx` | ±2 | Adds `size="xl"` |
| `src/app/page.tsx` | +22 | "Export data…" button and dialog mount |

**Total:** 8 files, +1,052 / −6. No new dependencies.

### Architecture
Clear split between a pure library and the UI:

```
lib/export/
  types ◀── selection ◀── serializers ◀── index (FORMATS registry, runExport)
                              │
                              └── pdf (no imports: Canvas → page ops → serialize → Uint8Array)
components/export/ExportDialog  ──uses──▶ lib/export (+ Modal, CategoryBadge, Toast)
```

- **Format registry (strategy pattern).** `FORMATS: Record<ExportFormat, FormatDefinition>`, where each entry has
  `serialize(payload) → BlobPart`, a MIME type and an extension. Adding a format means adding one entry.
- **Single options object.** `ExportOptions` (format, from, to, categories, sort, filename) is the only source of
  truth; the summary and preview are derived with `useMemo`.
- **Phase state machine:** `{configure} → {working} → {done, result}`, typed as a discriminated union.

### Key components (inside `ExportDialog.tsx`)
`FormatPicker` (radio cards), `DateRange` (presets plus validated inputs), `CategoryPicker` (toggle chips with a count
for each category within the date range), `SortPicker`, `FilenameInput` (shows the extension and the cleaned-up name),
`SummaryPanel` (count, total, date span, bar per category), `PreviewTable` (first 50 rows, sticky header),
`SuccessPanel`, `Spinner`.

### Technical approach
- **CSV:** its own serialiser (BOM, escaping, formula guard), so it no longer uses `lib/csv.ts`.
- **JSON:** `{ meta: { generatedAt, filters, recordCount, totalAmount, currency }, expenses: [...] }`.
- **PDF:** written from scratch with no library:
  - US-Letter pages, using the standard Helvetica and Helvetica-Bold fonts (WinAnsi encoding, so no font embedding);
  - an AFM width table for accurate right-alignment, and binary search to shorten long text with "...";
  - zebra rows, the table header repeated on each page, a totals row, and "Page x of y" via a second pass;
  - the cross-reference table offsets are worked out by hand. This is correct only because every character is kept
    below 256, so string length equals byte length;
  - verified with `pdfinfo` and `pdftotext` on 133 rows (4 pages).
- **Download:** the same Blob + anchor technique as v1.
- **User interaction:** a modal with options on the left and a live preview on the right; Ctrl/Cmd+Enter to export;
  validation disables the export button; then a success screen.
- **State:** local `useState` only. Derived data uses `useMemo`. No global state.

### Error handling and edge cases
| Case | Handling |
|---|---|
| Start date after end date | Inline `role="alert"` error, inputs get `aria-invalid`, export disabled ✅ |
| Filename empty or only illegal characters | Error shown; the cleaned-up name is previewed ✅ |
| Zero matching rows | Preview shows an empty state; export disabled; PDF writer also prints "No records match" ✅ |
| Serialisation throws | `try/catch` → error toast, dialog goes back to configure ✅ |
| Closing mid-export | `closeIfIdle` blocks Esc, backdrop and X while working ✅ |
| Non-Latin-1 text in PDF | Common Unicode punctuation is substituted; anything else (emoji, CJK) becomes `?` ⚠️ by design |
| **Deselecting the last category** | `ExportDialog.tsx:310–314`: removing the only selected category gives `[]`, which means "all categories", so the selection silently resets to everything. 🐞 **Bug** |

### Security
- CSV formula guard ✅. PDF literal strings escape `\ ( )` ✅. Filenames are cleaned (path separators, reserved
  characters, control characters, leading dots) ✅.
- No network, no `eval`, no `innerHTML`. Nothing new to attack.

### Performance
- `summarize()` copies an array for every expense (`selection.ts:25`:
  `map.set(c, [...(map.get(c) ?? []), e])`), which is **O(n²)**. That's harmless at hundreds of rows but becomes
  noticeable at roughly 10k or more. It also runs on every keystroke, because the filename lives in the same
  `options` object the `useMemo`s depend on. 🐢
- `selectForExport` runs twice per change (selection plus the counts for the date range).
- The keyboard shortcut effect has no dependency array (`ExportDialog.tsx:89–91`), so it re-subscribes on every
  render. Cheap but untidy.
- **Deliberate 450 ms minimum spinner time** (`MIN_WORKING_MS`) so the loading state is visible. It slows every export
  on purpose.
- PDF generation is synchronous on the main thread. Roughly fine up to a few thousand rows.
- Bundle: dashboard 5.33 → **12.1 kB** (+6.8 kB). The PDF writer is bundled even if never used.

### Complexity
Moderate. The library is small, pure and testable. `ExportDialog.tsx` at 565 lines is the hot spot: nine
subcomponents in one file. The PDF writer is the most intricate code in any branch (manual byte offsets) and has no
tests.

### Extensibility and maintainability
- ✅ The format registry makes new formats cheap, and the library has no React imports, so it can be tested in
  isolation.
- ⚠️ **Duplicated CSV logic.** `lib/csv.ts` is still used by the Expenses page, so there are now two CSV serialisers
  with slightly different formula-guard rules.
- ⚠️ The column order is fixed by `EXPORT_COLUMNS` in some places and hard-coded in `toPDF` (which uses a different
  order: Date, Category, Description, Amount).
- ⚠️ The home-made PDF writer means fixing PDF bugs ourselves and has no Unicode support. That's acceptable for v2;
  swapping in `jsPDF`/`pdf-lib` is a one-function change thanks to `toPDF`.

---

## 3. Version 3: Cloud-integrated Export Hub

### Files

| Layer | File | LOC | Role |
|---|---|---|---|
| Domain | `lib/cloud/types.ts` | 94 | Template, format, destination and period IDs; `Report`, `ExportRequest`, `ExportJob`, `Schedule`, `Connection`, `ShareRecord` |
| | `lib/cloud/templates.ts` | 237 | Period maths and 4 report builders (Monthly, Tax, Category, Ledger) → `Report` |
| | `lib/cloud/render.ts` | 140 | `Report` → CSV / TSV / JSON / Markdown / HTML, `fileName`, `sha256`, `triggerDownload` |
| | `lib/cloud/share.ts` | 60 | Encodes and decodes share links (deflate-raw + base64url in the URL fragment), expiry options |
| | `lib/cloud/schedule.ts` | 51 | `nextRun`, `isDue`, `describeCadence`, `relativeTime` |
| | `lib/cloud/destinations.ts` | 168 | Settings for each of the 9 destinations: allowed formats, OAuth scopes, pipeline step names, `simulated` flag |
| State | `context/CloudContext.tsx` | 294 | `CloudProvider`: persistence, job engine, scheduler, sync status |
| UI | `app/exports/page.tsx` | 157 | Hub page, hash-based tabs, `SyncCard` |
| | `app/share/page.tsx` | 88 | Read-only viewer for share links |
| | `components/cloud/ExportComposer.tsx` | 256 | Template → period → destination → format, live preview, routing between flows |
| | `components/cloud/Panels.tsx` | 517 | `AutomationsPanel`, `ActivityPanel`, `SharedLinksPanel`, `IntegrationsPanel` |
| | `components/cloud/{Connect,Email,Sheets,Share,Schedule}Dialog.tsx` | 91–217 each | One modal per flow |
| | `components/cloud/{JobTray,SyncPill,ReportView,primitives}.tsx` | 38–111 | Global tray, navbar pill, report renderer, tiles, badges, toggle, QR code |
| Shell | `providers.tsx`, `Navbar.tsx`, `page.tsx`, `Modal.tsx` | — | Provider and tray mount, nav link and pill, read-only header on `/share`, `size="lg"` |
| Deps | `package.json` | +1 | `qrcode-generator@^2.0.4` (MIT, no dependencies of its own, ships TS types) |

**Total:** 26 files, +3,266 / −30.

### Architecture
Three layers with a clear boundary between pure logic and React:

```
            ┌────────────────────── lib/cloud (pure TS, no React) ──────────────────────┐
 Expense[] ─▶ templates.buildReport ─▶ Report ─▶ render.{csv,json,md,html,tsv} ─▶ Blob ─▶ sha256
                                         └────▶ share.encodeShare ─▶ URL fragment
            └────────────────────────────────────────────────────────────────────────────┘
                     ▲                                                     ▲
 CloudContext: run(request) = job pipeline (stages, progress, offline wait) │ scheduler tick (30 s) ─┘
              persistence (localStorage x4), sync status, connections/shares/schedules
                     ▲
 UI: ExportComposer ─▶ {Share,Email,Sheets,Connect,Schedule}Dialog ─▶ cloud.run(...)
     Panels (read cloud state) · JobTray (activeJobs) · SyncPill (sync)
```

The key design decision is an **intermediate `Report` model**: templates produce
`{title, subtitle, highlights[], tables[], notes[]}`, and every renderer and viewer consumes that shape. So
4 templates × 4 formats need only 4 + 4 functions, not 16, and the share viewer reuses the same `ReportView` as the
in-app preview.

### Key components
- **`CloudProvider.run()`.** A job pipeline: create the job → collect records → render (real `Blob` plus SHA-256) →
  delivery steps for that destination → finish. Progress lives in `active` (in memory); finished jobs go to `history`
  (localStorage, capped at 100). Before a simulated upload step, if `!navigator.onLine` it waits for the browser's
  `online` event and then carries on.
- **Scheduler.** A `setInterval` every 30 s plus a run on mount. A schedule is due when
  `isDue = nextRun(lastRunAt ?? createdAt) <= now`, which naturally **catches up runs missed while the app was
  closed**. A `fired` set stops React's dev-mode double effects from running a schedule twice.
- **Sync status.** Works out `syncing | offline | never | pending | synced` from the active jobs, `navigator.onLine`,
  the last successful backup-type job, and how many expenses have `updatedAt` later than it.
- **Share links.** The report JSON is deflate-raw compressed (`CompressionStream`), base64url-encoded and placed in
  `/share#r=…`. The fragment never reaches a server. Measured sizes: Monthly or Category for a year ≈ 0.7 kB (QR
  version 18); Tax for a year ≈ 1.5 kB (QR version 29); full 357-row ledger ≈ 3.7 kB (too big for a QR code, and the
  UI says so).

### Technical approach
- **File generation:** string renderers → `Blob` → the same anchor download as v1 and v2. No PDF file; instead a
  self-contained, print-styled HTML report with a "Save as PDF" button that calls `window.print()`.
- **Real features:** download, share link and viewer, QR code, `navigator.share`, `mailto:`, clipboard (Markdown and
  TSV), SHA-256 fingerprints, schedules, offline wait, history.
- **Simulated features:** the OAuth consent screens, uploads to Drive, Dropbox, OneDrive, Notion and Slack, email
  delivery and the Google Sheets write. These are timed stages that make no network calls. Every one carries a
  **Demo** badge, and there's a banner across the hub.
- **User interaction:** a guided step-by-step builder, a separate modal for each destination, a background tray on
  every page, hash-based tabs (`/exports#activity`), and recipe cards.
- **State:**
  - global `CloudContext` (a `useState` per entity, a generic `useStored` hook for localStorage, refs so long-running
    jobs read the latest expenses and connections);
  - each dialog's form state stays inside that dialog;
  - discriminated unions for each dialog's phase and for the composer's current flow.

### Error handling and edge cases
| Case | Handling |
|---|---|
| Any pipeline failure | `try/catch` in `run()` → job marked `failed` with a message, error toast, `lastStatus` on the schedule ✅ |
| Destination disconnected (e.g. a schedule targeting it) | Fails with "X isn't connected. Reconnect it in Integrations." ✅ |
| Offline | Simulated steps wait for `online`, then resume ✅ |
| `CompressionStream` missing | Falls back to uncompressed (prefix `j` instead of `z`) ✅ |
| Link cut off or corrupted | Decode fails → "This link can't be opened" ✅ (tested) |
| Expired link | Viewer shows an "expired" screen ✅ |
| Too large for a QR code | Explained in the UI, no crash ✅ |
| Monthly day 29–31 | Clamped to the month's length; "last day" option ✅ (tested on Feb 28) |
| Clipboard denied | `copyText` returns `false` → error toast ✅ |
| Empty period | Action disabled with an explanation ✅ |
| **Not a secure context** (opened over `http://192.168.x.x` from another device) | `crypto.subtle` doesn't exist, so `sha256()` (`render.ts:126`) throws and **every v3 export fails**, including plain downloads. The clipboard API is also unavailable. 🐞 |
| **"Keep in sync" in Sheets** | `SheetsDialog.tsx:43` creates a **new schedule on every write** without checking for an existing one, so writing to the same sheet twice gives two duplicate daily automations. 🐞 |
| **Deleted expenses** | Sync status counts only added or edited expenses (`CloudContext.tsx:248`). A deletion after the last backup still shows "Backed up". ⚠️ |
| **localStorage quota** | `setItem` in `useStored` (`CloudContext.tsx:41`) isn't wrapped in `try/catch`. Exceeding the quota throws inside an effect. History stores full share URLs (up to ~4 kB each). ⚠️ |
| Corrupted stored JSON | `read()` falls back if parsing fails, but doesn't check the shape of the parsed data ⚠️ |
| Page reloaded mid-job | In-flight jobs disappear (only finished jobs are saved); simulated jobs aren't resumed ⚠️ |
| Scheduled **download** with no user click | Browsers may block or prompt for automatic downloads ⚠️ |

### Security
- **Share-link privacy is good by construction.** Data sits in the fragment and never reaches a server. Redaction
  happens *before* encoding, so hidden descriptions really aren't in the link.
- **Expiry is advisory only. 🔒** `expiresAt` is a plain field inside the payload, checked only by the viewer page.
  Anyone holding the link can decode it, or remove the field and re-encode it. It isn't signed or encrypted, so it must
  **never be presented as access control**. The UI's wording ("anyone with the link can view… until it expires") is
  accurate about access, but could be read as a guarantee.
- **No revocation.** Removing a link from the list only forgets it on your device. The UI says so.
- **Untrusted payload rendering.** `/share` renders data from the link through React (auto-escaped), so there's no
  XSS. But schema validation is minimal (`share.ts:46` only checks `v === 1` and that `report.tables` exists). A
  crafted link with the wrong shape will throw during render; the app's `error.tsx` catches it, but the user gets a
  generic error page.
- **HTML export:** every interpolated value goes through `esc()` (entity-encodes `& < > " '`) ✅. The one inline
  `onclick="print()"` is a fixed string.
- **CSV:** formula guard ✅, now with an exemption for signed numbers and `-` placeholders (a real bug fixed during
  testing). **Markdown:** escapes `|` but not link syntax, so a description like `[x](javascript:…)` passes through
  to Notion or Slack. Low risk, since those apps sanitise links.
- **Share links stored locally.** `localStorage` keeps full share URLs, i.e. complete copies of the data. Same trust
  boundary as the expenses themselves.
- The mock OAuth screen asks for no credentials and says so. Default account `you@example.com` (no real addresses).
- **Dependency risk:** one small, long-established, MIT package with no dependencies of its own.

### Performance
- Templates: Monthly is O(n·m), filtering the whole list for each month (and again for the previous month). Fine at
  thousands of rows. Category and Tax are O(n·c).
- **Simulated latency applies to real work too.** `run()` waits 300 ms plus 350 ms per step even for a local
  download, so a v3 download takes about 1 s against roughly 0 ms for v1. Simulated destinations take about 2–4 s.
- `buildReport` runs again on every template or period change in the composer, and `EmailDialog` renders the whole
  attachment just to show its size.
- SHA-256 hashes the entire Blob (async, native). Negligible.
- Bundle: `/exports` **14.5 kB** / 127 kB first load; `/share` 2.19 kB; dashboard shrinks to 4.69 kB because export
  code moved to its own route. `CloudProvider` and `JobTray` load on **every** page.

### Complexity
Highest by far (3.3k lines). The pure library (~750 lines) is straightforward and was tested on all four templates,
five periods and four formats, plus the share round trip and the schedule maths. The complexity is concentrated in:
- `CloudContext.run()`: async, with timers, refs and three pieces of state;
- the scheduler effect, which has to cope with re-entry and React Strict Mode;
- `Panels.tsx` at 517 lines with four unrelated panels; this should be split.

### Extensibility and maintainability
- ✅ The `Report` model plus the destination table make it cheap to add templates, formats or destinations; a
  destination is one table entry.
- ✅ The `simulated` flag sits on each destination, so swapping a mock for a real API is local: replace the
  delivery steps for that destination in `run()`.
- ⚠️ `run()` uses an `if`-chain on `dest.id` for real delivery (`download`, `link`). With real integrations this
  should become a `deliver(job, blob)` function on each destination.
- ⚠️ Turning the mocks into real integrations needs a **backend** (OAuth tokens can't safely live in the browser),
  server-side scheduling, and real email sending. Today's architecture is browser-only, so the UI layer carries over
  but the engine doesn't.
- ⚠️ No automated tests for the context and scheduler, which are the riskiest code.

---

## 4. Technical deep dive: side by side

| Concern | v1 | v2 | v3 |
|---|---|---|---|
| **Trigger** | Dashboard button | Dashboard button → modal | Dashboard / nav → `/exports` route, plus schedules |
| **Data selection** | All, newest first | Date range + presets, categories, 4 sort orders | Template × period preset (no custom range or category filter) |
| **Output model** | Rows | Rows (`Expense[]`) | `Report` (highlights + several tables + notes) |
| **Formats** | CSV | CSV, JSON, PDF (real binary) | CSV, JSON, Markdown, HTML (print → PDF), TSV clipboard |
| **PDF strategy** | — | Hand-written PDF 1.4 writer | Browser print of a styled HTML document |
| **Delivery** | Anchor download | Anchor download | Download, share link, QR, mailto, clipboard, *simulated* cloud |
| **Execution** | Synchronous, instant | Sync work + 450 ms minimum spinner | Async job pipeline with stages, offline wait, 1–4 s simulated latency |
| **State** | None | Local `useState` + `useMemo` | Global context, 4 localStorage stores, refs |
| **Persistence** | — | — | Connections, history, schedules, share links |
| **Validation** | Disabled when empty | Date range, filename, empty result | Email addresses, connection required, empty period, schedule form |
| **Feedback** | Browser download only | Spinner → success screen + toast | Tray progress, toasts, history, sync pill |
| **Accessibility** | Native button | Focus-trapped modal, `aria-pressed`, `aria-invalid`, `role=alert`, live region | As v2, plus `role=switch`, `role=tab`; tabs lack arrow-key navigation and `aria-controls` |
| **Dependencies added** | 0 | 0 | 1 (`qrcode-generator`) |
| **LOC added** | 15 | 1,052 | 3,266 |
| **Files touched** | 2 | 8 | 26 |
| **Bundle impact** | +0.4 kB dashboard | +6.8 kB dashboard | +14.5 kB new route; provider on all pages |
| **`try/catch` sites** | 0 | 2 | 14 |
| **Automated tests in repo** | ❌ | ❌ | ❌ |

### How the download works (same in all three)
`new Blob([content], {type})` → `URL.createObjectURL` → a temporary `<a download>` added to the page and clicked →
removed → `revokeObjectURL` after 1 s. This works in all modern browsers. The 1 s revoke delay is a common heuristic
for Safari.

### State-management patterns
- **v1:** stateless; reads from context.
- **v2:** a "single options object + derived memos" pattern. One phase state machine (a discriminated union) controls
  the UI mode. No global state, and it disappears when the dialog closes.
- **v3:** a "service context". `CloudProvider` acts like a client-side backend (jobs, scheduler, persistence). UI
  components are thin and call `run()`. Refs (`expensesRef`, `connRef`, `schedulesRef`) let long-running async jobs
  avoid stale closures without re-creating callbacks. `useStored` loads after mount so server-rendered markup stays
  the same.

---

## 5. Defects and risks found

| # | Ver. | Severity | Location | Issue | Suggested fix |
|---|---|---|---|---|---|
| 1 | v3 | **High** | `lib/cloud/render.ts:126` | `crypto.subtle` is missing outside secure contexts, so *all* exports fail over plain HTTP on a LAN | Make the fingerprint optional: `if (!crypto.subtle) return ""` |
| 2 | v3 | **High** (if marketed) | `lib/cloud/share.ts` | Link expiry is client-enforced and can be removed by editing the payload | Document it as a convenience, or sign/encrypt the payload (needs a key, i.e. a server) |
| 3 | v2 | Medium | `ExportDialog.tsx:310` | Deselecting the last category resets to "all" | Keep a separate `"all"` flag, or block deselecting the last one |
| 4 | v3 | Medium | `SheetsDialog.tsx:43` | Duplicate "Keep in sync" schedules | Upsert by `(destination, target)` |
| 5 | v3 | Medium | `CloudContext.tsx:41` | `localStorage.setItem` can throw (quota) inside an effect | `try/catch` + toast; trim history and share list |
| 6 | v1 | Low | `page.tsx:28` | No error handling or feedback | Wrap in `try` + toast, as the Expenses page does |
| 7 | v1 | Low | `lib/csv.ts` | Column reorder silently changes the Expenses page export | Accept and document it, or make column order a parameter |
| 8 | v2 | Low | `selection.ts:25` | O(n²) `summarize`; recomputed on every filename keystroke | `push` into arrays; split filename out of the memo dependencies |
| 9 | v2 | Low | `lib/export/serializers.ts` | Second CSV serialiser alongside `lib/csv.ts` | Have the Expenses page use `lib/export` |
| 10 | v3 | Low | `CloudContext.tsx:248` | Sync status ignores deletions | Track a "last mutation at" timestamp in `ExpenseContext` |
| 11 | v3 | Low | `share.ts:46` | Only minimal checking of untrusted share payloads | Validate the shape (or use zod) before rendering |
| 12 | v3 | Low | `CloudContext.tsx` `run()` | Artificial delay also slows real local downloads | Only add delays for `simulated` destinations |
| 13 | v2 | Info | `ExportDialog.tsx` | 450 ms minimum spinner is a deliberate UX delay | Remove, or only show the spinner after 150 ms |
| 14 | all | Info | — | No automated tests; the PDF writer, scheduler and share codec are the riskiest untested code | Add Vitest for `lib/export` and `lib/cloud` (both pure, easy to test) |

---

## 6. Assessment summary

| Criterion (1–5) | v1 | v2 | v3 |
|---|---|---|---|
| Meets its own brief | 5 | 5 | 4 (much is simulated by design) |
| Code clarity | 5 | 4 | 3 |
| Architecture / separation | 3 (n/a) | 4 | 5 |
| Robustness / error handling | 2 | 4 | 3 (broad, but bugs #1, #4, #5) |
| Security posture | 4 | 5 | 3 (expiry semantics, payload validation) |
| Performance | 5 | 4 | 3 |
| Extensibility | 2 | 4 | 5 |
| Production readiness *as shipped* | 4 | 4 | 2 (mocks need a backend) |
| Maintenance cost | Very low | Moderate | High |

### Recommendation: combine, don't pick
The three branches overlap less than they appear to. Their strongest parts compose:

1. **Use v3's `Report` model and renderers as the core** (`lib/cloud/templates.ts` + `render.ts`). It's the most
   extensible design and is already tested across every template × format combination.
2. **Add v2's selection layer and PDF writer.** Bring custom date ranges, category filters and sort orders into the
   templates (v3 only has period presets), and register v2's `toPDF` as a fifth format so users get a real `.pdf` and
   not just print-to-PDF.
3. **Keep v1's interaction as the fast path.** A one-click "Export CSV" on the dashboard, next to an "Export…" button
   that opens the full composer.
4. **Ship only v3's real features now:** share links (presented honestly as unrevocable snapshots), QR code,
   clipboard Markdown/TSV, download, history and fingerprints, and schedules that download locally. **Hold the
   simulated integrations** behind a feature flag until there's a backend for OAuth, server-side scheduling and email.
5. **Before merging,** fix defects #1–#5 and add unit tests for the pure libraries.

Roughly, step 1 + 2 + 3 means merging about 1,000 lines from `lib/cloud` and `lib/export` with a slimmed-down
composer UI. The `CloudContext` engine should only come across if automations are wanted in the first release.
