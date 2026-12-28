#!/data/data/com.termux/files/usr/bin/python

# ============================================================
# Termux Full Setup  (v5)
# C-Firefly
# ============================================================
#
# Safe / repeatable / idempotent Termux setup.
#
#   1. Mandatory packages   (core tools every setup needs)
#   2. Development languages (OPTIONAL - you pick which ones)
#   3. Network tools         (OPTIONAL)
#   4. ZSH + Oh My Zsh + plugins + Powerlevel10k
#        -> zsh becomes the DEFAULT session
#   5. Extras (Nerd Font, handy CLI tools, storage access)
#   6. Status summary only
#   7. Termux:API  (checks the Android app, opens the download page
#        if it is missing, then runs termux-api-setup.sh)
#
#   "A" = the recommended full setup = 1, 4, 5, 7
#
# Re-running is safe: every step checks what already exists and
# repairs only what is missing. A summary of what is installed
# and what is left is shown at the end.
# ============================================================

import importlib.util
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path


# ============================================================
# RICH (optional, plain fallback)
# ============================================================

def _plain(text):
    return re.sub(r"\[/?[a-z ]+\]", "", str(text))


class _FallbackConsole:
    def print(self, *args, **kwargs):
        print(*[_plain(a) for a in args])


class _FallbackPanel:
    @staticmethod
    def fit(text, *args, **kwargs):
        text = _plain(text)
        line = "=" * 50
        return f"{line}\n{text}\n{line}"


try:
    from rich.console import Console
    from rich.panel import Panel
except ImportError:
    print("[•] Installing Rich...")
    try:
        _code = subprocess.run(
            [sys.executable, "-m", "pip", "install", "rich"],
        ).returncode
        if _code != 0:
            subprocess.run(
                [sys.executable, "-m", "pip", "install",
                 "--break-system-packages", "rich"],
                check=True,
            )
        from rich.console import Console
        from rich.panel import Panel
    except Exception as e:
        print(f"[!] Could not install Rich: {e}")
        print("[!] Continuing without Rich.")
        Console = _FallbackConsole
        Panel = _FallbackPanel

console = Console()


# ============================================================
# COLORS
# ============================================================

r = "\033[1;31m"
g = "\033[1;32m"
y = "\033[1;33m"
c = "\033[1;36m"
stp = "\033[0m"
dim = "\033[2m"
white = "\033[1;37m"


# ============================================================
# PATHS
# ============================================================

HOME = str(Path.home())
PREFIX = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")

MY_BIN = os.path.join(HOME, ".my_bin")
USER_DIR = os.path.join(MY_BIN, "User")
USER_FILE = os.path.join(USER_DIR, "user_info.json")

TERMUX_DIR = os.path.join(HOME, ".termux")
TERMUX_SHELL = os.path.join(TERMUX_DIR, "shell")      # what Termux launches
FONT_FILE = os.path.join(TERMUX_DIR, "font.ttf")
FONT_MARKER = os.path.join(TERMUX_DIR, ".nerd_font_installed_by_setup")

ZSH_DIR = os.path.join(HOME, ".oh-my-zsh")
ZSH_CUSTOM = os.path.join(ZSH_DIR, "custom")
ZSH_PLUGIN_DIR = os.path.join(ZSH_CUSTOM, "plugins")
ZSH_THEME_DIR = os.path.join(ZSH_CUSTOM, "themes")
ALIAS_DIR = os.path.join(ZSH_CUSTOM, "aliases")
ALIAS_FILE = os.path.join(ALIAS_DIR, "from_setup.zsh")
P10K_DIR = os.path.join(ZSH_THEME_DIR, "powerlevel10k")

TARGET_ZSHRC = os.path.join(HOME, ".zshrc")
BACKUP_ZSHRC = os.path.join(HOME, ".zshrc.backup")
TARGET_BASHRC = os.path.join(HOME, ".bashrc")
BACKUP_BASHRC = os.path.join(HOME, ".bashrc.backup")


# ============================================================
# CONSTANTS
# ============================================================

SETUP_MARKER = "# >>> TERMUX-FULL-SETUP >>>"
SETUP_MARKER_END = "# <<< TERMUX-FULL-SETUP <<<"
ZSH_BLOCK_VERSION = "# setup-version: 2"

BASH_MARKER = "# >>> TERMUX-FULL-SETUP-ZSH-AUTOSTART >>>"
BASH_MARKER_END = "# <<< TERMUX-FULL-SETUP-ZSH-AUTOSTART <<<"

ALIAS_HEADER = "# managed by termux_full_setup.py"
LEGACY_ALIAS_MARKER = "#___Termux-Setup___"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
import t_common

# Core tools: small, useful on every phone.
MANDATORY_PACKAGES = [
    "git", "curl", "wget", "zsh", "nano", "vim", "neovim",
    "tree", "unzip", "zip", "htop", "eza",
    "python", "jq", "openssh", "ncurses-utils", "man",
]

# Optional packs (NOT part of the recommended setup).
LANGUAGE_CHOICES = [
    ("Node.js", "nodejs"),
    ("C / C++ (Clang)", "clang"),
    ("Go", "golang"),
    ("PHP", "php"),
    ("Rust", "rust"),
]
LANGUAGE_PACKAGES = [pkg for _label, pkg in LANGUAGE_CHOICES]
NETWORK_PACKAGES = ["nmap", "cloudflared"]
NETWORK_PIP = ["requests", "flask"]

EXTRA_PACKAGES = ["fzf", "bat", "ripgrep", "fd", "zoxide", "tmux"]

# Sections that are optional: they do not count towards "remaining".
OPTIONAL_SECTIONS = {"2", "3"}
RECOMMENDED_SECTIONS = {"1", "4", "5", "7"}
VALID_SECTIONS = {"1", "2", "3", "4", "5", "7"}

# Human-friendly labels used by the menu and the status report.
# Second value = technical key (package name or special check, see
# item_installed()).
MENU_GROUPS = [
    ("1", "Mandatory Packages", [
        ("Git", "git"),
        ("Curl", "curl"),
        ("Wget", "wget"),
        ("ZSH", "zsh"),
        ("Nano", "nano"),
        ("Vim", "vim"),
        ("Neovim", "neovim"),
        ("Tree", "tree"),
        ("Unzip", "unzip"),
        ("Zip", "zip"),
        ("Htop", "htop"),
        ("Eza", "eza"),
        ("Python", "python"),
        ("JQ", "jq"),
        ("OpenSSH", "openssh"),
        ("Ncurses utils (clear)", "ncurses-utils"),
        ("Man pages", "man"),
    ]),
    ("2", "Development Languages (optional, you pick)", [
        (label, pkg) for label, pkg in LANGUAGE_CHOICES
    ]),
    ("3", "Network & Web Tools (optional)", [
        ("Nmap", "nmap"),
        ("Cloudflared", "cloudflared"),
        ("Python Requests", "requests (pip)"),
        ("Python Flask", "flask (pip)"),
    ]),
    ("4", "ZSH Environment", [
        ("Oh My Zsh", "oh-my-zsh"),
        ("Autosuggestions plugin", "zsh-autosuggestions"),
        ("Syntax highlighting plugin", "zsh-syntax-highlighting"),
        ("Powerlevel10k theme", "powerlevel10k"),
        ("Custom aliases", "aliases"),
        ("Managed .zshrc configuration", ".zshrc"),
        ("ZSH as default shell", "default shell"),
        ("Bash-to-ZSH fallback", "bash fallback"),
    ]),
    ("5", "Extras", [
        ("Fzf", "fzf"),
        ("Bat", "bat"),
        ("Ripgrep", "ripgrep"),
        ("Fd", "fd"),
        ("Zoxide", "zoxide"),
        ("Tmux", "tmux"),
        ("Meslo Nerd Font", "Nerd Font"),
        ("Shared storage access", "storage access"),
    ]),
    ("7", "Termux:API", [
        ("Termux:API package", "termux-api"),
        ("Termux:API Android app", "termux-api app"),
        ("API permissions & self-test", "api setup"),
    ]),
]

PLUGINS = {
    "zsh-autosuggestions":
        "https://github.com/zsh-users/zsh-autosuggestions.git",
    "zsh-syntax-highlighting":
        "https://github.com/zsh-users/zsh-syntax-highlighting.git",
}

OMZ_INSTALL_URL = (
    "https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/"
    "master/tools/install.sh"
)
P10K_URL = "https://github.com/romkatv/powerlevel10k.git"
FONT_URL = (
    "https://github.com/romkatv/powerlevel10k-media/raw/master/"
    "MesloLGS%20NF%20Regular.ttf"
)

FAILURES = []          # human readable reasons shown in the summary
_PKG_INDEX_UPDATED = False


# ============================================================
# TEMPLATES
# ============================================================

ZSH_BLOCK_BODY = r'''# setup-version: 2
# Managed by termux_full_setup.py - re-running the setup refreshes this block.
# Put your own settings ABOVE or BELOW this block.

export ZSH="$HOME/.oh-my-zsh"
export ZSH_DISABLE_COMPFIX=true

typeset -U path
[[ -d "$HOME/.my_bin" ]] && path=("$HOME/.my_bin" $path)

# Theme (falls back safely if Powerlevel10k is missing)
if [[ -f "$ZSH/custom/themes/powerlevel10k/powerlevel10k.zsh-theme" ]]; then
  ZSH_THEME="powerlevel10k/powerlevel10k"
else
  ZSH_THEME="robbyrussell"
fi

zstyle ':omz:update' mode disabled

# Plugins (only those that really exist; syntax-highlighting must be last)
plugins=(git)
for _p in zsh-autosuggestions zsh-syntax-highlighting; do
  [[ -f "$ZSH/custom/plugins/$_p/$_p.plugin.zsh" ]] && plugins+=("$_p")
done
unset _p

[[ -f "$ZSH/oh-my-zsh.sh" ]] && source "$ZSH/oh-my-zsh.sh"

# Aliases
[[ -f "$ZSH/custom/aliases/from_setup.zsh" ]] && source "$ZSH/custom/aliases/from_setup.zsh"

# Powerlevel10k config (run `p10k configure` to change it)
[[ -f "$HOME/.p10k.zsh" ]] && source "$HOME/.p10k.zsh"

# Optional extras
command -v zoxide >/dev/null 2>&1 && eval "$(zoxide init zsh)"
[[ -f "$PREFIX/share/fzf/key-bindings.zsh" ]] && source "$PREFIX/share/fzf/key-bindings.zsh"
[[ -f "$PREFIX/share/fzf/completion.zsh" ]] && source "$PREFIX/share/fzf/completion.zsh"
'''

BASH_BLOCK_BODY = r'''# Safety net: if Termux starts bash, hand over to zsh.
# Skip once with:  TERMUX_NO_ZSH=1 bash
case $- in
  *i*)
    if [ -z "$ZSH_VERSION" ] && [ -z "$TERMUX_NO_ZSH" ] && [ -x "$PREFIX/bin/zsh" ]; then
      exec "$PREFIX/bin/zsh"
    fi
    ;;
esac
'''

ALIAS_FILE_BODY = ALIAS_HEADER + r'''
# Re-running the setup overwrites this file. Put personal aliases in ~/.zshrc.

if command -v eza >/dev/null 2>&1; then
  alias ls='eza --icons --group-directories-first'
  alias ll='eza -l --icons --group-directories-first'
  alias la='eza -la --icons --group-directories-first'
  alias tree='eza -T --icons'
fi

alias update='pkg update -y && pkg upgrade -y'
alias reload='exec zsh'
alias ..='cd ..'
alias ...='cd ../..'
alias myip='curl -s ifconfig.me; echo'

mkcd() { mkdir -p "$1" && cd "$1"; }
'''


# ============================================================
# INTERRUPT / UI HELPERS
# ============================================================

def handle_interrupt():
    print()
    print()
    print(f"{y}[!] Setup interrupted by user (Ctrl+C).{stp}")
    print(f"{c}[•] No existing configuration was intentionally removed.{stp}")
    print(f"{c}[•] You can run the setup again safely.{stp}")
    sys.exit(130)


def clear():
    try:
        os.system("clear")
    except KeyboardInterrupt:
        handle_interrupt()


def pause(seconds=1):
    try:
        time.sleep(seconds)
    except KeyboardInterrupt:
        handle_interrupt()


def print_success(message):
    print(f"{g}[✓] {message}{stp}")


def print_error(message):
    print(f"{r}[✗] {message}{stp}")


def print_info(message):
    print(f"{c}[•] {message}{stp}")


def print_warning(message):
    print(f"{y}[!] {message}{stp}")


def print_panel(title, lines=()):
    body = f"[bold green]{title}[/bold green]"
    if lines:
        body += "\n\n" + "\n".join(lines)
    console.print(Panel.fit(body))


def ask(prompt, default=""):
    try:
        return input(prompt).strip()
    except KeyboardInterrupt:
        handle_interrupt()
    except EOFError:
        print()
        return default


def ask_yes_no(prompt, default=True):
    answer = ask(prompt, "").lower()
    if not answer:
        return default
    return answer in ("y", "yes")


def record_failure(message):
    if message not in FAILURES:
        FAILURES.append(message)


# ============================================================
# COMMAND HELPERS
# ============================================================

def run_cmd(cmd):
    """Run a shell command (output streams live). Returns exit code."""

    print()
    print(f"{y}[+] Running:{stp} {cmd}")

    env = os.environ.copy()
    env["DEBIAN_FRONTEND"] = "noninteractive"

    try:
        result = subprocess.run(cmd, shell=True, env=env)
    except KeyboardInterrupt:
        handle_interrupt()
    except Exception as e:
        print_error(f"Command execution error: {e}")
        return 1

    if result.returncode == 0:
        print_success("Command completed successfully.")
    else:
        print_error(f"Command failed! Exit code: {result.returncode}")

    return result.returncode


def command_exists(command):
    return shutil.which(command) is not None


def installed_packages():
    """Set of installed Termux (dpkg) packages."""

    try:
        out = subprocess.run(
            ["dpkg-query", "-W", "-f=${db:Status-Abbrev} ${Package}\n"],
            capture_output=True,
            text=True,
        ).stdout
    except KeyboardInterrupt:
        handle_interrupt()
    except Exception:
        return set()

    result = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "ii":
            result.add(parts[1])
    return result


def module_installed(module):
    return importlib.util.find_spec(module) is not None


def update_package_index():
    global _PKG_INDEX_UPDATED

    if _PKG_INDEX_UPDATED:
        return

    _PKG_INDEX_UPDATED = True
    print_info("Refreshing package lists (once)...")

    if run_cmd("pkg update -y") != 0:
        print_warning("Could not refresh package lists, trying anyway.")


def pkg_install(packages):
    """
    Install missing Termux packages.
    Returns the list of packages that are still missing afterwards.
    """

    installed = installed_packages()
    missing = [p for p in packages if p not in installed]

    if not missing:
        print_success("Already installed: " + ", ".join(packages))
        return []

    print_info("Missing: " + " ".join(missing))
    update_package_index()

    code = run_cmd("pkg install -y " + " ".join(missing))

    if code != 0 and len(missing) > 1:
        # One bad package must not block the others.
        print_warning("Retrying packages one by one...")
        still = [p for p in missing if p not in installed_packages()]
        for package in still:
            run_cmd(f"pkg install -y {package}")

    installed = installed_packages()
    failed = [p for p in missing if p not in installed]

    for package in failed:
        record_failure(f"package '{package}' could not be installed")

    return failed


def pip_install(modules):
    """Install missing Python modules. Returns the ones still missing."""

    failed = []

    for module in modules:
        if module_installed(module):
            print_success(f"Python module '{module}' already installed.")
            continue

        python = f'"{sys.executable}"'
        code = run_cmd(f"{python} -m pip install {module}")

        if code != 0:
            print_warning("Retrying with --break-system-packages...")
            code = run_cmd(
                f"{python} -m pip install --break-system-packages {module}"
            )

        if code != 0 or not module_installed(module):
            failed.append(module)
            record_failure(f"python module '{module}' could not be installed")

    return failed


# ============================================================
# FILE HELPERS
# ============================================================

def read_text(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def write_text(path, content):
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def backup_file(path, backup_path):
    """Copy path -> backup_path once (never overwrites a backup)."""

    if not os.path.isfile(path) or os.path.isfile(backup_path):
        return True

    try:
        shutil.copy2(path, backup_path)
        print_success(f"Backed up {os.path.basename(path)}.")
        return True
    except Exception as e:
        print_error(f"Could not back up {path}: {e}")
        return False


def write_block(path, start, end, body):
    """
    Insert or refresh a marked block inside a file without touching
    the rest of it. Returns 'added', 'updated' or 'unchanged'.
    """

    content = read_text(path)
    block = start + "\n" + body.strip("\n") + "\n" + end + "\n"
    pattern = re.compile(
        re.escape(start) + r".*?" + re.escape(end) + r"\n?",
        re.S,
    )

    if pattern.search(content):
        new_content = pattern.sub(lambda m: block, content, count=1)
        state = "updated"
    else:
        if content and not content.endswith("\n"):
            content += "\n"
        if content:
            content += "\n"
        new_content = content + block
        state = "added"

    if new_content == read_text(path):
        return "unchanged"

    write_text(path, new_content)
    return state


def block_present(path, start, end, must_contain=None):
    content = read_text(path)
    if start not in content or end not in content:
        return False
    if must_contain and must_contain not in content:
        return False
    return True


# ============================================================
# USER INFORMATION + STATIC DEVICE PROFILE
# ============================================================

SETUP_SCRIPT_VERSION = "5.0.0"
USER_INFO_SCHEMA_VERSION = 2


def default_user_info():
    """Return the current user-info structure without device measurements."""
    return {
        "schema_version": USER_INFO_SCHEMA_VERSION,
        # Keep these top-level fields for compatibility with older scripts.
        "name": "",
        "title": "",
        "device_name": "",
        "device": {},
        "hardware": {},
        "software": {},
    }


def load_user_info():
    """Load user_info.json while preserving unknown/older fields."""
    if not os.path.isfile(USER_FILE):
        return default_user_info()

    try:
        with open(USER_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        # Keep the damaged file instead of silently overwriting it.
        corrupt_path = USER_FILE + f".corrupt-{int(time.time())}"
        try:
            shutil.copy2(USER_FILE, corrupt_path)
            print_warning(
                "user_info.json contains invalid JSON; a copy was kept at "
                + corrupt_path
            )
        except Exception:
            print_error(f"Could not read user_info.json: {e}")
        return default_user_info()
    except OSError as e:
        print_error(f"Could not read user_info.json: {e}")
        return default_user_info()

    if not isinstance(data, dict):
        print_warning("user_info.json is not a JSON object; using a new profile.")
        return default_user_info()

    # Add newer sections without deleting fields written by older versions.
    data.setdefault("schema_version", USER_INFO_SCHEMA_VERSION)
    data.setdefault("name", "")
    data.setdefault("title", "")
    data.setdefault("device_name", "")
    for section in ("device", "hardware", "software"):
        if not isinstance(data.get(section), dict):
            data[section] = {}

    return data


def save_user_info(info):
    """Safely save the complete profile; never replace it with partial data."""
    if not isinstance(info, dict):
        raise TypeError("User information must be a dictionary.")

    os.makedirs(USER_DIR, exist_ok=True)
    info["schema_version"] = USER_INFO_SCHEMA_VERSION
    temp_path = USER_FILE + ".tmp"

    try:
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(info, f, indent=4, ensure_ascii=False, sort_keys=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, USER_FILE)
        return True
    except Exception:
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except OSError:
            pass
        raise


def get_android_property(prop_name):
    """Read one Android system property using getprop, if available."""
    getprop = shutil.which("getprop")
    if not getprop and os.path.isfile("/system/bin/getprop"):
        getprop = "/system/bin/getprop"
    if not getprop:
        return ""

    try:
        result = subprocess.run(
            [getprop, prop_name],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ""


def read_cpu_model():
    """Read a useful CPU description from /proc/cpuinfo where available."""
    cpuinfo = "/proc/cpuinfo"
    if not os.path.isfile(cpuinfo):
        return ""

    preferred_keys = ("model name", "hardware", "processor", "model")
    found = {}

    try:
        with open(cpuinfo, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if ":" not in line:
                    continue
                key, value = line.split(":", 1)
                key = key.strip().lower()
                value = value.strip()
                if key in preferred_keys and value:
                    found.setdefault(key, value)
    except OSError:
        return ""

    for key in preferred_keys:
        value = found.get(key, "")
        # Avoid returning a generic logical processor index.
        if value and not re.fullmatch(r"\d+", value):
            return value
    return ""


def read_total_ram_bytes():
    """Read installed/visible physical RAM total; does not read free RAM."""
    meminfo = "/proc/meminfo"
    try:
        with open(meminfo, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    parts = line.split()
                    # Linux reports MemTotal in kB (1024 bytes).
                    return int(parts[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def read_storage_capacity():
    """Return total capacity of the filesystem containing Termux HOME.

    This intentionally stores total capacity only. Free/available storage is
    transient and is not written to user_info.json.
    """
    try:
        usage = shutil.disk_usage(HOME)
        return {
            "total_bytes": int(usage.total),
            "measurement_path": os.path.realpath(HOME),
        }
    except OSError:
        return {}


def get_termux_app_version():
    """Try to read the Termux app version from termux-info, if installed."""
    command = shutil.which("termux-info")
    if not command:
        return ""

    try:
        result = subprocess.run(
            [command],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""

    output = (result.stdout or "") + "\n" + (result.stderr or "")
    patterns = (
        r"(?im)^\s*Termux app version\s*:\s*(.+?)\s*$",
        r"(?im)^\s*TERMUX_VERSION\s*=\s*(.+?)\s*$",
    )
    for pattern in patterns:
        match = re.search(pattern, output)
        if match:
            return match.group(1).strip()
    return ""


def collect_device_profile():
    """Collect stable device, hardware and software facts only.

    Deliberately excluded: free RAM, free storage, battery, running processes,
    network state, and other values that can change from moment to moment.
    """
    device = {
        "manufacturer": get_android_property("ro.product.manufacturer"),
        "brand": get_android_property("ro.product.brand"),
        "model": get_android_property("ro.product.model"),
        "device_codename": get_android_property("ro.product.device"),
        "board": get_android_property("ro.product.board"),
        "android_version": get_android_property("ro.build.version.release"),
        "android_sdk": get_android_property("ro.build.version.sdk"),
        "android_security_patch": get_android_property(
            "ro.build.version.security_patch"
        ),
    }

    storage = read_storage_capacity()
    hardware = {
        "cpu_model": read_cpu_model(),
        "cpu_architecture": platform.machine(),
        "cpu_cores": os.cpu_count(),
        "soc_model": get_android_property("ro.soc.model"),
        "soc_manufacturer": get_android_property("ro.soc.manufacturer"),
        "board_platform": get_android_property("ro.board.platform"),
        "hardware_platform": get_android_property("ro.hardware"),
        "primary_abi": get_android_property("ro.product.cpu.abi"),
        "supported_abis": get_android_property("ro.product.cpu.abilist"),
        "total_ram_bytes": read_total_ram_bytes(),
        "storage_total_bytes": storage.get("total_bytes"),
        "storage_measurement_path": storage.get("measurement_path", ""),
    }

    software = {
        "termux_app_version": get_termux_app_version(),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "setup_script_version": SETUP_SCRIPT_VERSION,
        "termux_prefix": PREFIX,
    }

    return {
        "device": device,
        "hardware": hardware,
        "software": software,
    }


def merge_detected_profile(existing, detected):
    """Update detected non-empty fields and preserve values we cannot read."""
    for section, values in detected.items():
        target = existing.setdefault(section, {})
        if not isinstance(target, dict):
            target = {}
            existing[section] = target

        for key, value in values.items():
            # Do not erase an earlier valid value when a property is unavailable.
            if value is None or value == "":
                continue
            target[key] = value

    return existing


def format_capacity(byte_count):
    if not isinstance(byte_count, (int, float)) or byte_count <= 0:
        return "unknown"
    gib = byte_count / (1024 ** 3)
    return f"{gib:.2f} GiB"


def refresh_device_profile():
    """Save stable device specifications without collecting live metrics."""
    info = load_user_info()
    before = json.dumps(info, sort_keys=True, ensure_ascii=False)

    try:
        detected = collect_device_profile()
        merge_detected_profile(info, detected)
        info["schema_version"] = USER_INFO_SCHEMA_VERSION
        after = json.dumps(info, sort_keys=True, ensure_ascii=False)

        # Avoid rewriting the JSON file when none of the saved facts changed.
        if after != before:
            save_user_info(info)
    except Exception as e:
        print_warning(f"Could not save device profile: {e}")
        return False

    model = info.get("device", {}).get("model", "")
    manufacturer = info.get("device", {}).get("manufacturer", "")
    cpu = info.get("hardware", {}).get("cpu_model", "")
    cores = info.get("hardware", {}).get("cpu_cores")
    ram = info.get("hardware", {}).get("total_ram_bytes")
    storage = info.get("hardware", {}).get("storage_total_bytes")

    device_label = " ".join(x for x in (manufacturer, model) if x) or "Unknown device"
    print_success(f"Device profile saved: {device_label}")
    print_info(
        "Hardware: "
        + (cpu if cpu else "CPU model unavailable")
        + (f" | {cores} CPU cores" if cores else "")
        + f" | RAM: {format_capacity(ram)}"
        + f" | Termux data partition: {format_capacity(storage)}"
    )
    return True


def create_folders():
    os.makedirs(MY_BIN, exist_ok=True)
    os.makedirs(USER_DIR, exist_ok=True)

    if not os.path.exists(USER_FILE):
        save_user_info(default_user_info())


def set_username():
    info = load_user_info()

    print()
    print("=" * 45)
    print("        USER INFORMATION SETUP")
    print("=" * 45)
    print()

    if any(info.get(key) for key in ("name", "title", "device_name")):
        print(
            f"{c}Saved:{stp} {info.get('name', '')} | "
            f"{info.get('title', '')} | {info.get('device_name', '')}"
        )
        if not ask_yes_no("Update user information? [y/N]: ", False):
            return

    name = ask(f"Name        [{info.get('name', '')}]: ") or info.get("name", "")
    title = ask(f"Title       [{info.get('title', '')}]: ") or info.get("title", "")
    device = (
        ask(f"Device Name [{info.get('device_name', '')}]: ")
        or info.get("device_name", "")
    )

    # Update only personal fields; keep device/hardware/software profile intact.
    info["name"] = name
    info["title"] = title
    info["device_name"] = device

    try:
        save_user_info(info)
    except Exception as e:
        print_error(f"Could not save user information: {e}")
        return

    print_success("User information saved.")
    print(f"{c}File:{stp} {USER_FILE}")
    pause(1)


# ============================================================
# 1. MANDATORY PACKAGES
# ============================================================

def mandatory_install():
    print_panel("Installing Mandatory Packages")

    failed = pkg_install(MANDATORY_PACKAGES)

    if failed:
        print_warning("Some mandatory packages failed: " + ", ".join(failed))
        return False

    print_success("Mandatory packages completed.")
    return True


# ============================================================
# 2. LANGUAGES (optional)
# ============================================================

def choose_from(title, choices):
    """Let the user pick items from a list. Returns package names."""

    print()
    print(f"{white}{title}{stp}")
    for index, (label, _pkg) in enumerate(choices, 1):
        print(f"  {c}{index}{stp}. {label}")
    print(f"  {c}a{stp}. All of them")
    print(f"  {dim}Press Enter to skip.{stp}")

    raw = ask("Pick (e.g. 1,3 or a): ", "").lower()

    if not raw:
        return []

    if raw in ("a", "all"):
        return [pkg for _label, pkg in choices]

    picked = []
    for part in re.split(r"[,\s]+", raw):
        if part.isdigit() and 1 <= int(part) <= len(choices):
            pkg = choices[int(part) - 1][1]
            if pkg not in picked:
                picked.append(pkg)

    return picked


def install_language():
    print_panel("Development Languages (optional)")

    picks = choose_from("Which languages do you want?", LANGUAGE_CHOICES)

    if not picks:
        print_info("No language selected, skipping.")
        return True

    failed = pkg_install(picks)

    if failed:
        print_warning("Some languages failed: " + ", ".join(failed))
        return False

    print_success("Selected languages completed.")
    return True


# ============================================================
# 3. NETWORK TOOLS (optional)
# ============================================================

def install_network_tool():
    print_panel(
        "Installing Network Tools (optional)",
        ["Nmap", "Cloudflared", "Requests", "Flask"],
    )

    failed = pkg_install(NETWORK_PACKAGES)
    failed += pip_install(NETWORK_PIP)

    if failed:
        print_warning("Some network tools failed: " + ", ".join(failed))
        return False

    print_success("Network tools completed.")
    return True


# ============================================================
# 4. ZSH  - CHECKS
# ============================================================

def get_zsh_path():
    return shutil.which("zsh") or (
        os.path.join(PREFIX, "bin", "zsh")
        if os.path.exists(os.path.join(PREFIX, "bin", "zsh"))
        else None
    )


def zsh_installed():
    return get_zsh_path() is not None


def oh_my_zsh_installed():
    return os.path.isfile(os.path.join(ZSH_DIR, "oh-my-zsh.sh"))


def plugin_installed(name):
    return os.path.isfile(os.path.join(ZSH_PLUGIN_DIR, name, f"{name}.plugin.zsh"))


def theme_installed():
    return os.path.isfile(os.path.join(P10K_DIR, "powerlevel10k.zsh-theme"))


def aliases_installed():
    return ALIAS_HEADER in read_text(ALIAS_FILE)


def zshrc_has_setup():
    return block_present(
        TARGET_ZSHRC,
        SETUP_MARKER,
        SETUP_MARKER_END,
        must_contain=ZSH_BLOCK_VERSION,
    )


def default_shell_is_zsh():
    zsh = get_zsh_path()

    if not zsh or not os.path.lexists(TERMUX_SHELL):
        return False

    try:
        return os.path.realpath(TERMUX_SHELL) == os.path.realpath(zsh)
    except Exception:
        return False


def bashrc_fallback_present():
    return block_present(TARGET_BASHRC, BASH_MARKER, BASH_MARKER_END)


# ============================================================
# 4. ZSH  - INSTALL STEPS
# ============================================================

def install_zsh_package():
    if zsh_installed():
        print_success("ZSH is already installed.")
        return True

    return not pkg_install(["zsh"])


def install_oh_my_zsh():
    if oh_my_zsh_installed():
        print_success("Oh My Zsh already installed.")
        return True

    # Half-finished earlier install: move it aside, never delete.
    if os.path.exists(ZSH_DIR):
        broken = f"{ZSH_DIR}.broken-{int(time.time())}"
        print_warning(f"Incomplete Oh My Zsh found, moving to {broken}")
        try:
            os.rename(ZSH_DIR, broken)
        except Exception as e:
            print_error(f"Could not move old folder: {e}")
            record_failure("Oh My Zsh folder is broken and could not be moved")
            return False

    print_info("Installing Oh My Zsh...")

    code = run_cmd(
        "RUNZSH=no CHSH=no KEEP_ZSHRC=yes "
        f'sh -c "$(curl -fsSL {OMZ_INSTALL_URL})"'
    )

    if code != 0 or not oh_my_zsh_installed():
        print_error("Oh My Zsh installation failed.")
        record_failure("Oh My Zsh installation failed (check internet)")
        return False

    print_success("Oh My Zsh installed.")
    return True


def install_git_plugin(name, repo_url):
    if plugin_installed(name):
        print_success(f"{name} already installed.")
        return True

    target = os.path.join(ZSH_PLUGIN_DIR, name)
    os.makedirs(ZSH_PLUGIN_DIR, exist_ok=True)

    if os.path.isdir(target) and not os.listdir(target):
        os.rmdir(target)          # empty leftover only

    print_info(f"Installing {name}...")

    code = run_cmd(f'git clone --depth=1 "{repo_url}" "{target}"')

    if code != 0 or not plugin_installed(name):
        print_error(f"Could not install {name}.")
        record_failure(f"plugin '{name}' could not be installed")
        return False

    print_success(f"{name} installed.")
    return True


def install_plugin():
    if not oh_my_zsh_installed():
        print_error("Oh My Zsh is not installed, skipping plugins.")
        return False

    ok = True
    for name, url in PLUGINS.items():
        if not install_git_plugin(name, url):
            ok = False
    return ok


def install_theme():
    if theme_installed():
        print_success("Powerlevel10k already installed.")
        return True

    if not oh_my_zsh_installed():
        print_error("Oh My Zsh is not installed, skipping theme.")
        return False

    os.makedirs(ZSH_THEME_DIR, exist_ok=True)

    if os.path.isdir(P10K_DIR) and not os.listdir(P10K_DIR):
        os.rmdir(P10K_DIR)

    code = run_cmd(f'git clone --depth=1 "{P10K_URL}" "{P10K_DIR}"')

    if code != 0 or not theme_installed():
        print_error("Powerlevel10k installation failed.")
        record_failure("Powerlevel10k installation failed")
        return False

    print_success("Powerlevel10k installed.")
    return True


def inject_alias():
    print_info("Installing custom aliases...")

    os.makedirs(ALIAS_DIR, exist_ok=True)

    try:
        existing = read_text(ALIAS_FILE)

        # Unknown user file: keep a copy before taking over this path.
        if (
            existing
            and ALIAS_HEADER not in existing
            and LEGACY_ALIAS_MARKER not in existing
        ):
            shutil.copy2(ALIAS_FILE, ALIAS_FILE + ".bak")

        if existing != ALIAS_FILE_BODY:
            write_text(ALIAS_FILE, ALIAS_FILE_BODY)
            print_success("Aliases written.")
        else:
            print_success("Aliases already up to date.")

    except Exception as e:
        print_error(f"Could not install aliases: {e}")
        record_failure("aliases could not be written")
        return False

    return True


def install_custom_zshrc():
    print_info("Configuring .zshrc safely...")

    try:
        if not backup_file(TARGET_ZSHRC, BACKUP_ZSHRC):
            return False

        state = write_block(
            TARGET_ZSHRC,
            SETUP_MARKER,
            SETUP_MARKER_END,
            ZSH_BLOCK_BODY,
        )
    except Exception as e:
        print_error(f"Could not update .zshrc: {e}")
        record_failure(".zshrc could not be configured")
        return False

    messages = {
        "added": "ZSH configuration added (your existing config is kept).",
        "updated": "ZSH configuration block refreshed.",
        "unchanged": "ZSH configuration already up to date.",
    }
    print_success(messages[state])
    return True


def set_default_shell():
    """
    Make zsh the default Termux session.

    Termux decides the login shell from the ~/.termux/shell symlink.
    `chsh -s zsh` creates it (note: Termux's chsh wants the shell NAME,
    not a full path). If that fails we create the symlink ourselves,
    and add a small bash fallback that hands over to zsh.
    """

    zsh = get_zsh_path()

    if not zsh:
        print_error("zsh not found, cannot set default shell.")
        record_failure("default shell not set because zsh is missing")
        return False

    if default_shell_is_zsh():
        print_success("ZSH is already the default shell.")
    else:
        if command_exists("chsh"):
            print_info("Setting zsh as default shell with chsh...")
            run_cmd("chsh -s zsh")

        if not default_shell_is_zsh():
            print_warning("chsh did not work, linking the shell manually...")
            try:
                os.makedirs(TERMUX_DIR, exist_ok=True)
                if os.path.lexists(TERMUX_SHELL):
                    os.remove(TERMUX_SHELL)
                os.symlink(zsh, TERMUX_SHELL)
            except Exception as e:
                print_error(f"Could not link {TERMUX_SHELL}: {e}")

        if default_shell_is_zsh():
            print_success("ZSH is now the default shell.")
        else:
            print_error("Could not set zsh as default shell.")
            record_failure("zsh is not set as default shell")

    # Safety net for sessions that still start bash.
    try:
        backup_file(TARGET_BASHRC, BACKUP_BASHRC)
        write_block(
            TARGET_BASHRC,
            BASH_MARKER,
            BASH_MARKER_END,
            BASH_BLOCK_BODY,
        )
        print_success("Bash fallback (auto-start zsh) is in place.")
    except Exception as e:
        print_warning(f"Could not add bash fallback: {e}")

    if command_exists("termux-reload-settings"):
        run_cmd("termux-reload-settings")

    return default_shell_is_zsh()


def verify_zsh_startup():
    """Start zsh once with the new config. Returns (ok, error_text)."""

    zsh = get_zsh_path()

    if not zsh:
        return False, "zsh not found"

    env = os.environ.copy()
    env["TERM"] = "xterm-256color"

    print_info("Testing that zsh starts cleanly (can take a few seconds)...")

    try:
        result = subprocess.run(
            [zsh, "-i", "-c", "echo __ZSH_OK__"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return False, "zsh took too long to start"
    except KeyboardInterrupt:
        handle_interrupt()
    except Exception as e:
        return False, str(e)

    ok = "__ZSH_OK__" in result.stdout
    return ok, (result.stderr or "").strip()


def setup_zsh():
    print_panel("ZSH COMPLETE SETUP")

    # Every step is idempotent, so re-running repairs whatever is missing.
    if not install_zsh_package():
        record_failure("zsh package is missing, ZSH setup stopped")
        return False

    install_oh_my_zsh()
    install_plugin()
    install_theme()
    inject_alias()
    install_custom_zshrc()
    set_default_shell()

    ok, err = verify_zsh_startup()

    if ok:
        print_success("zsh starts correctly with the new configuration.")
    else:
        print_error("zsh did not start cleanly.")
        record_failure("zsh startup test failed")

    if err:
        print_warning("zsh reported:")
        print("\n".join("    " + line for line in err.splitlines()[-8:]))

    return ok


# ============================================================
# 5. EXTRAS
# ============================================================

def nerd_font_installed():
    return os.path.isfile(FONT_MARKER) and os.path.isfile(FONT_FILE)


def install_nerd_font():
    """MesloLGS NF - the font Powerlevel10k needs for its icons."""

    if nerd_font_installed():
        print_success("Nerd Font already installed.")
        return True

    if not command_exists("curl"):
        print_error("curl is missing, cannot download the font.")
        return False

    os.makedirs(TERMUX_DIR, exist_ok=True)
    tmp = FONT_FILE + ".download"

    code = run_cmd(f'curl -fL --retry 3 -o "{tmp}" "{FONT_URL}"')

    try:
        size_ok = code == 0 and os.path.getsize(tmp) > 100_000
    except OSError:
        size_ok = False

    if not size_ok:
        print_error("Font download failed.")
        record_failure("Nerd Font download failed (check internet)")
        if os.path.exists(tmp):
            os.remove(tmp)
        return False

    try:
        if os.path.isfile(FONT_FILE) and not os.path.isfile(FONT_FILE + ".bak"):
            shutil.copy2(FONT_FILE, FONT_FILE + ".bak")
        os.replace(tmp, FONT_FILE)
        write_text(FONT_MARKER, "MesloLGS NF Regular\n")
    except Exception as e:
        print_error(f"Could not install font: {e}")
        record_failure("Nerd Font could not be installed")
        return False

    if command_exists("termux-reload-settings"):
        run_cmd("termux-reload-settings")

    print_success("Nerd Font installed.")
    return True


def storage_ready():
    return os.path.isdir(os.path.join(HOME, "storage"))


def setup_storage():
    if storage_ready():
        print_success("Storage access already set up.")
        return True

    if not command_exists("termux-setup-storage"):
        print_warning("termux-setup-storage not available.")
        return False

    print_info("Android will ask for storage permission - tap Allow.")
    run_cmd("termux-setup-storage")
    pause(3)

    if storage_ready():
        print_success("Storage access ready.")
        return True

    print_warning("Storage not ready yet (permission not granted?).")
    record_failure("storage access not granted")
    return False


def install_extras():
    print_panel(
        "Installing Extras",
        ["fzf, bat, ripgrep, fd, zoxide, jq, openssh",
         "Nerd Font (icons for Powerlevel10k)",
         "Storage access (~/storage)"],
    )

    pkg_install(EXTRA_PACKAGES)
    install_nerd_font()
    setup_storage()
    return True


# ============================================================
# 7. TERMUX:API
# ============================================================
#
# Flow:
#   1. install the `termux-api` package
#   2. make sure the Termux:API *Android app* answers
#        - if not: open the latest download page automatically,
#          wait while you install + open it, then re-check
#   3. run termux-api-setup.sh (permissions, storage, self-test)
#   4. verify a few key permissions and remember that it is done

API_PACKAGE = "com.termux.api"
API_SCRIPT = os.path.join(BASE_DIR, "termux-api-setup.sh")
API_MARKER = os.path.join(MY_BIN, ".termux_api_setup_done")
API_PROBE_TIMEOUT = 10

API_DOWNLOAD_PAGES = {
    "GITHUB": "https://github.com/termux/termux-api/releases/latest",
    "F_DROID": "https://f-droid.org/packages/com.termux.api/",
    "GOOGLE_PLAY": "https://play.google.com/store/apps/details?id=com.termux.api",
}

# (label, command) - same idea as the checks in termux-api-setup.sh
API_PERMISSION_CHECKS = [
    ("Battery", ["termux-battery-status"]),
    ("SMS", ["termux-sms-list", "-l", "1"]),
    ("Call log", ["termux-call-log", "-l", "1"]),
    ("Contacts", ["termux-contact-list"]),
]


def run_probe(cmd, timeout=API_PROBE_TIMEOUT):
    """
    Run a command with a HARD timeout.

    Returns (returncode, stdout); returncode is None on timeout/error.
    The whole process group is killed, because termux-api helpers can
    leave a child behind that would keep the pipe open forever.
    """

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
    except (OSError, ValueError):
        return None, ""

    def kill_group():
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    try:
        out, _err = proc.communicate(timeout=timeout)
        return proc.returncode, out or ""

    except subprocess.TimeoutExpired:
        kill_group()
        try:
            proc.communicate(timeout=3)
        except Exception:
            pass
        return None, ""

    except KeyboardInterrupt:
        kill_group()
        handle_interrupt()


def wake_lock(enable):
    """Keep Termux alive while we wait for the APK install."""

    command = "termux-wake-lock" if enable else "termux-wake-unlock"

    if command_exists(command):
        run_probe([command], 10)


def api_package_visible():
    """True if Android reports the Termux:API app (may be hidden on 11+)."""

    if not command_exists("pm"):
        return False

    code, out = run_probe(["pm", "path", API_PACKAGE], 8)
    return code == 0 and "package:" in out


def api_app_responding():
    """True if the Termux:API app answers a real request."""

    if not command_exists("termux-battery-status"):
        return False

    code, out = run_probe(["termux-battery-status"], API_PROBE_TIMEOUT)
    return code == 0 and '"percentage"' in out


def termux_apk_source():
    """Which store this Termux came from (plugins must match it)."""

    release = os.environ.get("TERMUX_APK_RELEASE", "").strip().upper()
    return release if release in API_DOWNLOAD_PAGES else ""


def api_download_page():
    """Returns (source_name, url) for the matching Termux:API download."""

    source = termux_apk_source()

    if not source:
        print_info("Where did you install Termux from?")
        print("  1) GitHub (default)")
        print("  2) F-Droid")
        answer = ask("Choice [1]: ", "1")
        source = "F_DROID" if answer == "2" else "GITHUB"

    if source == "GOOGLE_PLAY":
        print_warning(
            "Play Store build detected. Termux:API must come from the SAME "
            "source as Termux. If it will not connect, reinstall both from "
            "GitHub or F-Droid."
        )

    return source, API_DOWNLOAD_PAGES[source]


def open_url(url):
    if command_exists("termux-open-url"):
        cmd = ["termux-open-url", url]
    elif command_exists("am"):
        cmd = ["am", "start", "-a", "android.intent.action.VIEW", "-d", url]
    else:
        return False

    code, _out = run_probe(cmd, 15)
    return code == 0


def ensure_api_app():
    """
    Make sure the Termux:API Android app is installed and answering.
    Opens the download page if it is missing and waits for the user.
    """

    print_info("Checking the Termux:API Android app...")

    if api_app_responding():
        print_success("Termux:API app is installed and responding.")
        return True

    visible = api_package_visible()

    if visible:
        print_warning("Termux:API app is installed but not answering.")
        print_info("Open the Termux:API app once, then come back here.")
        print_info("Also set its battery usage to Unrestricted/No restrictions.")
    else:
        print_warning("Termux:API app was not found on this phone.")

    source, url = api_download_page()
    open_page = not visible          # only auto-open when it is missing

    while True:
        if open_page:
            print()
            print_info(f"Opening the latest download page ({source.replace('_', '-')}):")
            print(f"    {url}")

            if open_url(url):
                print_success("Download page opened in your browser.")
            else:
                print_warning("Could not open the browser. Open the link above manually.")

            print()
            print("  1. Download the .apk (GitHub: under 'Assets')")
            print("  2. Install it (allow your browser to install apps if asked)")
            print("  3. Open the Termux:API app ONCE")
            print("  4. Come back to Termux - the setup is waiting for you")
            open_page = False

        print()
        answer = ask(
            "Press Enter to re-check  |  d = open page again  |  s = skip: ",
            "s",
        ).lower()

        if answer in ("s", "skip"):
            print_warning("Skipping Termux:API. Run option 7 again later.")
            record_failure("Termux:API app not installed/connected (step 7 skipped)")
            return False

        if answer in ("d", "download"):
            open_page = True
            continue

        if api_app_responding():
            print_success("Termux:API app is installed and responding.")
            return True

        print_warning("Still no answer from the Termux:API app.")
        print_info("Did you open the app once after installing it?")


def verify_api_permissions():
    """Quick check of key permissions. Returns the labels that failed."""

    failed = []

    for label, cmd in API_PERMISSION_CHECKS:
        code, out = run_probe(cmd, 20)

        if code == 0 and out.strip():
            print_success(f"{label} works.")
        else:
            print_warning(f"{label} did not work (permission not granted?).")
            failed.append(label)

    return failed


def api_setup_done():
    return os.path.isfile(API_MARKER)


def setup_termux_api():
    print_panel(
        "Termux:API Setup",
        ["termux-api package",
         "Termux:API Android app (checked, downloaded if missing)",
         "Permissions, storage and self-test"],
    )

    if pkg_install(["termux-api"]):
        print_error("The termux-api package could not be installed.")
        return False

    if not ensure_api_app():
        return False

    if not os.path.isfile(API_SCRIPT):
        print_error(f"termux-api-setup.sh not found next to this script:\n    {API_SCRIPT}")
        record_failure("termux-api-setup.sh is missing (keep it in the same folder)")
        return False

    print_info("Running termux-api-setup.sh (tap ALLOW on each popup)...")
    code = run_cmd(f'bash "{API_SCRIPT}" setup')

    if code != 0:
        record_failure(f"termux-api-setup.sh exited with code {code}")
        return False

    print()
    print_info("Verifying key permissions...")
    failed = verify_api_permissions()

    if failed:
        record_failure("API permission missing: " + ", ".join(failed)
                       + " (run: bash termux-api-setup.sh perms)")
        return False

    try:
        write_text(API_MARKER, f"done {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    except Exception as e:
        print_warning(f"Could not save the API marker: {e}")

    print_success("Termux:API setup completed.")
    return True


# ============================================================
# STATUS / SUMMARY
# ============================================================

def item_installed(key, pk):
    """Is one technical item from MENU_GROUPS installed?"""

    special = {
        "oh-my-zsh": oh_my_zsh_installed,
        "zsh-autosuggestions": lambda: plugin_installed("zsh-autosuggestions"),
        "zsh-syntax-highlighting": lambda: plugin_installed("zsh-syntax-highlighting"),
        "powerlevel10k": theme_installed,
        "aliases": aliases_installed,
        ".zshrc": zshrc_has_setup,
        "default shell": default_shell_is_zsh,
        "bash fallback": bashrc_fallback_present,
        "Nerd Font": nerd_font_installed,
        "storage access": storage_ready,
        "termux-api app": lambda: "termux-api" in pk and api_app_responding(),
        "api setup": api_setup_done,
    }

    if key in special:
        return bool(special[key]())

    if key.endswith("(pip)"):
        return module_installed(key.split()[0])

    return key in pk


def collect_status():
    """Return a detailed installed/missing report for every section."""

    pk = installed_packages()

    return [
        (option, title, [(label, item_installed(key, pk)) for label, key in entries])
        for option, title, entries in MENU_GROUPS
    ]


def progress_bar(done, total, width=22):
    """Return a small ANSI-coloured progress bar."""
    if total <= 0:
        return f"{dim}[no items]{stp}"
    filled = round(width * done / total)
    empty = width - filled
    return f"{g}{'█' * filled}{stp}{r}{'░' * empty}{stp}"


def print_summary():
    """Item-by-item report. Optional sections do not count as remaining."""
    status = collect_status()

    print()
    print("=" * 58)
    print(f"{white}                 TERMUX SETUP SUMMARY{stp}")
    print("=" * 58)

    total_done = 0
    total_all = 0
    remaining_groups = []

    for option, title, items in status:
        optional = option in OPTIONAL_SECTIONS
        done = [(name, ok) for name, ok in items if ok]
        missing = [(name, ok) for name, ok in items if not ok]

        if not optional:
            total_done += len(done)
            total_all += len(items)

        if not missing:
            group_mark = f"{g}✓ COMPLETE{stp}"
        elif optional and not done:
            group_mark = f"{dim}○ NOT INSTALLED (optional){stp}"
        elif not done:
            group_mark = f"{r}✗ NOT STARTED{stp}"
        else:
            group_mark = f"{y}◐ PARTIAL{stp}"

        print()
        print(f"{c}[{option}] {title}{stp}  {group_mark}")
        print(f"    {progress_bar(len(done), len(items), 18)}  "
              f"{len(done)}/{len(items)} completed")

        for name, ok in items:
            if ok:
                print(f"    {g}✓{stp} {name:<30} {g}INSTALLED{stp}")
            elif optional:
                print(f"    {dim}○ {name:<30} not installed{stp}")
            else:
                print(f"    {r}✗{stp} {name:<30} {r}REMAINING{stp}")

        if missing and not optional:
            remaining_groups.append((option, title, [name for name, _ in missing]))

    percent = round((total_done / total_all) * 100) if total_all else 100
    print()
    print("-" * 58)
    print(f"{white}OVERALL PROGRESS{stp}  {dim}(optional sections not counted){stp}")
    print(f"{progress_bar(total_done, total_all, 30)}  {percent}%")
    print(f"Completed : {g}{total_done}{stp} / {total_all}")
    print(f"Remaining : {r}{total_all - total_done}{stp} / {total_all}")

    if remaining_groups:
        choices = ",".join(option for option, _, _ in remaining_groups)
        print()
        print(f"{y}Sections that still need attention:{stp}")
        for option, title, missing in remaining_groups:
            print(f"  {y}{option}. {title}{stp}: {', '.join(missing)}")
        print()
        print(f"{c}Run the script again and choose: {choices} (or A){stp}")
    else:
        print()
        print(f"{g}✓ The recommended setup is complete. Nothing remains!{stp}")

    if FAILURES:
        print()
        print(f"{r}Problems recorded during this run:{stp}")
        for reason in FAILURES:
            print(f"  {r}✗{stp} {reason}")

    print()
    return not remaining_groups


def launch_zsh_now():
    zsh = get_zsh_path()

    if not zsh or not sys.stdin.isatty():
        return

    if os.environ.get("ZSH_VERSION"):
        return

    print(f"{g}ZSH is your default session from the next Termux start.{stp}")
    print(f"{c}To use it right now without restarting, choose Yes.{stp}")
    print(f"{c}(First start: Powerlevel10k asks a few style questions.){stp}")
    print()

    if ask_yes_no("Start zsh now? [Y/n]: ", True):
        try:
            os.execv(zsh, [zsh])
        except Exception as e:
            print_error(f"Could not start zsh: {e}")
            print_info("Type 'zsh' or restart Termux.")


# ============================================================
# MENU
# ============================================================

def parse_choice(raw):
    raw = raw.lower().strip()

    if raw in ("all", "a"):
        return set(RECOMMENDED_SECTIONS)

    items = {x for x in re.split(r"[,\s]+", raw) if x}

    if not items:
        return None

    if items & {"6", "s", "status"}:
        return {"status"}

    if items <= VALID_SECTIONS:
        return items

    return None


def print_menu_group(number, title, entries):
    print(f"{c}{number}.{stp} {white}{title}{stp} "
          f"{dim}({len(entries)} items){stp}")
    if number == "4":
        print(f"    {dim}Prerequisite: ZSH package from section 1.{stp}")
    if number == "7":
        print(f"    {dim}Needs the Termux:API Android app - downloaded for you if missing.{stp}")
    for index, (label, _technical_name) in enumerate(entries):
        branch = "└─" if index == len(entries) - 1 else "├─"
        print(f"    {dim}{branch}{stp} {label}")
    print()


def menu():
    """Show the main choices and the contents of each setup section."""
    clear()

    print("=" * 58)
    print(f"{white}                 WELCOME TO TERMUX SETUP{stp}")
    print("=" * 58)
    print()
    print(f"{g}✓ Mandatory packages are checked first on every setup run.{stp}")
    print(f"{dim}Each section below shows exactly what it installs/configures.{stp}")
    print()

    groups = {number: (title, entries) for number, title, entries in MENU_GROUPS}

    for number in ("1", "2", "3", "4", "5"):
        title, entries = groups[number]
        print_menu_group(number, title, entries)

    print(f"{c}6.{stp} {white}Show detailed status summary only{stp}")
    print()

    title, entries = groups["7"]
    print_menu_group("7", title, entries)

    print(f"{c}A.{stp} {white}Recommended full setup{stp} "
          f"{dim}(= 1, 4, 5, 7){stp}")
    print()
    print(f"{dim}Tip: choose several sections like 4,5,7 - add 2,3 for optional packs.{stp}")
    print()

    while True:
        raw = ask("Enter your choice (e.g. 4,5,7 or A): ", "all")
        choice = parse_choice(raw)

        if choice is not None:
            return choice

        print_warning("Invalid choice. Use 1-7, A, or comma-separated sections.")


# ============================================================
# MAIN
# ============================================================

def run_selected(choice):
    clear()
    print(f"{g}Starting Mandatory Setup...{stp}")

    if not mandatory_install():
        print_warning("Mandatory setup incomplete, continuing anyway.")

    if "2" in choice:
        install_language()

    if "3" in choice:
        install_network_tool()

    if "4" in choice:
        setup_zsh()
        install_self()      # .zshrc may be new: load t- commands

    if "5" in choice:
        install_extras()

    # Last on purpose: it needs you (APK install + permission popups).
    if "7" in choice:
        setup_termux_api()


# ============================================================
# t-setup COMMANDS
# ============================================================

SELF_DIR = os.path.join(MY_BIN, "SETUP")
SELF_FILES = ["termux_full_setup.py", "termux-api-setup.sh", "setup.sh", "t_common.py"]

HELP = """t-setup              open the setup menu
t-setup info         version, folder and what is installed
t-setup clean        clean ~/.zshrc (keeps lock, banner, theme blocks)
t-setup help         show this help
t-setup uninstall    remove t-setup, its aliases and files"""

CLEAN_HEAD = """# Clean .zshrc. The t- tools keep their own marked blocks.
# Put personal aliases in ~/.my_bin/aliases.zsh
export PATH="$HOME/.local/bin:$PATH"
HISTFILE="$HOME/.zsh_history"
HISTSIZE=5000
SAVEHIST=5000
setopt share_history hist_ignore_dups"""


def install_self():
    """Copy this project to ~/.my_bin/SETUP and create t-setup."""
    os.makedirs(SELF_DIR, exist_ok=True)
    if os.path.realpath(BASE_DIR) != os.path.realpath(SELF_DIR):
        for name in SELF_FILES:
            source = os.path.join(BASE_DIR, name)
            if os.path.isfile(source):
                shutil.copy2(source, os.path.join(SELF_DIR, name))
    t_common.add_command("setup", Path(SELF_DIR) / "termux_full_setup.py")


def find_block(text, pattern):
    found = re.search(pattern, text, re.M | re.S)
    return found.group(0) if found else ""


def clean_zshrc():
    old = read_text(TARGET_ZSHRC)
    lock = find_block(old, t_common.LOCK_RE.pattern.replace("(?ms)", ""))
    banner = find_block(old, r"^# >>> termux-banner >>>$.*?^# <<< termux-banner <<<$")
    instant = find_block(old, r'^if \[\[ -r "\$\{XDG_CACHE_HOME[^\n]*p10k-instant-prompt.*?^fi$')
    setup = find_block(old, "^" + re.escape(SETUP_MARKER) + "$.*?^" + re.escape(SETUP_MARKER_END) + "$")

    print_warning("Lines outside those blocks are removed. A backup is saved.")
    if not t_common.confirm("Clean ~/.zshrc now?"):
        return
    if old:
        saved = TARGET_ZSHRC + ".before-clean-" + time.strftime("%Y%m%d-%H%M%S")
        shutil.copy2(TARGET_ZSHRC, saved)
        print_info(f"Backup: {saved}")
    t_common.write(Path(TARGET_ZSHRC), t_common.join(
        lock, banner, instant, CLEAN_HEAD, setup, t_common.SOURCE_LINE))
    print_success("Clean .zshrc written. Open a new session.")


def uninstall():
    if not t_common.confirm("Remove t-setup? Installed packages stay."):
        return
    if block_present(TARGET_ZSHRC, SETUP_MARKER, SETUP_MARKER_END) and t_common.confirm(
            "Also remove its theme, plugins and aliases from Zsh?"):
        pattern = re.escape(SETUP_MARKER) + r".*?" + re.escape(SETUP_MARKER_END) + r"\n?"
        t_common.write(Path(TARGET_ZSHRC),
                       re.sub(pattern, "", read_text(TARGET_ZSHRC), flags=re.S))
        if ALIAS_HEADER in read_text(ALIAS_FILE):
            os.remove(ALIAS_FILE)
    t_common.remove_command("setup")
    if os.path.isfile(API_MARKER):
        os.remove(API_MARKER)
    shutil.rmtree(SELF_DIR, ignore_errors=True)
    print_success("t-setup removed. Open a new session.")


def command(word):
    word = word.lstrip("-")
    if word in ("help", "h"):
        print(HELP)
    elif word == "info":
        print(f"t-setup {SETUP_SCRIPT_VERSION}\n  folder: {SELF_DIR}")
        print_summary()
    elif word == "clean":
        clean_zshrc()
    elif word == "uninstall":
        uninstall()
    else:
        print_warning(f"Unknown command: {word}")
        print(HELP)
        return 1
    return 0


def main():
    if len(sys.argv) > 1:
        return command(sys.argv[1])

    if not command_exists("pkg"):
        print_error("The 'pkg' command was not found. Run this inside Termux.")
        return 1

    create_folders()
    install_self()
    refresh_device_profile()

    choice = menu()

    if choice == {"status"}:
        print_summary()
        return 0

    set_username()

    wake_lock(True)
    try:
        run_selected(choice)
    finally:
        wake_lock(False)

    all_done = print_summary()

    if "4" in choice and zsh_installed() and default_shell_is_zsh():
        launch_zsh_now()
    elif not all_done:
        print(f"{y}Fix the items above and run the script again.{stp}")

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())

    except KeyboardInterrupt:
        handle_interrupt()

    except EOFError:
        print()
        print_warning("Input closed. Exiting safely.")
        sys.exit(0)

    except Exception as e:
        print()
        print_error(f"Unexpected error: {e}")
        print(f"{y}[!] Your existing configuration was not intentionally removed.{stp}")
        sys.exit(1)
