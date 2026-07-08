# CampusAtlas Evaluation Framework

This directory contains the comprehensive evaluation framework for CampusAtlas, designed to measure, validate, and prove the reliability of the system. The framework evaluates six key aspects of system performance:

1. **Retrieval Accuracy** - Are we finding the correct evidence?
2. **Answer Grounding** - Are generated answers supported by retrieved sources?
3. **Citation Accuracy** - Are citations correctly referencing source material?
4. **Governance Compliance** - Does tier-based access control work properly?
5. **Refusal Accuracy** - Does the system properly refuse unknown questions?
6. **Overall Trust Score** - Composite metric determining system readiness

## Directory Structure

```
backend/evaluation/
├── datasets/
│   ├── golden_set.json          # 14 questions for retrieval/grounding/citation evaluation (note: target was 100-200, but limited by available data)
│   ├── known_questions.json     # Questions that should be answerable from knowledge base (derived from golden_set)
│   ├── unknown_questions.json   # Questions that should return "Information not found..."
│   └── governance_tests.json    # Tests for tier-based access controls
├── runners/
│   ├── retrieval_eval.py        # Evaluates Recall@5, Recall@10, MRR, NDCG
│   ├── grounding_eval.py        # Evaluates grounded/partially grounded/unsupported answers
│   ├── citation_eval.py         # Evaluates citation accuracy (>95% target)
│   ├── governance_eval.py       # Evaluates tier governance compliance
│   ├── unknown_questions_eval.py # Evaluates refusal accuracy (100% target)
│   └── full_eval.py             # Runs all evaluations and produces comprehensive report
├── reports/
│   ├── retrieval_report.json
│   ├── grounding_report.json
│   ├── citation_report.json
│   ├── governance_report.json
│   ├── unknown_questions_report.json
│   └── evaluation_report.json   # Combined report from full_eval.py
└README.md
```

## Evaluation Metrics & Targets

| Metric | Target | Description |
|--------|--------|-------------|
| Retrieval Recall@10 | ≥ 0.7 | Percentage of relevant documents found in top 10 results |
| Retrieval MRR | ≥ 0.5 | Mean Reciprocal Rank of first relevant document |
| Answer Grounding | ≥ 80% | Percentage of answers fully supported by sources |
| Citation Accuracy | ≥ 95% | Percentage of citations correctly referencing source material |
| Governance Compliance | 100% | No unauthorized access to restricted tiers/departments |
| Question Refusal | 100% | Correct refusal of questions outside knowledge base |
| Overall Trust Score | ≥ 0.8 | Weighted composite score for system readiness |

## Running the Evaluations

### Individual Evaluations

Each evaluation can be run independently:

```bash
# Retrieval evaluation
python -m backend.evaluation.runners.retrieval_eval

# Grounding evaluation
python -m backend.evaluation.runners.grounding_eval

# Citation evaluation
python -m backend.evaluation.runners.citation_eval

# Governance evaluation
python -m backend.evaluation.runners.governance_eval

# Unknown questions evaluation
python -m backend.evaluation.runners.unknown_questions_eval
```

### Full Evaluation

To run all evaluations and generate a comprehensive report:

```bash
python -m backend.evaluation.runners.full_eval
```

This will:
1. Run all five individual evaluations
2. Generate individual JSON reports in `/reports/`
3. Generate a combined JSON report (`evaluation_report.json`)
4. Generate a human-readable Markdown report (`evaluation_report.md`)

## Notes

- The current `golden_set.json` contains 14 questions, which is below the target of 100-200 questions. This is due to the limited available data in the development environment. For a production evaluation, a larger dataset should be curated from the actual university knowledge base.
- All evaluation scripts are designed to be non-invasive and only read from the system; they do not modify any data or configuration.
- The evaluation framework assumes that the CampusAtlas service is running and accessible via the local API endpoints.

## Generated Files

After running the evaluations, the following report files will be generated in the `backend/evaluation/reports/` directory:

- `retrieval_report.json`: Retrieval performance metrics
- `grounding_report.json`: Answer grounding evaluation
- `citation_report.json`: Citation accuracy evaluation
- `governance_report.json`: Tier governance and access control evaluation
- `unknown_questions_report.json`: Refusal rate for out-of-scope questions
- `evaluation_report.json`: Combined report from all evaluations
- `evaluation_report.md`: Human-readable summary of the evaluation results

## Troubleshooting

If any evaluation script fails, check the following:
1. Ensure the CampusAtlas backend is running and accessible.
2. Verify that all required Python packages are installed (see `backend/requirements.txt`).
3. Check the logs in the terminal output for specific error messages.
4. Ensure that the dataset files are present in the `backend/evaluation/datasets/` directory.

For further assistance, consult the project documentation or contact the development team.