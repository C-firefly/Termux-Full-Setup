# Termux Full Setup

One command to turn a fresh Termux into a ready-to-use environment: core tools, **ZSH as your default shell** (Oh My Zsh + Powerlevel10k), handy CLI extras, and **Termux:API** with permissions, all with a clear **installed / remaining** summary at the end.

Safe to re-run: every step checks what already exists and only repairs what is missing.

<br>
<p align="center"><img src="menu.jpg" alt="Termux Full Setup menu" width="320"></p>
<br>
<br>

# Features

- **Interactive menu** - pick only the sections you want, or press `A` for the recommended full setup
- **ZSH as the default session** - Oh My Zsh, autosuggestions, syntax highlighting and the Powerlevel10k theme
- **Safe config handling** - your existing `.zshrc` is backed up and only a marked block is managed
- **Termux:API setup** - checks the Android app, opens the latest download page if it is missing, then runs the permission setup
- **Optional packs** - development languages and network tools are not forced on you
- **Status summary** - an item-by-item report of what is installed and what is left, with a progress bar
- **Self-healing** - re-run any time to fix what failed or is missing
<br>
- **✅ Essential packages installation** -
- ✅ Tree, Zip, Unzip, Htop, Eza, Git, Curl, Wget, Vim, Neovim
- ** ✅ ZSH installation** -
- ✅ Oh My Zsh installation
- ✅ ZSH Autosuggestions
- ✅ ZSH Syntax Highlighting
- ✅ Powerlevel10k theme
- ✅ Custom ".zshrc" support
- ✅ Development languages
- ✅ Network tools
- ✅ User information storage
- ✅ Modular installation system
- ✅ Interactive installation menu

<br>

## Requirements

- Android phone with **Termux** installed from **GitHub or F-Droid** (the Play Store build is outdated)
- Internet connection
- For the API step: the **Termux:API** Android app from the **same source** as Termux (the script helps you get it)

<br>

## Installation

```bash
pkg install git -y
git clone https://github.com/<your-username>/Termux-Full-Setup.git
cd Termux-Full-Setup
bash setup.sh
```

`setup.sh` updates Termux, installs Python and starts the Python setup. Keep these files in the same folder:

| File | Purpose |
|------|---------|
| `setup.sh` | Launcher: storage permission, `pkg update/upgrade`, Python, then starts the setup |
| `termux_full_setup.py` | The main interactive setup |
| `termux-api-setup.sh` | Termux:API permissions, self-test and quick toggles (Wi-Fi, torch, ...) |

<br>

## Menu

| # | Section | What it does |
|---|---------|--------------|
| 1 | **Mandatory packages** | git, curl, wget, zsh, nano, vim, neovim, tree, unzip, zip, htop, eza, python, jq, openssh, ncurses-utils, man |
| 2 | **Development languages** *(optional)* | You choose: Node.js, C/C++ (Clang), Go, PHP, Rust |
| 3 | **Network & web tools** *(optional)* | nmap, cloudflared, Python `requests` and `flask` |
| 4 | **ZSH environment** | Oh My Zsh, plugins, Powerlevel10k, aliases, managed `.zshrc`, ZSH as default shell |
| 5 | **Extras** | fzf, bat, ripgrep, fd, zoxide, tmux, Meslo Nerd Font, shared storage access |
| 6 | **Status summary** | Shows installed / remaining items without installing anything |
| 7 | **Termux:API** | API package, Android app check, permissions and self-test |
| A | **Recommended full setup** | Runs sections **1, 4, 5 and 7** |

Choose several sections at once, for example `4,5,7`, or add the optional packs with `2,3`.

Mandatory packages (section 1) are always checked first.

<br>

<!--
  IMAGE 2 - setup summary screenshot
  Save your image as images/summary.png, then use:

  <p align="center"><img src="images/summary.png" alt="Setup summary" width="320"></p>
-->

<br>
<br>

## How ZSH becomes the default

Termux starts the shell linked at `~/.termux/shell`. The setup:

1. runs `chsh -s zsh` and checks that the link really points to zsh (and creates it itself if `chsh` fails)
2. adds a small fallback to `~/.bashrc` that hands over to zsh if a session still starts bash
3. starts zsh once to test that the new configuration loads without errors
4. offers to start zsh right away, so you do not have to restart Termux

On the first zsh start, Powerlevel10k asks a few style questions. Run `p10k configure` any time to change the look.

To open bash once without the fallback:

```bash
TERMUX_NO_ZSH=1 bash
```

<br>

## Termux:API step

Section 7 does this in order:

1. Installs the `termux-api` package.
2. Checks whether the **Termux:API Android app** answers.
3. If it does not, opens the latest download page automatically (GitHub or F-Droid, matching your Termux), then waits while you install and open the app once.
4. Runs `termux-api-setup.sh` (permission popups, storage, self-test).
5. Verifies battery, SMS, call log and contacts access.

Install the APK, open **Termux:API** once, return to Termux and press Enter. Or type `s` to skip and run section 7 again later.

### Quick commands (`termux-api-setup.sh`)

```bash
bash termux-api-setup.sh              # full API setup
bash termux-api-setup.sh status       # battery / Wi-Fi / phone info
bash termux-api-setup.sh test         # re-run the API self-test
bash termux-api-setup.sh perms        # re-run permission prompts / auto-grant
bash termux-api-setup.sh torch on     # also: wifi, bt, data, airplane
bash termux-api-setup.sh adb-pair     # ADB wireless self-pairing (no root)
bash termux-api-setup.sh install      # install the shortcut command: tapi
```

Some Android limits apply: Bluetooth, mobile data and airplane mode need root, Shizuku or ADB; the script opens the settings page when it cannot do it directly.

<br>

# Troubleshooting

## Python command not found

Install Python:

pkg install python -y

Check:

python --version

---

Git command not found

pkg install git -y

---

ZSH command not found

pkg install zsh -y

Check:

zsh --version

---

Permission denied

Make the shell script executable:

chmod +x setup.sh

Then:

./setup.sh

---

Storage permission problem

Run:

termux-setup-storage

Then allow storage permission from Android.

---

".zshrc" not loading

Try:

source ~/.zshrc

Or completely restart Termux.

---

**ZSH is not the default after setup**
Close Termux completely (swipe it away) and open it again. Then check with `echo $SHELL` or `readlink ~/.termux/shell`.

**Icons look like empty boxes**
Install the Nerd Font from section 5 and restart Termux.

**Termux:API does not respond**
Open the Termux:API app once, set its battery usage to *Unrestricted*, and make sure it came from the same source (GitHub or F-Droid) as Termux.

**"No mirror or mirror group selected"**
Harmless. Run `termux-change-repo` and pick a mirror group for more reliable downloads.

<br>

## Files the setup changes

| Path | Change |
|------|--------|
| `~/.zshrc` | A marked block is added or refreshed; a one-time backup is saved as `~/.zshrc.backup` |
| `~/.bashrc` | A marked zsh fallback block; backup saved as `~/.bashrc.backup` |
| `~/.termux/shell` | Link to zsh (the default shell) |
| `~/.termux/font.ttf` | Meslo Nerd Font (existing font saved as `font.ttf.bak`) |
| `~/.oh-my-zsh/custom/aliases/from_setup.zsh` | Aliases managed by the setup |
| `~/.my_bin/User/user_info.json` | Your name, title and saved device profile |

Nothing outside these paths is removed or overwritten.

<br>

---

# ⚠️ Guidelines

1. Run on a Fresh Termux Installation

For the best result, run the setup on a relatively clean Termux environment.

2. Keep Internet Connected

Several components are downloaded from the internet.

3. Do Not Interrupt Package Installation

Avoid closing Termux while:

pkg update
pkg upgrade
pkg install

is running.

4. Backup Configuration

Always backup:

~/.zshrc

before replacing it.

5. Check Installation Errors

Do not assume a command succeeded only because the script continued.

The installer should ideally check the return code of commands.

6. Avoid Duplicate Git Clones

Before cloning plugins or themes, check whether the directory already exists.

Example:

if [ ! -d "$ZSH_CUSTOM/plugins/zsh-autosuggestions" ]; then
    git clone ...
fi

7. Keep Secrets Out of Git

Never commit:

API keys
BOT tokens
Passwords
Private credentials
Personal secrets

to the repository.

Use environment variables or local configuration files instead.

---

## Contributing

Issues and pull requests are welcome. If something fails on your device, please include the Android version, the Termux version and the problem list shown at the end of the setup.

## ⭐ Support

If this project is useful to you:

 ⭐ Star the repository<br>
 🍴 Fork the project<br>
 🐛 Report bugs<br>
 💡 Suggest improvements

<br>

## Author

Made by **Towhid (C-FIREFLIES)**.


---

## t-setup commands

Install: `bash setup.sh`, then open a new session.

```
t-setup
t-setup clean
t-setup info | help
t-setup uninstall
```
