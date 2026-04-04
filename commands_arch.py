"""Arch/EndeavourOS command allow-list for NL-Shell validation."""

ARCH_COMMANDS = {
    # Core shell and file ops
    "ls", "cd", "pwd", "cp", "mv", "rm", "mkdir", "rmdir", "touch", "cat",
    "less", "more", "head", "tail", "grep", "find", "sed", "awk", "echo",
    "printf", "tee", "xargs", "sort", "uniq", "wc", "diff", "patch", "which",
    "whereis", "realpath", "basename", "dirname", "env", "printenv", "source",
    "export", "alias", "clear", "sleep", "watch", "man",

    # Arch package and build tools
    "pacman", "yay", "paru", "makepkg", "flatpak", "snap",

    # System and process tools
    "uname", "hostname", "hostnamectl", "date", "uptime", "timedatectl", "nproc",
    "ps", "top", "htop", "kill", "killall", "systemctl", "journalctl", "loginctl",

    # Storage and fs
    "df", "du", "mount", "umount", "lsblk", "tar", "zip", "unzip", "gzip", "gunzip",

    # Networking
    "ip", "ifconfig", "ss", "netstat", "ping", "curl", "wget", "ssh", "scp",
    "traceroute", "dig", "nslookup",

    # Dev and package managers
    "git", "docker", "kubectl", "python", "python3", "pip", "pip3",
    "node", "npm", "yarn", "cargo", "gcc", "g++",

    # Editors
    "nano", "vim", "vi", "nvim", "code",

    # Power / battery
    "upower", "acpi",

    # Hardware / diagnostics
    "lspci", "lsusb", "sensors", "free",

    # Scheduling
    "crontab", "at",

    # Misc common
    "open", "xdg-open", "whoami", "id", "lsof",
}
