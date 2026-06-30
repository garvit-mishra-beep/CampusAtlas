import os
import shutil
import re

# 1. Define files and their categories
FILE_CATEGORIES = {
    # 00-overview
    "CHANGELOG.md": "00-overview",
    "GLOSSARY.md": "00-overview",
    "FAQ.md": "00-overview",
    
    # 01-product
    "PRD.md": "01-product",
    "PROJECT_CONTEXT.md": "01-product",
    "ROADMAP.md": "01-product",
    
    # 02-architecture
    "TECH_SPEC.md": "02-architecture",
    "DECISIONS.md": "02-architecture",
    "GRAPH_TOPOLOGY.md": "02-architecture",
    "ARCHAEOLOGY.md": "02-architecture",
    
    # 03-engineering
    "SCHEMA.md": "03-engineering",
    "PROMPTS.md": "03-engineering",
    "AGENT_ROLES.md": "03-engineering",
    "AGENT_PROMPTS.md": "03-engineering",
    "MODEL_REGISTRY.md": "03-engineering",
    "HALLUCINATION_GUARD.md": "03-engineering",
    "AGENT_MEMORY.md": "03-engineering",
    "PROMPT_REGRESSION.md": "03-engineering",
    "API.md": "03-engineering",
    
    # 04-operations
    "ENV.md": "04-operations",
    "SETUP.md": "04-operations",
    "DEPLOYMENT.md": "04-operations",
    "LOCAL_LLM_SETUP.md": "04-operations",
    "PERFORMANCE.md": "04-operations",
    "OBSERVABILITY.md": "04-operations",
    "INCIDENT_RUNBOOK.md": "04-operations",
    "CHAOS_ENGINEERING.md": "04-operations",
    
    # 05-security
    "SECURITY.md": "05-security",
    "DATA_POISONING.md": "05-security",
    "MULTI_TENANCY.md": "05-security",
    
    # 06-governance
    "GOVERNANCE.md": "06-governance",
    "AUDIT.md": "06-governance",
    
    # 07-compliance
    "COMPLIANCE.md": "07-compliance",
    "DATA_PRIVACY.md": "07-compliance",
    
    # 08-business
    "PRICING.md": "08-business",
    "TERMS_OF_USE.md": "08-business",
    "MARKETPLACE.md": "08-business",
    
    # 09-reference
    "CLAUDE.md": "09-reference",
    "CONVENTIONS.md": "09-reference",
    "ONBOARDING.md": "09-reference",
    "DX.md": "09-reference",
    "TESTING.md": "09-reference",
    "CONTRIBUTING.md": "09-reference",
    "BUGS.md": "09-reference",
}

REPO_ROOT = "d:\\SLM"
DOCS_DIR = os.path.join(REPO_ROOT, "docs")

def get_target_repo_path(filename):
    if filename == "README.md":
        return "README.md"
    if filename in FILE_CATEGORIES:
        return f"docs/{FILE_CATEGORIES[filename]}/{filename}"
    return None

def compute_relative_link(source_filename, target_filename_with_hash):
    # Split hash if present
    parts = target_filename_with_hash.split('#')
    target_filename = parts[0]
    hash_suffix = f"#{parts[1]}" if len(parts) > 1 else ""
    
    source_repo_path = get_target_repo_path(source_filename)
    target_repo_path = get_target_repo_path(target_filename)
    
    if not source_repo_path or not target_repo_path:
        return target_filename_with_hash # fallback
        
    source_dir = os.path.dirname(source_repo_path)
    target_dir = os.path.dirname(target_repo_path)
    
    # Compute relative path from source_dir to target_repo_path
    rel_dir = os.path.relpath(target_dir, source_dir).replace('\\', '/')
    
    if rel_dir == ".":
        return f"{target_filename}{hash_suffix}"
    else:
        return f"{rel_dir}/{target_filename}{hash_suffix}"

def update_links_in_content(content, source_filename):
    # Regex to find markdown links: [text](path)
    # Group 1: text, Group 2: link target
    def link_replacer(match):
        text = match.group(1)
        target = match.group(2)
        
        # Check if target is one of our docs (ends with .md or contains .md#)
        target_clean = target.split('#')[0]
        if target_clean in FILE_CATEGORIES or target_clean == "README.md":
            new_target = compute_relative_link(source_filename, target)
            return f"[{text}]({new_target})"
        return match.group(0)
        
    pattern = r'\[([^\]]+)\]\(([^)]+)\)'
    return re.sub(pattern, link_replacer, content)

def execute_reorganization():
    # A. Create target folders
    categories = set(FILE_CATEGORIES.values())
    for cat in categories:
        os.makedirs(os.path.join(DOCS_DIR, cat), exist_ok=True)
    os.makedirs(os.path.join(DOCS_DIR, "00-overview"), exist_ok=True) # ensure exists

    # B. Read all contents
    contents = {}
    for filename in FILE_CATEGORIES:
        source_path = os.path.join(REPO_ROOT, filename)
        if os.path.exists(source_path):
            with open(source_path, "r", encoding="utf-8") as f:
                contents[filename] = f.read()
                
    # C. Programmatic Deduplication: Remove inline schema lists in TECH_SPEC.md and point to SCHEMA.md
    if "TECH_SPEC.md" in contents:
        tech_spec = contents["TECH_SPEC.md"]
        # Find SCHEMA section and replace with reference link
        schema_section_pattern = r'## \d\. Database Schemas.*?(?=## \d|$)'
        tech_spec = re.sub(
            r'For detail on database layouts and prompt templates, refer to \[SCHEMA\.md\]\(SCHEMA\.md\) and \[PROMPTS\.md\]\(PROMPTS\.md\)\.',
            'Database schemas are defined in [SCHEMA.md](SCHEMA.md). Production prompt templates are defined in [PROMPTS.md](PROMPTS.md).',
            tech_spec,
            flags=re.DOTALL
        )
        contents["TECH_SPEC.md"] = tech_spec

    # D. Rewrite links and write files to target locations
    for filename, content in contents.items():
        # Update links
        updated_content = update_links_in_content(content, filename)
        
        # Add Related Documents section to major files
        if filename in ["TECH_SPEC.md", "PRD.md", "SECURITY.md", "GOVERNANCE.md"]:
            updated_content += "\n\n## Related Documents\n"
            if filename == "TECH_SPEC.md":
                updated_content += "- [Database Schemas](SCHEMA.md)\n- [Active Model Registry](MODEL_REGISTRY.md)\n- [Pipeline Topologies](GRAPH_TOPOLOGY.md)\n"
            elif filename == "PRD.md":
                updated_content += "- [Project Context](PROJECT_CONTEXT.md)\n- [Project Roadmap](ROADMAP.md)\n"
            elif filename == "SECURITY.md":
                updated_content += "- [Multi-Tenancy](MULTI_TENANCY.md)\n- [Data Ingestion Poisoning](DATA_POISONING.md)\n"
            elif filename == "GOVERNANCE.md":
                updated_content += "- [Compliance Audits](AUDIT.md)\n- [Data Privacy](DATA_PRIVACY.md)\n"
            
            # Re-update links since we appended new ones
            updated_content = update_links_in_content(updated_content, filename)

        # Write to target
        target_rel_path = get_target_repo_path(filename)
        target_abs_path = os.path.join(REPO_ROOT, target_rel_path)
        with open(target_abs_path, "w", encoding="utf-8") as f:
            f.write(updated_content)

    # E. Create docs/MAP.md (Structural Map)
    map_content = """# Documentation Map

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
- [ARCHAEOLOGY.md](02-architecture/ARCHAEOLOGY.md): Design records history.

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
"""
    with open(os.path.join(DOCS_DIR, "MAP.md"), "w", encoding="utf-8") as f:
        f.write(map_content)

    # F. Create root-level README.md (Documentation Index)
    readme_content = """# SLM (Student Learning Machine) Documentation System

Welcome to the production documentation index for the SLM platform.

## 📁 System Map
- **[System Directory Map](docs/MAP.md)**: Catalog of all system documents.

## 🧭 Reading Paths

### 1. New Developer Path
1. [ONBOARDING.md](docs/09-reference/ONBOARDING.md) — Team guides.
2. [PROJECT_CONTEXT.md](docs/01-product/PROJECT_CONTEXT.md) — Product vision.
3. [SETUP.md](docs/04-operations/SETUP.md) — Local installation.

### 2. Backend Engineer Path
1. [TECH_SPEC.md](docs/02-architecture/TECH_SPEC.md) — Systems architecture.
2. [SCHEMA.md](docs/03-engineering/SCHEMA.md) — SQL & Vector DB schema.
3. [API.md](docs/03-engineering/API.md) — Endpoint specs.

### 3. Frontend Engineer Path
1. [PRD.md](docs/01-product/PRD.md) — Scope boundaries.
2. [API.md](docs/03-engineering/API.md) — endpoint specs.
3. [CONVENTIONS.md](docs/09-reference/CONVENTIONS.md) — Linters.

### 4. Site Reliability Engineer (SRE) Path
1. [DEPLOYMENT.md](docs/04-operations/DEPLOYMENT.md) — ECS Fargate tasks.
2. [OBSERVABILITY.md](docs/04-operations/OBSERVABILITY.md) — Alert thresholds.
3. [INCIDENT_RUNBOOK.md](docs/04-operations/INCIDENT_RUNBOOK.md) — Mitigation runbooks.

---

### Golden Rule Compliance
> [!IMPORTANT]
> If evidence does not exist in the indexed knowledge base, the system MUST return the exact string:
> `"Information not found in the university knowledge base."`
"""
    with open(os.path.join(REPO_ROOT, "README.md"), "w", encoding="utf-8") as f:
        f.write(readme_content)

    # G. Clean up original flat files in repo root (excluding README.md)
    for filename in FILE_CATEGORIES:
        if filename == "README.md":
            continue
        flat_path = os.path.join(REPO_ROOT, filename)
        if os.path.exists(flat_path):
            os.remove(flat_path)
            
    print("Documentation Reorganization successfully completed!")

if __name__ == "__main__":
    execute_reorganization()
