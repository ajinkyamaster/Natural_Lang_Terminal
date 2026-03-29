# Contributing

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install openai google-genai anthropic
```

## Development Principles

- keep execution permission-gated
- preserve pass-through behavior for real shell commands
- avoid breaking adapter isolation
- keep provider SDK imports lazy inside adapter functions

## Commit Style

Use clear, focused commits. Examples:

- feat: add prompt fallback rules for missing tools
- fix: improve context detection for tool availability
- docs: expand README troubleshooting section

## Before Opening PR

1. run smoke tests in TESTING.md
2. verify no secrets are present
3. confirm script starts and handles errors gracefully
