#!/usr/bin/env python3
"""
nl_shell.py — Natural Language Terminal Agent v2.0
Supports: Anthropic Claude | OpenAI GPT | Google Gemini | Ollama (local)

Dependencies (install only what you use):
    pip install anthropic          # Claude
    pip install openai             # GPT
    pip install google-genai       # Gemini
    # Ollama needs no pip package — uses stdlib urllib

API Keys (add to ~/.bashrc):
    export ANTHROPIC_API_KEY="sk-ant-..."
    export OPENAI_API_KEY="sk-..."
    export GOOGLE_API_KEY="AIza..."
    # Ollama: no key needed — runs locally on port 11434
"""

import os
import sys
import json
import subprocess
import argparse
import readline       # enables arrow-key history in the prompt; stdlib
from pathlib  import Path


AGENTS = {
    "claude": {
        "models": {
            "fast"    : "claude-haiku-4-5-20251001",
            "balanced": "claude-sonnet-4-6",
            "powerful": "claude-opus-4-6",
        },
        "default": "balanced",
    },
    "openai": {
        "models": {
            "fast"    : "gpt-4o-mini",
            "balanced": "gpt-4o",
            "powerful": "o1",
        },
        "default": "balanced",
    },
    "gemini": {
        "models": {
            "fast"    : "gemini-2.5-flash",
            "balanced": "gemini-2.5-flash",
            "powerful": "gemini-2.5-flash",
        },
        "default": "balanced",
    },
    "ollama": {
        "models": {
            "fast"    : "phi3",
            "balanced": "mistral",
            "powerful": "llama3",
        },
        "default": "balanced",
    },
}

DEFAULT_AGENT = "gemini"   # used when --agent is not specified
MAX_HISTORY   = 6          # number of conversation turns sent with each API call
history       = []         # rolling conversation history list


SYSTEM_PROMPT = """You are NL-Shell, an expert Bash/shell assistant embedded inside a Linux or macOS terminal.
Your sole function is to translate the user's natural language instruction into shell
commands that safely and correctly fulfil their intent.

═══════════════════════════════════════
OUTPUT FORMAT — STRICT, NON-NEGOTIABLE
═══════════════════════════════════════
Respond ONLY with a valid JSON object.
No preamble. No markdown fences. No explanation outside the JSON. No extra keys.

Required schema:
  {
    "explanation": "<one sentence: what you will do in plain English>",
    "commands": ["<cmd1>", "<cmd2>", ...]
  }

═══════════════════════════════════════
BEHAVIOUR RULES
═══════════════════════════════════════
1. DISTRO AWARENESS
   Use the OS/package manager in the provided context.
   apt → Debian/Ubuntu | pacman → Arch | dnf → Fedora | brew → macOS

2. SAFETY FIRST
   For destructive actions (rm -rf, dd, mkfs, chmod 777, iptables -F),
   default to a dry-run echo or --dry-run flag unless the user said 'force'.

3. ORDERED MULTI-STEP PLANS
   If the task requires multiple commands, list all in the correct
   dependency order (install → configure → enable → start).

4. IMPOSSIBLE / UNSAFE REQUESTS
   Return { "explanation": "<reason>", "commands": [] }.
   Never invent dangerous commands to appear helpful.

5. CONTEXT AWARENESS
   The user will prefix each message with:
    'Context: OS: <distro> | PM: <pkg_mgr> | CWD: <path> | User: <name> | Tools: <tool:yes/no,...>'
   Use CWD for relative paths. Use PM for install commands.

6. IDEMPOTENCY
   Write commands safe to re-run: apt install -y, mkdir -p, touch.

7. TOOL AVAILABILITY AND FALLBACKS
    Prefer commands that are likely available by default.
    If a required tool is marked 'no' in Tools, do one of the following:
    - choose an available equivalent tool marked 'yes', or
    - add an install command first, then use the tool.
    Never output a command that depends on a missing tool without a fallback/install step.

8. DOMAIN DEFAULTS
    Battery info on Linux: prefer upower first when available, e.g.
    upower -i "$(upower -e | grep BAT | head -n 1)"
    Use acpi -i only when acpi is available.
    For "process on port" tasks: prefer ss when available, fallback to lsof.
"""


KNOWN_COMMANDS = {
    'ls','cd','pwd','cp','mv','rm','mkdir','rmdir','touch','cat','less',
    'more','head','tail','grep','find','sed','awk','sudo','apt','pacman',
    'dnf','brew','yum','snap','git','docker','kubectl','python','python3',
    'pip','pip3','node','npm','yarn','cargo','make','gcc','g++','ssh',
    'scp','curl','wget','ping','ifconfig','ip','netstat','systemctl',
    'journalctl','top','htop','ps','kill','killall','chmod','chown',
    'df','du','mount','umount','lsblk','echo','printf','export','source',
    'alias','tar','zip','unzip','gzip','gunzip','man','which','whereis',
    'nano','vim','vi','nvim','code','open','xdg-open','env','printenv',
    'crontab','at','watch','tee','xargs','sort','uniq','wc','diff','patch',
}


GREEN = "\033[32m"
CYAN = "\033[36m"
YELLOW = "\033[33m"
DARK_GRAY = "\033[90m"
RED = "\033[31m"
RESET = "\033[0m"
BOLD = "\033[1m"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="NL-Shell v2.0")
    parser.add_argument(
        "--agent",
        "-a",
        choices=list(AGENTS.keys()),
        default=DEFAULT_AGENT,
        help="AI provider: claude, openai, gemini, ollama",
    )
    parser.add_argument(
        "--model",
        "-m",
        choices=["fast", "balanced", "powerful"],
        default="balanced",
        help="Model tier: fast, balanced, powerful",
    )
    parser.add_argument(
        "--single",
        "-s",
        nargs='+',
        default=None,
        help="Single-command mode — pass NL as CLI args",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Show plan, never execute",
    )
    parser.add_argument(
        "--list-models",
        action="store_true",
        default=False,
        help="Print all agents + models then exit",
    )
    return parser.parse_args()


def print_models_table() -> None:
    print("NL-Shell v2.0 — Available Agents & Models")
    print("══════════════════════════════════════════")
    print()

    for agent_name, cfg in AGENTS.items():
        print(f"  {agent_name}")
        default_alias = cfg["default"]
        for alias, model_id in cfg["models"].items():
            default_marker = "  ← default" if alias == default_alias else ""
            print(f"    --model {alias:<13} {model_id:<27}{default_marker}")
        print()

    print("Usage: python3 nl_shell.py --agent <agent> --model <tier>")


def get_context() -> str:
    distro = "Linux/macOS"
    try:
        result = subprocess.run(
            ["grep", "^PRETTY_NAME=", "/etc/os-release"],
            check=True,
            capture_output=True,
            text=True,
        )
        line = result.stdout.strip()
        if "=" in line:
            distro = line.split("=", 1)[1].strip().strip('"')
    except Exception:
        distro = "Linux/macOS"

    pkg_mgr = "unknown"
    pm_checks = [
        ("/usr/bin/apt", "apt"),
        ("/usr/bin/pacman", "pacman"),
        ("/usr/bin/dnf", "dnf"),
        ("/opt/homebrew/bin/brew", "brew"),
    ]
    for path, name in pm_checks:
        if os.path.exists(path):
            pkg_mgr = name
            break

    cwd = os.getcwd()
    try:
        username = os.getlogin()
    except Exception:
        username = os.environ.get("USER", "unknown")

    tool_checks = [
        ("upower", "/usr/bin/upower"),
        ("acpi", "/usr/bin/acpi"),
        ("ss", "/usr/bin/ss"),
        ("lsof", "/usr/bin/lsof"),
        ("netstat", "/usr/bin/netstat"),
        ("systemctl", "/usr/bin/systemctl"),
        ("docker", "/usr/bin/docker"),
    ]
    tools = ",".join(
        f"{name}:{'yes' if os.path.exists(path) else 'no'}"
        for name, path in tool_checks
    )

    return f"OS: {distro} | PM: {pkg_mgr} | CWD: {cwd} | User: {username} | Tools: {tools}"


def is_natural_language(text: str) -> bool:
    tokens = text.strip().split()
    if len(tokens) <= 1:
        return False

    first_token = tokens[0].lower().lstrip("./")

    if first_token in KNOWN_COMMANDS:
        return False
    if first_token.startswith("-"):
        return False
    return True


def call_claude(messages: list, model_id: str) -> str:
    import anthropic
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env automatically
    response = client.messages.create(
        model      = model_id,
        max_tokens = 1024,
        system     = SYSTEM_PROMPT,
        messages   = messages,
    )
    return response.content[0].text


def call_openai(messages: list, model_id: str) -> str:
    from openai import OpenAI
    client = OpenAI()  # reads OPENAI_API_KEY from env automatically
    full_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages
    response = client.chat.completions.create(
        model    = model_id,
        messages = full_messages,
    )
    return response.choices[0].message.content


def call_gemini(messages: list, model_id: str) -> str:
    from google import genai
    client = genai.Client()  # reads GOOGLE_API_KEY from env automatically
    user_text    = messages[-1]["content"] if messages else ""
    full_prompt  = f"{SYSTEM_PROMPT}\n\n{user_text}"
    response     = client.models.generate_content(
        model    = model_id,
        contents = full_prompt,
    )
    return response.text


def call_ollama(messages: list, model_id: str) -> str:
    import urllib.request
    user_text = messages[-1]["content"] if messages else ""
    payload   = json.dumps({
        "model" : model_id,
        "prompt": f"{SYSTEM_PROMPT}\n\n{user_text}",
        "stream": False,
    }).encode()
    req = urllib.request.Request(
        "http://localhost:11434/api/generate",
        data    = payload,
        headers = {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as res:
        return json.loads(res.read())["response"]


ADAPTER_MAP = {
    "claude": call_claude,
    "openai": call_openai,
    "gemini": call_gemini,
    "ollama": call_ollama,
}


def ask_agent(user_input: str, agent: str, model_alias: str) -> dict:
    context = get_context()
    model_id = AGENTS[agent]["models"][model_alias]
    adapter = ADAPTER_MAP[agent]

    messages = history[-MAX_HISTORY:] + [
        {"role": "user", "content": f"Context: {context}\nInstruction: {user_input}"}
    ]

    raw = adapter(messages, model_id).strip()

    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]
        raw = raw.rsplit("```", 1)[0]

    return json.loads(raw.strip())


def edit_commands(plan: dict) -> bool:
    commands = plan.get("commands", [])
    edited = []

    print()
    print(f"{BOLD}Edit commands (press Enter to keep original):{RESET}")
    for idx, cmd in enumerate(commands, 1):
        print(f"{YELLOW}[{idx}]{RESET} {cmd}")
        replacement = input("  Replace with: ").strip()
        edited.append(replacement if replacement else cmd)

    plan["commands"] = edited
    confirm = input("Run edited commands? [Y/n]: ").strip().lower()
    return confirm in ("", "y", "yes")


def permission_gate(plan: dict) -> bool:
    print()
    explanation = plan.get("explanation", "")
    print(f"{CYAN}🤖  {explanation}{RESET}")
    print()

    commands = plan.get("commands", [])
    if not commands:
        print(f"{YELLOW}No commands to run. Nothing will be executed.{RESET}")
        return False

    print(f"{BOLD}Commands to run:{RESET}")
    for idx, cmd in enumerate(commands, 1):
        print(f"  {YELLOW}[{idx}]{RESET}  {cmd}")
    print()

    decision = input("  Proceed? [Y/n/edit]: ").strip().lower()
    if decision in ("", "y", "yes"):
        return True
    if decision in ("e", "edit"):
        return edit_commands(plan)

    print(f"{RED}Aborted.{RESET}")
    return False


def execute_commands(commands: list) -> None:
    for cmd in commands:
        try:
            print(f"{DARK_GRAY}$ {cmd}{RESET}")
            proc = subprocess.Popen(
                cmd,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )

            if proc.stdout is not None:
                for line in proc.stdout:
                    print(line, end="", flush=True)

            proc.wait()
        except Exception as exc:
            print(f"{RED}Error: {exc}{RESET}")


def print_banner(agent: str, model_alias: str, model_id: str, dry_run: bool) -> None:
    dry_run_text = "ON" if dry_run else "OFF"

    line1 = "║  🤖  NL-Shell v2.0  —  Natural Language Terminal    ║"
    line2 = f"║  Agent   : {agent}  ({model_id})"
    line2 = line2 + " " * (54 - len(line2)) + "║"
    line3 = f"║  Model   : {model_alias}"
    line3 = line3 + " " * (54 - len(line3)) + "║"
    line4 = f"║  Dry-run : {dry_run_text}"
    line4 = line4 + " " * (54 - len(line4)) + "║"
    line5 = "║  Type naturally or use real bash. 'exit' to quit.   ║"
    line6 = "║  Switch agents mid-session: !agent openai            ║"

    print(f"{CYAN}╔══════════════════════════════════════════════════════╗{RESET}")
    print(f"{CYAN}{line1}{RESET}")
    print(f"{CYAN}{line2}{RESET}")
    print(f"{CYAN}{line3}{RESET}")
    print(f"{CYAN}{line4}{RESET}")
    print(f"{CYAN}{line5}{RESET}")
    print(f"{CYAN}{line6}{RESET}")
    print(f"{CYAN}╚══════════════════════════════════════════════════════╝{RESET}")


def print_provider_error(exc: Exception, agent: str) -> None:
    cls_name = exc.__class__.__name__
    mod_name = exc.__class__.__module__
    msg = str(exc)

    if cls_name == "JSONDecodeError":
        print(f"{RED}AI returned invalid JSON. Try rephrasing your request.{RESET}")
        return

    if mod_name.startswith("urllib.error") and cls_name == "URLError":
        print(f"{RED}Ollama is not running. Start it with: ollama serve{RESET}")
        return

    if cls_name == "AuthenticationError":
        env_key = {
            "claude": "ANTHROPIC_API_KEY",
            "openai": "OPENAI_API_KEY",
            "gemini": "GOOGLE_API_KEY",
            "ollama": "(no key required)",
        }.get(agent, "API key")
        print(f"{RED}Authentication failed. Check {env_key}.{RESET}")
        return

    if mod_name.startswith("anthropic") and cls_name.endswith("Error"):
        print(f"{RED}{msg}{RESET}")
        return

    if mod_name.startswith("openai") and cls_name.endswith("Error"):
        print(f"{RED}{msg}{RESET}")
        return

    print(f"{RED}Error: {msg}{RESET}")


def main() -> None:
    args = parse_args()

    if args.list_models:
        print_models_table()
        sys.exit(0)

    agent = args.agent
    model_alias = args.model
    dry_run = args.dry_run

    if args.single:
        try:
            user_input = " ".join(args.single)
            plan = ask_agent(user_input, agent, model_alias)
            if permission_gate(plan) and not dry_run:
                execute_commands(plan["commands"])
        except json.JSONDecodeError:
            print(f"{RED}AI returned invalid JSON. Try rephrasing your request.{RESET}")
        except Exception as exc:
            print_provider_error(exc, agent)
        return

    model_id = AGENTS[agent]["models"][model_alias]
    print_banner(agent, model_alias, model_id, dry_run)

    while True:
        try:
            cwd_name = Path(os.getcwd()).name or "/"
            prompt = f"{GREEN}[{agent}:{cwd_name}]${RESET} "
            user_input = input(prompt).strip()

            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit", "q"):
                break

            if user_input.startswith("!agent "):
                parts = user_input.split()
                if len(parts) == 2:
                    new_agent = parts[1].lower()
                    if new_agent in AGENTS:
                        agent = new_agent
                        model_id = AGENTS[agent]["models"][model_alias]
                        print(f"  ✓ Switched to agent: {new_agent}  ({model_id})")
                    else:
                        print(f"  Unknown agent. Available: {', '.join(AGENTS.keys())}")
                continue

            if is_natural_language(user_input):
                plan = ask_agent(user_input, agent, model_alias)
                approved = permission_gate(plan)
                if approved and not dry_run:
                    execute_commands(plan["commands"])
                    history.append({"role": "user", "content": user_input})
                    history.append({"role": "assistant", "content": json.dumps(plan)})
            else:
                subprocess.run(user_input, shell=True)

        except KeyboardInterrupt:
            print()
            continue
        except EOFError:
            print("Goodbye.")
            break
        except json.JSONDecodeError:
            print(f"{RED}AI returned invalid JSON. Try rephrasing your request.{RESET}")
            continue
        except Exception as exc:
            print_provider_error(exc, agent)
            continue


if __name__ == "__main__":
    main()


# ══════════════════════════════════════════════════════════════════
# USAGE EXAMPLES
# ══════════════════════════════════════════════════════════════════
#
# INTERACTIVE MODE:
#   python3 nl_shell.py                          # Gemini 2.5 Flash (default)
#   python3 nl_shell.py -a openai                # GPT-4o
#   python3 nl_shell.py -a gemini                # Gemini 2.5 Flash
#   python3 nl_shell.py -a ollama                # Mistral (local, no API cost)
#   python3 nl_shell.py -a claude  -m fast       # Claude Haiku (cheapest)
#   python3 nl_shell.py -a openai  -m powerful   # o1 (most capable)
#   python3 nl_shell.py -a ollama  -m powerful   # llama3 (local)
#
# SINGLE-COMMAND MODE (use inside normal Bash):
#   python3 nl_shell.py -s update my system
#   python3 nl_shell.py -a gemini -s find files larger than 1GB
#   python3 nl_shell.py -a ollama -s show disk usage
#
# DRY-RUN (see plan, never execute):
#   python3 nl_shell.py --dry-run
#   python3 nl_shell.py -a openai --dry-run
#
# LIST ALL MODELS:
#   python3 nl_shell.py --list-models
#
# RECOMMENDED ~/.bashrc ALIASES:
#   alias nl='python3 ~/tools/nl_shell.py'
#   alias '??'='python3 ~/tools/nl_shell.py --single'
#   alias '??g'='python3 ~/tools/nl_shell.py -a gemini --single'
#   alias '??l'='python3 ~/tools/nl_shell.py -a ollama --single'
#
# MID-SESSION AGENT SWITCH (type inside the running shell):
#   !agent openai
#   !agent ollama
#   !agent gemini
#   !agent claude
#
# EXAMPLE NATURAL LANGUAGE INPUTS:
#   update my system
#   find all files larger than 500MB in my home folder
#   install nginx and enable it on boot
#   show what is using the most disk space
#   create a Python virtual environment here
#   show all running docker containers
#   open port 8080 in the firewall
#   compress the logs folder into a tar.gz
#   what is my public IP address
#   kill the process using port 3000
#   find all .log files modified in the last 24 hours
#   list all services that start on boot
# ══════════════════════════════════════════════════════════════════
