name: 🚀 Feature Request
description: Propose a new feature, enhancement, or architectural change for CampusAtlas
labels: [enhancement, feature]
body:
  - type: markdown
    attributes:
      value: |
        Have an idea for CampusAtlas? We would love to hear it! Please outline your proposal below.
  - type: textarea
    id: problem
    attributes:
      label: Problem Statement
      description: Is your feature request related to a problem or limitation? Please describe.
      placeholder: A clear description of what the problem is (e.g., "It is difficult to track X...").
    validations:
      required: true
  - type: textarea
    id: proposal
    attributes:
      label: Proposed Solution
      description: Describe the solution or feature you'd like to see implemented.
      placeholder: Detailed description of the user experience, APIs, or database changes proposed.
    validations:
      required: true
  - type: textarea
    id: alternatives
    attributes:
      label: Alternatives Considered
      description: Describe any alternative solutions or workarounds you've considered.
      placeholder: Any other ways this could be solved.
    validations:
      required: false
  - type: textarea
    id: context
    attributes:
      label: Additional Context
      description: Add any other context, mockup screenshots, or diagrams here.
    validations:
      required: false
