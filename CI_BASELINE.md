# CI Baseline

The recorded result of the **first** CI run against the canonical repository
(PR #1, `chore/canonical-codebase` → `main`). This is the reference point for
every future PR: a change should not add new failures beyond this baseline, and
should ideally remove some.

> **How to fill this in:** open PR #1, let the workflows finish, then record each
> job's result below (✓ pass / ✗ fail) with a one-line note. Failures are
> expected and *meaningful* — before Sprint 6.1, CI was green only because there
> was no real code to test. **Do not fix anything to make CI green here** — lint
> and formatting are technical debt tracked separately, not correctness bugs.

**Run:** _pending — populate after PR #1's first CI run._
**Commit:** _<sha>_ · **Date:** _<yyyy-mm-dd>_

## Workflows (`.github/workflows/`)

| Workflow | Job | Result | Notes |
| --- | --- | --- | --- |
| `ci.yml` | Backend — ruff | ⏳ | Expected ✗ (~696 issues; tech debt) |
| `ci.yml` | Backend — mypy | ⏳ | `\|\| true` in CI, so non-blocking; record findings |
| `ci.yml` | Backend — pytest | ⏳ | Runs a subset; query/admin/generation tests are `--ignore`d |
| `ci.yml` | Frontend — lint | ⏳ | |
| `ci.yml` | Frontend — tsc `--noEmit` | ⏳ | |
| `ci.yml` | Frontend — build | ⏳ | |
| `ci.yml` | Infrastructure | ⏳ | compose validation |
| `quality-gates.yml` | Quality gates | ⏳ | evaluation thresholds |
| `security.yml` | Security | ⏳ | |
| `docker-build.yml` | Docker build | ⏳ | |
| `smoke-tests.yml` | Smoke tests | ⏳ | |
| `deployment-validation.yml` | Deployment validation | ⏳ | |
| `release.yml` | Release | ⏳ | likely tag-gated |
| `pipeline.yml` | Pipeline | ⏳ | |

## Summary (fill after run)

- Backend: ⏳
- Frontend: ⏳
- Infrastructure: ⏳
- Quality Gates: ⏳
- Security: ⏳

## Known-expected failures (not to be "fixed" for baseline)
- Backend ruff: ~696 lint issues (183 auto-fixable). Technical debt — separate track.
- Backend mypy: type findings likely; non-blocking in `ci.yml`.
- Any correctness defects still open per `DEFECT_REGISTER.md` (P0-1, P1-2).
