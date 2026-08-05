## Description

Please include a summary of the change, relevant context, and the problem it solves. 
List any dependencies that are required for this change.

Fixes # (issue reference)

## Type of Change

- [ ] Bug fix (non-breaking change which fixes an issue)
- [ ] New feature (non-breaking change which adds functionality)
- [ ] Breaking change (fix or feature that would cause existing functionality to not work as expected)
- [ ] Documentation update (non-breaking change to docs or README)
- [ ] CI/CD or infra modification

## Code Quality Check

Please check and run checks before submitting:

- [ ] My code follows the code style guidelines of this project (run `./scripts/check.sh` locally).
- [ ] I have performed a self-review of my own code.
- [ ] I have commented my code, particularly in hard-to-understand areas.
- [ ] I have made corresponding changes to the documentation.
- [ ] My changes generate no new warnings or lint errors.
- [ ] I have added tests that prove my fix is effective or that my feature works.
- [ ] New and existing unit tests pass locally.
- [ ] Any dependent changes have been merged and published in downstream modules.

## Deployment impact

Please describe if there are database schema migrations (Alembic) or environment variable changes.
- [ ] No migrations or env configurations changed
- [ ] Alembic migration added (`alembic revision -m "..."`)
- [ ] New environment variables introduced (updated `.env.example`)
