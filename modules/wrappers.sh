#!/usr/bin/env bash
# Creates separate local wrapper files in $HOME and ~/.config that source/include
# the corresponding files from ~/dotfiles, so dotfiles updates flow in while
# local edits in $HOME / ~/.config never modify ~/dotfiles.

set -euo pipefail

BASE="${BASE:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}"
CFG_DIR="${CFG_DIR:-$HOME/.config}"
BKUP_DIR="${BKUP_DIR:-$HOME/.dotfiles_backup}"

if ! declare -F log_info &>/dev/null; then
    source "$BASE/modules/func.sh"
fi

mkdir -p "$CFG_DIR" "$BKUP_DIR"

# Write a wrapper file if it doesn't already have our wrapper marker.
# If dest is a symlink (e.g. from an earlier link_config), remove the symlink
# without touching the target in $BASE.
write_wrapper() {
    local dest="$1"
    local bkup_name="$2"
    local marker="$3"
    local content="$4"

    mkdir -p "$(dirname "$dest")"

    if [[ -L "$dest" ]]; then
        rm -f "$dest"
    elif [[ -e "$dest" ]]; then
        if grep -qF "$marker" "$dest" 2>/dev/null; then
            log_info "Wrapper already exists (keeping local edits): $dest"
            return 0
        fi
        rm -rf "${BKUP_DIR:?}/$bkup_name"
        mv "$dest" "$BKUP_DIR/$bkup_name"
        log_info "Backed up existing $dest → $BKUP_DIR/$bkup_name"
    fi

    printf '%s\n' "$content" > "$dest"
    log_success "Created wrapper → $dest"
}

# Replace a directory symlink with a real directory so wrapper files live inside it.
ensure_real_dir() {
    local dir="$1"
    local bkup_name="$2"

    if [[ -L "$dir" ]]; then
        rm -f "$dir"
    elif [[ -d "$dir" ]]; then
        return 0
    elif [[ -e "$dir" ]]; then
        rm -rf "${BKUP_DIR:?}/$bkup_name"
        mv "$dir" "$BKUP_DIR/$bkup_name"
    fi
    mkdir -p "$dir"
}

setup_all_wrappers() {
    local marker="dotfiles wrapper"

    # 1. Shell, Git, Tmux
    write_wrapper "$HOME/.zshrc" ".zshrc" "$marker" \
"# >>> dotfiles wrapper >>>
[ -f \"$BASE/.zshrc\" ] && source \"$BASE/.zshrc\"
# <<< dotfiles wrapper <<<

# Add machine-local zsh settings below:"

    write_wrapper "$HOME/.gitconfig" ".gitconfig" "$marker" \
"# >>> dotfiles wrapper >>>
[include]
    path = $BASE/.gitconfig
# <<< dotfiles wrapper <<<

# Add machine-local git settings below:"

    write_wrapper "$HOME/.tmux.conf" ".tmux.conf" "$marker" \
"# >>> dotfiles wrapper >>>
source-file $BASE/.tmux.conf
# <<< dotfiles wrapper <<<

# Add machine-local tmux settings below:"

    # 2. Hyprland
    ensure_real_dir "$CFG_DIR/hypr" "hypr"
    ln -snf "$BASE/hypr/scripts" "$CFG_DIR/hypr/scripts"
    write_wrapper "$CFG_DIR/hypr/hyprland.lua" "hyprland.lua" "$marker" \
"-- >>> dotfiles wrapper >>>
package.path = \"$BASE/hypr/?.lua;$BASE/hypr/?/init.lua;\" .. package.path
dofile(\"$BASE/hypr/hyprland.lua\")
-- <<< dotfiles wrapper <<<

-- Add machine-local Hyprland Lua overrides below:"

    for hconf in hypridle.conf hyprlock.conf hyprpaper.conf; do
        if [[ -f "$BASE/hypr/$hconf" ]]; then
            write_wrapper "$CFG_DIR/hypr/$hconf" "$hconf" "$marker" \
"# >>> dotfiles wrapper >>>
source = $BASE/hypr/$hconf
# <<< dotfiles wrapper <<<"
        fi
    done

    # 3. Waybar
    ensure_real_dir "$CFG_DIR/waybar" "waybar"
    ln -snf "$BASE/waybar/scripts" "$CFG_DIR/waybar/scripts"
    write_wrapper "$CFG_DIR/waybar/config.jsonc" "waybar-config.jsonc" "$marker" \
"{
    // >>> dotfiles wrapper >>>
    \"include\": [\"$BASE/waybar/config.jsonc\"]
}"
    write_wrapper "$CFG_DIR/waybar/style.css" "waybar-style.css" "$marker" \
"/* >>> dotfiles wrapper >>> */
@import url(\"file://$BASE/waybar/style.css\");

/* Add machine-local Waybar CSS overrides below: */"

    # 4. Rofi
    ensure_real_dir "$CFG_DIR/rofi" "rofi"
    write_wrapper "$CFG_DIR/rofi/config.rasi" "rofi-config.rasi" "$marker" \
"/* >>> dotfiles wrapper >>> */
@import \"$BASE/rofi/config.rasi\""

    # 5. Terminals (Kitty, Ghostty, Alacritty)
    if [[ -f "$BASE/kitty/kitty.conf" ]]; then
        ensure_real_dir "$CFG_DIR/kitty" "kitty"
        write_wrapper "$CFG_DIR/kitty/kitty.conf" "kitty.conf" "$marker" \
"# >>> dotfiles wrapper >>>
include $BASE/kitty/kitty.conf
# <<< dotfiles wrapper <<<"
    fi

    if [[ -f "$BASE/ghostty/config" ]]; then
        ensure_real_dir "$CFG_DIR/ghostty" "ghostty"
        write_wrapper "$CFG_DIR/ghostty/config" "ghostty-config" "$marker" \
"# >>> dotfiles wrapper >>>
config-file = $BASE/ghostty/config
# <<< dotfiles wrapper <<<"
    fi

    if [[ -f "$BASE/alacritty/alacritty.toml" ]]; then
        ensure_real_dir "$CFG_DIR/alacritty" "alacritty"
        write_wrapper "$CFG_DIR/alacritty/alacritty.toml" "alacritty.toml" "$marker" \
"# >>> dotfiles wrapper >>>
import = [\"$BASE/alacritty/alacritty.toml\"]
# <<< dotfiles wrapper <<<"
    fi
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    setup_all_wrappers
fi
