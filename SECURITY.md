# Security Notes

## Do Not Commit Secrets

Never commit:

- real API keys
- tokens
- private credentials
- shell history containing secrets

This repository is configured to ignore common secret locations and virtual environment files, but you are still responsible for what you stage.

## Key Storage

Recommended:

- store keys in shell environment variables
- keep them in ~/.bashrc (local machine only)

Examples:

```bash
export OPENAI_API_KEY="sk-..."
export GOOGLE_API_KEY="AIza..."
export ANTHROPIC_API_KEY="sk-ant-..."
```

## Before Every Push

Run a local scan:

```bash
rg -n "(sk-proj-|sk-ant-|AIza|api[_-]?key|token|secret)" .
```

If anything sensitive appears, remove it before commit.

## If a Key Was Exposed

1. Revoke/rotate key immediately in provider dashboard.
2. Replace local key in ~/.bashrc.
3. Remove exposed key from repo history if already committed.
