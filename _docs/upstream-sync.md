# Upstream Sync (`nickjj/dotfriedrice`)

Tracks the latest reviewed commit on `nickjj/master` so periodic syncs only
inspect new upstream changes. Managed via `./run upstream:diff` and
`./run upstream:mark`.

- **Last reviewed commit**: `06a6321f3fbdea84301dfdff1989296e95a43f11`
- **Last reviewed date**: `2026-12-02`
- **Upstream remote**: `https://github.com/nickjj/dotfriedrice.git` (`nickjj/master`)

## Permanent Skips & Superseded Tools

Changes upstream that touch these areas are skipped by default unless explicitly
wanted:

| Upstream (`nickjj/dotfriedrice`)                                                                | Local replacement / reason to skip                                      |
| :---------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------- |
| `waybar`, `walker`, `swaybg` (bg), `swayidle`, `swaylock`, `mako` / `dunst`, `dfr-theme-set-bg` | Replaced by `umbriel` + `noctalia` (`noctalia dmenu` replaces `walker`) |
| `neovim` (`lazy-lock.json`, plugins), `alacritty`, `keyd`                                       | Replaced by `kate`, `kitty`, and `kanata`                               |
| `firefox` (`prefs.js`, `native-theme`)                                                          | Replaced by `zen-browser` (`firefox` is in Fedora `gui_skip`)           |
| `satty`                                                                                         | Replaced by `tensaku` (`satty` is in Fedora `gui_skip`)                 |
| `gvfs-mtp`                                                                                      | Explicitly skipped                                                      |
| Hardcoded GTK `color-scheme` / theme scripts                                                    | Managed dynamically by Noctalia                                         |
| `dfr-tz-set`, `ymp3` (`youtube-dl`)                                                             | Not used                                                                |
