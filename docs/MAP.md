# Documentation Map

This catalog maps every document in the SLM system to its architectural hierarchy.

## [00-Overview]
- [CHANGELOG.md](00-overview/CHANGELOG.md): Version history.
- [GLOSSARY.md](00-overview/GLOSSARY.md): System terminology definitions.
- [FAQ.md](00-overview/FAQ.md): Common institutional questions.

## [01-Product]
- [PRD.md](01-product/PRD.md): Product scope.
- [PROJECT_CONTEXT.md](01-product/PROJECT_CONTEXT.md): Domain descriptions.
- [ROADMAP.md](01-product/ROADMAP.md): Production milestones.

## [02-Architecture]
- [TECH_SPEC.md](02-architecture/TECH_SPEC.md): Pipeline diagrams and flows.
- [DECISIONS.md](02-architecture/DECISIONS.md): Architectural Decision Records.
- [GRAPH_TOPOLOGY.md](02-architecture/GRAPH_TOPOLOGY.md): Service DAG layouts.
- [ARCHAEOLOGY.md](02-architecture/ARCHAEOLOGY.md): Architecture reassessment log.

## [03-Engineering]
- [SCHEMA.md](03-engineering/SCHEMA.md): Database schemas.
- [PROMPTS.md](03-engineering/PROMPTS.md): Production prompt registry.
- [AGENT_ROLES.md](03-engineering/AGENT_ROLES.md): Pipeline worker contracts.
- [AGENT_PROMPTS.md](03-engineering/AGENT_PROMPTS.md): JSON interfaces.
- [MODEL_REGISTRY.md](03-engineering/MODEL_REGISTRY.md): Active serving checkpoints.
- [HALLUCINATION_GUARD.md](03-engineering/HALLUCINATION_GUARD.md): Sentence entailment checks.
- [AGENT_MEMORY.md](03-engineering/AGENT_MEMORY.md): Session Redis payload cache.
- [PROMPT_REGRESSION.md](03-engineering/PROMPT_REGRESSION.md): Evaluator CI gates.
- [API.md](03-engineering/API.md): Swagger REST schemas.
- [EVALUATION.md](03-engineering/EVALUATION.md): Evaluation metrics and benchmarks.

## [04-Operations]
- [ENV.md](04-operations/ENV.md): Environment configs.
- [SETUP.md](04-operations/SETUP.md): Local installation steps.
- [DEPLOYMENT.md](04-operations/DEPLOYMENT.md): ECS clusters.
- [LOCAL_LLM_SETUP.md](04-operations/LOCAL_LLM_SETUP.md): Local Ollama serving.
- [PERFORMANCE.md](04-operations/PERFORMANCE.md): stage latency budgets.
- [OBSERVABILITY.md](04-operations/OBSERVABILITY.md): Alerting rules.
- [INCIDENT_RUNBOOK.md](04-operations/INCIDENT_RUNBOOK.md): Ops runbooks.
- [CHAOS_ENGINEERING.md](04-operations/CHAOS_ENGINEERING.md): Fault validations.

## [05-Security]
- [SECURITY.md](05-security/SECURITY.md): Access rules and protections.
- [DATA_POISONING.md](05-security/DATA_POISONING.md): Checksum gates.
- [MULTI_TENANCY.md](05-security/MULTI_TENANCY.md): Department scopes.

## [06-Governance]
- [GOVERNANCE.md](06-governance/GOVERNANCE.md): Ingestion sign-offs workflows.
- [AUDIT.md](06-governance/AUDIT.md): Retention constraints.

## [07-Compliance]
- [COMPLIANCE.md](07-compliance/COMPLIANCE.md): FERPA requirements.
- [DATA_PRIVACY.md](07-compliance/DATA_PRIVACY.md): Student deletion rights.

## [08-Business]
- [PRICING.md](08-business/PRICING.md): Costs model.
- [TERMS_OF_USE.md](08-business/TERMS_OF_USE.md): Institutional usage policies.
- [MARKETPLACE.md](08-business/MARKETPLACE.md): Publisher textbooks portal.

## [09-Reference]
- [CLAUDE.md](09-reference/CLAUDE.md): coding agent instructions.
- [CONVENTIONS.md](09-reference/CONVENTIONS.md): Linters configs.
- [ONBOARDING.md](09-reference/ONBOARDING.md): reading paths.
- [DX.md](09-reference/DX.md): Automation scripts.
- [TESTING.md](09-reference/TESTING.md): Test commands commands.
- [CONTRIBUTING.md](09-reference/CONTRIBUTING.md): PR processes.
- [BUGS.md](09-reference/BUGS.md): Bug log template.
