#!/usr/bin/env bash
# Installs and configures SDDM with Keyitdev's sddm-astronaut-theme (Qt6).

BASE="${BASE:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)}"
if ! declare -F log_info &>/dev/null; then
    source "$BASE/modules/func.sh"
fi

THEME_DIR="/usr/share/sddm/themes/sddm-astronaut-theme"

install_sddm_astronaut() {
    local theme_conf="${1:-Themes/astronaut.conf}"
    log_info "Installing SDDM and Qt6 dependencies..."
    sudo pacman -S --noconfirm --needed sddm qt6-svg qt6-virtualkeyboard qt6-multimedia-ffmpeg

    log_info "Installing sddm-astronaut-theme into $THEME_DIR..."
    if [[ -d "$THEME_DIR/.git" ]]; then
        sudo git -C "$THEME_DIR" pull --ff-only || {
            sudo rm -rf "$THEME_DIR"
            sudo git clone -b master --depth 1 https://github.com/keyitdev/sddm-astronaut-theme.git "$THEME_DIR"
        }
    else
        sudo rm -rf "$THEME_DIR"
        sudo git clone -b master --depth 1 https://github.com/keyitdev/sddm-astronaut-theme.git "$THEME_DIR"
    fi

    if [[ -d "$THEME_DIR/Fonts" ]]; then
        log_info "Copying SDDM theme fonts to /usr/share/fonts/..."
        sudo cp -r "$THEME_DIR/Fonts/"* /usr/share/fonts/
        sudo fc-cache -f >/dev/null 2>&1 || true
    fi

    # Sync any custom themes & backgrounds from dotfiles/sddm/
    if [[ -d "$BASE/sddm/backgrounds" ]]; then
        shopt -s nullglob
        for bg in "$BASE/sddm/backgrounds/"*; do
            [[ "$(basename "$bg")" == ".gitkeep" ]] && continue
            sudo cp -f "$bg" "$THEME_DIR/Backgrounds/"
        done
        shopt -u nullglob
    fi
    if [[ -d "$BASE/sddm/themes" ]]; then
        shopt -s nullglob
        for tm in "$BASE/sddm/themes/"*.conf; do
            sudo cp -f "$tm" "$THEME_DIR/Themes/"
        done
        shopt -u nullglob
    fi

    if [[ -f "$THEME_DIR/metadata.desktop" ]]; then
        sudo sed -i "s|^ConfigFile=.*|ConfigFile=$theme_conf|" "$THEME_DIR/metadata.desktop"
    fi

    log_info "Configuring /etc/sddm.conf and virtual keyboard..."
    sudo mkdir -p /etc/sddm.conf.d
    printf '[Theme]\nCurrent=sddm-astronaut-theme\n' | sudo tee /etc/sddm.conf >/dev/null
    # Override any KDE Plasma SDDM drop-in (e.g. kde_settings.conf, 10-theme.conf)
    for conf in /etc/sddm.conf.d/kde_settings.conf /etc/sddm.conf.d/10-theme.conf; do
        if [[ -f "$conf" ]]; then
            sudo sed -i 's|^Current=.*|Current=sddm-astronaut-theme|' "$conf"
        fi
    done
    printf '[Theme]\nCurrent=sddm-astronaut-theme\n' | sudo tee /etc/sddm.conf.d/zz-astronaut-theme.conf >/dev/null
    printf '[General]\nInputMethod=qtvirtualkeyboard\n' | sudo tee /etc/sddm.conf.d/virtualkbd.conf >/dev/null

    # Disable Plasma Login / other DMs and force-enable SDDM as display-manager
    for dm in plasmalogin gdm lightdm lxdm ly; do
        sudo systemctl disable "${dm}.service" 2>/dev/null || true
    done
    sudo systemctl enable --force sddm.service

    log_success "SDDM configured with sddm-astronaut-theme ($theme_conf)."
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    set -euo pipefail
    install_sddm_astronaut "$@"
fi
