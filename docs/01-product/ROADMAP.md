# SLM — 90-Day Launch Roadmap

**Goal:** Take SLM from current scaffold (docs + architecture decided) to a live pilot serving one real department, with the Golden Rule (`"Information not found in the university knowledge base."`), <5s latency, and Tier 1/2/3 governance all enforced in production — not just specified.

**Structure:** Three 30-day phases, each ending in a hard go/no-go gate. Nothing moves to the next phase until its gate criteria are met.

---

## Phase 1 — Days 1–30: Foundation (Build the pipeline end-to-end)

**Objective:** A single internal user can upload a document, ask a question, and get a grounded, cited answer — on the real stack, even if rough.

| Days | Workstream | Deliverable | Owner |
|---|---|---|---|
| 1–5 | Infra | Postgres + Qdrant + Redis + Temporal stood up in dev (docker-compose or local k8s); CI pipeline running tests on push | Platform |
| 1–5 | Auth | JWT + bcrypt auth, role model (student/faculty/admin), tier-aware access middleware | Backend |
| 6–12 | Ingestion | Upload endpoint → Temporal workflow: Marker/Unstructured parsing → structural-semantic chunking → bge-large-en-v1.5 embedding → Qdrant upsert with full payload schema (`tier_level`, `department`, `checksum`, etc.) | Backend + ML |
| 6–12 | Frontend skeleton | Next.js app shell, auth flow, file upload UI, basic chat UI (no streaming yet) | Frontend |
| 13–20 | Retrieval | Hybrid (dense+sparse) Qdrant query with tier/department payload filters, RRF fusion, bge-reranker-v2-m3 cross-encoder reranking | ML |
| 13–20 | Generation | vLLM serving Qwen2.5-14B-Instruct (or Llama-3.1-8B for dev), grounding-constrained prompt from `PROMPTS.md`, streaming response | ML + Backend |
| 21–26 | Grounding guard | Exact-string "Information not found" path wired; concurrent per-sentence entailment check running alongside streaming (not blocking it) | ML |
| 21–26 | Citations | Citation payload (document, page, section) returned with every answer; PDF highlight-overlay viewer wired to citation source | Frontend |
| 27–30 | Internal dogfood | 5–10 internal team members upload real course material and use the system daily | Whole team |

**Phase 1 Gate (Day 30) — must all be true to proceed:**
- [ ] End-to-end flow works: upload → index → ask → grounded cited answer, no manual steps
- [ ] "Information not found" returns correctly when evidence is absent (tested deliberately with off-topic questions)
- [ ] Tier filtering provably restricts retrieval (a Tier-3-only document never surfaces when a Tier-1-only filter is applied)
- [ ] p50 end-to-end latency under 5s on dev hardware (p95 can still be rough)
- [ ] Zero unhandled exceptions in a 1-hour internal dogfood session

---

## Phase 2 — Days 31–60: Hardening (Make it correct and observable under real conditions)

**Objective:** The system is accurate enough and instrumented enough to trust with a real, non-technical pilot group.

| Days | Workstream | Deliverable | Owner |
|---|---|---|---|
| 31–37 | Eval suite | Golden Q&A set per product domain (Learning / Campus Knowledge / Academic Productivity), automated grounding-rate + citation-accuracy scoring, wired into CI (`PROMPT_REGRESSION.md`) | ML |
| 31–37 | Governance workflow | Real Tier 1 approval flow (who can mark something "official"), tier-change audit trail, content quarantine path for flagged/duplicate documents | Backend + Product |
| 38–45 | Load testing | Locust load test simulating realistic concurrent query volume for the pilot department's size; tune vLLM batching, Qdrant shard sizing, Redis cache hit rate | Platform + ML |
| 38–45 | Observability | Prometheus dashboards live for GPU queue depth, retrieval/rerank latency, cache hit rate, "not found" rate; Sentry wired; alert thresholds set per `OBSERVABILITY.md` | Platform |
| 46–52 | Security pass | Auth review, path-traversal tests, dependency scan, tier-bypass attempt tests (can a student query retrieve Tier-1-restricted content meant for faculty only, etc.) | Security |
| 46–52 | Multi-tenancy check | Department-level isolation verified — cross-department leakage tests pass | Backend |
| 53–60 | Content seeding | Real Tier 1/2/3 content ingested for the pilot department (academic regulations, one or two course's worth of faculty notes, reference material) — not synthetic test data | Pilot department + Content team |
| 53–60 | UAT | 10–15 real students from the pilot department use it in a closed beta, structured feedback collected | Pilot department |

**Phase 2 Gate (Day 60) — must all be true to proceed:**
- [ ] Grounding-rate eval score above agreed threshold (e.g., ≥95% correct grounded/not-found classification on the golden set)
- [ ] p95 latency under 5s under realistic pilot-scale concurrent load
- [ ] Zero cross-tenant or cross-tier data leakage in adversarial testing
- [ ] Real pilot content ingested and tier-approved through the actual governance workflow, not seeded manually
- [ ] UAT feedback reviewed; no "trust-breaking" issues open (hallucinated policy answers, wrong citations, etc.)

---

## Phase 3 — Days 61–90: Pilot Launch (Go live with the real department)

**Objective:** SLM is live for the pilot department's full student population, with the operational muscle to respond if something breaks.

| Days | Workstream | Deliverable | Owner |
|---|---|---|---|
| 61–67 | Production deploy | ECS Fargate services live, GPU autoscaling layer (Modal/Baseten or EKS GPU pool) live, PgBouncer tuned, production secrets/config finalized per `ENV.md` | Platform |
| 61–67 | Runbooks live | `INCIDENT_RUNBOOK.md` validated against at least one simulated incident (e.g., GPU saturation, Qdrant node loss) before go-live | Platform |
| 68–72 | Compliance/legal check | `DATA_PRIVACY.md`, `TERMS_OF_USE.md`, `COMPLIANCE.md` reviewed by an actual legal/compliance stakeholder, not just AI-drafted | Legal/Compliance |
| 68–72 | Launch comms | Student-facing onboarding materials, faculty briefing on how content gets added/approved, support contact path | Product/Comms |
| 73–80 | Soft launch | Opened to the full pilot department (not just UAT group), traffic ramped gradually, on-call rotation active | Whole team |
| 81–87 | Monitor & stabilize | Daily review of grounding-rate, latency, and "not found" rate dashboards; fast-follow fixes for anything UAT didn't catch | Whole team |
| 88–90 | Launch retro + Phase 2 roadmap | Formal retro against success metrics; scope confirmed for next 90 days (additional departments, Phase 2 web ingestion per `ROADMAP.md`) | Product |

**Phase 3 / Launch Gate (Day 90) — definition of a successful launch:**
- [ ] Pilot department fully live, real students using it without a manual onboarding step from the team
- [ ] p95 latency under 5s sustained over a full week of real production traffic
- [ ] Grounding-rate and "not found" accuracy holding at or above the Phase 2 eval threshold under real queries, not just the golden set
- [ ] At least one on-call incident (real or drilled) handled using the runbook without improvisation
- [ ] No unresolved P0/P1 trust issues (any hallucinated policy/regulation answer is treated as P0)

---

## Cross-Cutting Risks to Track Weekly

| Risk | Why it matters | Mitigation owner |
|---|---|---|
| GPU autoscaling cost overrun | vLLM autoscaling under real load can spike cost fast if not capped | Platform |
| Tier 1 content approval bottleneck | If only one person can approve official content, ingestion stalls | Product + Pilot department |
| Grounding-rate regression from a prompt change | Any edit to `PROMPTS.md` must pass `PROMPT_REGRESSION.md` before deploy — no exceptions, even under launch pressure | ML |
| Pilot department content not ready in time | Phase 2 content seeding (Days 53–60) is the most likely schedule slip — start sourcing real documents in Phase 1, not Phase 2 | Pilot department |
| Legal/compliance review starting too late | `TERMS_OF_USE.md`/`COMPLIANCE.md` need real legal eyes before Day 68, not after | Legal |

---

## What "90 Days" Does Not Include

To keep this roadmap honest: full multi-department rollout, Phase 2 (URL/HTML ingestion) and Phase 3 (lecture transcripts) from the product roadmap, the faculty content-management tooling, and the marketplace concept are explicitly **out of scope** for this 90-day window. This roadmap's only job is one department, live, trustworthy, and fast.
