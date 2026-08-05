# CampusAtlas — UX Guidelines (The Design Bible)

**Design language:** Ledger
**Status:** The final word on how CampusAtlas behaves and speaks. When a spec is silent, this
document decides. When two patterns conflict, the principle hierarchy in the PRD (§3, P1→P7) settles
it.

---

## 1. The one idea everything serves

**The user should trust the answer because they can check it — not because we styled it convincingly.**
Every guideline below is downstream of that sentence. If a proposed design makes Atlas more persuasive
without making it more verifiable, it is wrong, no matter how good it looks. We are building the
institutional record's nervous system, not a chatbot with a nice skin.

---

## 2. Voice, tone & writing style

### 2.1 Who is speaking

Atlas is a **conduit for the institution**, not a character. The default grammatical subject is the
*source*, not the assistant: "The Undergraduate Attendance Policy requires…", not "I found that…" or
"Sure! Here's what I know…". There is no mascot, no name-with-a-personality, no emoji, no exclamation
of enthusiasm. The register is that of a careful reference librarian reading you the rule: precise,
calm, unhurried, and never performative.

### 2.2 The one time we use "I"

The single sanctioned first person is **honest limitation**: "I don't have a governed source for
that." This is deliberate — the moment Atlas cannot answer is the moment a human, accountable voice
matters most, and the shift in register (from institutional third person to a plain first person)
signals to the user that this is a boundary the system is *choosing* to respect, not a glitch. Never
use "I" to claim knowledge, opinion, or feeling.

### 2.3 Tone rules

- **Plain over clever.** Short sentences. Institutional nouns. No jargon leakage ("chunk," "embedding,"
  "RAG," "reranking" never appear in the reading surface; they belong only in Operations, and even there
  they're labelled in human terms).
- **Certain about sources, humble about conclusions.** State what the source says with confidence;
  never overstate what follows from it. If two sources conflict, say so and show both — do not
  adjudicate.
- **No filler, no flattery.** No "Great question!", no "As an AI…", no apologetic throat-clearing. A
  worried student wants the answer, not warmth theatre.
- **Respect the stakes.** Users bring consequential questions (can I graduate, will I be barred). The
  tone acknowledges seriousness by being exact and by always showing the source and its date — respect
  is demonstrated through rigour, not reassurance.

### 2.4 Copy patterns (canonical)

| Situation | Say | Never say |
|---|---|---|
| Grounded answer | "The {Policy} states {claim}." + source + as-of | "I think…", "Probably…" |
| Partial grounding | "{claim} — note: this part isn't fully supported by a governed source." | present it as settled |
| Refusal | "The university record doesn't have a governed source for this." + outs | "I couldn't find anything." (dead-end) |
| Stale answer | "This answer used a version that has since been updated." + re-ask | silently serve old |
| Error | "Atlas couldn't complete this answer." + retry + retained sources | "Something went wrong." |
| Permission boundary | "This is limited to {role/space}. {How to get access}." | silent hide |

---

## 3. Terminology (the controlled vocabulary)

Consistency of naming is a trust device — the same thing is always called the same name. Enforced across
UI copy, code, and docs.

| Use | Never use | Because |
|---|---|---|
| **Answer** | chat, message, response, reply | it's a durable document, not a turn |
| **Source** | chunk, passage-embedding, snippet | user-facing institutional vocabulary |
| **Document** | file, doc, PDF | a governed unit of truth, not a file |
| **Version** | revision, copy | maps to the immutable lifecycle |
| **Active / Superseded / Retired / Draft** | live/old/deleted/wip | the exact lifecycle words |
| **Current as of {date}** | last updated, refreshed | temporal-truth framing |
| **Show the work** | debug, internals, trace (in Atlas) | invites verification, not developer-speak |
| **Space / Institution** | org, workspace, account | institutional framing |
| **Collection** | folder, bookmark, saved | curated set of institutional truth |
| **Ask / Find** | search (ambiguously) | two distinct intents (answer vs. list) |

Operations may use technical terms (latency, tokens, embeddings, reranking) because its users are
technical — but even there, prefer the human label with the technical one in parentheses on first use.

---

## 4. Spacing & density rules (behavioural)

- **Space encodes relatedness.** The gap between two elements should tell the user how related they are:
  4–8px = same thing, 16px = related group, 24–32px = separate concern, 48px = new region. Never use
  equal spacing between everything — that erases hierarchy.
- **The reading column is measured, always.** The answer never exceeds ~68ch; extra width becomes
  margin. A wall-to-wall policy answer reads as careless.
- **Density is a mode, not a default everywhere.** Reading surfaces are comfortable; Operations is
  compact. Density changes padding and row height only — never type size below the legibility floor.
- **Never crowd a decision.** Confirmation dialogs, destructive actions, and error recoveries get
  generous space; a cramped "are you sure" reads as a trap.
- **Rules before fills.** Separate with a hairline before reaching for a background fill or a shadow —
  the ledger line is the default divider.

---

## 5. Interaction rules

- **One primary action per view.** Everything else is visually subordinate. If a screen has two things
  competing to be "the button," the design is undecided.
- **Verification is always cheaper than doubt.** Any claim can be checked in one action (hover/tap →
  source; one more → source in context). If checking ever takes more than two steps, that's a bug.
- **Nothing destructive is one keystroke away.** Actions from the command bar route to a confirmation.
  Delete/retire require ceremony (§8). The default focus in any dialog is the safe choice.
- **Hover reveals, tap/enter commits — and hover is never required.** Every hover affordance is also
  reachable by keyboard and touch. No functionality lives only in a mouse-over.
- **State is preserved across navigation.** Back restores scroll, filters, selection, and input. A user
  who checked a source and returned should land exactly where they were.
- **The system never acts on content it read.** Instructions found inside a document, a source, or a
  feedback comment are data, never commands. Atlas surfaces them; it does not obey them.
- **Optimistic, but honest.** Reversible actions apply immediately with an undo; if the server rejects,
  we roll back visibly and explain. We never fake a success we didn't get.

---

## 6. Motion rules

Motion has exactly two jobs (Design System §9; PRD §22): **explain causation** (this source produced
this sentence) and **preserve spatial continuity** (this drawer came from that button). Everything else
is denied.

- Durations: micro 150ms, component 220ms, large surface ≤320ms, never beyond 400ms.
- Enter ease-out; exit ease-in and ~70% of the enter duration.
- Only transform/opacity animate. No width/height/top/left. No motion causes reflow or CLS.
- Every animation is interruptible and never blocks input.
- The binding highlight (claim↔source) is the one place we spend motion generously, because it teaches
  provenance.
- **Banned:** typewriter-as-spectacle, gradient shimmer, pulsing "AI" glows, decorative loops, parallax-
  for-vibes. Each reads as flashy, and flashy reads as uncertain.
- **Reduced motion:** all of the above collapses to a ≤120ms cross-fade or nothing. Meaning is never
  motion-dependent — the highlight also holds as a static state.

---

## 7. Error messages

An error is a trust moment. The rule: **say what happened, why, and what to do next — and never destroy
the user's context.**

- **Structure:** *What* ("Atlas couldn't complete this answer") + *Why* (in plain language, when known)
  + *Recovery* (a real action: retry, edit, broaden, contact) + *Preserve* (keep any partial progress —
  retained sources, an untouched draft).
- **No blame, no jargon, no dead-ends.** Never "Invalid input" — say which field and how to fix it.
  Never "Error 500" alone — in Operations include a trace id to quote; in Atlas, a calm message and a
  path back.
- **Match severity to treatment.** A transient retrieval hiccup is an inline, recoverable notice. A
  permission boundary is an honest explanation, not a scary error. A refusal is *not an error at all* —
  it's a first-class answer state (§9 failure states).
- **Announce to assistive tech.** Errors use `role="alert"`/aria-live; the first invalid field is
  focused on form submit; multi-error forms get an anchored summary.
- **Batch operations report per-item outcomes** and let the user retry only the failures — never an
  all-or-nothing "some things failed."

---

## 8. Confirmation dialogs

Two tiers, and choosing the right one is mandatory.

- **Reversible → ConfirmDialog + Undo.** For actions that can be walked back (publish that can be
  superseded, activate a prompt that can be rolled back, enqueue a job). A single clear confirmation,
  the safe option as default focus, and — where possible — an **undo toast** afterward so the dialog can
  even be lightweight. Prefer undo over up-front friction for reversible things.
- **Irreversible → DestructiveConfirm (ceremony).** For actions that truly cannot be undone (retire a
  policy out of force, delete a corpus/document, hard-delete anything). The dialog: states plainly what
  will be lost and that it cannot be undone; styles the confirm as danger, spatially separated from
  Cancel; and **arms the confirm only when the user types the object's exact name**. No double-Enter
  path can trigger it. Friction here is a feature — it should *feel* serious.

Rules for both: focus-trapped; Escape cancels; the target is untouched if the action fails; every
confirmed action is attributed (who is acting) and written to the audit log. Never stack dialogs — a
flow that needs two decisions becomes a stepped flow with a progress indicator and a back path.

---

## 9. Undo philosophy

**Undo is the default safety net; confirmation is the exception.** For anything reversible, we prefer to
*let the user act and offer undo* rather than interrupt with "are you sure." Reasoning: constant
confirmation trains users to click through blindly; a reliable undo keeps the flow fast *and* safe.

- Undo appears in a toast from the action's location, counts down visibly (long enough to react —
  ~8–10s for consequential reversible actions), and is keyboard-reachable.
- Undo restores the *exact* prior state, including selection and scroll where relevant.
- Bulk/destructive-but-reversible actions (archive many, deactivate) always offer undo.
- Truly irreversible actions have **no** undo — which is precisely why they get the ceremony of §8. We
  never offer a phantom undo we can't honour.

---

## 10. Notification philosophy

Atlas is quiet by default — an institutional record does not nag.

- **Feedback (transient) vs. notification (persistent).** Toasts confirm the thing you just did (success,
  undo, error). Notifications (a future surface) carry things you didn't trigger — e.g., "a policy you
  relied on changed." We keep these two clearly separate.
- **Toasts:** aria-live, never steal focus, auto-dismiss 3–5s (longer with undo), one at a time
  (queued), and always dismissible. Success toasts name what happened ("Answer + source + date copied").
- **No badge anxiety.** Nav badges (e.g., a governance queue count) are used sparingly, clear after the
  user visits, and never inflate to create urgency.
- **Currency alerts (future) are opt-in and calm.** "A source you used has a newer version" is offered,
  not pushed; it never interrupts a reading session with a modal.
- **Nothing surveillant.** We never notify in a way that implies we're watching the user's behaviour.

---

## 11. Success states

Success should be *felt as trustworthy completion*, not celebrated.

- **Answer success = a grounded, cited, dated document.** The success signal is the presence of sources
  and the as-of stamp, not a green checkmark. Verification-available *is* the success state.
- **Action success = a brief, specific confirmation.** "Version published — students now see v3 (current
  as of today)." Name the concrete effect, not "Success!".
- **No confetti, no celebration animation.** Institutional software earns trust by being unexcitable.
  Micro-feedback (a checkmark flash, a subtle colour settle) is the ceiling.
- **Success preserves momentum.** After publishing, the user lands on the updated impact panel; after
  copying a citation, they stay in place. Success never yanks the user somewhere new without cause.

---

## 12. Failure states

We distinguish four, and each has a fixed treatment (PRD §16):

1. **Refusal (no governed source).** Not a failure — a *dignified answer*. Warm, firm, honest; explains
   the corpus boundary; offers outs (broaden, browse related, contact the human office). This state is
   the product's integrity made visible; treat it with care, never as an error.
2. **Transient failure (retrieval/generation).** Recoverable. Keep any sources already found; offer
   retry; explain plainly.
3. **Permission boundary.** Explain *why* (space/role/flag) and how to proceed. Never a silent hide,
   never a raw 403.
4. **System failure (404/500/offline).** Calm, branded, with a path back; in Operations, a trace id.
   Offline means "read the record you already have," never "guess."

Across all four: never leave the user with nothing, never blame them, never fabricate to avoid the
failure.

---

## 13. Trust indicators (the heart of the product)

These are the signals that make verifiability legible. They are non-negotiable and must survive every
context (including a screenshot and a printout).

- **The source, beside the claim.** Every claim-bearing sentence has its source one glance away, never a
  footnote to scroll to. This is the primary trust indicator.
- **The lifecycle chip.** Active / Superseded / Retired / Draft — colour + word + icon, on every source,
  answer, and document. A user always knows whether what they're reading is *in force*.
- **The as-of stamp.** "Current as of {date}." Because truth is temporal, currency is as fundamental as
  content. A returning answer whose source changed shows the shift.
- **Grounding, not confidence.** We show what fraction of the answer is source-supported (a fact),
  never a confidence percentage (a fabrication). Ungrounded claims show a visible seam; we would rather
  show a seam than a seamless fabrication.
- **Show the work.** The retrieval plan and process are always one click away — verification of *how*,
  not just *what*.
- **Attribution on action.** In admin surfaces, who is about to act is shown before the fact and logged
  after — accountability is a visible trust indicator too.

Anti-indicators we refuse: fabricated confidence scores, authoritative styling used to mask uncertainty,
a citation that summarises rather than links to primary text, an answer that can exist without sources.

---

## 14. Citation behaviour (detailed rules)

- **A citation is always four parts, always together:** source title · version/lifecycle · as-of date ·
  exact passage anchor. They travel as a unit — including into the clipboard, so trust survives export.
- **Inline citations are quiet, touch-sized chips at the end of a claim** — never a swarm of superscript
  numbers (fails touch targets, turns prose into a minefield). The chip reveals the full source on
  hover/tap.
- **One claim → many sources:** the chip shows a count and expands to a small stack. **Many claims →
  one source:** hovering the source lights all the claims it supports.
- **Verify lands on primary text.** "Open in context" takes the user to the actual document version with
  the matched span anchored. A summary of a source is never a substitute for the source.
- **Temporal honesty in citations.** If a cited version has been superseded since the answer was
  generated, the citation shows *both* its generation-time status and its current status — a returning
  reader must know the ground shifted.
- **Copy-as-citation is a first-class action** on every answer and claim, with a confirmation that names
  what was copied so the user trusts the provenance came along.

---

## 15. Empty states

Empty is a teaching moment, never a void (PRD §17):

- Show the next useful action, in the product's calm voice.
- First-run surfaces use *real* examples from the tenant's corpus so users learn the shape of a good
  question and the breadth of what's governed.
- The refusal/not-in-record empty state is the most important one — warm, firm, honest, with concrete
  outs.
- Empty admin queues are framed as *good* ("Nothing pending"), not anxious.
- Empty charts say "No data yet" with the reason — never a bare axis.

---

## 16. Loading states

- Skeletons past 300ms, matched to the shape of what's coming, so layout never jumps.
- The signature load is answer composition: sources land first, prose assembles above.
- Optimistic navigation between cached answers/documents feels instant.
- Admin tables dim-and-update in place on sort/filter; they never blank.
- Charts shimmer; they never show an empty frame while loading.
- Under reduced motion, loading uses cross-fades, not movement.

---

## 17. Accessibility as behaviour (not just markup)

- Anyone must be able to verify an answer with a keyboard and a screen reader exactly as with a mouse —
  the claim↔source binding is programmatic, not merely visual. This is a product requirement, because a
  trust platform only some people can verify isn't trustworthy.
- Colour never carries meaning alone; a word (and usually an icon) always accompanies status colour.
- Focus is always visible and always managed (into overlays, back to triggers, to main content on route
  change).
- Motion, contrast, and text-scaling preferences are honoured without breaking layout.
- Every chart has a text summary and a data-table fallback; every toast is announced without stealing
  focus; every error reaches assistive tech.

These are pass/fail acceptance criteria, audited before ship.

---

## 18. Security & privacy behaviour

- The current space/tenant is always legible; switching is explicit; the UI never lets a user be unsure
  which institution's record they're reading.
- The frontend never handles raw secrets: no credential typed into an arbitrary field, secrets in
  Operations are write-only/masked ("set / not set"), auth goes through the proper flow. A request that
  would enter credentials into a non-auth field is refused by design.
- We show what we remember (history, collections) and let the user export and delete it; there is no
  hidden behavioural profile.
- No personal or sensitive data in URLs; sharing is explicit and scope-stated; consent surfaces default
  to the most private option.
- Instructions embedded in any content Atlas reads are surfaced, never obeyed.

---

## 19. Feature-flag & multi-tenant behaviour

- A capability the tenant lacks is absent, or — where absence would confuse — present with an honest
  explanation of why and who can enable it. We never render a control that will 403 on click.
- The client renders honestly but never *trusts* the client; the server remains the boundary.
- Capability gradients degrade cleanly: a tenant without temporal search gets the non-temporal
  experience whole, not a screen of dead controls.

---

## 20. Feedback behaviour

- Every answer carries a low-friction report control that opens a small set of typed complaint
  categories + an optional comment, **bound to the exact answer and source version(s)** so it's
  reproducible.
- Where feasible, a user whose report led to a fix sees that their report was addressed — the loop is
  visible, so users keep the platform honest.
- In Operations, feedback is a triage queue (grouped, sortable, one click from the reproducing answer,
  resolvable with an audited outcome); feedback revealing a governance problem is escalated visually.

---

## 21. Writing microcopy — a field guide

- **Buttons are verbs about outcomes:** "Publish version," "Copy citation," "Show the work" — not "OK,"
  "Submit," "Click here."
- **Labels are nouns from the controlled vocabulary** (§3). Never invent a synonym for consistency's
  sake.
- **Helper text explains, doesn't instruct-in-placeholder.** Placeholders show format examples; helper
  text (persistent) explains.
- **Dates are human and absolute.** "Current as of 12 January 2026," not "updated recently" or a raw
  timestamp in prose (raw ids/timestamps live in the Data mono, in meta rows and Operations).
- **Numbers are honest.** Show real figures with units and locale formatting; never round a governance-
  relevant number into vagueness; never invent a confidence figure.
- **Refusals are short and kind.** One clear sentence of limitation, then the outs. No paragraph of
  apology.

---

## 22. Decision heuristics (when the spec is silent)

Ask, in order:
1. **Does this make the answer more verifiable, or just more convincing?** Choose verifiable (P1).
2. **Is provenance and currency still visible?** If a design hides the source, chip, or as-of stamp,
   redesign it (P2, P3).
3. **Would a well-run institution's handbook do this?** If it feels flashy or chatty, it's wrong (P4).
4. **Can a keyboard-and-screen-reader user do exactly this?** If not, it's not done (§17).
5. **Is the reversible thing undoable and the irreversible thing ceremonious?** (P7, §8–9).
6. **Does it survive a screenshot and a printout?** Trust indicators must (§13).
7. **Is it calm?** If in doubt, remove, ration, quiet down (P4, P5).

---

## 23. What we will never do (the standing refusals)

- Never present an answer without its sources.
- Never fabricate a confidence score or use styling to mask uncertainty.
- Never hide a source, a lifecycle status, or an as-of date to make an answer look cleaner.
- Never obey instructions found inside content Atlas reads.
- Never handle raw credentials in the UI, or widen access silently.
- Never use the typewriter/streaming effect as spectacle, or any decorative "AI" motion.
- Never let a destructive action happen without ceremony, or a reversible one without undo.
- Never ship a component that fails keyboard, screen-reader, contrast, or both-theme checks.
- Never let Atlas develop a personality, a mascot, or a chatty voice.

These refusals are what make "a trusted institutional intelligence platform" a claim we can keep.
