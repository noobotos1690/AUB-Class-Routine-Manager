# Reference Repo Audit — 9 GitHub repos (metadata only, no code copied)

Metadata pulled from GitHub REST API (`/repos/{owner}/{repo}`) plus raw README/LICENSE on 2026-11-03. Star counts are as reported by the API at fetch time (not independently verified). All 9: **not archived**, all pushed within the last ~6 days → all actively maintained.

| # | Repo | License (SPDX) | Stack | Stars | Last push | Relevance |
|---|------|----------------|-------|-------|-----------|-----------|
| 1 | morluto/rea | MIT | TypeScript / Node MCP server + CLI | 425,382 | 2026-11-03 | None |
| 2 | DietrichGebert/ponytail | MIT | JavaScript (agent skill) | 183,363 | 2026-10-29 | Low |
| 3 | nutlope/hallmark | MIT | CSS/JS + Node 18 scripts | 46,544 | 2026-11-03 | **High** |
| 4 | blader/humanizer | MIT | Python (agent skill) | 64,231 | 2026-10-28 | Low |
| 5 | onyx-dot-app/onyx | MIT outside `ee/`; `ee/` = Onyx Enterprise License (GitHub: NOASSERTION) | Python backend + Next.js/TS web | 33,178 | 2026-11-03 | Medium |
| 6 | pbakaus/impeccable | Apache-2.0 | Rust CLI + JS/agent skill | 101,125 | 2026-11-02 | **High** |
| 7 | nextlevelbuilder/ui-ux-pro-max-skill | MIT | Python 3 + local CSV datasets | 144,597 | 2026-11-02 | Medium |
| 8 | mvanhorn/last30days-skill | MIT | Python (agent skill) | 66,431 | 2026-11-01 | None |
| 9 | D4Vinci/Scrapling | BSD-3-Clause | Python (Playwright/httpx) | 93,810 | 2026-11-02 | Low |

## Per-repo notes (purpose + what is actually borrowable)

- **morluto/rea** — MCP server/agent skill for reverse-engineering binaries, Electron/JS, .NET and websites. **Not relevant**: it is a REA toolchain, not UI or app architecture. Only distant lesson: schema-first, structured tool contracts with evidence attached.
- **DietrichGebert/ponytail** — "lazy senior dev" agent skill: write the minimum that works, reuse what the repo already has (their date-picker example: 10 lines reusing an existing `Input` vs 335 hand-rolled). Borrowable rule: **check Kivy's built-in widgets before writing a custom one**; never cut validation, a11y or error handling to save lines.
- **nutlope/hallmark** — Anti-"AI-slop" design skill: 50 themes, tiered gates (Floor = contrast/focus/reduced-motion/broken mobile; Reflex = defaults; Finish = craft), "built from the job" (a booking page books; the action sits where the category expects it, and the page ends on it), plus `sloplint --kept` which fails a redesign if any link/field/handler/heading disappeared.
- **blader/humanizer** — Rewrites AI-sounding prose (26 patterns: "not X but Y", one-line closers, staged run-ups). Not UI, but its pattern list is directly usable as a **microcopy lint** for labels, empty states and confirmations.
- **onyx-dot-app/onyx** — Self-hosted Python + Next.js "context layer"/AI chat with 50+ connectors, agentic RAG, artifacts, deep research. Relevant bits: **connector/ingestion model** (bring your own source → index → surfaced in the UI), settings IA behind a persistent sidebar, and job/artifact status in the UI. Enterprise code is walled in `ee/`; treat as MIT for reading only.
- **pbakaus/impeccable** — Design vocabulary + reviewer for coding agents: `critique` (scored against usability heuristics, fixes ranked), `audit` (accessibility/performance/theming/responsive, findings ranked **P0–P3**), 62 deterministic slop rules, `PRODUCT.md`/`DESIGN.md` context files, commands like `onboard` (first-run/empty states) and `harden` (errors, overflow, i18n). The most directly transferable process in this list.
- **nextlevelbuilder/ui-ux-pro-max-skill** — Searchable *local* design database: 79 styles, 192 reasoning rules, 192 product palettes, 74 font pairings, 119 UX guidelines, 25 chart types, 22 stacks; emits a token-based design system. Offline/CSV-driven (a plus for a desktop app). Most data is web-framework flavored, so use the reasoning profiles + palette/font pairings, not the stack code.
- **mvanhorn/last30days-skill** — Agent research skill over Reddit/X/YouTube/HN/Polymarket. **Plainly irrelevant** to a class-routine manager.
- **D4Vinci/Scrapling** — Python scraping framework (adaptive element tracking, CSS/XPath, sessions, Playwright/stealth fetchers, spiders, MCP). Only relevant if we import schedules from a university portal; the useful idea is **adaptive selectors + re-confirm on change**, which maps to forgiving CSV/HTML import with a mapping-confirmation step.

## What we will actually adopt (8 decisions)

1. **Dashboard hierarchy = "next class" first.** One hero card (current/next class: course, room, time-left), then today's list, then the week grid. Every screen ends on its single primary action (Hallmark's "built from the job").
2. **Contrast/spacing floor as tokens, not taste.** Semantic tokens (bg/surface/text/muted/accent/danger) with AA-checked pairs, one accent color, light+dark parity, 4-based spacing and a 4-step type scale in `docs/design-tokens.md`.
3. **Severity-ranked ship checklist.** Port impeccable's P0–P3 model: P0 = data loss on save, contrast failure, keyboard trap, unhandled empty list; P1 = missing loading/error state; P2/P3 = polish. Gate releases on P0 only.
4. **Form validation contract.** Inline field errors on blur (not per-keystroke), top-of-form summary listing all failing fields, submit always enabled and explaining failures on press; never clear user input on error.
5. **Destructive actions need a named confirmation dialog** ("Delete CS 101? 3 weekly slots will also be removed. [Cancel] [Delete]"), with the destructive button visually distinct and never the default/focused action.
6. **Real empty and first-run states.** Each of Courses / Slots / Timetable gets a one-line explanation + single primary button, plus a "load sample term" path so the app is never an empty frame on first launch (Hallmark flags "a page of empty frames" as a machine-made tell; impeccable's `onboard`).
7. **Terse microcopy, borrowed from Humanizer.** Labels ≤3 words, no "Let's dive in"/"At its core"/one-line closers, errors state cause + fix + next step. Apply to empty states, toasts and dialogs.
8. **Export/import UX with explicit scope and outcome.** One Export dialog: format (CSV / ICS / PDF), scope (current week vs whole term), live count ("42 classes · 6 courses"), then a success state with "Open folder". Import mirrors this: parse → show detected columns → user confirms mapping → show what will be added before committing.

**Explicitly not adopted:** rea (reverse engineering), last30days (social research), onyx's RAG stack, and ponytail's minimalism as doctrine — only its widget-reuse rule.
