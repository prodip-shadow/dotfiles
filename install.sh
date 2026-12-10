#!/usr/bin/env bash

set -euo pipefail

# --- Configuration ---
CFG_DIR="$HOME/.config"
BASE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DOWNLOADS="$HOME/Github"
BKUP_DIR="$HOME/.dotfiles_backup"

mkdir -p "$CFG_DIR" "$DOWNLOADS" "$BKUP_DIR" "$HOME/.local/bin" "$HOME/.local/share" "$HOME/.local/share/icons" "$HOME/Pictures/Screenshots" "$HOME/Documents" "$HOME/Downloads" "$HOME/Music" "$HOME/Videos" "$CFG_DIR/xfce4/xfconf/xfce-perchannel-xml"

# --- Helpers ---
source "$BASE/modules/func.sh"
print_banner "Arch Linux + Hyprland Dotfiles Installer"

# --- Package Manager Check ---
PKG_MANAGER=$(detect_package_manager)
if [[ "$PKG_MANAGER" != "pacman" ]]; then
    log_error "Unsupported package manager: $PKG_MANAGER! Arch Linux (pacman) is required."
    exit 1
fi

# --- 1. Prerequisites & AUR Helper Selection First ---
print_step "1/6" "Prerequisites & AUR Helper"
source "$BASE/modules/prereq.sh"
print_banner "Arch Linux + Hyprland Dotfiles Installer"
print_step "1/6" "AUR Helper"
source "$BASE/modules/aur.sh"

# --- 2. Interactive Terminal, Browser & Editor Selection ---
print_step "2/6" "Default Terminal, Browser & Editor Selection"
source "$BASE/modules/terminal.sh"
source "$BASE/modules/browser.sh"
source "$BASE/modules/editor.sh"

# --- 3. Core Hyprland Setup Packages ---
print_step "3/6" "Installing Core Hyprland Packages"
PACKAGES=(
    # Hyprland & Wayland core
    "hyprland"
    "hyprlock"
    "hypridle"
    "imagemagick"
    "hyprpolkitagent"
    "hyprland-guiutils"
    "xdg-desktop-portal-hyprland"

    # Bar, Shell UI, Launcher & Notifications
    "waybar"
    "gtk4"
    "gtk4-layer-shell"
    "python-gobject"
    "rofi"
    "wlogout"
    "matugen-bin"

    # File Manager & System Tools
    "thunar"
    "tumbler"
    "ffmpegthumbnailer"
    "gvfs"
    "thunar-archive-plugin"
    "file-roller"
    "adw-gtk-theme"
    "papirus-icon-theme"
    "qt6ct"
    "breeze"
    "btop"
    "fastfetch"
    "neovim"
    "tmux"
    "ripgrep"
    "fzf"
    "psmisc"
    "xdg-utils"
    "libnotify"
    "github-cli"
    "yt-dlp"
    "vlc"

    # Clipboard, Brightness, Media, Audio & Network
    "wl-clipboard"
    "wl-clip-persist"
    "cliphist"
    "brightnessctl"
    "playerctl"
    "pavucontrol"
    "pipewire"
    "pipewire-pulse"
    "wireplumber"
    "bluez"
    "bluez-utils"
    "blueman"
    "networkmanager"
    "nm-connection-editor"

    # Shell & Prompt
    "zsh"
    "zsh-syntax-highlighting"
    "zsh-autosuggestions"
    "zoxide"
    "atuin"
    "eza"

    # Cursor & Fonts
    "miku-cursor-theme"
    "ttf-firacode-nerd"
    "ttf-jetbrains-mono-nerd"
    "ttf-meslo-nerd"
    "noto-fonts"
    "noto-fonts-emoji"
)

log_info "Installing ${#PACKAGES[@]} core packages via ${HELPER}..."
$INSTALL_CMD "${PACKAGES[@]}"

# Powerlevel10k (official/CachyOS name or AUR -git)
if pacman -Si zsh-theme-powerlevel10k &>/dev/null; then
    $INSTALL_CMD zsh-theme-powerlevel10k
else
    $INSTALL_CMD zsh-theme-powerlevel10k-git || log_warn "Could not install Powerlevel10k."
fi

# Noctalia & Quickshell
log_info "Installing noctalia and quickshell..."
if ! sudo pacman -S --noconfirm --needed noctalia 2>/dev/null; then
    $INSTALL_CMD noctalia || $INSTALL_CMD noctalia-shell || log_warn "Could not install noctalia."
fi
$INSTALL_CMD quickshell || log_warn "Could not install quickshell."

# Optional / AUR extras (best-effort so missing AUR packages never abort install)
log_info "Installing optional desktop & theme extras..."
for extra_pkg in "pokemon-colorscripts-git" "antigravity-ide"; do
    $INSTALL_CMD "$extra_pkg" 2>/dev/null || log_warn "Optional package skipped: $extra_pkg"
done
log_success "Core Hyprland packages installed."

# --- 4. Symlink Hyprland & Desktop Configs ---
print_step "4/6" "Linking Desktop & Hyprland Configs"
LN_DIRS=(
    "alacritty"
    "btop"
    "fastfetch"
    "ghostty"
    "gtk-3.0"
    "gtk-4.0"
    "hypr"
    "kitty"
    "matugen"
    "qt6ct"
    "rofi"
    "waybar"
    "wlogout"
)

for dir in "${LN_DIRS[@]}"; do
    [[ -d "$BASE/$dir" ]] || continue
    link_config "$BASE/$dir" "$CFG_DIR/$dir" "$dir"
done

if [[ -f "$BASE/gtk-3.0/bookmarks.template" ]]; then
    sed "s|__HOME__|$HOME|g" "$BASE/gtk-3.0/bookmarks.template" > "$CFG_DIR/gtk-3.0/bookmarks"
    log_success "Configured Finder sidebar bookmarks (gtk-3.0/bookmarks)."
fi

if [[ -f "$BASE/thunar/thunar.xml.template" ]]; then
    THUNAR_XML="$CFG_DIR/xfce4/xfconf/xfce-perchannel-xml/thunar.xml"
    if [[ -f "$THUNAR_XML" && ! -e "$BKUP_DIR/thunar.xml" ]]; then
        cp -a "$THUNAR_XML" "$BKUP_DIR/thunar.xml"
    fi
    sed "s|__HOME__|$HOME|g" "$BASE/thunar/thunar.xml.template" > "$THUNAR_XML"
    log_success "Configured Thunar macOS Finder layout (thunar.xml)."
fi

if [[ -d "$BASE/noctalia/plugins/wallpaperCarousel" ]]; then
    mkdir -p "$HOME/.local/share/noctalia/plugins"
    link_config "$BASE/noctalia/plugins/wallpaperCarousel" "$HOME/.local/share/noctalia/plugins/wallpaperCarousel" "noctalia-wallpaperCarousel"
fi

if [[ -d "$BASE/noctalia/plugins/todayDay" ]]; then
    mkdir -p "$HOME/.local/share/noctalia/plugins"
    link_config "$BASE/noctalia/plugins/todayDay" "$HOME/.local/share/noctalia/plugins/todayDay" "noctalia-todayDay"
fi

if [[ -f "$BASE/noctalia/settings.toml.template" ]] && [[ ! -f "$HOME/.local/state/noctalia/settings.toml" ]]; then
    mkdir -p "$HOME/.local/state/noctalia"
    sed "s|__HOME__|$HOME|g" "$BASE/noctalia/settings.toml.template" > "$HOME/.local/state/noctalia/settings.toml"
    log_success "Initialized Noctalia default settings."
fi

# Enable Noctalia community plugin if Noctalia is already running
if command -v noctalia &>/dev/null; then
    noctalia msg config-set notification.enable_daemon true 2>/dev/null || true
    noctalia msg plugins update 2>/dev/null || true
    noctalia msg plugins enable yngwe/wallpaperCarousel 2>/dev/null || true
    noctalia msg plugins enable ashborn/todayDay 2>/dev/null || true
fi

if command -v xdg-mime &>/dev/null; then
    xdg-mime default thunar.desktop inode/directory || true
fi

if command -v gsettings &>/dev/null; then
    gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark' 2>/dev/null || true
    gsettings set org.gnome.desktop.interface gtk-theme 'adw-gtk3-dark' 2>/dev/null || true
    gsettings set org.gnome.desktop.interface icon-theme 'Matugen-Folders' 2>/dev/null || true
    gsettings set org.gnome.desktop.wm.preferences button-layout 'close,minimize,maximize:' 2>/dev/null || true
fi

# --- 5. Symlink Home Dotfiles & Local Scripts ---
print_step "5/6" "Linking Shell Dotfiles & Local Scripts"
link_config "$BASE/.zshrc" "$HOME/.zshrc" ".zshrc"
link_config "$BASE/.p10k.zsh" "$HOME/.p10k.zsh" ".p10k.zsh"
link_config "$BASE/.gitconfig" "$HOME/.gitconfig" ".gitconfig"
link_config "$BASE/.tmux.conf" "$HOME/.tmux.conf" ".tmux.conf"

if [[ ! -d "$HOME/.tmux/plugins/tpm" ]]; then
    git clone --depth 1 https://github.com/tmux-plugins/tpm "$HOME/.tmux/plugins/tpm" 2>/dev/null || log_warn "Could not clone tmux TPM."
fi
if [[ -x "$HOME/.tmux/plugins/tpm/bin/install_plugins" ]]; then
    "$HOME/.tmux/plugins/tpm/bin/install_plugins" >/dev/null 2>&1 || true
fi

if [[ -d "$BASE/local-bin" ]]; then
    for bin_file in "$BASE/local-bin/"*; do
        [[ -e "$bin_file" ]] || continue
        name="$(basename "$bin_file")"
        chmod +x "$bin_file"
        link_config "$bin_file" "$HOME/.local/bin/$name" "local-bin-$name"
    done
fi

if [[ -d "$BASE/scripts" ]]; then
    chmod +x "$BASE/scripts/"* 2>/dev/null || true
    link_config "$BASE/scripts" "$HOME/.scripts" "scripts"
fi

# Enable essential system & user services
sudo systemctl enable --now NetworkManager bluetooth 2>/dev/null || true
systemctl --user enable --now pipewire.socket pipewire-pulse.socket wireplumber.service 2>/dev/null || true

# SDDM Login Screen (sddm-astronaut-theme)
bash "$BASE/modules/sddm.sh" || log_warn "SDDM setup skipped or failed."

# Set Zsh as default login shell
if command -v zsh &>/dev/null && [[ "${SHELL:-}" != "$(command -v zsh)" ]]; then
    chsh -s "$(command -v zsh)" || log_warn "Could not change default shell to zsh automatically."
fi

# --- 6. Custom Fonts ---
source "$BASE/modules/fonts.sh"

# --- 6. Wallpapers & Matugen Theme ---
print_step "6/6" "Wallpapers & Matugen Color Theme"
WP_DIR="$HOME/Wallpapers"
mkdir -p "$WP_DIR"

if [[ -d "$BASE/wallpapers" ]] && compgen -G "$BASE/wallpapers/*" > /dev/null; then
    cp -a "$BASE/wallpapers/." "$WP_DIR/"
    log_success "Wallpapers copied to $WP_DIR."
else
    log_warn "Wallpaper directory is empty or missing."
fi

chmod +x "$BASE/matugen/"*.sh "$BASE/waybar/scripts/"*.py "$BASE/waybar/scripts/"*.sh "$BASE/hypr/scripts/"* 2>/dev/null || true

if [[ -f "$WP_DIR/wall.jpg" ]] && command -v matugen &> /dev/null; then
    if matugen -c "$CFG_DIR/matugen/config.toml" image "$WP_DIR/wall.jpg" -t scheme-fidelity -m dark --source-color-index 0; then
        log_success "Matugen theme generated from wall.jpg."
    else
        log_warn "Matugen theme generation finished with warnings."
    fi
fi

# --- Finish ---
source "$BASE/modules/welcome.sh"
