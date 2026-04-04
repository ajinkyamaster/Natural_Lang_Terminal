"""Windows command allow-list for NL-Shell validation."""

WINDOWS_COMMANDS = {
    # Core shell and file ops
    "dir", "cd", "pwd", "copy", "move", "del", "mkdir", "rmdir", "type",
    "more", "find", "sort", "echo", "set", "cls", "where", "whoami",

    # Cross-platform tools often available on Windows
    "ls", "cp", "mv", "rm", "touch", "cat", "grep", "awk", "sed", "curl",

    # Windows package managers
    "winget", "choco", "scoop",

    # Windows shells and process/system tools
    "powershell", "pwsh", "cmd", "tasklist", "taskkill", "wmic",
    "Get-Process", "Get-Service", "Get-Command", "Get-CimInstance",

    # Networking
    "ipconfig", "netstat", "ping", "tracert", "nslookup", "ssh", "scp",

    # Storage and diagnostics
    "systeminfo", "diskpart", "chkdsk", "Get-Volume", "Get-PSDrive",

    # Dev and package managers
    "git", "docker", "kubectl", "python", "python3", "pip", "pip3",
    "node", "npm", "yarn", "cargo", "gcc", "g++",

    # Editors and launchers
    "notepad", "code", "start",

    # Archive utilities (if installed)
    "tar", "zip", "unzip", "gzip", "gunzip",
}
