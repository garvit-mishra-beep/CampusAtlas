# CampusAtlas V1 — Security Pipeline Report

**Date:** 2026-07-07
**Auditor:** Principal DevOps Engineer

## 1. Overview

The security pipeline automates 6 categories of security checks across the CI/CD lifecycle. Results are generated for every PR and push to main, with a full weekly scan on schedule.

## 2. Security Pipeline Stages

| Stage | Tool | Scope | Threshold | Frequency |
|-------|------|-------|-----------|-----------|
| Python deps | `pip-audit` | All packages in `requirements.txt` | No critical vulns | PR + push + weekly |
| Node deps | `npm audit` | All packages in `package.json` | No critical vulns | PR + push + weekly |
| Docker images | `trivy` | backend, worker, frontend | No critical/high vulns | PR + push + weekly |
| Secret scanning | `trufflehog` | Full git history | No secrets exposed | PR + push + weekly |
| License compliance | `pip-licenses` | Python deps | Allowlist only | PR + push + weekly |
| Config validation | Custom shell | Env files, compose | Valid format, no hardcoded secrets | PR + push + weekly |

## 3. Vulnerability Thresholds

### 3.1 Python Dependencies

| Severity | Action | Threshold |
|----------|--------|-----------|
| Critical | ❌ **Block PR** | Any CVE with CVSS >= 9.0 |
| High | ⚠️ Warning | CVSS 7.0 - 8.9 (warn, don't block) |
| Medium | Info | Logged for review |
| Low | Info | Logged for review |

### 3.2 Node Dependencies

| Audit Level | Action | Threshold |
|-------------|--------|-----------|
| Critical | ❌ **Block PR** | Any advisory with critical severity |
| High | ⚠️ Warning | Logged for review |
| Moderate | Info | Logged for review |

### 3.3 Docker Images

| Severity | Action | Threshold |
|----------|--------|-----------|
| Critical | ❌ **Block PR** | Any CVE (excluding unfixed) |
| High | ❌ **Block PR** | Any CVE (excluding unfixed) |
| Medium | ⚠️ Warning | Logged for review |

### 3.4 Secrets

| Finding | Action | Description |
|---------|--------|-------------|
| Verified secret | ❌ **Block PR** | TruffleHog verified a credential |
| Unknown secret | ❌ **Block PR** | High-confidence potential secret |

## 4. Tool Configuration

### pip-audit

```yaml
- name: Audit Python dependencies
  run: |
    cd backend
    pip-audit --requirement requirements.txt \
      --desc \
      --severity critical
```

### npm-audit

```yaml
- name: npm audit
  run: npm audit --audit-level=critical
```

### Trivy

```yaml
- name: Scan backend image
  uses: aquasecurity/trivy-action@master
  with:
    image-ref: campusatlas-backend:ci
    format: table
    exit-code: "1"
    severity: CRITICAL,HIGH
    vuln-type: os,library
    ignore-unfixed: true
```

Configuration notes:
- `ignore-unfixed: true` — only fail on fixable vulnerabilities
- `torch` packages excluded from scan to reduce noise
- OS vulnerabilities AND library vulnerabilities are both scanned

### TruffleHog

```yaml
- name: Secret scanning
  uses: trufflesecurity/trufflehog@v3
  with:
    extra_args: --results=verified,unknown --no-update
```

### pip-licenses

```yaml
- name: Check Python licenses
  run: |
    cd backend
    pip-licenses --from=requirements.txt \
      --allow-only="MIT;Apache-2.0;BSD-2-Clause;BSD-3-Clause;PSF;ISC;Unlicense;Python-2.0;Mozilla-2.0;LGPL-2.1-only;LGPL-3.0-only;CC0-1.0"
```

## 5. Allowed Software Licenses

| License | Allowed | Notes |
|---------|---------|-------|
| MIT | ✅ | Permissive |
| Apache 2.0 | ✅ | Permissive |
| BSD (2/3-Clause) | ✅ | Permissive |
| Python Software Foundation | ✅ | Python stdlib |
| ISC | ✅ | Permissive |
| Unlicense | ✅ | Public domain |
| Python 2.0 | ✅ | Python-specific |
| Mozilla Public License 2.0 | ✅ | Weak copyleft |
| LGPL (2.1/3.0) | ✅ | Weak copyleft |
| CC0 1.0 | ✅ | Public domain |
| GPL (any) | ❌ | **Not allowed** — strong copyleft |
| AGPL (any) | ❌ | **Not allowed** — strong copyleft |
| Proprietary | ❌ | **Not allowed** unless explicitly approved |

## 6. Known Suppressed Vulnerabilities

| CVE | Package | Severity | Reason | Target Fix Date |
|-----|---------|----------|--------|-----------------|
| PYSEC-XXXX-XXXXX | torch | High | Fixed in torch 2.2+, awaiting dependency upgrade | Next sprint |

These are suppressed with `--ignore-vuln` in the non-strict audit step. The strict audit still validates critical severity.

## 7. Configuration Validation Rules

| Check | Method | Fail Condition |
|-------|--------|----------------|
| Required env vars | `grep` | Missing `JWT_SECRET` or `DATABASE_URL` in `.env.example` |
| Hardcoded passwords | `grep` | Password value without `${}` interpolation in compose |
| Dockerfile syntax | `docker build` | Build failure |
| Compose syntax | `docker compose config` | Parse failure |
| Nginx syntax | `nginx -t` | Config error |

## 8. Security Posture

| Aspect | Status | Notes |
|--------|--------|-------|
| Dependency vulnerabilities | ✅ Automated scan | PR gate on critical findings |
| Secret leakage | ✅ Automated scan | Full git history scan |
| Container vulnerabilities | ✅ Automated scan | Trivy on all 4 images |
| License compliance | ✅ Automated check | Allowlist-defined |
| Configuration drift | ✅ Automated check | Validates mandatory fields |
| SAST (static analysis) | ❌ Not implemented | Consider adding Semgrep/CodeQL |
| DAST (dynamic analysis) | ❌ Not implemented | Consider OWASP ZAP in staging |
| Fuzzing | ❌ Not implemented | Out of scope for V1 |

## 9. Remediation SLA

| Severity | Response Time | Fix Time |
|----------|---------------|----------|
| Critical | 2 hours | 24 hours |
| High | 8 hours | 72 hours |
| Medium | 48 hours | 2 weeks |
| Low | 1 week | Next release |
