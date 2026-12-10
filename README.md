# Custom Hyprland Dotfiles

Minimal, modular Arch Linux + Hyprland dotfiles built around the current desktop setup—without extra software bloat.

## What's Included

- **Window Manager**: `hypr/` (Lua-modularized Hyprland config, `hyprlock`, `hypridle`, clipboard & switcher scripts)
- **Status Bar & Shell UI**: `waybar/`, `noctalia/`, `rofi/`, `wlogout/`, `sddm/`
- **Theming**: `matugen/`, `gtk-3.0/`, `gtk-4.0/`, `qt6ct/`, `wallpapers/`, `fonts/`
- **Terminal & CLI**: `ghostty/`, `kitty/`, `alacritty/`, `fastfetch/`, `btop/`, `.zshrc`, `.p10k.zsh`, `.tmux.conf`, `scripts/`, `local-bin/`
- **Installer**: `install.sh` + `modules/` (AUR helper choice, core Hyprland dependencies, interactive terminal/browser/editor selection, SDDM Astronaut theme, automatic backup to `~/.dotfiles_backup`)

## Installation

```bash
git clone <your-repo-url> ~/dotfiles
cd ~/dotfiles
chmod +x install.sh
./install.sh
```

During installation, you will be prompted to:
1. Select an AUR helper (`paru` or `yay`) after updating the system (`pacman -Syu`).
2. Select your default terminal (`kitty`, `ghostty`, `alacritty`, `wezterm`, `foot`, `tilix`, or `Skip`).
3. Choose your browser (`Brave (Recommended)`, `Google Chrome`, `Firefox`, `Zen Browser`, `Chromium`, `Vivaldi`, `Qutebrowser`, or `Skip`).
4. Choose your default code editor (`VS Code`, `Cursor`, `Zed`, `VSCodium`, `Sublime Text`, `Kate`, `Neovim (Terminal)`, or `Skip`).

Existing configs in `~/.config`, `~/`, and `~/.local/bin` are safely backed up to `~/.dotfiles_backup` before symlinking.

## Uninstall

To unlink the dotfiles and restore your previous backups from `~/.dotfiles_backup`:

```bash
chmod +x uninstall.sh
./uninstall.sh
```
