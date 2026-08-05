# CampusAtlas — Frontend Information Architecture

**Design language:** Ledger
**Scope:** Every route, nested route, overlay, drawer, panel, context menu, navigation flow,
breadcrumb, permission boundary, role, and state transition in the Next.js 15 App Router.
**Convention:** Routes are App Router segments. `[param]` = dynamic. `(group)` = route group (no URL
segment). Overlays that must be linkable use **intercepting/parallel routes** (`@modal`, `(.)`), so a
modal is a real URL that survives refresh and share.

---

## 1. Roles & permission model

All IA is gated by role **and** tenant. Roles are hierarchical in capability but scoped by tenant —
holding a role never crosses a tenant boundary.

| Role | Surface access | Can |
|---|---|---|
| **Anonymous** | Atlas (public tenant only) | Ask/Find within the public corpus; verify; no history persistence beyond the session; no Studio/Operations |
| **Member** (student) | Atlas | Everything Anonymous can, plus persistent History, Collections, Feedback submission, account/preferences |
| **Author** (faculty/content owner) | Atlas + Studio | Member, plus manage *their* documents/versions, preview, publish/supersede/retire within their governance scope |
| **Operator** (registrar/platform admin) | Atlas + Studio + Operations | Author (across scope), plus corpus, prompts, dictionary, evaluation, observability, feedback triage, jobs, feature flags, tenancy (read/manage per grant), audit (read) |
| **Auditor** (compliance) | Atlas (read) + Operations→Audit (read) | Reconstruct historical answers; read audit and provenance; export; **no mutation anywhere** |
| **Owner** (tenant owner) | All | Operator, plus tenant settings, role assignment, feature-flag control, destructive corpus actions |

**Permission boundaries are enforced twice:** the server is the authority (every API call is
authorised regardless of what the UI rendered), and the client renders honestly (it never shows a
control the current role can't use — a disabled/absent control, with an explanation where absence
would confuse; PRD §26). A role change mid-session re-derives the rendered IA on the next navigation
and explains any newly-removed capability rather than 403-ing silently.

---

## 2. Top-level route map

```
/                              → redirect to /ask (authed) or /welcome (anon, per tenant policy)
/welcome                       → public landing for anonymous tenants (scope + sign-in)
/auth
  /auth/sign-in
  /auth/sign-out
  /auth/select-space           → tenant/space chooser (multi-tenant members)
  /auth/session-expired        → gentle re-auth, preserves return path

(atlas)                        → the reading surface (Member+, or Anonymous on public tenant)
  /ask                         → Ask/Home (focused query bar, recents, collections)
  /answers/[answerId]          → Answer view (three-column reading layout)
    /answers/[answerId]/work       → show-the-work (parallel @drawer route)
    /answers/[answerId]/source/[sourceId] → source-in-context (parallel @drawer route)
  /find                        → Find (list-mode search results, filterable)
  /documents/[documentId]      → Document view (full governed document)
    /documents/[documentId]/versions/[versionId] → a specific version (read)
  /collections                 → Collections index
  /collections/[collectionId]  → a collection
  /history                     → the user's answer history
  /account                     → preferences, theme, density, privacy controls, data export

(studio)                       → authoring/governance (Author+)
  /studio                      → document workspace (owner's documents + lineage)
  /studio/documents/[documentId]        → document detail + version timeline
  /studio/documents/[documentId]/new-version → version uploader/editor
  /studio/documents/[documentId]/preview/[versionId] → "what will Atlas say?" sandbox
  /studio/queue                → this author's pending transitions

(operations)                   → platform console (Operator+, Auditor→audit only)
  /ops                         → console home (health summary, quick links)
  /ops/corpus                  → corpus overview & analytics
  /ops/corpus/documents        → all documents (dense table)
  /ops/corpus/documents/[id]   → document admin detail
  /ops/governance              → governance queue (all pending transitions)
  /ops/quality                 → AI-quality dashboard
  /ops/quality/evaluation      → evaluation runs index
  /ops/quality/evaluation/[runId] → a run's report
  /ops/quality/observability   → observability (traffic, latency, cost, alerts, traces)
  /ops/quality/feedback        → feedback triage queue
  /ops/quality/feedback/[id]   → a feedback item (bound to its answer + source version)
  /ops/prompts                 → prompt versions (list)
  /ops/prompts/[name]          → a prompt's version lineage + diff/activate/rollback
  /ops/dictionary              → dictionary versions (by kind)
  /ops/dictionary/[kind]       → a dictionary kind's lineage + import/export
  /ops/jobs                    → background jobs + schedules
  /ops/flags                   → feature flags (per tenant)
  /ops/tenancy                 → spaces/tenants, membership, roles (Owner)
  /ops/audit                   → the audit record (Auditor + Operator read)
  /ops/settings                → tenant settings, secrets (write-only/masked), branding (Owner)

/error, /not-found, /forbidden, /offline   → status surfaces
```

Route groups `(atlas)`, `(studio)`, `(operations)` carry each surface's own layout (chrome, nav,
theme defaults) and a segment-level guard that redirects on insufficient role before any data loads.

---

## 3. Layouts (App Router `layout.tsx` nesting)

```
RootLayout                     — providers (Query, theme, tenant, motion, toaster), fonts, command bar mount
 ├─ (atlas)/layout             — reading chrome: slim nav rail (Collections/History) + query bar
 ├─ (studio)/layout            — authoring chrome: workspace nav + breadcrumbs
 └─ (operations)/layout        — console chrome: persistent sidebar (Corpus/Governance/Quality/Platform/Record) + breadcrumbs
```

The command bar and toaster live at RootLayout so they're summonable from any surface. Surface switch
(Atlas ↔ Studio ↔ Operations) happens through the command bar and an explicit switcher in the chrome —
never an ambient tab that blurs the boundary (PRD §6.1).

---

## 4. Every page, with purpose, states & permissions

For each page: **P** = purpose, **Roles**, **Key states**, **Empty/Loading/Error**.

### 4.1 `/welcome`
- **P:** anonymous entry for public tenants — states the scope ("You're viewing the public record of
  {Institution}") and offers sign-in.
- **Roles:** Anonymous. **States:** default; tenant-not-public → redirect to sign-in.
- **Empty/Loading/Error:** n/a / branded skeleton / tenant-resolve error.

### 4.2 `/ask` (Home)
- **P:** shortest path from question to verified answer; the front door.
- **Roles:** Member+ (Anonymous on public tenant, without persisted history).
- **States:** empty-first-run (example questions from the tenant corpus); returning (recent answers +
  collections); composing (after submit, transitions to `/answers/[id]`); offline (generation disabled,
  cached answers readable).
- **Empty/Loading/Error:** example-question empty state / focused-bar skeleton / corpus-unavailable
  banner with retry.

### 4.3 `/answers/[answerId]`
- **P:** present an answer as a verifiable document (three-column reading layout).
- **Roles:** owner of the answer (Member) or anyone with a share grant; Auditor for historical
  reconstruction (read).
- **States:** composing (sources land → prose assembles); grounded (all claims supported); partial
  (some claims flagged ungrounded, seam shown); refusal (no governed source → RefusalPanel); stale (a
  cited version has since been superseded → as-of amber tick + "re-ask" offer); shared (read view for
  a non-owner).
- **Empty/Loading/Error:** refusal *is* the "empty" answer / composition state / generation-failure
  state that preserves any sources already found + retry.

### 4.4 `/find`
- **P:** browse primary sources directly (retrieval without generation).
- **Roles:** Member+.
- **States:** default results (provenance on every row); filtered (type/department/lifecycle/temporal);
  temporal ("as it stood on…"); no-results (suggestions + "may be outside the governed corpus").
- **Empty/Loading/Error:** helpful no-results / row skeletons / retrieval-error + retry.

### 4.5 `/documents/[documentId]` & `/…/versions/[versionId]`
- **P:** read the whole governed document / a specific historical version.
- **Roles:** Member+ (active versions); Author/Operator/Auditor (any version, per scope).
- **States:** active; viewing-superseded (amber chip + "a newer version is active" banner); retired
  (retired chip + "no longer in force" banner, still readable for the record).
- **Empty/Loading/Error:** n/a / document skeleton / not-found or forbidden.

### 4.6 `/collections` & `/collections/[collectionId]`
- **P:** curate and reuse bundles of institutional truth.
- **Roles:** Member+ (owner); shared collections readable by grantees.
- **States:** empty (explains collections + create CTA); populated; shared (scope shown).
- **Empty/Loading/Error:** teaching empty state / card skeletons / load error.

### 4.7 `/history`
- **P:** return to durable past answers.
- **Roles:** Member+ (self only).
- **States:** empty; populated (grouped by date); an item may be stale (currency tick).

### 4.8 `/account`
- **P:** preferences (theme, density, motion), privacy controls (what's remembered, export, delete),
  visible data.
- **Roles:** Member+.
- **States:** default; export-in-progress; delete-confirmation (DestructiveConfirm).

### 4.9 Studio pages
- **`/studio`** — P: an author's documents + lineage. Roles: Author+. States: empty (no owned docs),
  populated.
- **`/studio/documents/[id]`** — P: document detail + version timeline + impact panel ("what is Atlas
  saying about this"). States: has-draft, all-published, has-superseded.
- **`/studio/documents/[id]/new-version`** — P: create a version (uploads land as **draft**). States:
  editing, uploading, validating, draft-created.
- **`/studio/documents/[id]/preview/[versionId]`** — P: run the real pipeline against an unpublished
  version. States: previewing, preview-result, preview-refusal.
- **`/studio/queue`** — P: this author's pending transitions.

### 4.10 Operations pages
Each is a dense, evidentiary console page (Operator+, Auditor read-only where noted).
- **`/ops`** — health summary + quick links (readiness, active alerts count, corpus size, last eval).
- **`/ops/corpus`** — analytics (counts, embedding coverage, language mix, lifecycle distribution as
  charts + tables).
- **`/ops/corpus/documents[/id]`** — all-documents table; admin document detail (reindex, lifecycle).
- **`/ops/governance`** — the platform-wide pending-transition queue.
- **`/ops/quality`** — AI-quality dashboard (grounding coverage, refusal rate, citation-verify pass,
  hallucination rate, eval-run sparkline).
- **`/ops/quality/evaluation[/runId]`** — runs index; a run's full report (per-stage, gate pass/fail).
- **`/ops/quality/observability`** — traffic/latency/error/cost time-series, alerts, traces.
- **`/ops/quality/feedback[/id]`** — triage queue; an item bound to its reproducing answer + source
  version, resolvable with an audited outcome.
- **`/ops/prompts[/name]`** — versioned prompts; lineage, diff, activate (single-active), rollback.
- **`/ops/dictionary[/kind]`** — versioned dictionaries; lineage, import/export, activate.
- **`/ops/jobs`** — job status + schedules (create/enable/disable/delete).
- **`/ops/flags`** — per-tenant feature flags (toggle, explanation, audited).
- **`/ops/tenancy`** — spaces, membership, roles (Owner).
- **`/ops/audit`** — the append-only record; filter, expand before/after, export (Operator + Auditor).
- **`/ops/settings`** — tenant settings, masked secrets, branding (Owner).

### 4.11 Status surfaces
- **`/forbidden` (403):** explains *why* (tenant/role/flag) with a path back — never a silent hide.
- **`/not-found` (404):** calm, branded, path back.
- **`/error` (500):** calm; in Operations includes a correlation/trace id to quote to support.
- **`/offline`:** honest degraded mode (read cached; no new asks).

---

## 5. Overlays — modals, drawers, sheets, popovers

Overlays that carry linkable state use parallel/intercepting routes (survive refresh & share); purely
transient ones are local UI state.

### 5.1 Drawers (linkable via parallel routes)
- **Show-the-work** `@drawer` at `/answers/[id]/work` — retrieval plan, hops, reranking,
  included/excluded candidates.
- **Source-in-context** `@drawer` at `/answers/[id]/source/[sourceId]` — the supporting passage in its
  document, matched span anchored, lifecycle + as-of.
- **Version timeline** (Studio/Ops) — a document's lifecycle history with transitions and actors.
- **Audit-entry detail** (Ops) — an entry's before/after state, request/trace id.
- **Diff view** (Ops) — prompt/version/dictionary before↔after diff (can widen to 640px).

### 5.2 Modals / dialogs (transient, some linkable)
- **CommandBar** overlay (global; not routed — ephemeral by nature).
- **ConfirmDialog** — reversible actions (publish, activate, enqueue job).
- **DestructiveConfirm** — irreversible actions (retire policy, delete corpus/document, hard-delete);
  typed confirmation.
- **Keyboard-help** overlay (`?`).
- **Share dialog** — scope-explicit sharing of an answer/collection.
- **Feedback dialog** — categorized report bound to the current answer + source version.
- **Session-expired** modal — gentle re-auth preserving place.
- **Copy-as-citation** — not a modal; an inline action with a confirmation toast.

### 5.3 Sheets (mobile)
- **Evidence Rail sheet** — peel-up source list behind the "Sources (n)" bar.
- **Filters sheet** — Find/table filters on mobile.
- **Actions sheet** — the touch equivalent of a row context menu.

### 5.4 Popovers / floating panels (transient)
- **LifecycleChip history** popover ("Active since…; supersedes v2…").
- **Metric-definition** popover (what "grounding coverage" means).
- **AsOfStamp** popover ("a newer version exists — re-ask?").
- **Command-bar mode hint** (inline, not a popover).
- **User/account** menu (chrome).
- **Notification** panel (currency alerts — future).

---

## 6. Context menus

Context menus are permission-filtered mirrors of an object's actions; on touch they surface via an
overflow (`⋯`) control.

- **Answer** (in History/Collections): Open, Copy-as-citation, Add to collection, Share, Report,
  Re-ask (if stale).
- **Source card:** Open in context, Open full document, Copy citation, Report source.
- **Ops document row:** Open, Reindex, View versions, Manage lifecycle (submenu: publish/supersede/
  retire — each gated + confirmed), View audit.
- **Prompt version row:** View, Diff against active, Activate, Rollback-to-this.
- **Dictionary row:** View, Export, Activate.
- **Job row:** View, Re-run, Disable schedule, Delete schedule (DestructiveConfirm).
- **Feedback row:** Open reproducing answer, Assign, Resolve (with outcome), Escalate.
- **Audit row:** Expand, Copy id, Export entry — **no mutate options** (append-only record).

Destructive items are always grouped last and in danger colour (`destructive-nav-separation`).

---

## 7. Navigation flows (primary)

### 7.1 Ask → Verify → Carry (Member)
`/ask` → submit → `/answers/[id]` (composing → grounded) → hover claim (bind to source) → open
`@drawer source` (verify in context) → back → Copy-as-citation (toast) → optionally Add to collection.
Back at any point returns with scroll/selection preserved (`state-preservation`).

### 7.2 Skeptic's deep dive (Member/Researcher)
`/answers/[id]` → `s` → `@drawer work` (retrieval plan, hops) → open an excluded candidate → return →
Report via Feedback dialog (bound to answer+source) → toast confirms routing.

### 7.3 Publish a policy (Author)
`/studio` → `/studio/documents/[id]` → `new-version` (upload → draft) → `preview/[versionId]` ("what
will Atlas say?") → back → Manage lifecycle → **ConfirmDialog** publish → transition draft→active
(prior→superseded) → audit toast → impact panel updates.

### 7.4 Quality patrol (Operator)
`/ops/quality` (spot regression) → `/ops/quality/evaluation/[runId]` (confirm) → `/ops/prompts/[name]`
→ Diff → Rollback (**ConfirmDialog**, audited) → enqueue re-eval (`/ops/jobs`) → return to `/ops/quality`
to confirm recovery. Then `/ops/quality/feedback` triage.

### 7.5 Reconstruct (Auditor)
`/ops/audit` (filter by date/actor/resource) → expand entry (before/after) → follow to the
answer/version as it stood → export provenance. Read-only throughout; no mutate affordances rendered.

### 7.6 Surface switch
Command bar → "Go to Operations" (permission-checked) → `/ops`. Or the chrome switcher. Switching
tenants goes through `/auth/select-space` and re-scopes everything.

---

## 8. Breadcrumbs

- **Atlas:** flat; no breadcrumbs. A back affordance + History suffice (you don't nest into answers).
- **Studio:** `Studio / {Document title} / {Version}` — appears at the version level (3 deep).
- **Operations:** `Ops / {Section} / {Object}` — appears from the object level, e.g.,
  `Ops / Prompts / answer-prompt / v4`, `Ops / Quality / Evaluation / run 2026-07-11`. Breadcrumbs
  reflect the real resource hierarchy and each segment is a navigable link (`breadcrumb-web`). Current
  location is also marked in the sidebar (`nav-state-active`).

---

## 9. State transitions (the machines that matter)

### 9.1 Answer lifecycle (client view)
```
idle → submitting → retrieving(sources appear) → composing(prose assembles)
   → grounded            (all claims supported)
   → partial             (≥1 ungrounded claim, seam shown)
   → refusal             (no governed source)
   → error               (transient failure; sources-so-far retained; retry → retrieving)
grounded/partial → stale (async: a cited version superseded → currency tick, offer re-ask)
```

### 9.2 Document/version lifecycle (governed; UI mirrors backend invariants)
```
(none) → draft            (on version upload; not student-facing)
draft → active            (publish; prior active → superseded automatically — one-active invariant)
active → superseded       (a newer version published)
active|superseded → retired (retire; "no longer in force", still readable)
```
The UI **cannot express an illegal transition** — the lifecycle control only offers legal next-states
for the current status, and each transition routes through a ConfirmDialog + writes an audit entry.

### 9.3 Prompt/dictionary version state (immutable + single-active)
```
created(inactive) → active   (activate → deactivates the previously active of the same name/kind)
active → inactive            (another version activated, or rollback to a prior version = activate it)
```
Versions are never edited in place; "rollback" is "activate an earlier immutable version."

### 9.4 Feedback item state
```
new → triaged → in-progress → resolved(outcome)   |   → escalated (governance issue)
```
Each transition is audited; the item stays bound to its reproducing answer + source version.

### 9.5 Job/schedule state
```
scheduled → queued → running → succeeded | failed(retry)   ; schedule: enabled ⇄ disabled ; deleted
```

### 9.6 Session/auth state
```
anonymous → authenticating → authenticated(space-scoped)
authenticated → expiring → session-expired(modal, place preserved) → re-authenticated
role-changed → capabilities re-derived on next navigation (removed capability explained, not 403'd)
offline ⇄ online (banner on reconnect; stale cached answers offer refresh)
```

---

## 10. Permission-boundary rendering matrix (summary)

| Surface / action | Anon | Member | Author | Operator | Auditor | Owner |
|---|---|---|---|---|---|---|
| Ask/Find/Verify | ✓ (public) | ✓ | ✓ | ✓ | ✓ (read) | ✓ |
| History/Collections | – | ✓ | ✓ | ✓ | – | ✓ |
| Submit feedback | – | ✓ | ✓ | ✓ | – | ✓ |
| Studio (own docs) | – | – | ✓ | ✓ | – | ✓ |
| Publish/retire | – | – | ✓ (scope) | ✓ | – | ✓ |
| Ops dashboards | – | – | – | ✓ | partial | ✓ |
| Prompts/Dictionary | – | – | – | ✓ | – | ✓ |
| Feedback triage/Jobs | – | – | – | ✓ | – | ✓ |
| Feature flags/Tenancy | – | – | – | read/grant | – | ✓ |
| Audit (read) | – | – | – | ✓ | ✓ | ✓ |
| Destructive corpus | – | – | – | – | – | ✓ |

"–" means the control is absent (or, where absence confuses, present with an honest explanation).
Every "✓" is still authorised server-side on each call — the table governs *rendering*, not security.
