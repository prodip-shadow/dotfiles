# Custom SDDM Astronaut Themes

Put your custom theme `.conf` files in `themes/` and custom wallpapers/videos in `backgrounds/`.

- **Themes:** `~/dotfiles/sddm/themes/<your-theme>.conf`
- **Backgrounds:** `~/dotfiles/sddm/backgrounds/<your-image-or-video>`

Inside your `.conf` file, reference a custom background as:
```ini
Background="Backgrounds/<your-image-or-video>"
```

Run `sddm-change` in your terminal to sync custom themes, pick any built-in or custom theme, and preview it.
