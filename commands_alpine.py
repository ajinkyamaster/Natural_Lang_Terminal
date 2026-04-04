"""Alpine Linux command allow-list for NL-Shell validation."""

ALPINE_COMMANDS = {
    # Core shell and file ops
    "ls", "cd", "pwd", "cp", "mv", "rm", "mkdir", "rmdir", "touch", "cat",
    "less", "more", "head", "tail", "grep", "find", "sed", "awk", "echo",
    "printf", "tee", "xargs", "sort", "uniq", "wc", "diff", "patch", "which",
    "whereis", "realpath", "basename", "dirname", "env", "printenv", "source",
    "export", "alias", "clear", "sleep", "watch", "man",

    # Alpine package tools
    "apk",

    # System and process tools
    "uname", "hostname", "date", "uptime", "nproc", "ps", "top", "htop",
    "kill", "killall", "rc-service", "rc-update",

    # Storage and fs
    "df", "du", "mount", "umount", "lsblk", "tar", "zip", "unzip", "gzip", "gunzip",

    # Networking
    "ip", "ifconfig", "ss", "netstat", "ping", "curl", "wget", "ssh", "scp",

    # Dev and package managers
    "git", "docker", "kubectl", "python", "python3", "pip", "pip3",
    "node", "npm", "yarn", "cargo", "gcc", "g++",

    # Editors
    "nano", "vim", "vi", "nvim", "code",

    # Hardware / diagnostics
    "lspci", "lsof", "free",

    # Scheduling
    "crontab", "at",

    # Misc common
    "xdg-open", "open", "whoami", "id",
}
