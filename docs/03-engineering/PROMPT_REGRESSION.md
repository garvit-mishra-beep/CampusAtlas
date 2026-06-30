# Prompt Regression Testing

To prevent prompt drift or degradation of generation quality when editing system instruction templates:

## 1. Golden Evaluation Dataset
The repository maintains an evaluation set in `backend/tests/eval_dataset.json` with 150 test queries across domains:
- **Questions**: Core questions that map to seeded institutional documents.
- **Expected Citations**: File names and page references.
- **Grounding Target**: Verifiable answer outputs.

## 2. Automated Validation Parameters
When a developer modifies [PROMPTS.md](PROMPTS.md), a regression script executes the following validations:

```bash
python scripts/evaluate_prompts.py --prompt-version generation_v1.1
```

The script evaluates:
- **Grounding Rate**: Proportion of answers that return citation blocks. (Target: >95%).
- **Golden Rule Adherence**: Ensuring empty retrievals correctly return `"Information not found in the university knowledge base."` (Target: 100%).
- **Entailment Accuracy**: Ensuring the model does not fail entailment checks. (Target: 100%).
