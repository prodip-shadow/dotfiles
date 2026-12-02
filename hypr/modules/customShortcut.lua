-- Custom keyboard shortcuts & overrides (auto-managed by Waybar Keybinds menu)
return {
    overrides = {
        ["SUPER + T"] = "SUPER + A",
    },
    custom_binds = {
        { name = "Shutdown", key = "SUPER + CTRL + ALT + S", command = "shutdown now" },
    },
}
