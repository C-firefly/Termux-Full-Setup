"""Shared by t-lock, t-banner and t-setup: aliases and startup-file helpers."""
import os
import re
import shutil
from pathlib import Path

HOME = Path.home()
BIN = HOME / ".my_bin"
ALIASES = BIN / "aliases.zsh"
SOURCE_LINE = '[[ -f "$HOME/.my_bin/aliases.zsh" ]] && source "$HOME/.my_bin/aliases.zsh"'
LOCK_RE = re.compile(r"(?ms)^# --- TERMUX LOCK ---$.*?^# --- END TERMUX LOCK ---$\n?")


def rc_file():
    zshrc = HOME / ".zshrc"
    if zshrc.exists() or os.environ.get("SHELL", "").endswith("zsh"):
        return zshrc
    return HOME / ".bashrc"


def read(path):
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="surrogateescape")


def write(path, text):
    """Write through a temp file, so a crash never leaves half a file."""
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8", errors="surrogateescape")
    os.replace(tmp, path)


def backup(path):
    """Keep one untouched copy of the startup file."""
    copy = Path(str(path) + ".before-t-tools")
    if path.exists() and not copy.exists():
        shutil.copy2(path, copy)


def join(*parts):
    return "\n\n".join(p.strip("\n") for p in parts if p and p.strip()) + "\n"


def below_lock(text, block):
    """Put block at the top of the startup file, but under the lock."""
    found = LOCK_RE.search(text)
    if not found:
        return join(block, text)
    rest = text[:found.start()] + text[found.end():]
    return join(found.group(0), block, rest)


def _other_aliases(name):
    return [l for l in read(ALIASES).splitlines()
            if not l.startswith(f"alias t-{name}=")]


def add_command(name, script):
    """Make `t-NAME` run the given script."""
    BIN.mkdir(exist_ok=True)
    line = f"alias t-{name}='python \"$HOME/{script.relative_to(HOME).as_posix()}\"'"
    write(ALIASES, "\n".join(_other_aliases(name) + [line]) + "\n")
    rc = rc_file()
    if SOURCE_LINE not in read(rc):
        backup(rc)
        write(rc, join(read(rc), SOURCE_LINE))


def remove_command(name):
    if ALIASES.exists():
        write(ALIASES, "\n".join(_other_aliases(name)) + "\n")


def confirm(question):
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        print()
        return False
