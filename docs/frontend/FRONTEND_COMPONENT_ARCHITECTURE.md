# CampusAtlas — Frontend Component Architecture

**Design language:** Ledger
**Stack:** React 19 · TypeScript · Tailwind + shadcn/Radix · TanStack Query · Zustand · React Hook Form
+ Zod · Framer Motion.
**Purpose:** the contract for every component — so engineers never guess an interaction, a prop, a
state, or an accessibility obligation.

---

## 0. Architectural conventions

- **Layering.** `primitives/` (tokens-only, no domain: Button, Field, Chip, Table, Chart) →
  `composites/` (domain-aware: SourceCard, EvidenceRail, AnswerCanvas) → `features/` (route-bound
  orchestrators: AnswerView, OpsQualityDashboard) → `app/` (App Router pages, thin).
- **Server vs client.** Pages and data-fetching wrappers are Server Components; anything with state,
  motion, or interaction is a Client Component (`"use client"`). Data comes down as serialized initial
  state and is hydrated into TanStack Query on the client for cache continuity.
- **State ownership.** *Server state* (answers, documents, metrics) → TanStack Query (the single
  source of truth for anything from the API; cache keys are stable and tenant-scoped). *Ephemeral UI
  state* (which claim is hovered, rail open) → local component state or a small Zustand store for
  cross-component coordination (e.g., the claim↔source binding bus). *Form state* → React Hook Form.
  We never duplicate server state into Zustand.
- **Events.** Components expose intent callbacks (`onVerify`, `onActivate`), not implementation. Data
  mutations go through typed TanStack `useMutation` hooks with optimistic updates + rollback where
  reversible.
- **Every component ships its full state set** (default/hover/focus/active/selected/disabled/loading/
  error/empty/skeleton — Design System §26) and a Storybook story per state.
- **Accessibility is a prop-level obligation**, not an add-on: components that render interactive
  content require the aria wiring described per-component below; reviews reject omissions.

Below, each component is specified with **Responsibilities / Props / State / Events / Composition /
Accessibility / Loading / Error / Testing / Performance.**

---

## 1. CommandBar

**Responsibilities.** The unified query/navigate/act front door (PRD §7.1). Detect intent, present
grouped results, route to Ask/Navigate/Act; never fire a destructive action directly.

**Props**
```ts
interface CommandBarProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  scope: TenantScope;                 // tenant + role → filters results & actions
  initialMode?: 'auto'|'ask'|'find'|'nav'|'act';
  onSubmitQuery: (q: string, mode: QueryMode) => void;   // routes to Ask/Find
  onNavigate: (target: NavTarget) => void;
  onRequestAction: (action: GovernedAction) => void;     // opens a confirm, never executes
}
type QueryMode = 'ask'|'find';
```

**State.** `query` (controlled), `detectedMode`, `activeIndex` (for `aria-activedescendant`), debounced
`results` (from a `useCommandSearch` query). Recents/suggestions from a small persisted store.

**Events.** `onOpenChange`, `onSubmitQuery`, `onNavigate`, `onRequestAction`; internal: keydown
(arrows/Enter/Escape/Tab), input change (re-detect mode).

**Composition.** `Dialog` (Radix) shell → `CommandInput` + `ModeIndicator` → `ResultGroup[]` →
`ResultItem` (icon+label+hint) → `Footer` (key hints). Uses `Chip` for mode.

**Accessibility.** `role="combobox"` with `aria-expanded`, `aria-controls`, `aria-activedescendant`;
listbox/option semantics; focus trapped while open, returns to origin on close; results announced
`aria-live="polite"`; the primary hint always states what Enter does.

**Loading.** Debounced (150ms); a subtle inline progress in the input, results skeleton for the group
being fetched; recents shown instantly while remote results load.

**Error.** Search failure shows an inline "couldn't search — retry" row, never an empty void; nav to a
forbidden target routes to `/forbidden` with explanation.

**Testing.** Unit: intent detection table (question/name/verb/`#`/`@`), keyboard model, Enter-never-
fires-destructive. Integration: open→type→navigate; permission scoping hides disallowed actions.
a11y: axe + keyboard-only traversal.

**Performance.** Debounce; `useDeferredValue` for results; virtualize long result groups; abort stale
requests (AbortController via Query). Mount once at RootLayout; render nothing when closed.

---

## 2. AnswerCanvas

**Responsibilities.** Render an answer as a document with **claim-level source binding** (PRD §10.3).
Parse claims, associate each with its verified sources, drive the bidirectional highlight, mark
grounding.

**Props**
```ts
interface AnswerCanvasProps {
  answer: AnswerDocument;             // claims[], each with sourceRefs[] + groundingStatus
  activeSourceId?: string | null;     // from the binding bus (hovering a source)
  onClaimFocus: (claimId: string, sourceIds: string[]) => void;
  onCopyCitation: (claimId?: string) => void;
  density: 'comfortable'|'compact';
  readOnly?: boolean;                 // shared/auditor view
}
interface Claim { id: string; text: string; sourceIds: string[]; grounding: 'supported'|'partial'|'unsupported'; }
```

**State.** `focusedClaimId` (hover/keyboard); derives the highlight. Binding coordination via the
Zustand `bindingStore` (`{focusedClaim, focusedSource}`) so EvidenceRail and Canvas stay in sync
without prop drilling.

**Events.** `onClaimFocus` (emits claim→sources to the bus), `onCopyCitation`, keyboard `[`/`]`
source-stepping moves focus claim-to-claim.

**Composition.** `article` → `ClaimSpan[]` (each a focusable span with `GroundingMarker`) +
inline `SourceChip`. Wrapped by `AnswerFrame` (title, AsOfStamp, LifecycleChip).

**Accessibility.** Each claim is a focusable element with `aria-describedby` pointing to its source
card ids → a screen-reader user can verify identically to a sighted user. Grounding status is conveyed
with text (`aria-label` "supported by 2 sources" / "not fully supported"), not colour alone. Honours
text scaling (measured column reflows, never truncates).

**Loading.** The composition state: renders `SourceCard` skeletons in the rail first, then streams
claim spans in source order (or a single cross-fade under reduced-motion). Layout reserved so no CLS.

**Error.** Generation failure surfaces an inline recoverable ErrorState above any partial content;
retained sources stay visible. An unsupported claim that survives verification is rendered with the
visible seam + an accessible warning, never hidden.

**Testing.** Unit: claim parsing, binding emit, grounding rendering, source-stepping. Snapshot: each
grounding state. a11y: describedby wiring, reduced-motion path. Integration with EvidenceRail: hover
claim ↔ source highlight.

**Performance.** Memoize claim spans (`React.memo`, stable ids); binding highlight uses CSS class
toggles + transform, no re-render of the whole article; streaming appends without reflow.

---

## 3. EvidenceRail

**Responsibilities.** Hold the answer's source cards, co-present with the answer; drive the source→
claim side of the binding; adapt to persistent panel (desktop) vs peel-up sheet (mobile).

**Props**
```ts
interface EvidenceRailProps {
  sources: SourceRef[];
  focusedClaimId?: string | null;     // highlight sources supporting this claim
  onSourceFocus: (sourceId: string, claimIds: string[]) => void;
  onOpenInContext: (sourceId: string) => void;   // opens the source @drawer route
  variant: 'panel'|'sheet';
  count: number;                      // for the mobile "Sources (n)" bar
}
```

**State.** `focusedSourceId`; open/closed (sheet variant), via `bindingStore` + local.

**Events.** `onSourceFocus` (emit source→claims to bus), `onOpenInContext`, sheet open/close.

**Composition.** `aside`/`Sheet` → `SourceCard[]` (stagger-entrance). Sheet variant behind a
`SourcesBar` (sticky, safe-area-aware).

**Accessibility.** Landmark `aria-label="Sources"`; cards are focusable and labelled; sheet is a
proper dialog with focus trap + Escape; the "Sources (n)" bar is a labelled button.

**Loading.** Card skeletons matching final card shape; staggered reveal on data.

**Error.** If a source fails to resolve, its card shows a compact "source unavailable — open document"
fallback rather than vanishing (a missing source must be visible, never silent).

**Testing.** Binding sync with Canvas; sheet focus-trap; stagger + reduced-motion. Performance:
virtualize if >~12 sources.

**Performance.** Shared-layout (Framer `layout`) for expand; memoized cards; sheet mounts lazily.

---

## 4. SourceCard

**Responsibilities.** Answer the four verification questions at a glance (document, authority, currency,
exact text — PRD §11); expand to full passage; link to source-in-context.

**Props**
```ts
interface SourceCardProps {
  source: SourceRef;                  // documentTitle, type, versionId, lifecycle, asOf, passage, matchSpan
  bound?: boolean;                    // currently linked to the focused claim
  onFocus?: () => void;
  onOpenInContext?: () => void;
  expanded?: boolean;
}
```

**State.** `expanded` (local); `bound` from parent/bus.

**Composition.** `Card` → header (title + `LifecycleChip`) → meta (`AsOfStamp` + type) → passage
(Record serif, matched span emphasised) → footer ("Open in context"). Bound state = 2px accent
left-rule.

**Accessibility.** Focusable; `aria-label` summarises "{title}, {lifecycle}, current as of {date}";
matched span marked with `<mark>` semantics; expand is a labelled `aria-expanded` control.

**Loading/Error.** Skeleton variant; unavailable-source fallback (see EvidenceRail).

**Testing.** Renders all lifecycle states; bound highlight; expand a11y. **Performance.** Pure/memo;
passage truncates with a clean expand (no layout jump).

---

## 5. ProvenanceChip / LifecycleChip

**Responsibilities.** State lifecycle (Active/Superseded/Retired/Draft) with colour **and** word **and**
icon; reveal transition history on hover.

**Props**
```ts
interface LifecycleChipProps {
  status: 'active'|'superseded'|'retired'|'draft';
  asOf?: string;                      // ISO; enables the history popover
  history?: LifecycleEvent[];
  size?: 'sm'|'md';
}
```

**Composition.** `Chip` (rectangle, `radius-sm`, status bg/fg tokens) → icon + label; hover →
`Popover` with transition history.

**Accessibility.** The word is the label (never colour alone); icon is decorative (`aria-hidden`);
popover is keyboard-reachable. Contrast verified per status in both themes.

**Testing.** All four statuses × both themes contrast; popover keyboard access. **Performance.** Trivial;
memoized.

---

## 6. AsOfStamp

**Responsibilities.** Show "current as of {date} · {status}"; flag when a newer version exists (returning-
answer staleness); offer re-ask.

**Props** `{ asOf: string; status: Lifecycle; newerAvailable?: boolean; onReask?: () => void }`.
**Composition.** Data-mono date + `Calendar` icon; amber tick + popover ("a newer version exists — re-
ask?") when `newerAvailable`. **Accessibility.** Full text label; the re-ask offer is a real button.
**Testing.** stale vs fresh; re-ask fires. **Performance.** trivial.

---

## 7. GroundingMarker

**Responsibilities.** Distinguish fully-grounded prose (quiet underline) from low-support prose (visible
amber seam); never fake confidence, never hide a seam.

**Props** `{ grounding: 'supported'|'partial'|'unsupported'; children }`.
**Composition.** wraps a claim span; supported → hairline `--color-grounded` underline; partial/
unsupported → `--color-ungrounded` underline + a small warning affordance. **Accessibility.** status in
`aria-label`, not colour alone. **Testing.** three states, contrast, SR label. **Performance.** CSS-only.

---

## 8. ShowTheWorkDrawer

**Responsibilities.** Expose retrieval plan, multi-step hops, reranking, included/excluded candidates —
verification of *process* (PRD §11). Linkable (`/answers/[id]/work`).

**Props**
```ts
interface ShowTheWorkProps {
  answerId: string;
  plan: RetrievalPlan;                // subQuestions[], hops[], graphTraversal?
  candidates: RankedCandidate[];      // included + excluded, with reranking deltas
  onOpenSource: (sourceId: string) => void;
}
```

**State.** section expand states; loaded lazily when opened. **Composition.** `Drawer` → `PlanSection`
(sub-questions), `HopList`, `GraphDiagram` (monoline node-link), `CandidateTable` (included/excluded,
Δ rerank). **Accessibility.** drawer dialog semantics; the diagram has a text/table fallback of nodes+
edges; candidate table is a proper sortable table. **Loading.** skeleton per section; fetched on open,
not with the answer (keeps the answer fast). **Error.** per-section error+retry; the answer is never
blocked by a work-drawer failure. **Testing.** lazy-load, diagram fallback, candidate deltas.
**Performance.** route-split; heavy diagram behind dynamic import; Canvas for large graphs.

---

## 9. RefusalPanel

**Responsibilities.** The dignified "no governed source" answer (PRD §17). Warm, firm, honest; offers
concrete outs.

**Props** `{ question: string; scopeExplanation: string; onBroaden: () => void; onBrowseRelated: () => void; contactOwner?: OwnerContact }`.
**Composition.** an answer-shaped surface (so it reads as a first-class response, not an error) →
statement → outs (broaden search, browse related, contact human). **Accessibility.** announced as the
answer result; actions are buttons. **Testing.** renders as answer state, actions fire.
**Performance.** trivial.

---

## 10. CitationCopy

**Responsibilities.** Copy answer (or a claim) + source title + version + as-of date, formatted to stay
verifiable outside Atlas (PRD §12). Confirm what was copied.

**Props** `{ answerId: string; claimId?: string; format?: 'plain'|'markdown'|'apa'-ish }`.
**Events.** writes clipboard; emits a success toast naming the payload. **Accessibility.** button with
descriptive label; toast is aria-live, non-focus-stealing. **Error.** clipboard-denied → fallback modal
with selectable text. **Testing.** payload shape includes provenance; fallback path. **Performance.**
trivial.

---

## 11. VersionTimeline

**Responsibilities.** A document's lifecycle history (Studio/Ops) — versions, transitions, actors, dates.
**Props** `{ documentId: string; versions: VersionSummary[]; onOpenVersion; onManageLifecycle? }`.
**Composition.** vertical timeline; each node = version + `LifecycleChip` + actor + date; legal next-
transition actions gated. **Accessibility.** ordered list semantics; each node focusable/labelled.
**Loading/Error.** skeleton nodes; load error+retry. **Testing.** ordering, gating of illegal
transitions. **Performance.** memoized nodes.

---

## 12. DiffView

**Responsibilities.** Before↔after diff for prompts/versions/dictionaries. **Props** `{ left: Versioned;
right: Versioned; mode: 'text'|'entries' }`. **Composition.** two-pane or unified diff, additions/
deletions marked with **symbol + colour** (not colour alone). **Accessibility.** changes announced with
text markers; keyboard next/prev change. **Loading/Error.** skeleton; error+retry. **Testing.** add/
remove/modify rendering, large-diff virtualization. **Performance.** memoized line diff; virtualize long
diffs.

---

## 13. DataTable (primitive)

**Responsibilities.** The dense, sortable, keyboard-navigable, virtualized, responsive-reshaping table
standard for Operations. Enforces a11y so no admin table can ship non-compliant.

**Props**
```ts
interface DataTableProps<T> {
  columns: ColumnDef<T>[];            // includes align, sortable, render, priority (for responsive)
  data: T[];
  sort?: SortState; onSortChange?: (s: SortState) => void;
  selection?: 'none'|'single'|'multi'; onSelectionChange?: (ids: string[]) => void;
  rowActions?: (row: T) => ActionItem[];   // → context menu / overflow / actions sheet
  batchActions?: BatchAction[];
  loading?: boolean; error?: unknown; onRetry?: () => void;
  emptyState?: React.ReactNode;
  virtualized?: boolean;              // auto true >50 rows
  density?: 'comfortable'|'compact';
  getRowId: (row: T) => string;
}
```

**State.** internal virtualization window; selection set; hover row. Sort/filter usually lifted to URL.
**Events.** sort, selection, row action, batch action, retry. **Composition.** `table` semantics →
sticky header → virtualized rows → `BatchActionBar` (rises on selection) → responsive `CardList`
fallback below `lg`. **Accessibility.** `aria-sort` per sortable header; row selection announced; full
keyboard nav (arrows/space/enter); actions reachable without hover; focus visible.
**Loading.** row skeletons; sort/filter dims-and-updates in place (never blanks). **Error.** in-region
error with retry; partial-failure batch reports per-row outcome. **Testing.** sort a11y, keyboard nav,
virtualization correctness, responsive reshape, batch partial-failure. **Performance.** virtualize
(>50), server pagination for large sets, memoized cells, stable row ids, no per-keystroke re-render.

---

## 14. MetricTile / BulletKPI

**Responsibilities.** Compact KPI with **always-visible text value**, target marker, delta, and optional
qualitative bands labelled by threshold (never colour alone). **Props** `{ label; value; unit?; target?;
bands?; delta?; trend?: Sparkline }`. **Composition.** micro-label + mono value + delta(icon+text+colour)
+ optional bullet track with target marker. **Accessibility.** value and target as text; bands labelled;
`aria-label` summarises "grounding coverage 96%, target 95%, up 2 points". **Loading/Error.** skeleton;
"—" with reason on no data. **Testing.** value-as-text invariant, target rendering, delta signs.
**Performance.** trivial; sparkline memoized.

---

## 15. Chart (primitive: TimeSeries / Anomaly / Bar / NodeLink)

**Responsibilities.** Standard-compliant charts (Design System §12): legend, keyboard+hover tooltip,
axis labels/units, **data-table fallback**, aria summary, skeleton, empty, error, responsive reshape,
reduced-motion. No chart ships without these.

**Props**
```ts
interface ChartProps {
  kind: 'line'|'anomaly'|'bar'|'stacked-bar'|'histogram'|'nodelink';
  series: Series[]; xAxis: AxisSpec; yAxis: AxisSpec;
  target?: number; anomalies?: AnomalyMarker[];
  summary: string;                    // required aria/text insight
  loading?: boolean; error?: unknown; onRetry?: () => void;
  onExport?: (fmt: 'csv'|'png') => void;
}
```

**Composition.** `Chart` shell (Recharts base) → `Legend` (interactive toggle) → plot (series with
distinct dash/shape, not colour alone) → `Tooltip` (hover+focus) → `DataTableFallback` (toggle) →
skeleton/empty/error overlays. **Accessibility.** focusable data points, keyboard tooltip, aria summary,
table fallback, anomalies by shape+annotation. **Loading.** shimmer, never an empty axis frame.
**Error.** message+retry, never a broken frame. **Testing.** table fallback parity, keyboard tooltip,
reduced-motion immediate-render, responsive tick reduction. **Performance.** SVG <1000 pts; Canvas +
downsample beyond; memoized scales; export off-main-thread.

---

## 16. AuditEntry

**Responsibilities.** Render an append-only record row; expand to before/after state, request/trace id.
**Props** `{ entry: AuditRecord; expanded?: boolean; onCopyId }`. **Composition.** row (actor, action,
resource, time) → expand → `DiffView`(before/after) + ids in Data mono. **Accessibility.** expand
control labelled; ids copyable via button. **No mutate affordances** (evidentiary). **Testing.**
before/after rendering, no-mutate invariant. **Performance.** virtualized in the audit table; lazy
before/after fetch.

---

## 17. ConfirmDialog / DestructiveConfirm

**Responsibilities.** Reversible confirmation (ConfirmDialog) vs. irreversible ceremony
(DestructiveConfirm: typed object-name gate, danger styling, "cannot be undone").

**Props**
```ts
interface DestructiveConfirmProps {
  title: string; consequence: string;   // what is lost
  confirmPhrase: string;                 // exact text the user must type
  onConfirm: () => Promise<void>;
  onCancel: () => void;
}
```

**State.** typed-phrase match arms the confirm button; submitting/success/error. **Accessibility.**
focus-trapped dialog; primary/secondary separated; danger button labelled; Escape cancels; error
announced. **Loading.** confirm shows loading, disabled during request. **Error.** recoverable error in-
dialog; the target is untouched on failure. **Testing.** arm-on-exact-match, no double-Enter fire,
failure leaves state intact. **Performance.** trivial.

---

## 18. FeedbackControl / FeedbackDialog

**Responsibilities.** Report an answer bound to its source version(s) with a typed complaint category +
optional comment (PRD §27). **Props** `{ answerId; sourceVersionIds: string[]; onSubmit }`.
**Composition.** trigger on every answer → `Dialog` with category radios + comment `Field`.
**Accessibility.** labelled radios, error announced, focus managed. **Loading/Error.** submit loading;
recoverable error keeps the draft. **Testing.** binding payload includes answer+source versions.
**Performance.** trivial; mutation with optimistic "reported" state.

---

## 19. Toast / UndoToast

**Responsibilities.** Non-focus-stealing feedback; undoable for reversible actions (PRD §23).
**Props** `{ message; variant; action?: { label; onAction }; duration?: number }`. **Accessibility.**
`aria-live="polite"` (assertive only for errors), never steals focus, action keyboard-reachable, auto-
dismiss 3–5s (longer with an undo). **Testing.** aria-live, undo fires within window, no focus theft.
**Performance.** single toaster at root; queue capped.

---

## 20. Field (form primitive)

**Responsibilities.** Bind label + control + helper + error with correct aria wiring so no engineer can
forget a11y. **Props** `{ label; required?; helper?; error?; children; readOnly? }` + RHF register.
**Composition.** `label[for]` + control + helper (`aria-describedby`) + error (`role="alert"`,
`aria-describedby`). **Accessibility.** the whole point: visible label, described-by helper/error, first-
invalid focus on submit handled by the parent form. **Testing.** aria wiring, error announce, blur-
validation. **Performance.** trivial.

---

## 21. Button

**Responsibilities.** The single interactive action primitive; variants map to hierarchy (one primary per
view). **Props** `{ variant: 'primary'|'secondary'|'ghost'|'danger'; size; loading?; disabled?; iconLeft?;
iconRight?; ... }`. **State.** default/hover/focus/active/loading/disabled. **Accessibility.** real
`button`; loading sets `aria-busy` + disables; icon-only requires `aria-label` + ≥44px hit; focus ring.
**Loading.** spinner replaces label width-stably (no bounds shift). **Testing.** each variant/state,
loading disables, a11y label enforcement. **Performance.** trivial; press uses transform scale.

---

## 22. Chip / Badge, Menu, Popover, Drawer, Sheet, Tabs (shadcn/Radix bases)

Each is a shadcn/Radix behavioural base **restyled to Ledger tokens** (Design System §29):
- **Chip/Badge** — rectangle `radius-sm`, status tokens, label+optional icon; never pill for status.
- **Menu/ContextMenu** — Radix; permission-filtered items, destructive grouped last, full keyboard,
  touch overflow fallback.
- **Popover/Tooltip** — transient, dismiss on outside/Escape, keyboard-reachable tooltip content.
- **Drawer/Sheet** — `e3`, slide-from-trigger, focus-trap, Escape/overlay/close, scrim 40–50%; Sheet is
  the mobile variant with safe-area padding.
- **Tabs** — used sparingly (Ops sub-sections); `aria` tab semantics, arrow-key nav.

Each inherits the universal obligations: full state set, reduced-motion, focus visibility, both themes,
touch targets. None ship with stock shadcn styling.

---

## 23. Feature-level orchestrators (composition examples)

- **AnswerView** (`/answers/[id]`) — composes `AnswerFrame` + `AnswerCanvas` + `EvidenceRail`, wires the
  `bindingStore`, mounts the `@drawer` slots (work/source), owns the answer Query + follow-up mutation,
  and the line-of-inquiry strip. Handles composing/grounded/partial/refusal/stale/error states.
- **OpsQualityDashboard** (`/ops/quality`) — composes `MetricTile[]` + `Chart[]` + eval-run sparkline;
  each metric from a Query with its own loading/empty/error; a page-level skeleton then independent
  hydration (no all-or-nothing block).
- **DocumentAdmin** (`/ops/corpus/documents/[id]`) — `VersionTimeline` + lifecycle actions
  (Confirm/DestructiveConfirm) + reindex (job enqueue) + `AuditEntry` list, all governed and audited.
- **StudioVersionFlow** — uploader → draft → `PreviewSandbox` ("what will Atlas say?") → lifecycle
  publish; the preview runs the real pipeline against an unpublished version via a dedicated Query.

---

## 24. Cross-cutting testing strategy

- **Unit** (Vitest + Testing Library): logic and rendering per component × per state; intent detection,
  claim parsing, lifecycle gating, chart table-fallback parity, destructive-confirm arming.
- **Accessibility** (axe + keyboard-only + SR smoke): every interactive component; the claim↔source
  describedby wiring; chart summaries; toast aria-live; focus management on overlays/route change.
- **Integration** (Testing Library + MSW mocking the API): the binding sync (Canvas↔Rail), the publish
  flow, the quality-patrol flow, batch partial-failure, offline read.
- **E2E** (Playwright): the five journey maps (PRD §5), across viewports (375/768/1280), light+dark,
  reduced-motion; deep-link reproduction; permission-boundary rendering per role.
- **Visual regression** (Playwright/Chromatic): each component's state matrix in both themes.
- **Contract**: Zod schemas validate API responses at the boundary; type-level tests keep prop
  contracts honest. Coverage target mirrors the backend's rigor.

---

## 25. Cross-cutting performance strategy

- **Rendering:** Server Components for pages/data-fetch; client islands only where interactive. Route-
  level code splitting; dynamic import for heavy, rarely-first-paint pieces (ShowTheWork diagram, charts,
  DiffView). (perf: bundle-splitting, lazy-loading.)
- **Data:** TanStack Query with tenant-scoped keys, `staleTime` tuned per resource, prefetch on intent
  (hovering a history item prefetches the answer), optimistic mutations with rollback for reversible
  actions, persisted cache for offline read.
- **Perceived speed:** skeletons past 300ms, sources-first composition, optimistic navigation between
  cached answers, no layout shift (reserve space; transform/opacity only). (perf: content-jumping, CLS.)
- **Lists/charts:** virtualize >50 rows; downsample >1000 points; debounce/throttle high-frequency
  input; keep per-frame work <16ms; move diffing/export off the main thread.
- **Assets:** subset+preload the two critical fonts; monoline SVG illustrations (tiny, themeable); no
  raster imagery in core; `loading="lazy"` for any below-fold media. (perf: font-preload,
  image-optimization.)
- **Motion:** transform/opacity only, interruptible, reduced-motion gated — motion never costs a reflow.
