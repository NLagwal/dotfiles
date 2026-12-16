# Fix Hostname hijacking and enable Kitty shell integration
export HOST=$(hostname)
export KITTY_SHELL_INTEGRATION="enabled"
# Secrets (not tracked in git)
[ -f "$HOME/.config/zsh/secrets.zsh" ] && source "$HOME/.config/zsh/secrets.zsh"

# Path for functions
fpath=(/usr/share/zsh/site-functions $fpath)
fpath=(~/.zsh/completions ~/.zfunc $fpath)

# History configuration
HISTFILE=~/.config/.histfile
HISTSIZE=10000
SAVEHIST=10000
setopt APPEND_HISTORY          
setopt INC_APPEND_HISTORY      
setopt HIST_IGNORE_SPACE      
setopt HIST_IGNORE_DUPS        
setopt HIST_IGNORE_ALL_DUPS    
setopt HIST_REDUCE_BLANKS      
setopt HIST_VERIFY  

# Vi mode
bindkey -v

# Basic options
setopt extendedglob
setopt prompt_subst

# ---------- COMPLETION (Optimized to load dump file) ----------
ZSH_COMPDUMP="${ZDOTDIR:-$HOME}/.zcompdump"
autoload -Uz compinit
# Check if dump file is fresh (less than 24h old) to avoid expensive scans
if [[ -s "$ZSH_COMPDUMP" && (! "$ZSH_COMPDUMP" -ot "$fpath[1]") ]]; then
    compinit -C
else
    compinit
fi
# Fix permissions on dump file to prevent slow-down on next load
touch "$ZSH_COMPDUMP"

zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}'
zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"

# Completion Styling

# ---------- GIT INTEGRATION (VCS Info) ----------
autoload -Uz vcs_info
precmd() {
    # Only run vcs_info if the shell is interactive
    if [[ -o interactive ]]; then
        vcs_info
    fi
}
zstyle ':vcs_info:git:*' formats ' %F{yellow}(%b)%f'
zstyle ':vcs_info:*' enable git

# ---------- PROMPT ----------
# Theme-inspired prompt
# Red Accent: #D3273F, Text: #E6E7E9, Light Yellow: #fbf1c7, Dark Yellow: #d79921
PS1='%F{#D3273F}[%f%F{#E6E7E9}%n%f%F{#D3273F}@%f%F{#d79921}%m%f %F{#fbf1c7}%~%f${vcs_info_msg_0_}%F{#D3273F}]%f
%F{#D3273F}❯%f '

#---------- PATH AND ENVIRONMENT VARIABLES ----------
export PATH="$HOME/.local/bin:/usr/sbin:$PATH"

export PATH="$PATH:/home/lag/.lmstudio/bin"
export DATA_DIR="/home/lag/.open-webui/"

# ---------- ALIASES ----------
alias ls='ls --color=auto'
alias grep='grep --color=auto'
alias domake='doas env PKG_CONFIG_PATH=/usr/local/lib64/pkgconfig make'
alias vid="vi ~/Documents/VulkanNotes/$(date +%d%m%y).md"
alias thing="sudo stress-ng --cpu 32 --matrix 0 --vm 4 --vm-bytes 80% --cache 0 --timeout 30m"
alias pit="tmux new -A -s pi 'pi'"
alias eni='cd ~/Projekt/ENICILION/'
alias shut="loginctl poweroff"
# alias bigsteam="gamescope -W 2560 -H 1600 -r 240 -f --steam -e -- steam -bigpicture"
# alias pigsteam="prime-run gamescope -W 2560 -H 1600 -r 240 -f --steam -e -- steam -bigpicture"
alias pigsteam='gamescope -W 2560 -H 1600 -r 240 -f -- flatpak run com.valvesoftware.Steam -bigpicture --force-grab-cursor'
# alias bigsteam="gamescope -W 2560 -H 1600 -r 240 --backend sdl --expose-wayland --force-grab-cursor -e -- steam -bigpicture"

alias gsteam="gamescope -W 2560 -H 1600 -r 240 -f --steam -e -- steam"
alias tvsteam="gamescope -W 3840 -H 2160 -r 119.88 -f --steam -e -- steam -bigpicture"
ai-toggle() {
    local CONF=/etc/NetworkManager/dnsmasq.d/ai-block.conf

    if [ -f "$CONF" ]; then
        sudo mv "$CONF" "$CONF.off"
        sudo systemctl restart NetworkManager
        echo "AI UNBLOCKED"
    else
        sudo mv "$CONF.off" "$CONF"
        sudo systemctl restart NetworkManager
        echo "AI BLOCKED"
    fi
}

# ---------- FZF (Fuzzy Finder) Configuration ----------
# Load FZF functions/bindings
if [[ -f /usr/share/fzf/key-bindings.zsh ]]; then
    source /usr/share/fzf/key-bindings.zsh
fi
if [[ -f /usr/share/fzf/completion.zsh ]]; then
    source /usr/share/fzf/completion.zsh
fi

export FZF_DEFAULT_OPTS='
--color=bg:#1D1A20,bg+:#1D1A20,fg:#E6E7E9,fg+:#ffffff,
--color=hl:#D3273F,hl+:#D3273F,info:#D3273F,border:#D3273F,
--color=prompt:#D3273F,pointer:#D3273F,marker:#D3273F
'
bindkey '^r' fzf-history-widget

# ---------- NVM (Node Version Manager) Lazy Initialization ----------
export NVM_DIR="$HOME/.nvm"

# Define functions for node commands that auto-load NVM on first call
# This completely bypasses the source command during shell startup.
nvm() {
  \unfunction nvm node npm yarn
  # Source NVM script and execute the command passed to the function
  [ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
  nvm "$@"
}

node() {
  \unfunction nvm node npm yarn
  [ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
  node "$@"
}

npm() {
  \unfunction nvm node npm yarn
  [ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
  npm "$@"
}

yarn() {
  \unfunction nvm node npm yarn
  [ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
  yarn "$@"
}

# ---------- CONDA Lazy Initialization ----------
conda() {
    unfunction conda
    __conda_setup="$('/usr/bin/conda' 'shell.zsh' 'hook' 2> /dev/null)"
    if [ $? -eq 0 ]; then
        eval "$__conda_setup"
    else
        if [ -f "/usr/etc/profile.d/conda.sh" ]; then
            . "/usr/etc/profile.d/conda.sh"
        else
            export PATH="/usr/bin:$PATH"
        fi
    fi
    unset __conda_setup
    conda "$@"
}
# --- Syntax Highlighting Styles (Put at the very end for final customization) ---
typeset -A ZSH_HIGHLIGHT_STYLES
ZSH_HIGHLIGHT_STYLES[default]='fg=#E6E7E9'
ZSH_HIGHLIGHT_STYLES[unknown-token]='fg=#D3273F'
ZSH_HIGHLIGHT_STYLES[reserved-word]='fg=#8ec07c,bold'
ZSH_HIGHLIGHT_STYLES[alias]='fg=#8ec07c,bold'
ZSH_HIGHLIGHT_STYLES[builtin]='fg=#8ec07c,bold'
ZSH_HIGHLIGHT_STYLES[function]='fg=#8ec07c,bold'
ZSH_HIGHLIGHT_STYLES[command]='fg=#8ec07c,bold'
ZSH_HIGHLIGHT_STYLES[precommand]='fg=#D3273F,underline'
ZSH_HIGHLIGHT_STYLES[path]='fg=#fbf1c7,underline'
ZSH_HIGHLIGHT_STYLES[globbing]='fg=#fbf1c7'
ZSH_HIGHLIGHT_STYLES[single-quoted-argument]='fg=#E6E7E9'
ZSH_HIGHLIGHT_STYLES[double-quoted-argument]='fg=#E6E7E9'
ZSH_HIGHLIGHT_STYLES[dollar-double-quoted-argument]='fg=#E6E7E9'

source /usr/share/zsh/site-functions/zsh-syntax-highlighting.zsh

export XCURSOR_THEME="Adwaita"
export XCURSOR_SIZE=20

# opencode
export PATH=/home/lag/.opencode/bin:$PATH
export PATH="$HOME/.npm-global/bin:$PATH"

# eval "$(zoxide init zsh)"
eval "$(zoxide init --cmd cd zsh)"
eval "$(dircolors -b)"

export PATH=$PATH:/home/lag/.spicetify
export PATH=$PATH:~/.spicetify


# Added by Antigravity CLI installer
export PATH="/home/lag/.local/bin:$PATH"


# SLSsteam: Add wrapper to PATH
# export PATH="$HOME/.local/share/SLSsteam/path:$PATH"
alias prime-steam='PATH="$HOME/.local/share/SLSsteam/path:$PATH" prime-run steam'

export PATH="$HOME/.cargo/bin:$PATH"
export DOTNET_ROOT="$HOME/.dotnet"
export PATH="$PATH:$HOME/.dotnet"


# strix
export PATH=/home/lag/.strix/bin:$PATH

# Qt Theming & Modern Icons
export QT_QPA_PLATFORMTHEME=kde
export KDE_SESSION_VERSION=6
export QT_STYLE_OVERRIDE=Fusion
alias pcm='pi -c'

# personal scripts
export PATH="$HOME/bin:$PATH"

# pi opencode shim: allow more in-session corrections before failing a turn
export OPENCODE_PI_TOOL_RESCUES=6
