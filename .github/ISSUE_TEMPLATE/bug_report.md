name: 🐛 Bug Report
description: Report a bug or error to help us improve CampusAtlas
labels: [bug, triage]
body:
  - type: markdown
    attributes:
      value: |
        Thank you for reporting a bug! Please fill out the template below with as much detail as possible to help us reproduce and resolve the issue.
  - type: textarea
    id: description
    attributes:
      label: Bug Description
      description: Provide a clear and concise description of the bug.
      placeholder: Describe what happens and what you expected to happen instead.
    validations:
      required: true
  - type: textarea
    id: steps
    attributes:
      label: Steps to Reproduce
      description: Explain the steps required to reproduce the bug.
      placeholder: |
        1. Start the local docker compose stack
        2. Call POST /api/v1/...
        3. See error...
    validations:
      required: true
  - type: textarea
    id: environment
    attributes:
      label: Environment Info
      description: Detail your local or production environment.
      placeholder: |
        - OS: Windows 11 / macOS / Linux
        - Python version: 3.12
        - Node version: 20
        - Docker version: 26.0.0
    validations:
      required: true
  - type: textarea
    id: logs
    attributes:
      label: Relevant Logs or Output
      description: Attach logs, error tracebacks, or screenshots if applicable.
      render: bash
    validations:
      required: false
