# NL-Shell v2.0

Natural Language Terminal Agent for Linux/macOS.

NL-Shell lets you type plain English in a terminal-like prompt. It asks an AI agent to generate a command plan, shows that plan, and only executes after your approval.

## Highlights

- Multi-agent support: Claude, OpenAI, Gemini, Ollama
- Permission-gated execution: nothing runs without explicit approval
- Edit mode before execution
- Dry-run mode for safe testing
- Mid-session agent switching
- Pass-through behavior for real shell commands

## Safety Model

NL-Shell follows this flow:

1. You type an instruction.
2. AI returns a JSON plan (explanation + commands).
3. NL-Shell shows the plan and asks for approval.
4. Commands run only after you confirm.

If you decline, nothing executes.

## Project Layout

- nl_shell.py: main script
- README.md: usage and setup
- SECURITY.md: key handling and secret safety
- TESTING.md: verification checklist and test prompts
- CONTRIBUTING.md: contribution workflow

## Requirements

- Linux or macOS
- Python 3.10+
- Internet for cloud agents (Claude/OpenAI/Gemini)
- Optional: Ollama for local inference

## Installation

1. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install provider SDKs you want:

```bash
pip install openai google-genai anthropic
```

3. Set API keys (examples):

```bash
export OPENAI_API_KEY="sk-..."
export GOOGLE_API_KEY="AIza..."
export ANTHROPIC_API_KEY="sk-ant-..."
```

To persist keys, add exports to ~/.bashrc and reload:

```bash
source ~/.bashrc
```

## Run

Interactive mode:

```bash
python3 nl_shell.py
```

Single-command mode:

```bash
python3 nl_shell.py --single show disk usage
```

Dry-run mode:

```bash
python3 nl_shell.py --dry-run --single install nginx and enable it on boot
```

List models:

```bash
python3 nl_shell.py --list-models
```

## Agent Switching (Interactive)

Inside NL-Shell:

```text
!agent gemini
!agent openai
!agent claude
!agent ollama
```

## Typical Usage

- show battery health
- show disk usage
- find all .log files modified in the last 24 hours
- list all docker containers
- update package index

## Troubleshooting

No module named openai/google/anthropic:

- activate the virtual environment
- install missing package in that environment

Authentication failed:

- check API key export in current shell
- verify key is valid and not revoked

Quota/rate limit errors:

- account/project has exhausted quota
- retry later or switch to another provider

Command not found in plan:

- use edit mode at approval prompt
- ask a more specific request
- rerun after ensuring required CLI tools are installed

## GitHub Push (First Time)

```bash
git init
git add .
git commit -m "feat: initial NL-Shell release"
git branch -M main
git remote add origin <your_repo_url>
git push -u origin main
```

## Disclaimer

AI-generated shell commands can be wrong. Always review commands before approving execution.
