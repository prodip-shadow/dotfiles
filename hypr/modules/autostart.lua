-------------------
---- AUTOSTART ----
-------------------

hl.on("hyprland.start", function()
	hl.exec_cmd("wl-paste --type text --watch cliphist store")
	hl.exec_cmd("wl-paste --type image --watch cliphist store")
	hl.exec_cmd("wl-clip-persist --clipboard regular")
	hl.exec_cmd("hypridle")
	hl.exec_cmd("waybar")
	hl.exec_cmd("sh -c 'command -v ghostty >/dev/null && ghostty --gtk-single-instance=true --initial-window=false'")
	hl.exec_cmd("~/.config/waybar/scripts/keybinds-menu.py --daemon")
	hl.exec_cmd("~/.config/waybar/scripts/app-launcher.py --daemon")
	hl.exec_cmd("~/.config/hypr/scripts/ws_switcher_ui.py --daemon")
	hl.exec_cmd("~/.config/hypr/scripts/screenshot_preview.py --daemon")
	hl.exec_cmd("noctalia -d")

	hl.exec_cmd("gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark'")
	hl.exec_cmd("gsettings set org.gnome.desktop.interface gtk-theme 'adw-gtk3-dark'")
	hl.exec_cmd("gsettings set org.gnome.desktop.interface icon-theme 'Matugen-Folders'")
	hl.exec_cmd("gsettings set org.gnome.desktop.interface cursor-theme 'miku-cursor-linux'")
	hl.exec_cmd("gsettings set org.gnome.desktop.interface cursor-size 24")

	hl.exec_cmd("hyprctl setcursor miku-cursor-linux 24")
	hl.exec_cmd("systemctl --user start hyprpolkitagent")
end)
