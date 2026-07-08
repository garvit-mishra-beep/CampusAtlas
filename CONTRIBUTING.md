# Contributing to CampusAtlas

CampusAtlas is engineered as a production platform, not a demo. These rules keep
history clean, reviews focused, and verification evidence easy to follow. They
are not optional.

## The one rule that dominates all others

**One defect, one PR.** A pull request fixes exactly one tracked issue and does
nothing else. If you notice a second problem while fixing the first, log it in
[DEFECT_REGISTER.md](DEFECT_REGISTER.md) and open a separate PR.

## PR standards

1. **One defect per PR.** No bundling unrelated fixes.
2. **Every bug fix ships with a regression test** that fails before the fix and
   passes after. For confirmed defects this is the strict-`xfail` guard in
   `backend/tests/verification/` flipping to a plain pass.
3. **No mixed refactors.** A behavioral fix and a refactor are two PRs.
4. **No opportunistic cleanup.** Lint, formatting, renames, and dead-code
   removal are their own PRs, never riders on a fix. (The ~696 ruff issues are
   tracked as debt, not fixed alongside correctness work.)
5. **CI must not regress.** A PR may not add failures beyond
   [CI_BASELINE.md](CI_BASELINE.md). Reducing failures is welcome.
6. **Evaluation must not regress.** Retrieval/answer/grounding metrics may not
   drop below the canonical baseline (see the evaluation quality gate).

## Workflow

```
Reproduce → Regression test → Minimal fix → Verify (test flips) → Commit → PR
```

- **Reproduce first.** Do not open a fix PR for a defect that isn't reproduced
  and listed in `DEFECT_REGISTER.md`.
- **Verify by execution**, not by reading. Run the regression test and confirm
  the flip.

## Branch & commit conventions

- Branches: `fix/<slug>`, `docs/<slug>`, `chore/<slug>`, `perf/<slug>`.
- One logical change per commit; Conventional Commits style
  (`fix(retrieval): …`, `docs: …`, `chore(ci): …`).
- Base fix branches on `main` once the canonical repo is merged; rebase (don't
  merge) to keep history linear.

## PR checklist (paste into the PR description)

- [ ] Fixes exactly one issue from `DEFECT_REGISTER.md` (ID: ____)
- [ ] Regression test added/updated and shown flipping fail → pass
- [ ] No unrelated refactor, cleanup, or formatting changes
- [ ] CI failures ≤ `CI_BASELINE.md` (no new failures)
- [ ] Evaluation metrics not regressed (if retrieval/generation touched)
- [ ] `DEFECT_REGISTER.md` status/PR column updated

## Documentation

Design decisions go in [docs/adr/](docs/adr/), not in commit messages or chat.
Factual status lives in `CURRENT_STATE.md`. Scope boundaries live in
`V1_SCOPE.md`.
