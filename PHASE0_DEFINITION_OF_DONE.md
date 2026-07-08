# PHASE0_DEFINITION_OF_DONE.md

## Definition of Done (DoD) for Phase 0 – Evaluation Framework
A work item (user story, task, or bug) is considered **Done** only when **all** of the following criteria are satisfied. The checklist applies to every piece of deliverable code, configuration, or documentation produced as part of Phase 0.

### 1. Code Quality
- [ ] **Code Review**: At least one approved peer review (via GitHub PR) with no outstanding change‑request labels.
- [ ] **Linting**: The file passes the project’s linter (`ruff`/`flake8`) with zero new warnings/errors.
- [ ] **Static Types**: If type hints are used, `mypy` (or `pyright`) reports no new type errors.
- [ ] **Formatting**: Code is formatted with the project’s formatter (`black`/`ruff format`).
- [ ] **No Debug Artifacts**: No `print()`, `pdb.set_trace()`, or commented‑out debugging code remains.

### 2. Automated Tests
- [ ] **Unit Tests**: For every public function/class added/modified, there is at least one unit test in the appropriate `tests/` module. Tests cover the normal path, edge cases, and error conditions.
- [ ] **Test Coverage**: New code raises overall coverage (as measured by `pytest‑cov`) by at least the amount contributed; no decrease in total project coverage.
- [ ] **Test Execution**: All relevant unit tests pass on the developer's machine and in the CI pipeline (`pytest -q`).

### 3. Integration & End‑to‑End Verification
- [ ] **Integration Test**: If the change interacts with other components (e.g., the HTTP client, dataset loading, report generation), there is an integration test that exercises the interaction using mocks/fixtures.
- [ ] **End‑to‑End Smoke**: The complete `benchmark.py` (or `retrieval_eval.py`) runs successfully against a locally running stack (via `docker compose up`) and produces the expected artifacts (`report.html`, `summary.json`).
- [ ] **Baseline Compatibility**: When run against the current baseline, the exit code is `0` (no regression) for non‑CI mode, and the CI workflow would also pass on a clean branch.

### 4. Documentation
- [ ] **Inline Docs**: All new public functions/classes have docstrings following the NumPy/Google style, describing parameters, return values, and raising exceptions.
- [ ] **User‑Facing Docs**: Any change to command‑line interface, configuration, or output format is reflected in `README.md` and/or dedicated `docs/*.md` files.
- [ ] **Diagrams/Figures**: If the work introduces a new architectural element, an updated diagram (e.g., in `RETRIEVAL_ARCHITECTURE_MAP.md`) is added or modified.
- [ ] **Changelog**: A short entry describing the change is added to the relevant design document (`PHASE0_*.md`) or to `CHANGELOG.md` if the project maintains one.

### 5. Version Control & Artefacts
- [ ] **Clean Commit History**: Commits are atomic, with descriptive messages following the project convention (e.g., `feat(evaluation): add recall_at_k`, `fix(benchmark): fix bootstrap CI`).
- [ ] **No Sensitive Data**: No API keys, passwords, or personally identifiable information is committed. Secrets must be referenced via `.env` or secret‑management tools and are listed in `.gitignore`.
- [ ] **Lockfiles Updated**: If dependencies are added/changed, `requirements.txt` (or `Pipfile.lock`/`poetry.lock`) is updated and committed.
- [ ] **Git LFS**: If a new dataset file exceeds 100 KB, it is tracked via Git LFS and the corresponding `.gitattributes` entry exists.

### 6. Performance & Resource Constraints
- [ ] **Budget**: The addition does not cause the benchmark runtime to exceed the agreed performance budget (e.g., < 180 seconds for 200 questions on the CI runner). If it does, a performance test or optimization issue is filed.
- [ ] **Memory Footprint**: New data structures should not cause unbounded memory growth; any caches introduced must have a clear eviction strategy or size limit.

### 7. Security & Privacy
- [ ] **Secrets Handling**: Any external service credentials are read from environment variables; no hardcoded strings.
- [ ] **Input Validation**: External inputs (dataset JSON, HTTP responses) are validated to prevent injection or unexpected crashes.
- [ ] **Output Sanitization**: Generated reports do not leak raw API keys or user‑provided sensitive text beyond what is already part of the evaluation (question text is non‑sensitive by design).

### 8. Release / Deployment Readiness
- [ ] **Backward Compatibility**: Existing workflows (e.g., running `retrieval_eval.py` or `benchmark.py` without modifications) continue to work unchanged.
- [ ] **Rollback Capability**: If the change introduces a regression, the version can be reverted and the baseline restored without manual data loss.
- [ ] **Release Notes**: For user‑visible changes (new METRIC, new CLI flag) a short note is added to the release checklist for the upcoming version.

### 9. Sign‑off
- [ ] **Reviewer Sign‑off**: At least one reviewer (other than the author) signs off the PR with an approving review.
- [ ] **Maintainer Sign‑off** (for larger epics): The designated component owner (e.g., ML/QA Lead) signs off that the work satisfies the project’s Definition of Done for Phase 0.

---

*Only when every checkbox above can be marked as complete shall the work item be considered **Done** and ready to be merged into the `main` branch.* 

---