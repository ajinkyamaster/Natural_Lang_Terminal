# Testing Guide

## Quick Smoke Test

```bash
source .venv/bin/activate
python3 nl_shell.py --list-models
python3 nl_shell.py --dry-run --single show disk usage
```

Expected:

- model list prints and exits
- dry-run shows plan and does not execute commands

## Interactive Checks

```bash
python3 nl_shell.py
```

Inside prompt:

1. show disk usage
2. show battery health
3. ls -la
4. !agent openai
5. !agent gemini
6. exit

Expected:

- NL instructions produce plan + approval prompt
- real shell command (ls -la) passes through
- agent switch updates prompt and model

## Permission Gate Checks

For any plan prompt:

- press Enter or y: executes
- n: aborts
- edit: allows command replacement before execution

## Regression Scenarios

Use dry-run and reject execution:

- install nginx and enable it on boot
- find all .log files modified in last 24 hours
- show process using port 3000
- show my public ip address

Verify commands are reasonable for your distro/tooling.
