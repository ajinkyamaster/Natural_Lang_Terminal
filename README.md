# NL-Shell v2.0

Natural Language System Assistant for Linux, macOS, and Windows terminals.

NL-Shell lets you type plain English in a terminal-like prompt. It asks an AI agent to generate a command plan, validates that plan against OS-specific command gates, shows the plan, and executes only after your approval.

## Highlights

- Multi-agent support: Claude, OpenAI, Gemini, Ollama
- Multi-OS awareness: Linux, macOS, Windows
- Distro/package-manager aware validation gates
- Permission-gated execution: nothing runs without explicit approval
- Edit mode before execution
- Dry-run mode for safe testing
- Mid-session agent switching
- Pass-through behavior for real shell commands
- Windows Assistant mode with preset intents and read-only default safety

## Safety Model

NL-Shell follows this flow:

1. You type an instruction.
2. AI returns a JSON plan (explanation + commands).
3. NL-Shell validates commands against current OS/distro command gates.
4. NL-Shell shows the plan and asks for approval.
5. Commands run only after you confirm.

If you decline, nothing executes.

## Validation Gates

Validation is mapped by detected distro family and package manager.

- Arch: commands_arch.py
- Debian/Ubuntu: commands_debian.py
- Fedora/RHEL: commands_fedora.py
- openSUSE: commands_opensuse.py
- Alpine: commands_alpine.py
- macOS: commands_macos.py
- Windows: commands_windows.py

This ensures generated commands are checked against the relevant ecosystem.

## Windows Assistant Mode

When running on Windows, NL-Shell behaves like a natural-language system assistant:

- Read-only mode is ON by default
- Mutating plans are blocked unless explicitly allowed
- Plain-language post-run summary is shown after execution
- Preset intents are available for common checks

Enable mutating actions on Windows only when needed:

```bash
python nl_shell.py --allow-changes
```

### Windows Presets

In interactive mode:

```text
!presets
!preset system-health
!preset battery-health
!preset gpu-status
!preset network-health
!preset storage-health
!preset windows-update-status
!preset security-status
!preset startup-impact
```

## Project Layout

- nl_shell.py: main script
- commands_arch.py: Arch validation gate
- commands_debian.py: Debian/Ubuntu validation gate
- commands_fedora.py: Fedora/RHEL validation gate
- commands_opensuse.py: openSUSE validation gate
- commands_alpine.py: Alpine validation gate
- commands_macos.py: macOS validation gate
- commands_windows.py: Windows validation gate
- README.md: usage and setup
- SECURITY.md: key handling and secret safety
- TESTING.md: verification checklist and test prompts
- CONTRIBUTING.md: contribution workflow

## Requirements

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

To persist keys, add exports to your shell profile and reload.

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

- show gpu usage
- show cpu temp
- show battery health
- show disk usage
- find all .log files modified in the last 24 hours
- list all docker containers
- check windows update status

## Troubleshooting

No module named openai/google/anthropic:

- activate the virtual environment
- install missing package in that environment

Authentication failed:

- check API key export in current shell
- verify key is valid and not revoked

Plan rejected after validation:

- this usually means commands did not match the detected OS/distro gate
- use edit mode at approval prompt
- ask a more specific request
- ensure required CLI tools are installed

Windows mutating actions blocked:

- re-run with --allow-changes only when you intentionally want system changes

## Disclaimer

AI-generated shell commands can be wrong. Always review commands before approving execution.
