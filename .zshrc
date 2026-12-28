# Clean .zshrc. The t- tools keep their own marked blocks.
# Put personal aliases in ~/.my_bin/aliases.zsh
export PATH="$HOME/.local/bin:$PATH"
HISTFILE="$HOME/.zsh_history"
HISTSIZE=5000
SAVEHIST=5000
setopt share_history hist_ignore_dups

[[ -f "$HOME/.my_bin/aliases.zsh" ]] && source "$HOME/.my_bin/aliases.zsh"
