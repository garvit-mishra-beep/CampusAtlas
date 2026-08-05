"""Identity & Access Management (Phase 16) — an independent platform layer.

Provides authentication abstraction (`AuthProvider` → `Principal`), a policy-driven
authorization model (roles → permissions, with resource-scoped checks), and FastAPI
dependency helpers (`require_permission`, `require_role`, `require_super_admin`, …).

Design rules:
* Authorization never depends on the authentication mechanism — everything is
  expressed against a `Principal`, so JWT/OAuth/LDAP can be added by writing a new
  `AuthProvider` with zero changes to policy or endpoints.
* Permissions are policy-driven and centralized — endpoints never check role strings.
* Backward compatible — the existing X-Actor-Id stand-in is the default provider,
  and the legacy `CurrentActor`/`AdminActor` deps keep working unchanged.
* Independent — this package does not modify the RAG, retrieval, evaluation,
  observability, or learning layers.
"""
