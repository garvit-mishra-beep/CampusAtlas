# CampusAtlas — Frontend Design System Specification

**Design language:** Ledger
**Purpose:** The single source of truth for every visual and interaction primitive in CampusAtlas.
Designers build Figma from this; engineers implement tokens and components from this; QA audits
against this.
**Stack targets:** Tailwind CSS (token layer), shadcn/ui + Radix (behaviour layer), Framer Motion
(motion layer), CSS custom properties (theme layer).

---

## 0. The Ledger language in one page

CampusAtlas looks the way a well-kept institutional ledger looks: ruled, exact, quiet, and
authoritative. The whole system is built from a few convictions:

- **Ink on paper, not glass on gradient.** Surfaces are near-paper, text is near-ink, and colour is
  rationed. The default screen is almost monochrome; colour appears only to carry *meaning*
  (lifecycle status, semantic state), never decoration. This is the opposite of the "AI-native"
  gradient-and-glow aesthetic, and that opposition is the point (PRD P4).
- **Serif for the record, sans for the tools, mono for the facts.** Three type roles map to three
  kinds of content: the *answer/document* reads in a scholarly serif; the *interface* runs in a
  hyperlegible humanist sans; *data, ids, citations, and code* sit in a mono. The reader always knows
  what kind of thing they're looking at from its typeface alone.
- **The rule line is the motif.** Hairline rules (1px, low-contrast) organise the interface the way
  ledger lines organise a page — separating without shouting. We prefer a rule to a shadow, a border
  to a fill, restraint to emphasis.
- **Every status is a chip with a word on it.** Colour never carries meaning alone; a lifecycle or
  state colour always co-occurs with a text label and usually an icon (accessibility and trust in one
  rule).

Everything below is the disciplined expression of those four convictions.

---

## 1. Design tokens — architecture

We use a **three-tier token model** so that themes, density, and brand can flex without rewriting
components:

1. **Primitive tokens** — raw values, no meaning. `--blue-600: #2563EB`, `--space-4: 16px`. Never used
   directly in components.
2. **Semantic tokens** — meaning, theme-aware. `--color-fg`, `--color-surface`, `--color-status-active`.
   Components use *only* these. They remap between light and dark, and between density modes.
3. **Component tokens** — component-scoped, derived from semantic. `--source-card-border`,
   `--command-bar-bg`. Used only inside their component; they inherit from semantic tokens so a
   global theme change propagates.

Rule: a component may reference component tokens and semantic tokens. It may **never** reference a
primitive directly. This is what lets us ship a high-contrast theme, a print theme, or a tenant
brand tint by swapping one layer.

Tokens are declared as CSS custom properties on `:root` (light), `:root[data-theme="dark"]`, and
density/`prefers-contrast` variants, then surfaced to Tailwind via `theme.extend` so utilities like
`bg-surface` and `text-fg` resolve to the semantic layer.

```css
/* Tier 1 — primitives (excerpt) */
:root {
  --blue-50:#F1F5FD; --blue-100:#E4ECFC; --blue-500:#3B82F6; --blue-600:#2563EB; --blue-700:#1D4ED8;
  --green-100:#DCFCE7; --green-600:#16A34A; --green-700:#15803D;
  --amber-100:#FEF3C7; --amber-600:#D97706; --amber-700:#B45309;
  --red-100:#FEE2E2; --red-600:#DC2626; --red-700:#B91C1C;
  --slate-50:#F8FAFC; --slate-100:#F1F5F9; --slate-200:#E2E8F0; --slate-300:#CBD5E1;
  --slate-400:#94A3B8; --slate-500:#64748B; --slate-600:#475569; --slate-700:#334155;
  --slate-800:#1E293B; --slate-900:#0F172A; --slate-950:#020617;
  --paper:#FCFCFB;      /* warm near-white, the "page" */
  --ink:#111418;        /* near-black with a hint of warmth, the "ink" */
}
```

Reasoning for the paper/ink primitives: pure `#FFFFFF`/`#000000` reads as clinical and, on large
reading surfaces, fatigues the eye. A warm near-white page and a soft near-black ink evoke printed
institutional documents — the exact register we want (PRD §2.2).

---

## 2. Color system

### 2.1 Semantic color tokens (light)

```css
:root {
  /* surfaces */
  --color-page: var(--paper);          /* app background */
  --color-surface: #FFFFFF;            /* cards, panels raised off the page */
  --color-surface-sunken: var(--slate-50);
  --color-surface-hover: var(--slate-100);

  /* text */
  --color-fg: var(--ink);              /* primary text — 15.8:1 on page */
  --color-fg-muted: var(--slate-600);  /* secondary — 7.0:1 */
  --color-fg-subtle: var(--slate-500); /* tertiary, meta — 4.6:1 */
  --color-fg-onAccent: #FFFFFF;

  /* lines — the ledger motif */
  --color-line: var(--slate-200);      /* hairline rules, dividers */
  --color-line-strong: var(--slate-300);

  /* brand accent — rationed */
  --color-accent: var(--blue-600);     /* interactive, links, focus */
  --color-accent-hover: var(--blue-700);
  --color-accent-weak: var(--blue-50);

  /* focus ring */
  --color-ring: var(--blue-600);

  /* lifecycle / status — meaning-bearing, never decorative */
  --color-status-active: var(--green-700);    --color-status-active-bg: var(--green-100);
  --color-status-superseded: var(--amber-700); --color-status-superseded-bg: var(--amber-100);
  --color-status-retired: var(--slate-600);    --color-status-retired-bg: var(--slate-200);
  --color-status-draft: var(--blue-700);        --color-status-draft-bg: var(--blue-50);

  /* semantic feedback */
  --color-success: var(--green-700); --color-success-bg: var(--green-100);
  --color-warning: var(--amber-700); --color-warning-bg: var(--amber-100);
  --color-danger:  var(--red-700);   --color-danger-bg:  var(--red-100);
  --color-info:    var(--blue-700);  --color-info-bg:    var(--blue-50);

  /* grounding — the trust signal */
  --color-grounded: var(--slate-300);     /* the quiet underline under supported prose */
  --color-ungrounded: var(--amber-600);   /* the visible seam under low-support prose */
}
```

### 2.2 Semantic color tokens (dark)

Dark mode is a **separately tuned tonal system**, not an inversion (a11y: color-dark-mode). We lift
surfaces with tone rather than borders, desaturate accents so they don't vibrate on dark, and
re-verify every pair for contrast.

```css
:root[data-theme="dark"] {
  --color-page: #0C0E12;               /* deep slate, not black — reduces halation */
  --color-surface: #14171D;
  --color-surface-sunken: #0F1216;
  --color-surface-hover: #1B1F26;

  --color-fg: #EDEFF2;                 /* 14.2:1 on page */
  --color-fg-muted: #A6AEBB;           /* 6.8:1 */
  --color-fg-subtle: #7E8695;          /* 4.6:1 */

  --color-line: #262B33;
  --color-line-strong: #333A44;

  --color-accent: #6BA1FF;             /* lightened; 6.1:1 on surface */
  --color-accent-hover: #8BB6FF;
  --color-accent-weak: #16213A;
  --color-ring: #6BA1FF;

  --color-status-active: #57D08A;      --color-status-active-bg: #12291D;
  --color-status-superseded: #E7B45B;  --color-status-superseded-bg: #2C2312;
  --color-status-retired: #9AA3B0;     --color-status-retired-bg: #23272E;
  --color-status-draft: #7FB0FF;        --color-status-draft-bg: #16213A;

  --color-success:#57D08A; --color-success-bg:#12291D;
  --color-warning:#E7B45B; --color-warning-bg:#2C2312;
  --color-danger:#F0817C;  --color-danger-bg:#2E1614;
  --color-info:#7FB0FF;    --color-info-bg:#16213A;

  --color-grounded:#3A424E;
  --color-ungrounded:#E7B45B;
}
```

### 2.3 Color usage rules

- **Colour is rationed.** On a typical reading screen, the only saturated colour is the accent on a
  single interactive element and any lifecycle chips present. If a screen has more than ~three
  saturated hues competing, something is wrong (PRD P4, P5).
- **Status colour is always paired with a label** (`color-not-only`). The green of "Active" never
  appears without the word.
- **The accent is for interaction, not branding.** Blue means "you can act here" (links, focus,
  primary buttons), not "this is important." Importance is carried by type scale and position, not
  colour (visual-hierarchy).
- **Every foreground/background pair in this doc meets AA**; the primary reading pair (ink on paper)
  targets AAA. Verify with a contrast tool before shipping any new pair (color-accessible-pairs).
- **Tenant brand tint** is permitted only as a *single* accent remap (the `--color-accent` family),
  never a recolouring of surfaces or status — so a tenant's blue can become their maroon without
  touching the meaning-bearing palette or breaking contrast.

### 2.4 High-contrast and print themes

- `:root[data-contrast="more"]` strengthens `--color-fg-subtle` to meet AAA, thickens `--color-line`,
  and increases focus-ring width. Triggered by `prefers-contrast: more` and a user setting.
- A print stylesheet flattens to ink-on-white, expands citations to full references (source, version,
  as-of date), and removes interactive chrome — because a printed Atlas answer must remain a
  self-verifying document (PRD §12).

---

## 3. Typography

### 3.1 The three type roles

| Role | Family | Used for | Why |
|---|---|---|---|
| **Record** (serif) | Crimson Pro | Answer prose, document body, source passages, headings on reading surfaces | Reads as an official document; gives the answer institutional gravity (PRD §2.2) |
| **Interface** (sans) | Atkinson Hyperlegible | All UI chrome, labels, buttons, tables, admin surfaces | Maximum character disambiguation → accessibility as a first principle; neutral, calm |
| **Data** (mono) | JetBrains Mono | Citations' version ids, checksums, trace ids, numbers in tables, code, diffs | Tabular figures prevent layout shift; signals "this is an exact fact, not prose" |

Reasoning for a serif in a modern app: it is the single most effective way to *not look like a
chatbot*. Every AI product uses a geometric or grotesque sans; a scholarly serif for the answer body
instantly reframes the content as a document to be read, not a message to be skimmed. It is used with
discipline — only on genuinely readable content, never on dense UI where its lower x-height would hurt
legibility.

`font-display: swap`; only the weights actually used are loaded and the two critical faces (Record
regular, Interface regular) are preloaded (perf: font-loading, font-preload). Numbers use tabular
figures wherever they sit in columns (`number-tabular`).

### 3.2 Type scale

A modular scale (ratio ≈ 1.25, hand-tuned at the small end for UI density). Sizes in rem (root 16px).

| Token | px | line-height | Role | Usage |
|---|---|---|---|---|
| `text-display` | 40 | 1.1 | Record | Reading-surface page titles (rare) |
| `text-h1` | 32 | 1.15 | Record | Document titles |
| `text-h2` | 25 | 1.2 | Record | Section headings in answers/documents |
| `text-h3` | 20 | 1.3 | Record/Interface | Sub-sections, panel titles |
| `text-answer` | 18 | 1.6 | Record | **Answer body** — the most-read text in the product |
| `text-body` | 16 | 1.5 | Interface | Default UI text, forms |
| `text-sm` | 14 | 1.45 | Interface | Secondary UI, table cells |
| `text-xs` | 12.5 | 1.4 | Interface/Data | Meta, chip labels, as-of stamps |
| `text-data` | 13 | 1.5 | Data (mono) | Ids, numbers, code |

Rules: body text never below 16px on mobile (`readable-font-size`, avoids iOS zoom); the answer body
is 18px because it is long-form reading and deserves it; line-height 1.5–1.65 for reading text
(`line-height`); measure capped at 68ch for the answer column and 75ch elsewhere (`line-length`).

### 3.3 Weights and hierarchy

Hierarchy is built from **size, weight, and space — not colour** (visual-hierarchy, weight-hierarchy).

- Record: 400 body, 600 headings, 500 for emphasised runs. (Crimson Pro's 700 reserved for the rare
  display title.)
- Interface: 400 body, 500 labels/buttons, 600 section headers. Never 700 in UI — it reads shouty
  against the calm baseline.
- Data: 400 default, 500 for emphasised figures.

Letter-spacing: default per family; a slight negative tracking (−0.01em) on large Record headings for
optical tightness; **positive** tracking (+0.04em) only on all-caps micro-labels (which we use
sparingly). Body text never gets tight tracking (`letter-spacing`).

### 3.4 Tailwind wiring

```js
// tailwind.config — theme.extend (excerpt)
fontFamily: {
  record: ['"Crimson Pro"', 'Georgia', 'serif'],
  sans:   ['"Atkinson Hyperlegible"', 'system-ui', 'sans-serif'],
  mono:   ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
},
fontSize: {
  'display':['2.5rem',  {lineHeight:'1.1'}],
  'h1':     ['2rem',    {lineHeight:'1.15'}],
  'h2':     ['1.5625rem',{lineHeight:'1.2'}],
  'h3':     ['1.25rem', {lineHeight:'1.3'}],
  'answer': ['1.125rem',{lineHeight:'1.6'}],
  'body':   ['1rem',    {lineHeight:'1.5'}],
  'sm':     ['0.875rem',{lineHeight:'1.45'}],
  'xs':     ['0.78rem', {lineHeight:'1.4'}],
  'data':   ['0.8125rem',{lineHeight:'1.5'}],
},
```

---

## 4. Spacing

A **4px base, 8px rhythm** system (`spacing-scale`). Everything is a multiple of 4; section-level
spacing steps in 8s. The scale is deliberately short — a constrained scale forces rhythm.

| Token | px | Typical use |
|---|---|---|
| `space-0` | 0 | reset |
| `space-1` | 4 | icon-to-label, tight inline gaps |
| `space-2` | 8 | control padding, chip internals |
| `space-3` | 12 | compact stacks |
| `space-4` | 16 | default component padding, form field gaps |
| `space-5` | 20 | card padding |
| `space-6` | 24 | between related groups |
| `space-8` | 32 | between sections |
| `space-10` | 40 | major section breaks |
| `space-12` | 48 | page-level vertical rhythm |
| `space-16` | 64 | reading-surface top breathing room |

Vertical rhythm tiers (`section-spacing-hierarchy`): 16 within a group, 24 between groups, 32 between
sections, 48 between major page regions. Density mode (see §6) scales component padding down one step
(`space-4`→`space-3`) without touching the type scale, giving admins tighter tables without shrinking
text below legibility. Whitespace is used to *group*, not merely to pad (`whitespace-balance`) — the
distance between two elements should encode how related they are.

---

## 5. Grid & layout

### 5.1 The reading layout (Atlas)

The signature layout is **three columns**: `[nav | canvas | evidence]`.

- **Nav rail** — 240px (collapsible to 56px icon rail). Collections, History.
- **Canvas** — fluid, but the *content* inside is capped at 68ch and centred, with the extra width
  becoming margin. This is the most important layout rule in the product: the answer is a measured
  reading column, never a full-bleed wall of text (`line-length-control`).
- **Evidence Rail** — 360px fixed (desktop). The source cards.

At `<1280px` the Evidence Rail becomes a summonable overlay; at `<1024px` the nav rail collapses to
icons; at `<768px` everything is one column and the Evidence Rail is a peel-up sheet behind a
persistent "Sources (n)" bar (PRD §21).

### 5.2 The console layout (Operations)

A **persistent left sidebar (256px) + content area**, and the content area uses a 12-column fluid grid
with a `max-w-[1600px]` cap so ultra-wide monitors don't stretch tables to unreadable widths
(`container-width`). Dense tables span the full content width; dashboards use the 12-col grid with KPI
tiles at 3–4 columns each.

### 5.3 Z-index scale

A named, enumerated scale so layering never becomes a guessing game (`z-index-management`):

```
--z-base:0; --z-raised:10; --z-sticky:20; --z-rail:30;
--z-dropdown:40; --z-overlay:50; --z-drawer:60; --z-dialog:70;
--z-command:80; --z-toast:90; --z-tooltip:100;
```

The command bar sits above drawers and dialogs (you can always summon it); toasts above the command
bar (feedback always visible); tooltips top-most.

---

## 6. Breakpoints & responsive rules

Systematic breakpoints (`breakpoint-consistency`), mobile-first (`mobile-first`):

| Name | Min width | Primary target | Reading layout |
|---|---|---|---|
| `base` | 0 | phone portrait | 1 column, Evidence as peel-up sheet |
| `sm` | 480 | large phone | 1 column, larger type |
| `md` | 768 | tablet portrait | canvas + collapsible nav; Evidence overlay |
| `lg` | 1024 | tablet landscape / small laptop | canvas + Evidence Rail; nav as icons |
| `xl` | 1280 | laptop | full three-column |
| `2xl` | 1600 | desktop | three-column with wider margins; console cap |

Responsive laws (non-negotiable): no horizontal scroll on any main content (`horizontal-scroll`);
`min-h-dvh` not `100vh` (`viewport-units`); fixed bars reserve safe padding for content beneath
(`fixed-element-offset`, `scroll-and-fixed-element-coexistence`); safe-area insets respected for the
mobile "Sources" bar and any bottom CTA (`safe-area-compliance`); viewport meta never disables zoom
(`viewport-meta`). Density adapts: gutters widen on larger screens (`adaptive-gutters-by-breakpoint`).

---

## 7. Elevation

We prefer **rules over shadows** (the ledger motif). Elevation is used sparingly and consistently
(`elevation-consistent`); a raised surface is distinguished first by a hairline border, then by the
smallest shadow that reads. Five levels, no more:

| Level | Use | Light | Dark |
|---|---|---|---|
| `e0` flat | page, inline surfaces | no shadow, `--color-line` border | same |
| `e1` raised | cards, source cards | `0 1px 2px rgba(15,23,42,.04)` + border | border only (tone lift) |
| `e2` overlay | dropdowns, popovers | `0 4px 12px rgba(15,23,42,.08)` | `0 4px 16px rgba(0,0,0,.4)` |
| `e3` drawer | side drawers, sheets | `0 8px 28px rgba(15,23,42,.12)` | `0 8px 32px rgba(0,0,0,.5)` |
| `e4` dialog | modals, command bar | `0 16px 48px rgba(15,23,42,.16)` | `0 16px 56px rgba(0,0,0,.6)` |

In dark mode, elevation is carried mostly by surface tone (each level ~1 step lighter) plus a subtle
shadow, because large soft shadows read poorly on dark (a11y: color-dark-mode). Shadows use the ink
hue, never pure black in light mode, so they feel like paper shadows, not drop-shadows.

---

## 8. Borders & radius

**Borders** are the primary separation device. Standard hairline is 1px `--color-line`; a stronger
1px `--color-line-strong` for emphasis; focus and selected states use a 2px accent border or ring.
Dividers between table rows are hairline; section rules are hairline with more surrounding space, not
a heavier line — weight comes from space, not ink.

**Radius** — a restrained scale. Institutional, not bubbly.

```
--radius-none:0;   --radius-sm:4px;   --radius-md:6px;
--radius-lg:8px;   --radius-xl:12px;  --radius-pill:999px;
```

- Inputs, buttons, cells: `radius-sm` (4px) — crisp, document-like.
- Cards, panels, source cards: `radius-md`–`lg` (6–8px).
- Dialogs, drawers, command bar: `radius-xl` (12px).
- Chips/badges: `radius-sm` (4px), **not** pill — we deliberately avoid the fully-rounded pill because
  it reads as consumer/playful; a lightly-rounded rectangle reads as a document tag. `radius-pill`
  exists only for avatars and count bubbles.

Consistency rule: a given component uses one radius across all its states; we never round a card more
on hover (that would shift bounds and read as flashy).

---

## 9. Motion & animation timing

Motion has two licences only — causal and spatial (PRD §22). Tokens:

```
--dur-instant:80ms;   --dur-fast:150ms;   --dur-base:220ms;   --dur-slow:320ms;
--ease-out: cubic-bezier(.16,1,.3,1);     /* enter */
--ease-in:  cubic-bezier(.4,0,1,1);       /* exit */
--ease-inout: cubic-bezier(.4,0,.2,1);
--spring-soft: 380 spring, damping 30;     /* finger-tracking, card press */
```

Rules: micro-interactions `--dur-fast`; component transitions `--dur-base`; larger surfaces (drawer,
dialog) `--dur-slow`, never beyond. Enter uses `--ease-out`, exit `--ease-in` and ~70% of enter
duration (`exit-faster-than-enter`). Only `transform`/`opacity` animate (`transform-performance`); no
width/height/top/left animation ever. Every animation is interruptible and non-blocking. Staggered
reveals (source cards landing, table rows) step 30–40ms per item (`stagger-sequence`). All of the
above collapses to a single ≤120ms cross-fade — or nothing — under `prefers-reduced-motion`.

Framer Motion usage: shared layout animations (`layout` prop) for the source-card expand and the
Evidence Rail summon (spatial continuity); `AnimatePresence` for drawers/dialogs/toasts;
`useReducedMotion()` gates every non-trivial animation. We never use Framer for decorative loops.

Signature motion — **the binding highlight**: hovering a claim animates a highlight from the claim to
its source card along the rail (a brief connective sweep, 150ms, opacity+transform), then settles both
in a held highlight state. This is the one place we spend motion budget generously, because it
*teaches provenance* (`motion-meaning`).

---

## 10. Icons

- **Library:** Phosphor (`@phosphor-icons/react`), regular weight as default, chosen for its even
  stroke and slightly humanist terminals that sit well beside Atkinson and Crimson. Bold weight for
  active/selected nav only. **No emoji as icons, ever** (`no-emoji-icons`).
- **Sizing tokens:** `icon-xs:16`, `icon-sm:18`, `icon-md:20` (default), `icon-lg:24`, `icon-xl:32`.
  One stroke weight per layer (`stroke-consistency`); filled vs. outline never mixed at the same
  hierarchy level (`filled-vs-outline-discipline`).
- **Semantic icon set (fixed mappings):** Active → `SealCheck`; Superseded → `ClockCounterClockwise`;
  Retired → `Archive`; Draft → `PencilLine`; Source → `Quotes`; Show-the-work → `PathBranch`;
  Grounding → `LinkSimple`; Refusal → `Prohibit`; Feedback → `ChatDots`; Audit → `ListChecks`;
  Temporal/as-of → `Calendar`. These are canonical — the same concept always uses the same glyph
  across the product (`icon-style-consistent`).
- **Colour:** icons inherit `currentColor`; they carry meaning only alongside text or with an
  `aria-label` (`aria-labels`); contrast ≥ 3:1 for UI glyphs (`icon-contrast`). Icon-only buttons
  always have an accessible label and a ≥44px hit area (`touch-target-minimum`).

---

## 11. Illustration & imagery style

Atlas is almost image-free by conviction — an institutional record does not need spot illustrations,
and stock-y "AI" imagery would betray the whole aesthetic. Where we need a visual:

- **Empty states** use a single, restrained line-drawing motif (thin monoline, one accent, drawn on
  the ledger-rule grid) — a document, a shelf, a stamp — never a cartoon mascot or a 3D blob.
- **Diagrams** (e.g., a retrieval-plan visualisation in show-the-work) are drawn in the same monoline
  language: hairline nodes and edges, labels in the Data mono, status in semantic colour.
- **No photography** in the core product. If a tenant supplies a crest/logo, it appears only in the
  chrome at small size with correct clear space (`correct-brand-logos`), never as decoration.

Reasoning: the absence of illustration *is* the visual identity — the seriousness of a reference work.
Every image we add must survive the question "would a well-designed institutional handbook include
this?"

---

## 12. Charts & data visualization

Charts appear in Operations (observability, evaluation, corpus analytics) and, later, as answer
content. They follow strict discipline because misleading data viz is a trust failure.

### 12.1 Chart palette

A categorical sequence tuned for both themes and for colourblind safety, always *supplemented* by
line-style/shape so colour is never the only channel (`pattern-texture`, `color-not-only`):

```
--chart-1:#2563EB (blue)   --chart-2:#0891B2 (cyan)   --chart-3:#16A34A (green)
--chart-4:#D97706 (amber)  --chart-5:#7C3AED (violet)  --chart-6:#DC2626 (red)
```

Series 1–3 are the default trio (distinct hue *and* distinct dash pattern: solid/dashed/dotted). Grid
lines are `--color-line` (low-contrast, never competing with data — `gridline-subtle`). Data-to-
background contrast ≥ 3:1, data labels ≥ 4.5:1 (`contrast-data`).

### 12.2 Chart type mapping (from data intent)

| Intent | Chart | Notes |
|---|---|---|
| Metric over time (latency, grounding coverage, request volume) | **Line** | area fill 20% only when a single series; distinguish series by dash not colour alone |
| Anomaly/alert monitoring (error spikes, refusal-rate jumps) | **Line with highlights** | anomaly marked by shape (circle) + text annotation, not colour (`anomaly` a11y) |
| KPI vs target (grounding ≥ threshold, citation-verify ≥ 100%) | **Bullet/KPI tile** | value always visible as text, target as a marker, qualitative bands labelled with thresholds |
| Composition (lifecycle distribution, language mix) | **Horizontal stacked bar** | not pie — >5 categories and we need exact comparison (`no-pie-overuse`) |
| Distribution (score histograms in evaluation) | **Bar/histogram** | |
| Relationship (a retrieval graph, entity links) | **Node-link diagram** | monoline, our illustration language |

Pie/donut is effectively banned (only ≤3 categories, and even then a bar is usually clearer).

### 12.3 Chart rules (universal)

Every chart: has a visible legend near the chart (`legend-visible`), interactive legend to toggle
series (`legend-interactive`); shows exact values on hover *and* keyboard focus (`tooltip-on-interact`,
`tooltip-keyboard`, `focusable-elements`); labels axes with units and locale-formatted numbers
(`axis-labels`, `number-formatting`); provides a **data-table fallback** and an aria text summary of
the key insight (`data-table`, `screen-reader-summary`); shows a skeleton while loading and a
meaningful empty state with the reason when there is no data (`loading-chart`, `empty-data-state`);
shows an error state with retry on load failure, never a broken frame (`error-state-chart`); reflows
or simplifies on mobile (fewer ticks, horizontal bars — `responsive-chart`); and respects
reduced-motion by rendering final state immediately (`animation-optional`). Interactive points have
≥44px touch targets (`touch-target-chart`). For data-heavy tenants, CSV/PNG export is offered
(`export-option`). Library: **Recharts** for standard charts (React-native, accessible base, SVG),
with a Canvas path (via a lightweight downsampling layer) reserved for >1,000-point series
(`large-dataset`).

---

## 13. Tables

Tables are the workhorse of Operations and must be dense, legible, and fully accessible.

- **Density:** row height 40px default, 32px in density mode; cell padding `space-3`/`space-2`. Numbers
  right-aligned in the Data mono with tabular figures (`number-tabular`), text left-aligned, status as
  chips.
- **Structure:** sticky header; hairline row rules (not zebra fills by default — zebra is opt-in for
  very wide tables); a subtle hover row highlight (`--color-surface-hover`) for tracking across
  columns; the first column can be pinned.
- **Sorting/filtering:** column headers sortable with `aria-sort` reflecting state (`sortable-table`);
  filters live above the table and persist in the URL; sorting/filtering dims-and-updates in place,
  never blanks the table.
- **Selection & batch:** checkbox column; a batch-action bar rises from the bottom when rows are
  selected, stating the count and the actions; destructive batch actions confirm and are undoable
  (`undo-support`).
- **Scale:** virtualized beyond ~50 rows (`virtualize-lists`); server-side pagination for large sets;
  a visible total count.
- **Empty/loading/error:** skeleton rows on load; a helpful empty state (not a blank grid); an error
  row-region with retry.
- **Responsive:** below `lg`, a table reshapes into a prioritised card list showing key columns with
  the rest behind an expander — never a horizontal-scrolling 12-column slab (`horizontal-scroll` ban).

---

## 14. Forms

Forms appear in Studio (versioning), Operations (prompts, dictionary, schedules, settings), and auth.
They follow strict, humane rules (forms domain):

- **Labels are always visible**, above the field, never placeholder-only (`input-labels`). Required
  fields marked with an asterisk *and* a legend (`required-indicators`).
- **Helper text is persistent** below complex fields (`input-helper-text`); placeholders show *format
  examples*, not instructions.
- **Validation on blur, not keystroke** (`inline-validation`); errors appear directly below the field
  in `--color-danger`, with cause + fix, never just "invalid" (`error-placement`, `error-clarity`);
  the first invalid field is auto-focused on submit (`focus-management`); multi-error forms get a
  summary with anchor links at the top (`error-summary`). Errors are announced via role="alert"
  (`aria-live-errors`).
- **Correct input types & autofill** for the right mobile keyboard and system autofill
  (`input-type-keyboard`, `autofill-support`); password fields (auth only) have a show/hide toggle
  (`password-toggle`). We never ask for secrets outside the proper auth/secret flow (PRD §24).
- **Submit feedback:** the button enters a loading state and is disabled during the request
  (`loading-buttons`, `submit-feedback`), then resolves to success or a recoverable error.
- **Long forms auto-save drafts** (`form-autosave`); dismissing a form with unsaved changes confirms
  (`sheet-dismiss-confirm`). Fields are grouped with fieldset/legend or clear visual grouping
  (`field-grouping`); read-only differs visibly from disabled (`read-only-distinction`); disabled
  controls are 0.4 opacity + not interactive (`disabled-states`).
- **Progressive disclosure** for advanced options (`progressive-disclosure`) — e.g., a prompt's
  advanced parameters are folded until asked for. Mobile inputs are ≥44px tall (`touch-friendly-input`).
- **Implementation:** React Hook Form for state, Zod for schema and inference, a shared `<Field>`
  wrapper that binds label+control+helper+error and wires aria attributes automatically so no engineer
  can forget them.

---

## 15. Cards

- **SourceCard** (the hero card): `e1` elevation, `radius-md`, `space-5` padding. Header row = document
  title (Interface 500) + LifecycleChip; sub-row = AsOfStamp (Data mono, `text-xs`, `--color-fg-subtle`)
  + document type; body = the supporting passage in Record serif with the matched span emphasised
  (background `--color-accent-weak`, not a garish highlight); footer = "Open in context" link. Hover
  raises to `e1`+border-accent and triggers the binding highlight. Selected/active (bound to the hovered
  claim) shows a 2px accent left-border — the "you are here" rule line.
- **Standard content card:** `e1`, `radius-lg`, hairline border, `space-5` padding; title, optional
  meta row, body, optional footer actions. Press gives a subtle 0.99 scale (`scale-feedback`), never a
  bounds shift (`stable-interaction-states`).
- **MetricTile / KPI card:** compact; label (Interface `text-xs` uppercase micro-label), value (Data
  mono, `text-h2`, tabular), delta vs. previous (semantic colour + arrow icon + text), and a target
  marker where relevant. Value is *always* text, never encoded only in a bar (`bullet` a11y).

Cards never nest more than one level; a card inside a card inside a card is a density smell — use a
list or a table instead.

---

## 16. Panels & drawers

- **Evidence Rail** is a *panel* (persistent, in-layout) on desktop and a *sheet* (overlay, peel-up) on
  mobile — same content, different container by breakpoint.
- **Drawers** (side, `e3`) carry contextual depth without leaving the page: show-the-work, a document's
  version timeline, an audit entry's before/after. They slide from the trigger's edge, are dismissible
  by Escape / overlay-click / a clear close control (`modal-escape`), trap focus while open, and return
  focus to the trigger on close. Width: 420px (contextual) to 640px (rich, e.g., diff view). Overlay
  scrim 40–50% (`scrim-and-modal-legibility`).
- **Popovers** (`e2`) for small, transient detail (a lifecycle chip's history, a metric's definition) —
  positioned by Radix, dismиss on outside-click/Escape, never trap focus.

---

## 17. Dialogs

Dialogs are for decisions, not for content (content goes in drawers/pages). Two kinds:

- **ConfirmDialog** (reversible action): `e4`, `radius-xl`, centred, focus-trapped, animates from
  centre with a scale+fade (`modal-motion`). Title states the action, body states the consequence,
  primary button is the action (accent), secondary is Cancel (default). Escape and overlay dismiss.
- **DestructiveConfirm** (irreversible): the same shell but the primary button is `--color-danger`,
  spatially separated from Cancel (`destructive-emphasis`), *disabled until* the user types the exact
  object name into a confirmation field, and the body plainly states "This cannot be undone" and what
  will be lost. No accidental-double-Enter path can trigger it.

Dialogs never stack more than one deep; a dialog that would open another dialog is redesigned into a
step flow. Multi-step flows show a progress indicator and allow back (`multi-step-progress`).

---

## 18. Menus & context menus

- **Dropdown menus** (Radix): `e2`, `radius-md`, `space-1` item padding, 40px item height (44 on
  touch), icon+label items, sections divided by hairline rules, destructive items grouped last and in
  danger colour (`destructive-nav-separation`). Full keyboard nav (arrows, type-ahead, Escape); current
  selection marked.
- **Context menus** (right-click in Operations tables/cards) mirror the row's available actions,
  permission-filtered — a user never sees an action they can't perform. On touch, the same actions are
  reachable via an explicit overflow (`⋯`) control, because right-click doesn't exist there
  (`overflow-menu`).
- **Overflow menus** appear whenever actions exceed the available inline space rather than cramming
  (`overflow-menu`).

---

## 19. Search & the command bar

The command bar is the product's spine (PRD §7.1) and its most distinctive component, so it is
specified tightly.

- **Invocation:** `⌘K`/`Ctrl-K` anywhere; also the persistent focused bar on Ask/Home. `e4`, centred,
  `radius-xl`, 640px wide, animates in from centre-top with a fast scale+fade.
- **Anatomy:** a single input in Interface `text-body`; a mode indicator (left) that shifts as intent is
  detected (Ask / Find / Navigate / Act); a results region below grouped by kind (Answers, Documents,
  Collections, Actions), each item with an icon, a label, and a right-aligned hint (shortcut or type);
  a footer with the active key hints.
- **Intent detection:** natural language → Ask; a name match → Navigate; a verb or `>` → Act; `#` →
  Collections; `@` → people (admin). The mode indicator and the primary hint always tell the user what
  Enter will do — no surprise actions, and Act items always route to a confirmation, never fire
  (PRD §7.1).
- **Behaviour:** debounced query (`debounce-throttle`); keyboard-first (arrows, Enter, Escape, Tab to
  cycle groups); recent and suggested queries when empty (`search-accessible`); results are
  permission- and tenant-scoped; nothing destructive is ever one keystroke away.
- **Accessibility:** a combobox pattern (`role="combobox"`/`listbox`/`option`, `aria-activedescendant`),
  focus returns to origin on close, results announced politely.

The standalone **Find** results view (list mode) reuses the same query semantics but renders a full,
filterable results page with provenance furniture on every row (PRD §13).

---

## 20. Keyboard navigation & shortcuts

Keyboard is first-class (PRD P6). The global model:

| Keys | Action |
|---|---|
| `⌘K` / `Ctrl-K` | Command bar |
| `/` | Focus the query bar (Ask) |
| `g` then `h/c/o` | Go to Home / Collections / Operations |
| `j` / `k` | Next / previous item (lists, tables, source cards) |
| `[` / `]` | Previous / next **citation** in an answer (source-stepping) |
| `s` | Toggle show-the-work drawer |
| `e` | Toggle Evidence Rail (mobile/overlay) |
| `c` | Copy-as-citation on the focused claim |
| `?` | Keyboard help overlay |
| `Esc` | Close top-most overlay / clear selection |

Rules: shortcuts are discoverable (the `?` overlay, and hints in menus/command bar); they never
override browser/AT shortcuts (`keyboard-shortcuts`); every drag interaction (e.g., reordering) has a
keyboard alternative (`keyboard-shortcuts`); focus is always visible (`focus-states`) and managed on
route change and overlay open/close (`focus-on-route-change`, `escape-routes`). Tab order always
matches visual order.

---

## 21. Focus states

A single, unmistakable focus treatment across the product: a 2px `--color-ring` ring at a 2px offset
(so it never touches the element's own border), `radius` matching the element. In high-contrast mode
the ring thickens to 3px. Focus is **never** removed (`focus-states`); `:focus-visible` is used so mouse
users don't see rings on click but keyboard users always do. Focus-within on composite widgets (source
card, table row) lifts the container subtly so the user knows which group they're in. On overlay open,
focus moves in and is trapped; on close, it returns to the trigger — no focus is ever lost to the void.

---

## 22. Hover states

Hover is an enhancement, never a requirement (`hover-vs-tap`) — every hover-revealed affordance is also
reachable by tap/focus. Standard hovers: interactive surfaces shift to `--color-surface-hover`; links
underline-on-hover (and are underlined-always in body prose for clarity); buttons darken one accent
step; cards raise one elevation step *without moving bounds*. All hover transitions are
150–220ms (`hover states with smooth transitions`). The signature hover is the claim↔source binding
(§9). Cursor is `pointer` on everything clickable (`cursor-pointer`). Hover never triggers a
destructive or navigational side effect — only reveals affordances.

---

## 23. Touch behaviour

- Targets ≥44×44 with ≥8px spacing (`touch-target-size`, `touch-spacing`); hit areas extended beyond
  small glyphs via padding/hitSlop (`no-precision-required`).
- `touch-action: manipulation` to kill the 300ms delay (`tap-delay`); visual press feedback within
  100ms (`tap-feedback-speed`, `press-feedback`).
- The Evidence Rail summon is a deliberate tap on the "Sources (n)" bar or a peel-up drag with a clear
  affordance (`swipe-clarity`), never a hidden swipe. We don't hijack horizontal swipe on content
  (`gesture-conflicts`) or block system gestures/back-swipe (`system-gestures`, `gesture-nav-support`).
- Every gesture has a visible-control alternative (`gesture-alternative`); primary touch targets stay
  clear of the notch/home indicator/safe areas (`safe-area-awareness`).

---

## 24. Desktop behaviour

Desktop is where the power user lives, so we lean into it: hover affordances, keyboard shortcuts,
right-click context menus, multi-select with shift/ctrl, the persistent three-column reading layout and
the persistent console sidebar, and denser tables. Pointer-fine devices get tighter targets and hover
tooltips; we detect via `@media (hover:hover) and (pointer:fine)` rather than assuming. Large screens
prefer the sidebar/rail layout over overlays (`adaptive-navigation`), and content is capped so
ultra-wide monitors add margin, not line-length.

---

## 25. Dark mode & light mode

Both themes are designed together and tested independently (`dark-mode-pairing`), never inferred from
one another. Light mode is the default (institutional documents live on light paper), dark mode is a
first-class equal for late-night study and admin on-call. The switch is instant, persisted per user,
and defaults to `prefers-color-scheme`. The theme toggle stamps `data-theme` on `:root`; every semantic
token remaps (§2). Verified independently: contrast pairs, elevation legibility (tone-based in dark),
status-chip distinguishability, focus-ring visibility, and chart palette. Images/illustrations use
`currentColor` monoline so they theme automatically; the one crest/logo asset ships in both tonal
variants. Nothing is hard-coded to a hex in a component — a screen that "only looks right in light
mode" is a bug.

---

## 26. States catalogue (every component's obligatory states)

Every interactive component must specify and implement: **default, hover, focus-visible, active/pressed,
selected, disabled, loading, error, empty (where applicable), and skeleton.** Reviews reject any
component missing a state. State transitions animate within the motion budget (`state-transition`),
never snap for major changes and never linger. Interaction states are equally distinct in both themes
(`state-contrast-parity`).

---

## 27. Accessibility (system-level acceptance criteria)

Restating the design-system obligations as auditable criteria (full treatment in PRD §20 and UX
Guidelines):

- Contrast AA everywhere, AAA for the reading pair; verified per pair.
- Status/meaning never by colour alone; label + often icon.
- Full keyboard operability; visible focus; managed focus; escape routes.
- Screen-reader semantics for the claim↔source binding, charts (summary + table), toasts (aria-live),
  errors (role=alert), sort state (aria-sort), and combobox (command bar).
- Reduced-motion and text-scaling honoured without layout breakage.
- Touch targets ≥44px; hit areas padded.

These are pass/fail gates in QA, not guidelines.

---

## 28. Content & density modes

Two density modes, user-selectable, defaulting by surface: **Comfortable** (reading surfaces — larger
padding, 18px answer type) and **Compact** (Operations — one padding step tighter, 32px rows). Density
changes padding and row height only; it never shrinks type below the legibility floor. This lets a
registrar pack a screen without us shipping a separate "pro" app.

---

## 29. Tailwind & shadcn integration notes

- Semantic tokens are exposed as Tailwind theme colours (`bg-surface`, `text-fg-muted`,
  `border-line`, `text-status-active`) so components read intention, not hex.
- shadcn/ui components are adopted as *behavioural* bases (Radix a11y) and **restyled** to the Ledger
  language — we replace their default radii, shadows, and colour mappings with our tokens, and we
  never ship a shadcn component with its stock look, because "looks like shadcn" is exactly the
  templated appearance the brief forbids. The generated components are a starting structure, not the
  final skin.
- Framer Motion wraps the components that need shared-layout/presence motion; a `<Motion>` reduced-
  motion gate is applied globally.
- A `<Field>` primitive standardises form a11y; a `<DataTable>` primitive standardises table a11y,
  virtualization, and responsive reshaping; a `<Chart>` primitive standardises the legend/tooltip/
  table-fallback/empty/loading obligations so no chart can ship non-compliant.

---

## 30. Do / Don't quick reference

**Do:** ration colour; separate with rules; measure the reading column; pair every status colour with a
word; keep motion causal or spatial; make everything keyboard-reachable; test both themes; cap
line-length; show values as text on charts; confirm-and-audit consequential actions.

**Don't:** use gradients or glows for vibes; animate width/height; use the typewriter effect as
spectacle; use pills for status; nest cards three deep; hide affordances behind hover-only; ship a
shadcn component with its stock skin; encode meaning in colour alone; let a table scroll horizontally on
mobile; invent a confidence percentage.
