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
import platform
import importlib.util
import re
import shlex
import shutil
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
MAX_VALIDATION_RETRIES = 2


SYSTEM_PROMPT = """You are NL-Shell, an expert shell assistant embedded inside a Linux, macOS, or Windows terminal.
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
    apt/apt-get → Debian/Ubuntu | pacman → Arch | dnf/yum → Fedora/RHEL
    zypper → openSUSE | apk → Alpine | brew → macOS
    winget/choco/scoop → Windows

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
        For "GPU usage" tasks on Linux:
        - prefer nvidia-smi when available,
        - else use radeontop or intel_gpu_top when available,
        - else return a safe detection command (for example lspci GPU lines) and include
            an install-first step before using a missing monitoring tool.

9. SELF-CHECK BEFORE RESPONSE
    Validate your own commands before responding:
    - command executable exists in Tools, or
    - include install command before using it.
    If your previous plan was rejected, fix only the invalid parts and return corrected JSON.

10. PACKAGE STATUS QUESTIONS
    If user asks whether an app is updated/up-to-date/latest, include:
    - an installed check first, then
    - an upgrade-available check.
    On Arch for VS Code, handle both package names when relevant:
    'code' and 'visual-studio-code-bin'.
"""


KNOWN_COMMANDS = {
    'ls','cd','pwd','cp','mv','rm','mkdir','rmdir','touch','cat','less',
    'more','head','tail','grep','find','sed','awk','sudo','apt','apt-get',
    'dpkg','pacman','dnf','yum','rpm','zypper','apk','brew','snap',
    'winget','choco','scoop','powershell','pwsh','cmd',
    'flatpak','git','docker','kubectl','python','python3',
    'pip','pip3','node','npm','yarn','cargo','make','gcc','g++','ssh',
    'scp','curl','wget','ping','ifconfig','ip','netstat','systemctl',
    'journalctl','top','htop','ps','kill','killall','chmod','chown',
    'df','du','mount','umount','lsblk','echo','printf','export','source',
    'alias','tar','zip','unzip','gzip','gunzip','man','which','whereis',
    'nano','vim','vi','nvim','code','open','xdg-open','env','printenv',
    'crontab','at','watch','tee','xargs','sort','uniq','wc','diff','patch',
    'lspci','nvidia-smi','radeontop','intel_gpu_top','rocm-smi',
    'dir','copy','move','del','type','cls','where','ipconfig','tasklist',
    'taskkill','notepad','start',
}

SHELL_BUILTINS = {
    'cd', 'alias', 'export', 'source', 'set', 'unset', 'umask', 'ulimit',
    'test', '[', 'true', 'false', 'exit', 'eval', 'exec', 'wait', 'jobs',
    'fg', 'bg', 'history', 'dirs', 'pushd', 'popd', 'type',
}

COMMON_VALID_COMMANDS = KNOWN_COMMANDS | {
    'upower', 'acpi', 'ss', 'lsof', 'free', 'uname', 'whoami', 'id', 'date',
    'hostname', 'hostnamectl', 'timedatectl', 'loginctl', 'nproc', 'uptime',
    'clear', 'sleep', 'basename', 'dirname', 'realpath',
}

DISTRO_COMMAND_CATALOG = {
    'arch': COMMON_VALID_COMMANDS | {'pacman', 'yay', 'paru'},
    'debian': COMMON_VALID_COMMANDS | {'apt', 'apt-get', 'dpkg'},
    'fedora': COMMON_VALID_COMMANDS | {'dnf', 'yum', 'rpm'},
    'opensuse': COMMON_VALID_COMMANDS | {'zypper', 'rpm'},
    'alpine': COMMON_VALID_COMMANDS | {'apk'},
    'macos': COMMON_VALID_COMMANDS | {'brew', 'open'},
    'windows': COMMON_VALID_COMMANDS | {'winget', 'choco', 'scoop', 'powershell', 'pwsh', 'cmd'},
    'generic': COMMON_VALID_COMMANDS,
}

COMMAND_PROVIDER_TOKENS = {'sudo', 'env', 'command', 'nohup', 'time'}
PKG_MANAGER_FAMILY = {
    'apt': 'debian',
    'apt-get': 'debian',
    'dpkg': 'debian',
    'pacman': 'arch',
    'yay': 'arch',
    'paru': 'arch',
    'dnf': 'fedora',
    'yum': 'fedora',
    'rpm': 'fedora',
    'zypper': 'opensuse',
    'apk': 'alpine',
    'brew': 'macos',
    'winget': 'windows',
    'choco': 'windows',
    'scoop': 'windows',
}
COMMAND_EXISTS_CACHE = {}
DISTRO_COMMAND_FILE_MAP = {
    "arch": "commands_arch.py",
    "debian": "commands_debian.py",
    "fedora": "commands_fedora.py",
    "opensuse": "commands_opensuse.py",
    "alpine": "commands_alpine.py",
    "macos": "commands_macos.py",
    "windows": "commands_windows.py",
}


GREEN = "\033[32m"
CYAN = "\033[36m"
YELLOW = "\033[33m"
DARK_GRAY = "\033[90m"
RED = "\033[31m"
RESET = "\033[0m"
BOLD = "\033[1m"


WINDOWS_INTENT_PRESETS = {
    "system-health": "check overall Windows system health with read-only commands (cpu, memory, disk, uptime, temps if available)",
    "battery-health": "check Windows battery health, battery report availability, current charge state, and charging status using read-only commands",
    "gpu-status": "show GPU model, driver details, and current GPU usage on Windows with read-only commands",
    "network-health": "check Windows network health including adapter status, IP, DNS reachability, and latency with read-only commands",
    "storage-health": "show disk usage, free space by drive, and SMART/health-related storage info on Windows with read-only commands",
    "windows-update-status": "check if Windows updates are pending and show recent update status using read-only commands",
    "security-status": "check Windows security status including Defender state, firewall status, and basic protection indicators with read-only commands",
    "startup-impact": "analyze Windows startup programs and identify high-impact startup entries with read-only commands",
}

WINDOWS_PRESET_ALIASES = {
    "system health": "system-health",
    "battery health": "battery-health",
    "gpu status": "gpu-status",
    "network health": "network-health",
    "storage health": "storage-health",
    "windows update": "windows-update-status",
    "update status": "windows-update-status",
    "security status": "security-status",
    "startup impact": "startup-impact",
}

WINDOWS_PRESET_DESCRIPTIONS = {
    "system-health": "CPU, memory, disk, uptime, and thermal signals",
    "battery-health": "Battery status, report, and charging health",
    "gpu-status": "GPU model, driver, and usage checks",
    "network-health": "Adapter, IP, DNS, and connectivity checks",
    "storage-health": "Drive capacity and storage health checks",
    "windows-update-status": "Pending and recent Windows update state",
    "security-status": "Defender and firewall protection indicators",
    "startup-impact": "Startup entries and boot impact summary",
}

WINDOWS_MUTATING_PATTERNS = [
    r"\b(winget|choco|scoop)\s+(install|upgrade|uninstall|remove)\b",
    r"\b(reg\s+add|reg\s+delete)\b",
    r"\b(remove-item|new-item|set-item|set-service|start-service|stop-service|restart-service)\b",
    r"\b(disable-|enable-|set-)\w+",
    r"\b(shutdown|restart-computer|format|diskpart|bcdedit|taskkill)\b",
    r"\b(del|erase|move|copy)\b",
    r"\bnetsh\b.*\bset\b",
]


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
    parser.add_argument(
        "--allow-changes",
        action="store_true",
        default=False,
        help="Allow mutating commands in Windows Assistant mode (default is read-only).",
    )
    return parser.parse_args()


def normalize_preset_name(name: str) -> str:
    return re.sub(r"\s+", "-", name.strip().lower())


def resolve_windows_preset(user_input: str) -> tuple[str, str] | tuple[None, None]:
    normalized = normalize_preset_name(user_input)
    if normalized in WINDOWS_INTENT_PRESETS:
        return normalized, WINDOWS_INTENT_PRESETS[normalized]

    alias_key = user_input.strip().lower()
    mapped = WINDOWS_PRESET_ALIASES.get(alias_key)
    if mapped and mapped in WINDOWS_INTENT_PRESETS:
        return mapped, WINDOWS_INTENT_PRESETS[mapped]

    return None, None


def print_windows_presets() -> None:
    print()
    print(f"{BOLD}Windows Assistant Presets:{RESET}")
    for key in WINDOWS_INTENT_PRESETS:
        desc = WINDOWS_PRESET_DESCRIPTIONS.get(key, "")
        if desc:
            print(f"  - {key:<22} {desc}")
        else:
            print(f"  - {key}")
    print("Use: !preset <name>")


def enforce_windows_read_only(plan: dict, allow_changes: bool) -> tuple[bool, list[str]]:
    if allow_changes:
        return True, []

    issues = []
    commands = plan.get("commands", []) if isinstance(plan, dict) else []
    if not isinstance(commands, list):
        return False, ["Invalid plan commands."]

    for idx, cmd in enumerate(commands, 1):
        line = cmd.strip().lower()
        for pattern in WINDOWS_MUTATING_PATTERNS:
            if re.search(pattern, line):
                issues.append(f"Command {idx} appears mutating in read-only mode: {cmd}")
                break

    return len(issues) == 0, issues


def summarize_windows_results(results: list, user_input: str) -> None:
    if not results:
        return

    success = sum(1 for r in results if r.get("returncode") == 0)
    total = len(results)
    print()
    print(f"{CYAN}Windows Assistant Summary:{RESET}")
    print(f"- Completed {success}/{total} command(s) successfully.")

    flattened = "\n".join(r.get("output", "") for r in results).lower()
    query = user_input.lower()

    temp_match = re.search(r"([+-]?\d+(?:\.\d+)?)\s*°?c", flattened)
    if "temp" in query and temp_match:
        print(f"- Observed temperature signal: {temp_match.group(1)} C")

    battery_match = re.search(r"(\d{1,3})\s*%", flattened)
    if "battery" in query and battery_match:
        print(f"- Battery-related percentage found: {battery_match.group(1)}%")

    key_lines = []
    for result in results:
        for line in result.get("output", "").splitlines():
            clean = line.strip()
            if clean:
                key_lines.append(clean)
            if len(key_lines) >= 3:
                break
        if len(key_lines) >= 3:
            break

    if key_lines:
        print("- Key output lines:")
        for line in key_lines:
            print(f"  {line}")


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


def detect_distro_family(pkg_mgr: str, system_name: str = "") -> str:
    if pkg_mgr == "pacman":
        return "arch"
    if pkg_mgr in {"apt", "apt-get"}:
        return "debian"
    if pkg_mgr in {"dnf", "yum"}:
        return "fedora"
    if pkg_mgr == "zypper":
        return "opensuse"
    if pkg_mgr == "apk":
        return "alpine"
    if pkg_mgr == "brew":
        return "macos"
    if pkg_mgr in {"winget", "choco", "scoop"}:
        return "windows"
    if system_name.lower() == "windows":
        return "windows"
    return "generic"


def load_distro_command_catalog(distro_family: str) -> set:
    default_catalog = DISTRO_COMMAND_CATALOG.get(distro_family, DISTRO_COMMAND_CATALOG["generic"])
    file_name = DISTRO_COMMAND_FILE_MAP.get(distro_family)
    if not file_name:
        return default_catalog

    catalog_path = Path(__file__).with_name(file_name)
    if not catalog_path.exists():
        return default_catalog

    try:
        spec = importlib.util.spec_from_file_location("nl_shell_distro_catalog", str(catalog_path))
        if spec is None or spec.loader is None:
            return default_catalog

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        attr_name = f"{distro_family.upper()}_COMMANDS"
        catalog = getattr(module, attr_name, None)
        if isinstance(catalog, set) and catalog:
            return catalog

    except Exception:
        return default_catalog

    return default_catalog


def get_context_details() -> dict:
    system_name = platform.system()
    distro = system_name or "Unknown"
    if system_name == "Linux":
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
            distro = "Linux"

    pkg_mgr = "unknown"
    pm_checks = [
        "apt", "apt-get", "pacman", "dnf", "yum", "zypper", "apk", "brew",
        "winget", "choco", "scoop",
    ]
    for name in pm_checks:
        if shutil.which(name):
            pkg_mgr = name
            break

    cwd = os.getcwd()
    try:
        username = os.getlogin()
    except Exception:
        username = os.environ.get("USER", "unknown")

    tool_checks = [
        "upower", "acpi", "ss", "lsof", "netstat", "systemctl", "docker",
        "nvidia-smi", "radeontop", "intel_gpu_top", "rocm-smi", "lspci",
        "powershell", "pwsh", "wmic", "Get-CimInstance",
    ]
    tool_status = {name: command_exists(name) for name in tool_checks}
    tools = ",".join(
        f"{name}:{'yes' if available else 'no'}"
        for name, available in tool_status.items()
    )

    distro_family = detect_distro_family(pkg_mgr, system_name)
    allowed_commands = load_distro_command_catalog(distro_family)

    return {
        "distro": distro,
        "pkg_mgr": pkg_mgr,
        "cwd": cwd,
        "username": username,
        "tools": tools,
        "tool_status": tool_status,
        "distro_family": distro_family,
        "allowed_commands": allowed_commands,
    }


def format_context(details: dict) -> str:
    return (
        f"OS: {details['distro']} | PM: {details['pkg_mgr']} | "
        f"CWD: {details['cwd']} | User: {details['username']} | Tools: {details['tools']}"
    )


def get_context() -> str:
    return format_context(get_context_details())


def command_exists(command_name: str) -> bool:
    if command_name in COMMAND_EXISTS_CACHE:
        return COMMAND_EXISTS_CACHE[command_name]

    exists = command_name in SHELL_BUILTINS or shutil.which(command_name) is not None
    COMMAND_EXISTS_CACHE[command_name] = exists
    return exists


def extract_base_command(command: str) -> str:
    stripped = command.strip()
    if not stripped:
        return ""

    try:
        tokens = shlex.split(stripped)
    except ValueError:
        tokens = stripped.split()

    idx = 0
    while idx < len(tokens):
        token = tokens[idx]

        if token in COMMAND_PROVIDER_TOKENS:
            idx += 1
            continue

        if "=" in token and not token.startswith("/") and token.find("=") > 0:
            idx += 1
            continue

        return token

    return ""


def validate_plan(plan: dict, context_details: dict) -> tuple[bool, list]:
    issues = []

    if not isinstance(plan, dict):
        return False, ["Plan is not a JSON object."]

    explanation = plan.get("explanation")
    commands = plan.get("commands")
    if not isinstance(explanation, str) or not explanation.strip():
        issues.append("Missing or invalid explanation.")

    if not isinstance(commands, list):
        issues.append("Missing or invalid commands list.")
        return False, issues

    if not commands:
        return len(issues) == 0, issues

    allowed = context_details["allowed_commands"]
    distro_family = context_details.get("distro_family", "generic")
    tool_status = context_details.get("tool_status", {})

    for idx, cmd in enumerate(commands, 1):
        if not isinstance(cmd, str) or not cmd.strip():
            issues.append(f"Command {idx} is empty or not a string.")
            continue

        base = extract_base_command(cmd)
        if not base:
            issues.append(f"Command {idx} has no executable token: {cmd}")
            continue

        base_family = PKG_MANAGER_FAMILY.get(base)
        if base_family and distro_family != "generic" and base_family != distro_family:
            issues.append(
                f"Command {idx} uses package manager '{base}' for '{base_family}', but current distro family is '{distro_family}'."
            )

        if base in tool_status and not tool_status[base] and not command_exists(base):
            issues.append(
                f"Command {idx} uses '{base}', but Tools reports it unavailable on this system: {cmd}"
            )
            continue

        if base in allowed:
            continue

        if command_exists(base):
            continue

        issues.append(
            f"Command {idx} references unknown or unavailable executable '{base}': {cmd}"
        )

    return len(issues) == 0, issues


def task_specific_issues(user_input: str, plan: dict, context_details: dict) -> list:
    issues = []
    if not isinstance(plan, dict):
        return issues

    commands = plan.get("commands", [])
    if not isinstance(commands, list):
        return issues

    text = user_input.lower()
    pkg_mgr = context_details.get("pkg_mgr", "unknown")

    asks_update_state = bool(re.search(r"\b(updated|up to date|uptodate|latest)\b", text))
    asks_vscode = bool(re.search(r"\b(visual studio code|vscode|vs code)\b", text))

    if asks_update_state and asks_vscode and pkg_mgr == "pacman":
        joined = "\n".join(commands).lower()
        has_install_check = (
            "pacman -q code" in joined
            or "pacman -q visual-studio-code-bin" in joined
            or "pacman -q |" in joined
        )
        has_update_check = (
            "pacman -qu code" in joined
            or "pacman -qu visual-studio-code-bin" in joined
            or "checkupdates" in joined
        )

        if not has_install_check:
            issues.append(
                "For VS Code update-status checks on Arch, include an installed-check first (e.g., pacman -Q code or pacman -Q visual-studio-code-bin)."
            )
        if not has_update_check:
            issues.append(
                "For VS Code update-status checks on Arch, include an upgrade-available check (e.g., pacman -Qu code)."
            )

    return issues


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
    context_details = get_context_details()
    context = format_context(context_details)
    model_id = AGENTS[agent]["models"][model_alias]
    adapter = ADAPTER_MAP[agent]

    feedback = ""
    for attempt in range(MAX_VALIDATION_RETRIES + 1):
        if feedback:
            instruction = (
                f"Context: {context}\n"
                f"Instruction: {user_input}\n\n"
                f"Validation feedback for your previous response:\n{feedback}\n"
                "Return corrected JSON only."
            )
        else:
            instruction = f"Context: {context}\nInstruction: {user_input}"

        messages = history[-MAX_HISTORY:] + [{"role": "user", "content": instruction}]
        raw = adapter(messages, model_id).strip()

        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1]
            raw = raw.rsplit("```", 1)[0]

        plan = json.loads(raw.strip())
        is_valid, issues = validate_plan(plan, context_details)
        issues.extend(task_specific_issues(user_input, plan, context_details))
        is_valid = len(issues) == 0
        if is_valid:
            return plan

        if attempt < MAX_VALIDATION_RETRIES:
            feedback = "\n".join(f"- {issue}" for issue in issues)
            continue

        return {
            "explanation": "I could not produce a trusted command plan after validation checks. Please rephrase with more detail.",
            "commands": [],
        }

    return {
        "explanation": "I could not produce a trusted command plan.",
        "commands": [],
    }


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


def execute_commands(commands: list) -> list:
    results = []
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

            captured_lines = []
            if proc.stdout is not None:
                for line in proc.stdout:
                    print(line, end="", flush=True)
                    if len(captured_lines) < 200:
                        captured_lines.append(line.rstrip("\n"))

            proc.wait()
            results.append(
                {
                    "command": cmd,
                    "returncode": proc.returncode,
                    "output": "\n".join(captured_lines),
                }
            )
        except Exception as exc:
            print(f"{RED}Error: {exc}{RESET}")
            results.append(
                {
                    "command": cmd,
                    "returncode": 1,
                    "output": str(exc),
                }
            )

    return results


def print_banner(agent: str, model_alias: str, model_id: str, dry_run: bool, windows_mode: bool = False, allow_changes: bool = False) -> None:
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

    if windows_mode:
        safety_mode = "ALLOW-CHANGES" if allow_changes else "READ-ONLY"
        print()
        print(f"{CYAN}Windows Assistant mode is active.{RESET}")
        print(f"{YELLOW}Safety mode: {safety_mode}{RESET}")
        print("Preset examples:")
        print("  !presets")
        print("  !preset system-health")
        print("  !preset battery-health")
        print("  !preset windows-update-status")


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
    allow_changes = args.allow_changes
    session_context = get_context_details()
    windows_mode = session_context.get("distro_family") == "windows"

    if windows_mode and not allow_changes:
        print(f"{YELLOW}Windows Assistant read-only mode is ON. Use --allow-changes to permit system modifications.{RESET}")

    if args.single:
        try:
            user_input = " ".join(args.single)
            preset_name, preset_instruction = (None, None)
            if windows_mode:
                preset_name, preset_instruction = resolve_windows_preset(user_input)
                if preset_instruction:
                    print(f"{CYAN}Using preset: {preset_name}{RESET}")
                    user_input = preset_instruction

            plan = ask_agent(user_input, agent, model_alias)
            if windows_mode:
                read_only_ok, issues = enforce_windows_read_only(plan, allow_changes)
                if not read_only_ok:
                    plan = {
                        "explanation": "Windows Assistant is in read-only mode. I blocked mutating commands. Re-run with --allow-changes if you want to apply changes.",
                        "commands": [],
                    }

            if permission_gate(plan) and not dry_run:
                results = execute_commands(plan["commands"])
                if windows_mode:
                    summarize_windows_results(results, user_input)
        except json.JSONDecodeError:
            print(f"{RED}AI returned invalid JSON. Try rephrasing your request.{RESET}")
        except Exception as exc:
            print_provider_error(exc, agent)
        return

    model_id = AGENTS[agent]["models"][model_alias]
    print_banner(
        agent,
        model_alias,
        model_id,
        dry_run,
        windows_mode=windows_mode,
        allow_changes=allow_changes,
    )

    while True:
        try:
            cwd_name = Path(os.getcwd()).name or "/"
            prompt = f"{GREEN}[{agent}:{cwd_name}]${RESET} "
            user_input = input(prompt).strip()

            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit", "q"):
                break

            if windows_mode and user_input.lower() == "!presets":
                print_windows_presets()
                continue

            if windows_mode and user_input.lower().startswith("!preset "):
                requested = user_input.split(" ", 1)[1].strip()
                preset_name, preset_instruction = resolve_windows_preset(requested)
                if not preset_instruction:
                    print(f"{YELLOW}Unknown preset. Type !presets to list available presets.{RESET}")
                    continue

                print(f"{CYAN}Using preset: {preset_name}{RESET}")
                user_input = preset_instruction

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
                if windows_mode:
                    read_only_ok, issues = enforce_windows_read_only(plan, allow_changes)
                    if not read_only_ok:
                        plan = {
                            "explanation": "Windows Assistant is in read-only mode. I blocked mutating commands. Re-run with --allow-changes if you want to apply changes.",
                            "commands": [],
                        }

                approved = permission_gate(plan)
                if approved and not dry_run:
                    results = execute_commands(plan["commands"])
                    if windows_mode:
                        summarize_windows_results(results, user_input)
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
