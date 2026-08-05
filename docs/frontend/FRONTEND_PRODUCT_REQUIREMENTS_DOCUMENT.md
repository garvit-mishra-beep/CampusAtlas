# CampusAtlas — Frontend Product Requirements Document

**Design language:** Ledger
**Status:** Baseline for Phase 13 (Student & Administrator Frontend)
**Audience:** Product design, UX writing, frontend engineering, accessibility, QA
**Stack:** Next.js 15 (App Router) · React 19 · TypeScript · Tailwind · shadcn/ui (Radix primitives) · TanStack Query · Zustand · React Hook Form · Zod · Framer Motion

---

## 0. How to read this document

This is not a feature list. It is the reasoning behind a product. Every screen, every
interaction, and every piece of chrome named here exists to solve a specific problem
that a university faces when it lets an AI system speak on its behalf. Where a decision
could reasonably have gone another way, the alternative and the reason for rejecting it
are written down. If you are building Figma frames, writing copy, or implementing
components, the "why" is load-bearing — change the why and the screen changes with it.

The backend is finished. It can already do enterprise RAG, knowledge-graph traversal,
multi-step retrieval planning, temporal retrieval, relationship-aware reranking,
adaptive context assembly, grounded generation, citation verification, evaluation,
observability, operations, multi-tenancy, feature flags, prompt/dictionary versioning,
feedback, audit, and background jobs. None of that is the product to a student. To a
student, the product is a single sentence they can trust because they can check it. The
frontend's entire job is to make that trust legible.

---

## 1. Vision

CampusAtlas is the place a university puts the answer to *"what is actually true here,
right now, and who says so."* It replaces the situation every institution lives with
today: the real rules are scattered across a dozen PDFs, three intranets, an email
someone forwarded in 2021, and the memory of one administrator who is on leave. When a
student asks "how many days of attendance can I miss before I'm barred from the exam,"
the honest institutional answer exists — it is just unfindable and unverifiable. Atlas
makes it findable *and* shows its work.

The vision is a **trusted institutional intelligence platform**, and the operative word
is *trusted*, not *intelligent*. Intelligence is table stakes and, frankly, commoditised.
Trust is the moat. A student will forgive Atlas for saying "I don't have a definitive
source for that" far faster than they will forgive one confidently wrong answer about
whether they can graduate. So the product is engineered around a single asymmetry: **a
verifiable "I'm not sure" is worth more than an unverifiable "here's your answer."**

The experience we are aiming for is *reading a well-maintained official handbook that has
grown a nervous system.* You ask in plain language; it answers in the institution's own
words, quotes the source next to the claim, tells you how current that source is, and
never pretends the handbook says something it doesn't. It should feel closer to a law
library's reading room than to a chat app — quiet, exact, and citational by reflex.

### What success looks like

Success is not "users love chatting with it." Success is that a student, a registrar, and
a dean's office all reach for the *same* Atlas answer to settle a question, and all three
accept it — because the source is right there and the lifecycle status is unambiguous.
Success is a drop in "let me email someone to be sure." Success is the day the compliance
office cites an Atlas answer's audit trail in a formal appeal and it holds up.

### What we are explicitly not building

We are not building a companion, a personality, or a general-knowledge oracle. Atlas does
not have opinions, does not do your homework, and does not answer questions the corpus
can't support. It has no avatar, no "thinking…" theatre, no anthropomorphic voice. The
absence of those things is a feature: it keeps the user's attention on the source, not on
the machine.

---

## 2. UX philosophy

### 2.1 Trust is a UI property, not a model property

You cannot make a model trustworthy from the frontend. You *can* make its trustworthiness
inspectable, and inspectability is what earns trust over repeated use. The philosophy that
governs every screen: **never ask the user to believe; always let the user check.** Concretely
this means the citation is not a footnote you scroll to — it sits beside the claim it
supports, one glance away, and the act of verifying is cheaper than the act of doubting.

### 2.2 The answer is a document

The central metaphor is deliberate and it is the thing that separates Atlas from every
chatbot. In a chat app, the answer is a *message* — ephemeral, conversational, addressed to
you personally, gone when you scroll. In Atlas, the answer is a **document** — it has
structure, it has sources, it has a lifecycle stamp, it can be linked to, printed, cited in
an appeal, and it reads in the institution's register, not in a friendly assistant's voice.
This reframing does enormous work. It tells the writer what tone to use, tells the designer
what layout to reach for (measured column, generous margins, real typography), and tells the
engineer that answers are addressable resources, not transient stream fragments.

### 2.3 Calm by default, depth on demand

The backend is staggeringly complex; the surface must not be. The default view is almost
austere: a question, an answer, its sources. All the machinery — the retrieval plan, the
graph hops, the reranking scores, the alternate candidates, the evaluation history — is
*present but folded*. This is progressive disclosure taken as a moral position: a first-year
student and a compliance auditor use the same screen, and neither is punished. The student
sees a clean answer; the auditor clicks "show the work" and gets the full provenance. Calm is
not the absence of information; it is information that waits to be asked for.

### 2.4 Speed is a trust signal

Slow software feels uncertain. A query bar that responds in under a frame, navigation that
never blocks, results that stream in a stable layout that never jumps — these read, at a gut
level, as *competence*. We treat perceived performance as part of the trust argument, which is
why the command bar, keyboard model, and optimistic navigation are first-class, not polish.

### 2.5 The institution speaks, not the assistant

Copy is written in the institution's register. Atlas is a *conduit*, grammatically and
tonally. It does not say "I found that…"; it says "The Undergraduate Attendance Policy states…".
The first person is reserved for exactly one situation — honest limitation ("I don't have a
governed source for this") — because that is the one moment where a human, accountable voice
matters more than an institutional one. Everywhere else, the source is the speaker.

---

## 3. Design principles

These are the seven principles we adjudicate disputes with. When two good ideas conflict, the
higher-numbered principle yields to the lower-numbered one.

**P1 — Verifiable over persuasive.** If a design makes the answer more convincing but not more
checkable, it is wrong. We never use visual confidence (bold, big, authoritative styling) to
paper over epistemic uncertainty. Grounding is shown, not performed.

**P2 — Provenance is not optional.** Every claim-bearing surface carries its source and its
lifecycle status. There is no "answer without sources" state that a user can accidentally reach
and mistake for authoritative. If sources are missing, that fact is the loudest thing on screen.

**P3 — Currency is always visible.** Because the backend is temporal, "true" is always "true as
of." A policy that changed last term is not wrong to show — it is wrong to show *without its
date and lifecycle chip*. The "as-of" stamp is as fundamental as the text itself.

**P4 — Calm carries authority.** Flashy reads as uncertain; restraint reads as institutional.
No gratuitous motion, no gradients-for-vibes, no AI shimmer. Motion exists only to explain
cause and effect (this source produced this sentence) or spatial change (this drawer came from
that button).

**P5 — Density without noise.** This is Figma's lesson, not Material's. Atlas users are often
information-dense professionals (registrars, deans) who want a lot on screen at once. We honour
that with tight, legible, tabular layouts — but every element must earn its pixels. Density is
a scalpel, not a dump.

**P6 — Keyboard is a first-class citizen.** Power users live on the keyboard. The command bar,
navigation, source-stepping, and every primary action have a shortcut. The mouse is supported,
never required.

**P7 — Reversible by default; irreversible with ceremony.** Governance actions in the admin
surface are consequential. Reversible actions happen instantly with an undo affordance;
irreversible ones (retire a policy, delete a corpus) require deliberate, typed confirmation and
say plainly what cannot be undone.

---

## 4. User personas

Personas here are not marketing fiction; each one changes a concrete design decision, noted
under "design consequence."

### 4.1 Maya — the undergraduate (primary, highest volume)

Second-year student, on her phone between classes, low patience, high stakes. She asks things
like "can I drop this course after the deadline" and "what's the minimum CGPA for the honours
track." She does not know or care what RAG is. She trusts institutions warily — she has been
burned by outdated advice before. She will screenshot the answer to show a friend or an advisor.

*What she needs:* a fast, plain answer; proof it's official; the date it's current as of; a way
to show someone else. *What breaks her trust:* a confident answer with no source, or a source
that turns out to be a retired policy.

*Design consequence:* mobile-first for the ask/answer/verify loop; the source and as-of stamp
must survive a screenshot (they live *with* the answer, not in a hover); a first-class "copy as
citation" that includes the source and date.

### 4.2 Rohan — the graduate researcher / power seeker

Doing a thesis, cross-referencing regulations, funding rules, and ethics policies. Asks layered,
multi-hop questions ("which grants are compatible with an international co-supervisor under the
current research-integrity policy"). Wants to see the reasoning, follow the graph, open every
source, and disagree with the system when it's wrong.

*Design consequence:* the desktop three-column reading layout; the Evidence Rail; the
show-the-work drawer exposing retrieval plan and graph hops; deep-linkable everything;
keyboard source-stepping.

### 4.3 Prof. Iyer — the faculty content owner

Owns the attendance and assessment policies for her department. She is not technical. She needs
to publish a new version, see what Atlas is now telling students about her policy, and catch it
when Atlas is answering from a superseded draft. She is accountable for correctness.

*Design consequence:* an authoring/governance surface that speaks in documents and versions, not
databases; a "what is Atlas saying about this?" preview bound to each policy; a lifecycle model
(draft → active → superseded → retired) that is visually unmistakable and hard to fumble.

### 4.4 Deepa — the platform administrator / registrar's office

Runs the corpus, watches quality, manages prompts and the dictionary, reviews feedback, reads the
audit log, schedules jobs. She lives in the operations surface all day. Enormous responsibility,
low tolerance for ambiguity, needs everything auditable.

*Design consequence:* the operations console — dense tables, batch actions with undo, immutable
audit views, the evaluation and observability dashboards; every consequential action confirmed
and logged; role-scoped so she cannot accidentally act outside her tenant.

### 4.5 Sam — the compliance / auditor (occasional, decisive)

Appears rarely, matters enormously. Needs to reconstruct exactly what Atlas told a student on a
given date, from which source version, and who approved that source. Reads the audit and
provenance trail, not the chat.

*Design consequence:* answers are permanent, addressable, and reconstructable; the audit platform
is presented as an evidentiary record (append-only, timestamped, exportable), never as a mutable
activity feed.

### 4.6 The anonymous / pre-auth visitor

A prospective student or parent who lands on a public-tenant instance. Limited scope, no personal
data, still deserves verifiable answers.

*Design consequence:* a graceful unauthenticated mode with clear scope boundaries and no leakage
of internal governance surfaces; feature-flag and tenant boundaries enforced in the UI, not just
the API.

---

## 5. User journey maps

Journeys are written as the *emotional and epistemic* arc, because that is what the UI has to
support — not just the click path.

### 5.1 Maya's "settle a worry" journey (the core loop)

1. **Trigger — anxiety.** Maya heard a rumour that missing three labs bars you from the final.
   She opens Atlas already tense. The landing surface must not add friction: the query bar is
   focused, the placeholder invites a real question, no onboarding wall.
2. **Ask — plain language.** She types "how many labs can I miss before I'm barred from the final."
   No syntax, no filters required. As she types, the command bar offers to interpret this as a
   question (vs. navigating to a document). She hits enter.
3. **Wait — legible, short.** A composition state, not a spinner: the source cards for the
   attendance policy appear *first*, then the answer composes above them. Seeing the sources land
   before the prose is itself reassuring — the machine found real documents, then spoke.
4. **Read — the answer as document.** Two sentences, in the institution's register: "The
   Undergraduate Attendance Policy requires 75% attendance per component. Missing more than 25% of
   scheduled labs bars a student from that component's final assessment." Beside each sentence, a
   source chip.
5. **Verify — one glance.** She hovers (or, on mobile, taps) the second sentence; the exact
   clause in the source card highlights. The as-of stamp reads "Current as of 12 Jan 2026 ·
   Active." Her anxiety resolves — not because Atlas said so, but because the *policy* said so and
   it's current.
6. **Act — carry it away.** She taps "Copy as citation." The clipboard gets the answer, the source
   title, the version, and the date. She pastes it to her group chat. The trust travels with the
   text.

Emotional arc: tense → oriented → reassured → equipped. The UI's job at each step is to *reduce
uncertainty faster than doubt can grow.*

### 5.2 Rohan's "cross-examine" journey

1. Asks a multi-hop question; the answer composes with several sources.
2. He doubts a step. He opens **show-the-work**: the retrieval plan lists the sub-questions Atlas
   decomposed the query into, the documents each hop retrieved, and which candidates were reranked
   up or down. He sees the graph traversal that connected "grant" to "co-supervisor eligibility."
3. He disagrees with one hop. He opens the source, sees it's a *superseded* version (amber chip),
   and reports it via feedback with a specific complaint. The feedback is bound to that exact
   answer and source version, so Deepa can reproduce it.
4. He copies three sources into a "reading set" for his thesis and deep-links the answer into his
   notes.

Emotional arc: curious → skeptical → satisfied-or-vindicated. The UI must reward skepticism, not
punish it — every doubt has a one-click path to resolution.

### 5.3 Prof. Iyer's "publish and confirm" journey

1. She uploads the revised attendance policy as a **new version** of an existing document (not a
   new document — lineage matters).
2. The system shows the version as **draft**; nothing student-facing has changed yet. This is
   crucial: publishing is deliberate, never a side effect of upload.
3. She previews **"what will Atlas say?"** against the draft — a sandbox that runs the real
   pipeline against the unpublished version so she can see the student-facing answer *before* it's
   live.
4. She publishes. The lifecycle transitions draft → active; the prior version becomes superseded
   automatically (the one-active-version invariant). An audit entry is written; she sees it.
5. A week later she checks the "what is Atlas saying about this policy" panel and confirms students
   are getting the new clause with the new date.

Emotional arc: careful → in-control → accountable-and-covered.

### 5.4 Deepa's "quality patrol" journey

Opens the operations console to the AI-quality dashboard: grounding coverage, refusal rate,
citation-verification pass rate, evaluation run history. Spots a regression after last night's
prompt change. Diffs the prompt versions, sees the change, rolls back to the prior immutable
version (one click, audited), and re-runs the evaluation to confirm the metric recovers. Reviews
the overnight feedback queue, triages three reports, schedules a re-index job for a document set.
Everything she did is in the audit log before she leaves the page.

### 5.5 Sam's "reconstruct" journey

Given a date and a student complaint, Sam finds the exact answer Atlas served, sees which source
versions were active then, who approved them, and exports the provenance as a signed record. He
never touches the "live" answer — he reconstructs the historical one. The UI must make *time
travel over the record* a first-class, obviously-read-only activity.

---

## 6. Information architecture

The IA is organised around **three surfaces**, not one app with many tabs. This separation is a
trust decision: the reading surface must never feel like an admin tool, and the admin tools must
never leak into a student's view.

### 6.1 The three surfaces

- **Atlas (the reading surface).** Where questions become documents. Query, answer, sources,
  verification, collections, history. This is what 95% of users ever see. Optimised for calm,
  reading, and verification.
- **Studio (the authoring/governance surface).** Where content owners manage documents, versions,
  and lifecycle. Optimised for careful, deliberate, auditable change. Faculty and content owners
  live here.
- **Operations (the platform console).** Where administrators run the platform: corpus, prompts,
  dictionary, evaluation, observability, feedback, audit, jobs, feature flags, tenancy.
  Optimised for density, control, and evidence. Registrars and platform admins live here.

Why three surfaces instead of a unified dashboard with permissions: a unified surface forces the
student experience to carry the visual weight of admin machinery, and it makes it too easy to
blur the line between "reading the record" and "editing the record." Physical separation encodes
the governance boundary in the product's shape. Movement between surfaces is explicit (a surface
switcher in the command bar), never accidental.

### 6.2 The organising nouns

Everything in Atlas is one of a small set of durable nouns, and the whole IA is these nouns and
their relationships:

- **Answer** — a resolved question, addressable and permanent, with sources, grounding, and an
  as-of stamp.
- **Source** — a passage of a document version that supports an answer.
- **Document** — a governed unit of institutional truth (a policy, a form, a handbook chapter).
- **Version** — an immutable snapshot of a document with a lifecycle status.
- **Collection** — a user-curated set of answers/sources (e.g., "my thesis regulations").
- **Space / Tenant** — the institution or sub-unit boundary; scopes everything.
- **Record entries** — audit, feedback, evaluation runs, jobs: the append-only evidentiary
  substrate under Operations.

Naming discipline matters: we never call an Answer a "chat" or a "message," never call a Source a
"chunk" (that's backend vocabulary), never call a Document a "file." The user's mental model is
*institutional*, so the nouns are institutional.

---

## 7. Navigation system

### 7.1 The command bar is the spine (⌘K / Ctrl-K)

The single most important navigation decision: the primary way to move and to ask is one
component — a command bar, invoked from anywhere, that unifies *query*, *navigate*, and *act*.
This is inspired by Raycast's and Linear's command palettes, but adapted: in those products the
palette is a shortcut for the mouse; in Atlas it is the front door. Reasoning: a query bar and a
navigation palette are the same gesture ("I know what I want, let me type it"), and fusing them
means the user never has to decide "am I searching or navigating" — they just type intent.

The bar has modes it detects from what you type:
- Natural-language question → routes to the reading surface and composes an answer.
- A document/policy name → navigates to that document.
- A verb ("publish…", "reindex…", "invite…") → surfaces the matching governed action (permission-checked).
- `>` prefix → forces command mode; `#` prefix → jump to a collection; `@` → a person (admin).

It never guesses destructively: an action from the command bar always lands on a confirmation, never fires immediately.

### 7.2 Persistent chrome, minimal

The reading surface has almost no permanent navigation — a slim left rail with Collections and
History, collapsible to icons, and the command bar. We resist a fat top nav because it competes
with the answer for authority. Reasoning (P4): the answer is the most important thing on screen;
chrome that shouts undermines it.

Operations, by contrast, has a persistent left sidebar (this is the one place density and a
standing nav are correct — an admin needs to see the whole platform's shape). The sidebar groups:
Corpus, Governance, Quality (Evaluation + Observability + Feedback), Platform (Prompts,
Dictionary, Feature Flags, Jobs, Tenancy), and Record (Audit). Current location is always marked;
the back stack is preserved with scroll and filter state (nav rule: state-preservation).

### 7.3 Deep linking is total

Every answer, source, document, version, collection, evaluation run, audit entry, and dashboard
view has a URL. This is non-negotiable for a trust product: Sam must be able to link an auditor
to *exactly* the answer in question; Maya must be able to send a friend *exactly* the policy. URLs
encode enough state (filters, selected source, as-of date for historical reconstruction) that a
pasted link reproduces the sender's view. We never put personal or sensitive data in query
strings (privacy rule); state that must be private rides in the resource id, not the params.

### 7.4 Breadcrumbs where hierarchy is real

The reading surface is flat (you don't nest into answers), so it uses no breadcrumbs — a back
affordance and history suffice. Studio and Operations have genuine hierarchy (Space → Document →
Version, Space → Corpus → Job) and there breadcrumbs appear, at three-plus levels deep, to keep
an admin oriented (nav rule: breadcrumb-web).

---

## 8. Screen inventory

Each screen is listed with its *reason to exist*. If a screen can't justify itself in one
sentence, it shouldn't ship.

### Atlas (reading surface)
- **Ask/Home** — a focused query bar with recent answers and collections; the front door. *Reason:*
  give a worried student the shortest path from question to verified answer.
- **Answer view** — the three-column reading layout (nav · answer canvas · Evidence Rail). *Reason:*
  present an answer as a verifiable document.
- **Show-the-work drawer** — retrieval plan, graph hops, reranking, included/excluded candidates.
  *Reason:* let skepticism resolve itself in one click.
- **Source view** — a document version rendered for reading, with the supporting passage anchored
  and the lifecycle/as-of chip. *Reason:* verification must land on the primary text, not a summary.
- **Document view** — the full governed document, its version history, and its current status.
  *Reason:* let a user read the whole policy, not just the cited clause.
- **Collections** — curated sets of answers/sources. *Reason:* researchers and advisors reuse and
  share bundles of institutional truth.
- **History** — the user's past answers, addressable and re-openable. *Reason:* answers are durable;
  people return to them.
- **Refusal / not-in-record state** — a dignified "no governed source" surface. *Reason:* the honest
  no is a core product moment, not an error.

### Studio (authoring/governance)
- **Document workspace** — list and lineage of a content owner's documents. *Reason:* owners think in
  documents and versions.
- **Version editor / uploader** — create a new version, see it as draft. *Reason:* deliberate,
  non-live change.
- **"What will Atlas say?" preview** — real pipeline against a draft. *Reason:* see the student-facing
  effect before publishing.
- **Lifecycle controls** — publish, supersede, retire, with confirmation and audit. *Reason:* make
  the governance model tangible and safe.
- **Impact panel** — "what is Atlas currently saying about this document." *Reason:* close the loop
  between authoring and answering.

### Operations (platform console)
- **Corpus overview & analytics** — document/chunk/embedding counts, language mix, lifecycle
  distribution. *Reason:* the health of the knowledge base at a glance.
- **Governance queue** — pending transitions and approvals. *Reason:* route deliberate change.
- **AI-quality dashboard** — grounding coverage, refusal rate, citation-verification, hallucination
  rate, evaluation run history. *Reason:* watch the thing that matters most (P1) over time.
- **Evaluation runs** — golden-set results, regressions, gate pass/fail, per-run reports. *Reason:*
  make quality a measured, historical fact.
- **Observability** — request/error/latency, cost, alerts, traces. *Reason:* run the platform.
- **Prompts** — versioned, immutable, diffable, activate/rollback. *Reason:* the prompt is
  consequential and must be governed like content.
- **Dictionary / query understanding** — versioned synonym/entity dictionaries, import/export.
  *Reason:* tune retrieval safely and reversibly.
- **Feedback** — triage queue bound to answers and source versions. *Reason:* turn user doubt into
  fixable signal.
- **Jobs** — background job status, scheduling, re-index. *Reason:* operate the pipeline.
- **Feature flags** — per-tenant capability toggles. *Reason:* roll capability out safely.
- **Tenancy / spaces** — tenant boundaries, membership, roles. *Reason:* enforce isolation.
- **Audit** — append-only evidentiary record, filterable, exportable. *Reason:* reconstruct what
  happened, for compliance.

### Cross-cutting
- Auth (sign-in, tenant selection), account/preferences, error surfaces (404, 403, 500, offline),
  and the command bar overlay.

---

## 9. Component inventory (product-level)

Named here as products, specified fully in the Component Architecture document. Each is listed
with the problem it solves.

- **CommandBar** — unified query/navigate/act. Solves "one gesture for intent."
- **AnswerCanvas** — renders an answer as a document with claim-level source binding. Solves
  "the answer is a document."
- **EvidenceRail** — the persistent source column mirroring the answer; hover-linked to claims.
  Solves "verify in one glance."
- **SourceCard** — a source passage with lifecycle chip, as-of stamp, and open-in-context.
  Solves "provenance beside the claim."
- **ProvenanceChip / LifecycleChip** — Active / Superseded / Retired / Draft, color- and
  text-coded. Solves "currency is always visible."
- **AsOfStamp** — the temporal marker. Solves "true as of when."
- **GroundingMarker** — the subtle underline distinguishing fully-grounded prose from
  system-flagged low-support prose. Solves "show grounding, don't fake confidence."
- **ShowTheWorkDrawer** — retrieval plan, hops, reranking. Solves "reward skepticism."
- **RefusalPanel** — the dignified no-source state. Solves "the honest no."
- **CitationCopy** — copy answer + source + version + date. Solves "trust travels with text."
- **VersionTimeline** — a document's lifecycle history. Solves "see the lineage."
- **DiffView** — prompt/version/dictionary diffs. Solves "what changed."
- **DataTable** — dense, sortable, keyboard-navigable, virtualized. Solves "admin density."
- **MetricTile / BulletKPI** — compact KPI with target ranges and always-visible values.
  Solves "quality at a glance without lying with color."
- **TimeSeriesChart / AnomalyChart** — observability and evaluation trends. Solves "watch the
  metric over time."
- **AuditEntry** — an append-only record row, expandable to before/after state. Solves "evidence."
- **ConfirmDialog / DestructiveConfirm** — reversible vs. typed-irreversible confirmation.
  Solves "reversible by default, irreversible with ceremony."
- **FeedbackControl** — bound to answer + source version. Solves "doubt → reproducible signal."
- **Toast / UndoToast** — non-focus-stealing, aria-live, undoable. Solves "safe reversibility."
- **EmptyState / LoadingComposition / ErrorState** — the three non-happy paths, each specified.

---

## 10. AI interaction model

This is the heart of the differentiation, so it is specified as a model, not a screen.

### 10.1 Query, not chat

The primary input is a **query bar**, not a chat thread. This is a deliberate rejection of the
conversational metaphor. Reasoning: a chat thread implies a relationship, a memory, a
personality, and an expectation of open-domain competence — all things that *increase* misplaced
trust and invite the model to freewheel. A query bar implies a *tool*: precise in, precise out,
no persona. Follow-ups are supported (see 10.4), but the mental model is "refine a query," not
"continue a conversation."

### 10.2 Composition, not streaming theatre

When an answer is being produced, we do not show a typing indicator or a token-by-token
typewriter as spectacle. We show **composition**: sources land first (the evidence the answer
will be built from), then the prose assembles above them. Token streaming is permitted only as a
subtle progressive reveal of already-grounded sentences, never as a "watch me think" performance.
Reasoning: the typewriter effect is the single most "AI-looking" pattern there is, and it
foregrounds the machine's cleverness instead of the source's authority (P4, P5). Sources-first
also has an epistemic payoff — the user sees that retrieval happened *before* generation, which is
the whole trust argument made visible.

### 10.3 Every claim is bound to a source

The AnswerCanvas parses the answer into claim units (sentences or clauses) and binds each to the
source(s) that support it, using the backend's citation-verification output. Interaction:
- Hover/focus a claim → its source card highlights in the Evidence Rail, and the exact supporting
  passage within the source scrolls into view and highlights.
- Hover/focus a source → the claims it supports underline in the answer.
- A claim the verifier could *not* fully ground is rendered with the GroundingMarker's
  "unsupported" treatment (never hidden, never silently dropped) and, ideally, the pipeline refuses
  rather than emits it. If an ungrounded claim survives, the UI flags it explicitly — we would
  rather show a visible seam than a seamless fabrication.

### 10.4 Refinement and follow-up

A follow-up is treated as a *new query with context*, and the UI is honest about it: the prior
answer remains addressable, and the follow-up produces a new answer document, not a mutating
thread. We show the thread of related answers in a lightweight "line of inquiry" strip, but each
node is a first-class, linkable answer. Reasoning: durable, citable answers beat an ephemeral
scroll — and it prevents the "context poisoning" confusion where a user can't tell which turn a
claim came from.

### 10.5 The system's voice and its one exception

Institutional register throughout (§2.5). The single first-person exception is honest limitation.
This is a deliberate tonal seam: the moment Atlas can't answer is the moment it must sound most
human and accountable, because that is when a person needs to feel a person stands behind the
system's restraint.

### 10.6 No fabricated confidence

We never display a confidence percentage the model invented. What we *do* show is **grounding
coverage** — a factual property of the answer (what fraction of claims are fully supported by
retrieved sources), derived from citation verification, not a vibe. If coverage is partial, we say
so in plain language and mark the specific unsupported claim. Reasoning (P1): a made-up "92%
confident" is exactly the kind of persuasive-but-unverifiable signal the whole product exists to
refuse.

---

## 11. Source-verification UX

Verification is the product's core value, so its UX is specified in detail.

The **Evidence Rail** is the mechanism. It is a persistent column (desktop) or a peel-up sheet
(mobile) that holds the source cards for the current answer, in citation order. The rail is not a
"references" section you scroll to — it is co-present with the answer, because the cost of
verifying must be lower than the cost of doubting (§2.1). The binding is bidirectional (§10.3) so
that the relationship "this text ← this source" is *felt* through motion and highlight, not merely
asserted with a footnote number.

Each source card answers four questions immediately, without a click: *What document is this?
(title + type)*, *Is it authoritative right now? (lifecycle chip)*, *How current is it? (as-of
stamp)*, and *What exactly does it say? (the supporting passage, quoted, with the matched span
emphasised)*. Opening the card expands to the full passage in context; opening the source view
lands the user in the primary document itself. We always let verification reach the primary text —
a summary of a source is not a source.

For the researcher, verification extends into the **show-the-work drawer**: not just "here is the
source," but "here is *why* this source and not another" — the retrieval plan, the reranking, the
excluded candidates. This is verification of the *process*, not just the *citation*, and it is what
separates a trust platform from a citation-decorated chatbot.

---

## 12. Citation UX

Citations are treated as first-class institutional objects, not academic footnotes. A citation in
Atlas always carries four parts and they always travel together: **source title**, **version /
lifecycle**, **as-of date**, and **the exact passage anchor**. When Maya copies a citation, all
four land in her clipboard, formatted so the answer remains verifiable outside Atlas — the trust
survives the export (§5.1).

Inline, citations are *quiet*. We reject the superscript-number-swarm of academic papers (it turns
the answer into a minefield of tiny targets and fails touch-target minimums) in favour of
**claim-level source chips** that sit at the end of a claim, sized for touch, and reveal the full
source on hover/tap. Reasoning: the reader should be able to read the answer as clean prose *and*
verify any sentence without hunting — the chip is present but subordinate until summoned.

When one claim rests on multiple sources, the chip shows the count and expands to a small stack;
when multiple claims share a source, hovering the source lights them all. When a cited version has
since been superseded (an answer viewed later than it was generated), the citation shows *both* its
generation-time status and current status, so a returning reader knows the ground has shifted — a
direct consequence of the temporal backend (P3).

---

## 13. Search UX

"Search" in Atlas has two faces, and conflating them is a common failure we avoid.

**Ask** (the default) is a question that produces an *answer document* — grounded, cited,
composed. **Find** is a lookup that produces a *list of documents/sources* — no generation, just
retrieval, ranked and filterable. The command bar detects intent, but the user can always force a
mode. Reasoning: sometimes you want the answer, sometimes you want to browse the primary sources
yourself; forcing everything through generation is both slower and, for a browse task, less
trustworthy (you want to see the raw shelf, not a summary of it).

Find results are presented as a dense, scannable list with the same provenance furniture as
everywhere else — every result carries its lifecycle chip and as-of stamp, because a search result
that looks authoritative but is actually retired is a trust bug. Filters (document type,
department, lifecycle status, date/temporal window) are prominent for the researcher and folded for
the student. Temporal search — "the attendance policy *as it stood* in Fall 2025" — is a
first-class filter, because the backend supports temporal retrieval and reconstructing the past is a
real institutional need (appeals, disputes).

Empty search states never dead-end: no results returns suggestions, related documents, and a clear
"this may be outside the governed corpus" explanation rather than a blank void (forms rule:
empty-states; chart/data rule: empty-data-state).

---

## 14. Chat / conversation UX (bounded)

We do support multi-turn refinement, but we bound it hard to avoid becoming the chatbot we refuse
to be (§10.1). The model is a **line of inquiry**: a sequence of linked answer documents, shown as
a slim horizontal strip of nodes above the current answer. Each node is a durable, addressable
answer; clicking one re-opens it exactly. Follow-ups carry context but produce new nodes, never
mutate old ones.

What we deliberately omit: no persistent "assistant" persona across sessions, no open-ended
small-talk, no memory of the user beyond their explicit collections and history, no "the AI
remembers you" framing. Reasoning: every one of those features trades verifiability and privacy for
a feeling of companionship that is actively wrong for an institutional record. The line of inquiry
gives users the one genuine benefit of conversation (build on the last answer) without the costs.

---

## 15. Admin UX

The Operations and Studio surfaces are where a different set of principles dominate: density,
control, reversibility, and evidence. The reasoning behind the admin experience:

Admins are not casual users; they are professionals doing a job all day, so we honour Figma's and
Linear's density lessons — tight tables, keyboard-first, minimal chrome per row, a lot on screen —
rather than the airy, oversized "friendly dashboard" that wastes an expert's screen and time (P5).
Every consequential action is **confirmed and audited**; reversible actions carry an inline undo,
and irreversible ones (retire a policy, delete a corpus, hard-delete anything) require typed
confirmation naming the exact object and stating what cannot be undone (P7). Governance is never
bypassable from the UI: the admin surface composes the same governed services the API enforces, so
there is no "back door" button that skips the lifecycle rules — the UI cannot express an illegal
transition.

The admin surface also carries the platform's *self-knowledge*: the AI-quality and observability
dashboards are not decorative — they are how Deepa catches a regression before students do (§5.4).
These are specified with real chart discipline (§ Design System): values always visible as text (not
hover-only), targets marked, anomalies flagged by shape not color alone, and a data-table fallback
for every chart. A dashboard that can only be read by a sighted user hovering a mouse is a
compliance liability, not an asset.

---

## 16. Error UX

Errors are a trust moment, so they are designed, not defaulted. The philosophy: **an error must say
what happened, why, and what to do next — never just "something went wrong."** (forms rule:
error-clarity, error-recovery.)

We distinguish four failure classes, each with a distinct treatment:
- **No governed source (refusal).** Not an error at all — the honest no (§17). Dignified, explains
  the corpus boundary, offers to broaden the search or contact a human.
- **Retrieval/generation failure (transient).** "Atlas couldn't complete this answer" with a retry;
  the prior sources, if any were found, remain visible so the user isn't left with nothing.
- **Permission boundary (403).** Explains *why* the user can't see something (wrong tenant, role,
  or a disabled feature flag) rather than pretending it doesn't exist — a silent hide is more
  confusing and more suspicious than an honest boundary (nav rule: empty-nav-state).
- **System error (500) / not found (404).** Calm, branded, with a path back and, in Operations, a
  correlation/trace id the admin can quote to support.

Critically, an error never destroys context: a failed follow-up leaves the line of inquiry intact;
a failed publish leaves the draft untouched; a failed batch action reports exactly which items
succeeded and which didn't, and lets the admin retry only the failures.

---

## 17. Empty states

Empty is an opportunity, not a void. Each empty state teaches the next action (forms rule:
empty-states).

- **First-run Ask/Home:** not a blank bar but a small set of *real* example questions drawn from the
  tenant's actual corpus, so a new user learns the shape of a good question and immediately sees the
  breadth of what's governed.
- **No collections / no history:** explains what collections are *for* (bundling institutional truth
  you return to) with a one-line path to create the first.
- **Refusal / not-in-record:** the most important empty state. It is warm but firm: "The university
  record doesn't have a governed source for this." It never fabricates, never apologises
  excessively, and it offers concrete outs — broaden the search, browse related documents, or reach
  the human office that owns this area. This state *is* the product's integrity made visible.
- **Empty admin tables/queues:** "Nothing pending" framed as a *good* state (an empty governance
  queue means the corpus is settled), not an anxious blank.
- **Empty charts:** "No data yet" with the reason (a metric with no runs, a new tenant) — never a
  bare axis frame (chart rule: empty-data-state).

---

## 18. Loading states

Loading is where perceived performance and trust intersect (§2.4). Rules:

- **Nothing blocks on a spinner past 300ms without becoming a skeleton** (perf rule:
  progressive-loading). Skeletons match the shape of what's coming so the layout never jumps (CLS
  discipline; perf rule: content-jumping).
- **Answer composition is the signature load** (§10.2): sources land first, then prose assembles.
  The layout is reserved up front so nothing reflows.
- **Optimistic navigation:** moving between already-fetched answers/documents is instant; TanStack
  Query's cache means revisiting an answer is not a reload.
- **Admin tables** show a skeleton of rows, then hydrate; sorting/filtering never blanks the table
  (it dims and updates in place).
- **Charts** show a shimmer placeholder, never an empty axis (chart rule: loading-chart).
- **Reduced-motion** users get the same states with cross-fades instead of movement (a11y:
  reduced-motion).

---

## 19. Offline behaviour

Atlas is a networked trust product; we do not pretend it works fully offline, but we degrade
honestly (perf rule: offline-support, network-fallback).

- **Read-your-own:** answers and sources the user has already opened are cached (TanStack Query
  persistence) and remain readable offline, clearly badged "offline copy — may be out of date." The
  as-of stamp becomes doubly important here: an offline answer is a *snapshot*, and the UI says so.
- **No new asks offline:** the query bar disables generation with a clear "you're offline"
  explanation and queues nothing silently (a queued, delayed institutional answer is worse than an
  honest "not now").
- **Reconnect:** a quiet banner on reconnection, and any stale cached answer offers a one-tap
  refresh to re-verify currency.
- **Slow network:** the composition state adapts — sources still land first; a slow generation shows
  progress honestly rather than an indeterminate spinner (perf rule: timeout-feedback).

Reasoning: for a platform whose entire value is currency and verifiability, silently serving a
possibly-stale answer as if it were live would be the worst possible failure. Offline is allowed to
mean "read the record you already have," never "guess."

---

## 20. Accessibility

Accessibility is not a compliance afterthought here; it is *co-extensive with the mission*. A trust
platform that only some people can verify is not trustworthy. Concretely (a11y rules throughout):

- **Contrast:** all text meets WCAG AA (4.5:1 body, 3:1 large); the palette is tuned for both
  themes independently (color-accessible-pairs). Lifecycle status is *never color alone* — every
  chip carries a text label and often an icon (color-not-only), so a colorblind registrar can tell
  Active from Retired.
- **Keyboard:** total keyboard operability (P6). Tab order matches reading order; the command bar,
  source-stepping (next/prev citation), drawer open/close, and every action have shortcuts; focus is
  always visible with a 2–4px ring (focus-states); focus moves to main content on route change
  (focus-on-route-change).
- **Screen readers:** the AnswerCanvas exposes the claim-source binding semantically (each claim's
  sources are programmatically associated, not just visually), so a screen-reader user can verify
  exactly as a sighted user can. Charts carry a text summary and a data-table fallback
  (screen-reader-summary, data-table). Toasts use aria-live and never steal focus
  (toast-accessibility). Errors use role="alert" (aria-live-errors).
- **Motion & type:** prefers-reduced-motion fully respected (reduced-motion); the answer canvas
  honours user text scaling without breaking layout (dynamic-type) — the measured column reflows, it
  doesn't truncate.
- **The chosen body font (Atkinson Hyperlegible)** is itself an accessibility decision: it was
  designed for maximum character disambiguation for low-vision readers, which is exactly right for a
  product people rely on to make consequential decisions.

Accessibility specialists should be able to audit against these as acceptance criteria, not
aspirations.

---

## 21. Responsive behaviour

The three surfaces have different responsive stories because they have different primary devices.

**Atlas (reading)** is genuinely mobile-first, because Maya is on her phone (§4.1). The three-column
desktop layout collapses gracefully: on mobile it becomes a single reading column with the Evidence
Rail as a peel-up sheet summoned by a persistent "Sources (n)" bar — verification is one thumb-tap
away, and the source + as-of stamp are always visible with the answer so they survive a screenshot.
Breakpoints: single column < 768px, answer + rail from 1024px, full three-column ≥ 1280px. The
measured reading column never exceeds ~68ch regardless of viewport (line-length control) — a policy
answer stretched to 200 characters per line is unreadable and, worse, feels careless.

**Studio and Operations** are desktop-primary (an admin managing a corpus on a phone is not a
journey we optimise, though we keep the read-only dashboards legible on tablet for the on-call
case). Below ~1024px, Operations sidebars collapse to a drawer and dense tables switch to a
prioritised card view showing the columns that matter, with the rest behind an expander
(content-priority). We never force a 12-column admin table into a horizontally-scrolling mess on a
narrow screen (horizontal-scroll is banned); we reshape it.

Touch targets meet 44×44 everywhere (touch-target-size), and interactive chart elements expand
their hit area on touch (touch-target-chart). Landscape is supported and readable (orientation-support).

---

## 22. Motion principles

Motion in Atlas has exactly two licences, and everything else is denied (P4; a11y: reduced-motion):

1. **Causal motion** — motion that explains a cause-and-effect relationship. When you hover a claim
   and its source lights up, the highlight *travels* the binding so the relationship is felt. When a
   source produces sentences, they reveal in source order. This motion is *epistemic* — it teaches
   the provenance relationship (animation rule: motion-meaning).
2. **Spatial motion** — motion that preserves continuity when the layout changes. Drawers slide from
   their trigger (modal-motion); the Evidence Rail peels from the "Sources" bar it lives behind; a
   source card expands in place, from its own bounds, so you never lose it (continuity,
   shared-element-transition).

Timing is disciplined (duration-timing): micro-interactions 150–220ms, larger transitions ≤ 320ms,
nothing over 400ms; ease-out on enter, ease-in on exit, exits ~70% of enter duration
(exit-faster-than-enter); springs for anything that tracks a finger or feels physical
(spring-physics). We animate only transform/opacity (transform-performance) so motion never causes
reflow or CLS (layout-shift-avoid). All motion is interruptible (interruptible) and never blocks
input (no-blocking-animation). Composition streaming respects reduced-motion by falling back to a
single cross-fade of the finished answer.

Explicitly banned: decorative loops, gradient shimmer, pulsing "AI" glows, parallax-for-vibes, and
the typewriter effect as spectacle. Each of those signals "flashy," and flashy reads as uncertain
(P4).

---

## 23. Microinteractions

The small moments that carry the product's character:

- **Source hover binding** — the signature microinteraction (§10.3). Sub-200ms, spatially continuous,
  bidirectional. This one interaction *is* the brand.
- **Copy-as-citation** — a crisp confirmation that names what was copied ("Answer + source + date
  copied"), so the user trusts that the provenance came along (success-feedback).
- **Lifecycle chip on hover** — reveals the transition history in a small popover ("Active since 12
  Jan 2026; supersedes v2 from 3 Sep 2025"), turning a status badge into a one-glance provenance
  story.
- **As-of stamp on a returning answer** — if the underlying source has since changed, the stamp gets
  a subtle amber tick and, on hover, offers "a newer version exists — re-ask?" This is the temporal
  backend made felt.
- **Command-bar mode shift** — as the user's typing changes intent (question → document name →
  action), the bar's affordance shifts with a quick cross-fade so the user always knows what enter
  will do.
- **Undo toast** — appears from the action's location, counts down visibly, and the undo target is
  keyboard-reachable (undo-support).
- **Destructive-confirm typing** — as the admin types the object's name to confirm, the confirm
  button arms only on an exact match, with a quiet state change — friction that is *felt* as
  seriousness, not as an obstacle.

Every microinteraction obeys press-feedback (visible within 100ms; tap-feedback-speed) and
scale-feedback (subtle 0.98 press on cards/buttons), and none shift layout (Stable Interaction
States).

---

## 24. Security UX

Security is largely invisible when done right, but several places surface it deliberately:

- **Tenant boundary is always legible.** The current space/tenant is shown in the chrome; switching
  is explicit; you can never be unsure which institution's record you're reading. Cross-tenant
  leakage is prevented in the UI (queries are tenant-scoped in the data layer), not just the API.
- **We never handle raw secrets in the UI.** Prohibited-action discipline (from platform policy):
  the frontend never asks a user to type an API key, token, or password into an arbitrary field; auth
  goes through the proper flow; secret values in Operations are write-only and masked, shown as
  "set / not set," never echoed. Any request that would enter credentials into a non-auth field is
  refused by design.
- **Consequential actions are confirmed and attributed.** Every governed change shows *who* is about
  to make it (the acting admin) and lands in the audit log with that attribution — the UI makes
  accountability visible before the fact, not just after.
- **Session and permission changes are honest.** A session expiry interrupts gently and preserves the
  user's place; a permission that's revoked mid-session explains itself rather than throwing a raw
  403.
- **No dark patterns around risk.** Destructive actions are never the default focus, never
  color-primary, always spatially separated from safe actions (destructive-emphasis,
  destructive-nav-separation).

---

## 25. Privacy UX

Privacy for an institutional platform is about *data minimisation made visible*:

- **We show what we remember.** History and collections are the *only* things Atlas retains about a
  user's activity, and they are visible, exportable, and deletable by the user. There is no hidden
  behavioural profile framed as "personalisation."
- **No sensitive data in URLs.** Deep links carry resource ids, never personal data or query text
  that could expose a sensitive question in a browser history or a shared link (privacy rule).
- **Sharing is deliberate and scoped.** Sharing an answer or collection is an explicit act with an
  explicit scope; the UI states who will be able to see it and never widens access silently.
- **Feedback is attributed carefully.** When a user reports a bad answer, the UI is clear about what
  gets attached (the answer, the source version, the complaint) and what does not (nothing extra is
  harvested).
- **Consent surfaces choose privacy by default.** Any cookie/telemetry choice defaults to the most
  private option; analytics is functional, not surveillant, and disclosed.

Reasoning: a platform that asks students to bring it their most anxious, consequential questions
("can I still graduate") has a heightened duty to be visibly restrained with their data. Privacy
here is not legal boilerplate; it is part of the same trust argument as citation.

---

## 26. Feature-flag UX

The backend has per-tenant feature flags and multi-tenancy; the frontend must express capability
differences *honestly*:

- **Capabilities, not broken buttons.** A flag-disabled feature is not a greyed, mysterious control —
  it is simply absent, or, where its absence would confuse ("why can't I do the thing my colleague
  can"), present with an honest explanation of why it's unavailable in this space and who can enable
  it (nav rule: empty-nav-state). We never show a control that 403s on click.
- **Flags are enforced client- and server-side.** The UI reads the tenant's flag set and renders
  accordingly, but never *trusts* the client — the server remains the boundary. The client rendering
  is a courtesy (don't show what you can't use), not a security control.
- **Rollout is legible in Operations.** For Deepa, feature flags are a first-class management screen:
  per-tenant toggles, the effect explained in plain language, changes audited. Turning a capability
  on for a tenant is a governed, reversible, logged action like any other.
- **Graceful capability gradients.** When a tenant lacks, say, temporal search, the UI degrades to
  the non-temporal experience cleanly rather than showing dead temporal controls — the product still
  feels whole at every flag configuration.

---

## 27. Feedback UX

Feedback is how user doubt becomes platform improvement, and its design determines whether that
loop actually closes:

- **Feedback is bound to evidence.** A report is never a free-floating "this was bad." It attaches to
  the exact answer and the exact source version(s) involved, plus the specific complaint (wrong,
  outdated, missing citation, missing information, poor explanation). Reasoning: Deepa can only fix
  what she can reproduce, and binding feedback to the answer+version makes it reproducible (§5.2,
  §5.4).
- **Reporting is low-friction but specific.** A single control on every answer opens a small, typed
  set of complaint categories plus an optional comment — enough structure to route and triage, little
  enough friction that a busy student actually uses it.
- **The loop is visible.** When feasible, a user who reported an issue that later got fixed sees that
  their report contributed (a quiet "this has been addressed" on the answer they flagged). Reasoning:
  feedback that vanishes into a void trains users to stop giving it; a visible loop trains them to
  keep the platform honest.
- **In Operations, feedback is a triage queue**, not a firehose — grouped by document/source, sortable
  by severity and recency, each item one click from the reproducing answer, resolvable with an audited
  outcome. Feedback that reveals a governance problem (an answer citing a superseded version) is
  escalated visually.

---

## 28. Future expansion

The architecture and IA are built so these can be added without re-founding the product:

- **Proactive currency alerts.** Because everything is temporal and governed, Atlas can eventually
  tell a user "a policy you relied on last month has changed" — the as-of infrastructure already
  models this; it becomes a notification surface.
- **Personal record integration.** With appropriate consent and privacy scoping, answers could become
  student-specific ("*your* attendance is at 72%, and the policy requires 75%") — the claim-source
  binding model extends to a personal-data source class without changing the trust UX.
- **Multi-lingual parity.** The corpus is already multi-lingual; the reading surface can present an
  answer in the user's language while citing the source in its original, with the binding intact —
  the Evidence Rail is language-agnostic by construction.
- **Embeddable answers.** Because an answer is a durable, addressable, self-verifying document, it can
  be embedded in other institutional systems (the LMS, the registrar's portal) carrying its full
  provenance furniture with it.
- **Richer authoring.** Studio can grow from version management toward collaborative drafting, review
  workflows, and approval chains — the lifecycle model already anticipates approvals.
- **Comparative and analytical answers.** Charts and tables as answer *content* (not just admin
  dashboards) — "compare the attendance requirements across departments" — which the data-viz system
  is already specified to support.

Each of these is intentionally *not* in the initial build (phase discipline), but none requires
undoing a foundational decision. The Ledger design language — answer-as-document, provenance-beside-
claim, currency-always-visible — is the constant they all extend.

---

## 29. Non-goals (so the product stays itself)

To keep the team honest, the things Atlas will *not* become, no matter the pressure:

- Not a general-knowledge assistant. It answers from the governed corpus or it declines.
- Not a personality or companion. No avatar, no name-with-a-face, no chit-chat.
- Not a productivity chat surface. Answers are documents, not a thread you live in.
- Not a black box. If it can't show the source and the process, it doesn't ship the feature.
- Not a dashboard-first admin clone. Operations is dense and evidentiary, not a template.

The discipline to say no to these is what makes the "yes" — a trusted institutional intelligence
platform — mean something.
