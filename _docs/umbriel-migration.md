# Migrating from niri to Umbriel

This repo used niri, started through uwsm. It now uses Umbriel, Noctalia's
wlroots-based compositor, with Noctalia as the shell. These notes record what
changed, what carried over from the old `config.kdl`, what was left behind on
purpose, how to switch single values back to your niri ones, and what to do
after the first `chezmoi apply`. The file lives in `_docs/`, so chezmoi never
deploys it.

The config passed `umbriel config validate` using Fedora 45's Terra RPM
(Umbriel 1.1.0), including its bundled effects, with the glass, flush and
touchpad overrides both enabled and disabled. `./run ci:test` passed for all
seven chezmoi profiles. A live login and screen sharing still need testing.

## What changed at a glance

| Area            | Before (niri)                                           | Now (Umbriel)                                                                                                 |
| :-------------- | :------------------------------------------------------ | :------------------------------------------------------------------------------------------------------------ |
| Compositor      | `niri` (Fedora: COPR `yalter/niri-git`)                 | `umbriel` (Arch: `extra`, Fedora: Terra)                                                                      |
| Config          | one `~/.config/niri/config.kdl`, 813 lines              | `~/.config/umbriel/config.toml` (includes and cast rule), 15 files in `conf.d/`, optional `config.local.toml` |
| Session entry   | `niri-uwsm.desktop`, `exec uwsm start` from `.zprofile` | `umbriel.desktop` (installed by the package), `exec start-umbriel` from `.zprofile`                           |
| Session manager | uwsm                                                    | none, Umbriel does that part itself                                                                           |
| Shell           | Noctalia through `noctalia.service`                     | same unit, now `After=umbriel.service` and `WantedBy=umbriel-session.target`                                  |
| Portals         | GNOME + GTK (`niri-portals.conf`)                       | Umbriel + GTK (`umbriel-portals.conf`)                                                                        |
| X11 apps        | `xwayland-satellite`                                    | Xwayland, started by Umbriel                                                                                  |
| Keyboard remap  | kanata                                                  | kanata, plus forward Delete on Muhenkan + Henkan                                                              |
| Keybinds        | 176                                                     | 287 after migration; 244 active after simplifying the keymap                                                  |

## Decisions

### uwsm is gone

Umbriel's own launcher does what uwsm did for niri. `start-umbriel` enters your
login shell to read `~/.config/zsh/.zprofile`, imports that environment into the
systemd user manager and D-Bus activation, and runs the compositor as
`umbriel.service` (`Type=notify`). The service queues `umbriel-session.target`
and `graphical-session.target`. Every command Umbriel launches (autostart,
`spawn`) gets its own transient scope under `app.slice`, which is what
`uwsm-app` was for, and a quit goes through `umbriel-shutdown.target`. Keeping
uwsm would mean two supervisors for one session, so it was removed.

| uwsm piece                            | Replacement                                                                            |
| :------------------------------------ | :------------------------------------------------------------------------------------- |
| `niri-uwsm.desktop` session entry     | `umbriel.desktop`, installed by the package, runs `start-umbriel`                      |
| `exec uwsm start` in `.zprofile`      | `exec start-umbriel`, only with `autostart_umbriel = true` (the greeter needs nothing) |
| `uwsm-app -- X` in binds              | plain `spawn X`, Umbriel scopes it                                                     |
| `uwsm-app -- X` in scripts            | `setsid --fork X`, so the script returns at once                                       |
| `uwsm stop` (exit bind)               | `session-quit`, which asks for confirmation                                            |
| `~/.config/uwsm/env`                  | the login profile: `.zprofile` sources `env.sh`, and `start-umbriel` reads the profile |
| `~/.config/uwsm/env-niri`             | `[environment]` in `conf.d/10-session.toml` (`XCURSOR_SIZE=24` is Umbriel's default)   |
| `wayland-session@niri.desktop.target` | `umbriel-session.target`                                                               |

If Noctalia still has `uwsm-app -- $CMD` under **Custom App Launch Command**,
reset that override. It is stored separately from the compositor config and
wraps apps opened from the launcher, dock and taskbar.

### Portals: Umbriel's in, GNOME's out

`xdg-desktop-portal-umbriel` implements four interfaces: ScreenCast, Screenshot,
InputCapture and GlobalShortcuts. Under niri, screen casting went through the
GNOME portal, so `xdg-desktop-portal-gnome` is no longer installed. The Umbriel
portal does not implement the file chooser, settings, app chooser and the rest,
so `xdg-desktop-portal-gtk` has to stay for those. You now run the Umbriel and
GTK backends instead of GNOME and GTK, and the capture path is native to the
compositor. `~/.config/xdg-desktop-portal/umbriel-portals.conf` routes it
(xdg-desktop-portal reads `<XDG_CURRENT_DESKTOP>-portals.conf`, and Umbriel sets
`XDG_CURRENT_DESKTOP=umbriel`):

| Interface                                                          | Backend               |
| :----------------------------------------------------------------- | :-------------------- |
| ScreenCast, Screenshot, InputCapture, GlobalShortcuts              | `umbriel`             |
| everything else (file chooser, app chooser, settings, access, ...) | `gtk` (the `default`) |

On Arch the portal is listed in `packages.yaml` (the `umbriel` package depends
on it anyway). On Fedora, Terra's `umbriel` RPM requires it, so DNF installs
it automatically.

### Thumb keys and the Umbriel shortcut layer

In `home/.system/etc/kanata/config.kbd`, Henkan is Backspace; holding Muhenkan
turns it into forward Delete on the navigation layer. CapsLock sends Meta the instant
it goes down, so Super+mouse chords work, and a quick tap takes that Meta back
and sends Esc instead. Umbriel sees a Meta tap with nothing pressed in between,
and its packaged config binds a bare `Mod` tap to the launcher, so every Esc tap
on CapsLock would open it. That is why no bare `Mod` bind exists in this config.

Hold `Mod+Space` and press `A`, `S`, `D` or `F` for scratchpads, or `B` to toggle
the bar. Umbriel enters the `quick` submap on press and leaves it on Space
release. Tapping the chord alone does nothing. Kanata doesn't remap Space,
so ordinary Space passes through immediately, with no tap-hold timer.
To search, press `Mod+Tab` and start typing in the overview.

### Zoom with the mouse

Press the wheel and start scrolling within 250 ms to zoom the monitor under the
pointer. Keep holding the wheel to continue zooming. Right-click during zoom,
or within the initial 250 ms, to reset. Release the wheel to end the gesture.

A quick middle click reaches the app on release (including autoscroll). For a
middle drag, hold the wheel for 250 ms **before moving**. Modified clicks bypass
the timer, so `Mod+MouseMiddle` still pans the strip immediately.

Kanata sends Umbriel's existing zoom shortcuts. On Fedora desktops, the service
runs as the `kanata` system user. `/etc/udev/rules.d/71-kanata.rules` gives it
access to keyboards and ordinary mice as they connect. Kanata handles hotplug
itself, without a polling script or a service restart. Touchpads, pointing
sticks, controllers and switches (including ThinkPad Extra Buttons) stay native.

Don't add the service account to the `input` group: that would bypass the filter.
Check which devices it grabbed with `journalctl -b -u kanata -g registering`.

### Delete back to the start of the line

`Mod+Backspace` (CapsLock + Henkan) runs `umbriel-delete-left`. It sends F13 to
Kitty and VS Code. Zsh uses `backward-kill-line` unless the cursor is already at
the start of the line. VS Code uses `deleteAllLeft` in an editable editor with no
selection and forwards F13 to the integrated terminal. On machines with an
existing VS Code keymap, merge the entries from
`home/dot_config/private_Code/User/create_keybindings.json` into
`~/.config/Code/User/keybindings.json` once; chezmoi only seeds missing files.

Other apps get `Shift+Home` then `Backspace` via `wtype`. Home can stop at
indentation or a visual line boundary. At column one, both this fallback and
VS Code's native command can join the line to the previous one.

### How the session starts

- Greeter login (the default, `autostart_umbriel = false`): greetd and the
  Noctalia greeter list the `Umbriel` session from the package's
  `umbriel.desktop`. The launcher reads `.zprofile` for the environment.
- TTY login: with `autostart_umbriel = true`, `.zprofile` runs
  `exec start-umbriel` on tty1 when no display is set. `start-umbriel` re-enters
  your login shell with `UMBRIEL_LOGIN_REENTRY=1`, which the guard checks, so it
  does not loop.
- Either way `umbriel.service` comes up first and `noctalia.service` follows it
  (ordered after the compositor and started by `umbriel-session.target`).
  The services script enables Noctalia even if it was already enabled for
  niri, adding the new target link without removing the old one.

## Where the config lives

Umbriel merges the included files in list order and applies `config.toml` last.
Its cast-target rule takes priority over Noctalia's scratchpad colours.
Tables merge, `[[window_rule]]`, `[[layer_rule]]` and `[[scratchpad]]`
entries add up, and a later file wins on the same key or chord. Because the
config has a `[keybinds]` table, Umbriel's built-in binds are not used: the
files below are the complete set.

| File                               | Contents                                                                                              |
| :--------------------------------- | :---------------------------------------------------------------------------------------------------- |
| `config.toml`                      | the two include lists and the final cast-target rule                                                  |
| `conf.d/10-session.toml`           | `focus_on_activate`, `[environment]`, `[screencast]`, hot corner, Noctalia startup and lid management |
| `conf.d/20-input.toml`             | keyboard (compose key, repeat), touchpad, mouse, cursor, primary paste off                            |
| `conf.d/30-appearance.toml`        | Umbriel defaults, blur behind translucent windows, your old look as comments                          |
| `conf.d/40-layout.toml`            | scrolling layout, width presets, stacking title bars, notes on the other layouts                      |
| `conf.d/45-scratchpads.toml`       | drop-down terminal and the stash                                                                      |
| `conf.d/50-animation-effects.toml` | shader presets, effect pools, active effects                                                          |
| `conf.d/60-window-rules.toml`      | packaged rules, rules carried from niri, examples ready to enable                                     |
| `conf.d/65-layer-rules.toml`       | Noctalia blur rules with a lower alpha cutoff for the bar and panels                                  |
| `conf.d/70-binds-shell.toml`       | 41 binds: Noctalia, Bar, Media & Hardware (with the one-hand media chords), Wallpaper                 |
| `conf.d/71-binds-apps.toml`        | 28 binds: Pointer, Applications, Tools                                                                |
| `conf.d/72-binds-capture.toml`     | 13 binds: Screenshots & Capture                                                                       |
| `conf.d/73-binds-system.toml`      | 19 binds: System, Monitors                                                                            |
| `conf.d/74-binds-windows.toml`     | 46 binds: Windows, Layout, Focus, Move, Scroll Wheel                                                  |
| `conf.d/75-binds-workspaces.toml`  | 14 binds: Workspaces, Workspace Numbers                                                               |
| `conf.d/76-binds-umbriel.toml`     | 83 binds including the three shortcut modes                                                           |
| `config.local.toml`                | this machine only, created once by chezmoi, loaded after runtime toggles                              |
| `noctalia.toml`                    | colours, written by Noctalia (last optional include, not tracked by chezmoi)                          |
| `state/*.toml`                     | runtime toggles written by `toggle-umbriel-*` and `rec-start` (optional includes, not tracked)        |

## Carried over and left behind

How the check was done: a second parser, written fresh from the old
`config.kdl`, found 176 active binds. They match the migration table one to one
(nothing missing, nothing extra). Each ported bind was then read back from the
real TOML files and compared on chord, action and options. Every top-level node
of the old config was walked through by hand, and the tables below are the
result.

### Keybinds at migration time

This table and the appendix record the initial port, not today's active shortcuts.
For current bindings see [Umbriel features](#umbriel-features-that-are-on-or-ready)
or run `umbriel-keybinds --list`.

All 174 binds that were kept used the key they had in niri. 154 do the same thing
as before, written in Umbriel's action names. The only change in spelling is on
twelve mouse-wheel chords, which Umbriel names `Wheel*` instead of
`WheelScroll*`. Options came across everywhere (`repeat`, `cooldown_ms`,
`allow_when_locked`, `allow_when_inhibited`). Launcher binds lost their
`uwsm-app` and `niri msg action spawn` wrappers, because Umbriel puts every
`spawn` into its own scope. The other 20 changed, and 2 are gone:

| Key                                      | In niri                      | Now                                                     | Why                                                                                                       |
| :--------------------------------------- | :--------------------------- | :------------------------------------------------------ | :-------------------------------------------------------------------------------------------------------- |
| `Mod+F4`                                 | `pick-window`                | `spawn umbriel-window-info`                             | Umbriel cannot click-to-pick. It reports the focused window's app id, title and a ready `[[window_rule]]` |
| `Shift+Print`                            | `screenshot-window`          | `spawn noctalia msg screenshot-window`                  | Noctalia takes the window screenshot                                                                      |
| `Mod+Shift+Print`                        | `screenshot` (niri's UI)     | `spawn noctalia msg screenshot-region --confirm-region` | region capture with a confirm step                                                                        |
| `Mod+Y`                                  | `set-dynamic-cast-window`    | `screencast-set-window`                                 | native action                                                                                             |
| volume, mic mute and brightness keys (6) | `spawn noctalia msg ...`     | same, plus `allow_when_locked = true`                   | Umbriel's recommended setting for these keys, so they work on the lock screen                             |
| `XF86NotificationCenter`                 | `toggle-niri-touchpad`       | `toggle-umbriel-touchpad`                               | script ported                                                                                             |
| `Mod+Shift+O`                            | `toggle-niri-glass`          | `toggle-umbriel-glass`                                  | script ported                                                                                             |
| `Mod+Alt+Z`                              | `toggle-niri-gaps`           | `toggle-umbriel-gaps`                                   | script ported                                                                                             |
| `Mod+Slash`                              | `niri-keybinds`              | `umbriel-keybinds`                                      | script ported                                                                                             |
| `Mod+Ctrl+Shift+Q`                       | `uwsm stop`                  | `session-quit`                                          | asks for confirmation (Umbriel's default)                                                                 |
| `Mod+Comma`                              | `consume-window-into-column` | `window-consume-from-right`                             | same behaviour, pulls the right neighbour in                                                              |
| `Mod+Shift+C`                            | `center-visible-columns`     | `window-center`                                         | approximation: no equivalent, this centres a floating window                                              |
| `Mod+Period`                             | `expel-window-from-column`   | `window-consume-or-expel-right`                         | approximation: no pure expel, a one-window column joins its right neighbour                               |
| `Mod+Shift+R`                            | `reset-window-height`        | `window-cycle-secondary-extent-back`                    | approximation: steps the height presets backwards (`Mod+Alt+R` steps forwards)                            |
| `Mod+F12`                                | Performance Plus plugin      | `umbriel-mode performance --toggle`                     | Standalone preset; see Desktop modes below                                                                |
| `Mod+F1`                                 | Noctalia keybind cheatsheet  | dropped                                                 | Use `Mod+Slash` to search or `Mod+Shift+Slash` for Umbriel’s overlay                                      |
| `Mod+Alt+O`                              | `toggle-window-rule-opacity` | dropped                                                 | Umbriel has no per-window rule toggle. Use `Mod+Shift+O` for glass on all windows.                        |

The original 113 extra bindings were in `76-binds-umbriel.toml` (104),
`70-binds-shell.toml` (8 media chords) and `73-binds-system.toml` (Eye Candy).
None uses a chord from the old config. The appendix lists all original binds.

### Animation presets

`Mod+Alt+O` then `A` cycles Smooth → Snappy → Minimal → Bouncy → Cinematic → Stock.
Smooth uses a subtle pop-in and native workspace slides. It shares a short,
damped drag (Silky) with Minimal, which fades windows. Snappy shortens the
transitions and snaps back quickly (Rubber). Bouncy adds spring overshoot and
a longer wobble (Jelly). Cinematic (formerly Original) uses reveal, squash,
a workspace wipe and elastic dragging. Stock leaves all animation settings
to Umbriel: native pop-ins, workspace slides and rigid dragging in 1.1.0.
See the [drag measurements](umbriel-animation-results.md).

`Shift+A` in the same menu switches Umbriel animations and elastic dragging off
or back on without changing Noctalia, cursor effects or power settings.
`toggle-umbriel-animations` saves the selection in `state/animations.toml`.
Chezmoi seeds Smooth once. Each preset lives in `animations/`. Performance
mode keeps animations off until you leave it.

### Desktop modes

`umbriel-mode` is a standalone port of detluck's Performance Plus. It uses
Umbriel and Noctalia directly, without a plugin. Press the active shortcut
again to return to General, or use the other one to switch directly.

- **General** (`umbriel-mode general`): your normal config, including manual
  glass (`Mod+Shift+O`) and flush (`Mod+Alt+Z`) choices. Manual shader selections
  are restored for windows and displays still present in the same session.
- **Performance** (`Mod+F12`): disables Umbriel and shell animations, drag
  physics, effects, blur, glass, shadows, rounding and the hot corner. Hides
  wallpaper, bar, dock and desktop widgets, silences notifications and OSDs,
  and requests the performance power profile when available. Does not pause
  media, clear history or disable locking.
- **Eye Candy** (`Mod+Shift+F12`): 75% opacity, live blur, 20 px corners,
  focused border pulse, long trail and screen vignette. Effect-only redraws
  are capped at 30 fps.

Use `umbriel-mode status` to check the mode or select `performance` or
`eye-candy` explicitly. The temporary TOML includes the regular config.
Noctalia's service runs `umbriel-mode general` at startup to restore the
previous shell and power settings from `~/.config/umbriel/state/mode.json`
after a logout or shell restart. That file is local, not managed by chezmoi.

### Everything else in config.kdl

| Old node (line)                                                                                    | Now                                                                                                                     | Status             |
| :------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------- | :----------------- |
| `environment {}` (19), `~/.config/uwsm/env*`                                                       | `[environment]` in `10-session.toml`, login profile for the rest                                                        | carried            |
| `input { keyboard }` (33)                                                                          | `[input.keyboard]`: compose key on Menu, repeat 200 ms and 40/s, NumLock on                                             | carried            |
| `input { touchpad }`                                                                               | `[input.touchpad]`: tap, disable while typing, natural scroll, flat at 0.7, button areas                                | carried            |
| `dwtp` (touchpad)                                                                                  | no switch in Umbriel                                                                                                    | dropped            |
| `input { mouse }`                                                                                  | `[input.mouse]`: flat at 0.2                                                                                            | carried            |
| `input { trackpoint }` (speed 0.4)                                                                 | libinput exposes a TrackPoint as a mouse, so it follows `[input.mouse]`. A per-device example is in `config.local.toml` | example only       |
| `include optional "touchpad-disabled.kdl"` (115)                                                   | `state/touchpad.toml`, written by `toggle-umbriel-touchpad`                                                             | carried            |
| `output "eDP-1"` (123): 1920x1080@60.056 at 0,0                                                    | not pinned, Umbriel enables every output at its preferred mode. Examples are in `config.local.toml`                     | left behind        |
| `screenshot-path null` (133)                                                                       | Noctalia's screenshot binds copy to the clipboard, `Mod+Print` also saves a file                                        | carried (Noctalia) |
| `clipboard { disable-primary }` (137)                                                              | `[input] middle_click_paste = false`                                                                                    | carried            |
| `cursor` (141)                                                                                     | `[input.cursor]`: hide when typing, hide after 5000 ms                                                                  | carried            |
| `hotkey-overlay { skip-at-startup }` (147)                                                         | `[general] show_cheatsheet = false`                                                                                     | carried            |
| `gestures { hot-corners { off } }` (152)                                                           | Umbriel's default: top-left corner opens the overview after 500 ms                                                      | changed on purpose |
| `prefer-no-csd` (160)                                                                              | already Umbriel's default                                                                                               | carried            |
| `overview { workspace-shadow off }` (163)                                                          | no separate switch, shadows follow `[appearance.shadow]`                                                                | dropped            |
| `recent-windows` (169): previews, default Alt+Tab binds                                            | Alt+Tab and Alt+Shift+Tab open Noctalia's window switcher. No previews setting, no same-app filter                      | replaced           |
| `debug { honor-xdg-activation-with-invalid-serial }` (185)                                         | `[general] focus_on_activate = true`                                                                                    | carried            |
| `/-switch-events` (190, disabled)                                                                  | lid is still handled by `logind.conf`, `10-session.toml` has an `[events]` example                                      | comment only       |
| `/-animations` (194, disabled)                                                                     | Umbriel animation presets are on, see the features table                                                                | replaced           |
| `layout` (246): gaps 1, focus ring 1 px, struts 64/64/10/10, tab indicator, transparent background | 64 px side struts for peeking at adjacent columns, no vertical struts, gap 8, border 2, Umbriel's tab bar               | adapted            |
| `layout`: `center-focused-column "never"`, preset widths (disabled)                                | `center_focused = "never"` is the default, `extent_presets = [0.333, 0.5, 0.667]` is the packaged value                 | carried            |
| `layer-rule` (335): wallpaper in the backdrop                                                      | dropped, Umbriel mirrors the wallpaper into the overview itself                                                         | dropped            |
| `window-rule` x10, `/-window-rule` x6 (disabled)                                                   | see the next table                                                                                                      | see below          |
| `binds` (522): 176 binds                                                                           | see above and the appendix                                                                                              | see above          |
| `include "noctalia.kdl"` (813)                                                                     | `[include.optional]` with `noctalia.toml`                                                                               | carried            |
| `config.kdl.local` (never included)                                                                | `config.local.toml`, which is included just before the theme                                                            | improved           |

### Window rules and layer rules, one by one

| Old rule                                                                       | Now                                                                                                                                                                                                          | Status                     |
| :----------------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :------------------------- |
| Cast target: ring #ffcc00 / #ff9500, orange glow, tab colours                  | `config.toml`: yellow/orange cast border and steady amber glow, no separate tab colours                                                                                                                      | carried, look changed      |
| Corner radius 20, clip to geometry                                             | Umbriel's defaults (radius 10)                                                                                                                                                                               | left behind on purpose     |
| Float list, 19 matches (plus 2 commented out)                                  | `60-window-rules.toml`: one list rule (15 app ids with `resolve`), four app-plus-title rules (gimp, soffice, thunar, virt-manager), one for zen. Picture-in-Picture comes from Umbriel's packaged title rule | carried                    |
| `dfr.floating.kitty` / `dfr.floating.thunar`: floating, 33% x 50%              | same rule with `default_floating_size`                                                                                                                                                                       | carried                    |
| Tensaku: floating, minimum 730x300                                             | floating, the minimum size is dropped (no such rule). Give it a size if it opens small                                                                                                                       | carried, minimum dropped   |
| gnome-control-center, pavucontrol, nm-connection-editor: floating 30% x 50%    | same                                                                                                                                                                                                         | carried                    |
| Widgets (`Widget$`): bottom-right, never focused                               | same position and focus, height raised from 4% to Umbriel's 10% minimum                                                                                                                                      | carried                    |
| Waydroid: 1/3 width, not forced to the edges                                   | `default_scrolling_extent = 0.33333`, `default_maximize_to_edges = false`                                                                                                                                    | carried                    |
| Noctalia window: floating 1080x920                                             | Umbriel's packaged rule (1020x900)                                                                                                                                                                           | carried, size is Umbriel's |
| `resolve`: floating                                                            | in the float list                                                                                                                                                                                            | carried                    |
| Disabled: `scratchpad` app id on workspace "scratch"                           | real scratchpads, `45-scratchpads.toml`                                                                                                                                                                      | replaced                   |
| Disabled: KeePassXC hidden from screencasts                                    | `block_capture = true` in `60-window-rules.toml` for screenshots and sharing                                                                                                                                 | enabled                    |
| Disabled: Steam notification toasts                                            | enabled, as Umbriel's packaged rule                                                                                                                                                                          | enabled                    |
| Disabled: zen and kitty `draw-border-with-background`, `org.gnome.*` radius 12 | nothing, they were off                                                                                                                                                                                       | dropped                    |
| Disabled: glass (75% opacity, blur, shadow)                                    | `toggle-umbriel-glass` on `Mod+Shift+O` (75% opacity and blur, no shadow)                                                                                                                                    | kept as a toggle           |
| Layer rule: wallpaper `place-within-backdrop`                                  | nothing                                                                                                                                                                                                      | dropped                    |
| (new) blur for Noctalia's bar, panels, dock, notifications, OSD, widgets       | `65-layer-rules.toml`, packaged rules with `blur_ignore_alpha = 0.1` for the bar and panels (their backgrounds can fall below the stock 0.4 cutoff)                                                          | added                      |

### Scripts

| Script                                                              | Change                                                                                                                                                                                                       |
| :------------------------------------------------------------------ | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `toggle-niri-gaps`, `-glass`, `-touchpad` -> `toggle-umbriel-*`     | Each writes or removes a file in `~/.config/umbriel/state/` (an optional include) and runs `umbriel msg config-reload`, so the choice survives a restart. Flush mode is `gap = 0` plus `corner_radius = 0`   |
| `niri-keybinds` -> `umbriel-keybinds`                               | Reads the include tree of `config.toml`, titles come from the trailing comments, the pick goes through Noctalia's dmenu. Menu chords show as `Mod+O, S`. `--list` prints the menu                            |
| `umbriel-window-info` (new)                                         | `Mod+F4`. Floating terminal with the focused window's fields and a `[[window_rule]]` to paste                                                                                                                |
| `screen-toolkit`                                                    | Focused output from `umbriel outputs --json`. Window markup uses `noctalia msg screenshot-window` and falls back to a region capture                                                                         |
| `rec-start`, `rec-stop`                                             | Open-maximized and the region struts go into `state/rec.toml`, which `rec-stop` removes. `REC_REGION_WIDTH` and `REC_REGION_HEIGHT` set the region (1920x1080). The old edits of `config.kdl.local` are gone |
| `output-scale`, `output-toggle-mouse-lock`, `output-mirror`         | Read `umbriel outputs --json`, change outputs with `wlr-randr`, and `wl-mirror --fullscreen-output` places the mirror. The scale list now stops at 4.0, Umbriel's maximum                                    |
| `dfr-launch-or-focus`, `dfr-launch-or-focus-tui`, `launch-or-cycle` | `umbriel windows --json` and `window-focus <id>`, `setsid --fork` instead of `uwsm-app`                                                                                                                      |
| `dfr-first-boot`                                                    | `setsid --fork` instead of `niri msg action spawn`, and the welcome text lists the real binds                                                                                                                |
| `keylight` and the other scripts that check for a desktop session   | the check accepts `UMBRIEL_SOCKET` (or a Wayland display) instead of `NIRI_SOCKET`                                                                                                                           |

### Packages, templates and system files

| Path                                                         | Change                                                                                                                                                                                                                          |
| :----------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `home/.chezmoidata/packages.yaml`                            | GUI lists on Arch and Fedora: removed `niri`, `uwsm`, `xdg-desktop-portal-gnome`, `xwayland-satellite`. Added `umbriel`, `wlr-randr`, Xwayland, and `xdg-desktop-portal-umbriel` on Arch. Fedora COPR `yalter/niri-git` removed |
| `home/.chezmoidata/defaults.yaml`, `home/.chezmoi.toml.tmpl` | `autostart_niri` is now `autostart_umbriel` (default still `false`), prompt text                                                                                                                                                |
| `dot_config/zsh/dot_zprofile.tmpl`                           | `exec start-umbriel` with the re-entry guard                                                                                                                                                                                    |
| `home/.chezmoiignore`                                        | `.config/umbriel` is GUI only. `noctalia.toml` and `state/` are runtime files                                                                                                                                                   |
| `run_onchange_before_00-create-dirs.sh.tmpl`                 | creates `~/.config/umbriel` when the package is installed                                                                                                                                                                       |
| `run_onchange_before_10-install-packages.sh.tmpl`            | NVIDIA rule file renamed `51-limit-free-buffer-pool-umbriel.json`, matching process `umbriel` (a precaution, not measured)                                                                                                      |
| `home/.chezmoitemplates/system-files`                        | `niri-uwsm.desktop` removed, the package installs `umbriel.desktop`                                                                                                                                                             |
| `home/.system/etc/kanata/config.kbd`                         | Muhenkan + Henkan sends Delete                                                                                                                                                                                                  |
| `dot_config/systemd/user/noctalia.service`                   | ordered after `umbriel.service`, wanted by `umbriel-session.target`                                                                                                                                                             |
| `dot_config/xdg-desktop-portal/`                             | `umbriel-portals.conf` added, `niri-portals.conf` deleted                                                                                                                                                                       |
| `dot_config/umbriel/`                                        | new, see above                                                                                                                                                                                                                  |
| `README.md`, `_docs/packages.md`, `_docs/upstream-sync.md`   | wording and package names                                                                                                                                                                                                       |
| deleted                                                      | `dot_config/niri/`, `dot_config/uwsm/`, `home/.system/usr/share/wayland-sessions/niri-uwsm.desktop`                                                                                                                             |

The follow-up cleanup renamed the OBS scene from "niri capture" to "Desktop
capture" without changing source IDs or the local PipeWire restore token.
The mpv image profile still uses X11 via Xwayland.

## Umbriel features that are on or ready

Everything here is configured and bound. Press `Mod+Slash` for a searchable list
of every bind, or `Mod+Shift+Slash` for Umbriel's own cheatsheet.
For layout, effects and screencast menus, release the mode chord to see the next keys.
`Esc` cancels; `umbriel submap` prints the active mode. Notifications can be hidden by Do Not Disturb.

Use `Mod+Shift+U` for Wayscriber annotations and `Mod+Shift+O` to toggle glass.
Use `Mod+,` and `Mod+.` for previous and next tab, and `Mod+[` and `Mod+]`
for consume/expel. Number shortcuts stop at 3, not the workspaces themselves.
Extra movement and workspace chords are commented out in `conf.d/75-*` and
`76-*`.

Use `Mod+Ctrl+W/A/S/D` to focus the monitor above/left/below/right. Add `Alt`
to move just the focused window, not its whole column. `Mod+Ctrl+,` moves
the workspace to the previous monitor and `Mod+Ctrl+.` to the next one.
`Mod+Ctrl+Tab` swaps the windows on the active workspaces of the current and
next monitors.

| Feature             | Keys                                                                                              | What it does                                                                                                                                                                                                               |
| :------------------ | :------------------------------------------------------------------------------------------------ | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Scratchpads         | Hold `Mod+Space` and press `A` terminal, `S` cycle, `D` send/restore, `F` show/hide stash         | To unstash, show the stash with `F`, focus the window and use `D` to return it to its saved workspace. Tap `S` repeatedly to cycle. Launches can join a visible pad                                                        |
| Overview            | `Mod+Tab` (yours), `Mod+Shift+Tab`, top-left hot corner, four-finger swipe up or down             | Window overview, and the spread overview. Three fingers still switch workspaces                                                                                                                                            |
| Window switcher     | `Alt+Tab`, `Alt+Shift+Tab`                                                                        | Tap to go back to the previous window. Hold Alt and press Tab to cycle in most-recently-used order (`shell.window_switcher.mru`); Shift reverses                                                                           |
| Cheatsheet          | `Mod+Shift+Slash`                                                                                 | Umbriel's keybind overlay, on demand only                                                                                                                                                                                  |
| Four layouts        | `Mod+O`, then `S` scrolling, `D` dwindle, `M` master, `F` stacking, `Space` cycle                 | Per workspace. Inside the menu: `X` flips the split, `=` and `-` change the master count, arrows and `1`-`4` snap stacking windows to halves and quarters, `C` clears. `Mod+Ctrl+T` flips the split directly               |
| Reset height        | `Mod+Shift+R`                                                                                     | `umbriel-reset-height` gives the focused scrolling tile 1/N of the column (one row per tab group). Other layouts request 50% height. In Dwindle, use `Mod+Ctrl+T` if there is no top/bottom split                          |
| Tab groups          | `Mod+,`, `Mod+.`, `Mod+Alt+Shift+Left/Right`, `Mod+Alt+Shift+T`                                   | Previous and next tab, move a tab, show or hide the tab bar. `Mod+Alt+T` (yours) still tabs a column                                                                                                                       |
| Effects             | `Mod+Alt+O`, then `B` border, `W` window, `S` screen, `C` cursor                                  | The letter cycles that effect, `Shift` toggles, `0` resets these four. On: cursor trail, vignette on your own screen while a whole output is being shared. Ready: border pulse and audio, scanlines, glow and path cursors |
| Animations          | `Mod+Alt+O`, then `A` to cycle or `Shift+A` to toggle                                             | Smooth (default), Snappy, Minimal, Bouncy, Cinematic (wipe and elastic drag), Stock (Umbriel defaults). Cycling turns animations on. Toggling restores your last preset. `0` resets visual effects only.                   |
| Screencast target   | `Mod+Y` (yours), `Mod+Ctrl+Y`, then `W` or `O`, `Shift` to follow, `S` stop, `C` clear            | Check “Allow changing the source with Umbriel actions” for a single window or monitor. Switching and following then work without another prompt.                                                                           |
| Window actions      | `Mod+Alt+X`, `Mod+Ctrl+F`, `Mod+Ctrl+Shift+P`, `Mod+Alt+M`, `Mod+Alt+Shift+M`, `Mod+Ctrl+Shift+D` | Kill, maximize to the edges, pin across workspaces on this monitor, minimize a floating window, restore the latest on this workspace, hide/restore floating windows                                                        |
| Move                | `Mod+Alt+A/D`, `Mod+Alt+Q/E`, `Mod+Alt+W/S`                                                       | Move a column left/right or to the first/last position. W/S moves a window vertically, including into or out of tabs, then to another workspace at the edge                                                                |
| Workspaces          | `Mod+Alt+Tab`, `Mod+Shift+1` to `3`, `Mod+Ctrl+1` to `3`, `Mod+Ctrl+H`, `Mod+Ctrl+Shift+H`        | Previous workspace, move a window and follow it, send it and stay, return moved workspaces to their home monitor                                                                                                           |
| Zoom and panning    | `Mod+Ctrl+=`, `-`, `0` (or wheel and middle click), `Mod+MouseMiddle`, `Mod+Ctrl+arrows`          | Zoom the monitor under the pointer, drag the strip, scroll the strip                                                                                                                                                       |
| Noctalia extras     | `Mod+Alt+Print`, `Ctrl+Alt+Print`                                                                 | Annotate a screenshot or the screen                                                                                                                                                                                        |
| One-hand media keys | `Mod+Ctrl+X`, `Z`, `C`, `Q`, `E`, plus `XF86AudioPlay`, `XF86AudioNext`, `XF86AudioPrev`          | Play or pause, previous and next track, seek back and forward for the left hand, no Fn needed (next section). The three XF86 keys of a media row also work on the lock screen                                              |
| Ready to enable     | edit `60-window-rules.toml`                                                                       | `background_render` for OBS (commented rule)                                                                                                                                                                               |

Defaults left as Umbriel ships them: corner radius, border width, gaps, shadows
and colours (Noctalia writes the colours), blur behind translucent windows and
Noctalia's surfaces, and the top-left hot corner. The startup cheatsheet stays
off, and there is no bare `Mod` bind (see kanata). Effects
cost power: pulse redraws continuously, audio responds to spectrum changes,
and cursor and screen effects disable direct scanout while they draw.

The local shaders in `~/.config/umbriel/effects/` replace the stock pulse,
audio and scanline examples. The music border needs Noctalia's audio provider.
To re-enable suppressed scanlines on a window, focus it and use `Mod+Alt+O`
then `W`; `Shift+W` toggles suppression. Inspect the result with `umbriel effects`.

### One-hand media keys

The Fn keys of your old config are untouched, but they take two hands: Fn sits
in the bottom-left corner and the F-row at the top. `70-binds-shell.toml` adds
five chords for the left hand that need no Fn: hold CapsLock (`Mod`) and `Ctrl`,
then tap the key. Plain `Mod` plus a letter is already taken by your window
binds, and `Mod+Ctrl` is where the free keys near the home row are.

| With `Mod+Ctrl` | What it does                                  | Same as                        |
| :-------------- | :-------------------------------------------- | :----------------------------- |
| `X`             | play or pause                                 | `XF86PickupPhone`              |
| `Z`             | previous track                                | `XF86HangupPhone`              |
| `C`             | next track                                    | `XF86Favorites`                |
| `Q` / `E`       | seek back / forward 5 seconds, hold to repeat | `playerctl position 5-` / `5+` |

They go through Noctalia (seeking through `playerctl`, like your old binds) and
work on the lock screen. Volume, mute, microphone and brightness stay on the Fn
keys only. The duplicate `Mod+Shift+H/L` seek bindings are gone. Without
any chord at all, the laptop's own Fn Lock (Fn+Esc on a ThinkPad) makes the
F-row send the media keys without Fn, and the Fn binds already handle them.

## Switching a value back to your niri one

The config already restores niri's 64 px side margins so you can see adjacent
columns. `Mod+Alt+Z` removes those margins, gaps and rounding until toggled again.
To restore other niri values, copy the relevant settings below into
`~/.config/umbriel/config.local.toml`. It loads after the flush toggle, so avoid
overriding side margins there if you want the toggle to control them.

| Setting                   | In niri                                         | Umbriel default                           |
| :------------------------ | :---------------------------------------------- | :---------------------------------------- |
| Corner radius             | 20                                              | 10                                        |
| Border (focus ring) width | 1 px                                            | 2 px                                      |
| Gap between windows       | 1                                               | 8                                         |
| Screen margins (struts)   | left 64, right 64, top 10, bottom 10            | none                                      |
| Hot corner                | off                                             | top-left opens the overview               |
| Laptop panel              | eDP-1 pinned to 1920x1080@60.056 at 0,0         | preferred mode, automatic position        |
| TrackPoint speed          | 0.4, flat                                       | follows the mouse (0.2, flat)             |
| Cast-target frame         | #ffcc00 focused, #ff9500 unfocused, orange glow | same colours, steady glow (`config.toml`) |
| Noctalia window size      | 1080x920                                        | 1020x900 (`60-window-rules.toml`)         |

```toml
# ~/.config/umbriel/config.local.toml (overrides conf.d/; theme colours load last)

[appearance]
corner_radius = 20
border_width = 1

[layout]
gap = 1

[layout.struts]
top = 10
bottom = 10

[hot_corners.top_left]
enabled = false

[output.eDP-1]
mode = "1920x1080@60.056"
position = [0, 0]

# Name from `libinput list-devices`; the one below is a guess for a ThinkPad.
[[input.device]]
name = "TPPS/2 Elan TrackPoint"
accel_profile = "flat"
sensitivity = 0.4
```

## After you apply

1. If your `~/.config/chezmoi/chezmoi.toml` sets `autostart_niri`, rename it to
   `autostart_umbriel`. The default is `false` (the greeter starts the session),
   so this only matters if you log in on tty1 and relied on the autostart.
2. Run `chezmoi init` to refresh the changed template, review `chezmoi diff`,
   then run `chezmoi apply`. The package script runs again because
   `packages.yaml` changed.
3. Run `umbriel config validate`. It checks the whole include tree and names the
   file and line of a problem. Reloads after that keep the previous config on an
   error, and `umbriel msg config-reload` always reports success, so watch for
   Umbriel's own banner.
4. Log out and pick the Umbriel session in the greeter (or log in on tty1 with
   `autostart_umbriel = true`).
5. Switch on Noctalia's Umbriel options if you want them:
   `[shell] umbriel_audio_provider_enabled` (needed by the audio border effect),
   `umbriel_overview_type_to_launch_enabled` and
   `umbriel_overview_close_on_launch_enabled`, named as in the Noctalia 5.8
   docs. They are off until you enable them.
6. Try a screen share and a file dialog. If the share picker does not appear,
   `journalctl --user -b` and the portal units are the place to look.
7. Try the media chords with one hand: hold CapsLock and `Ctrl`, then `X` plays
   or pauses, `Z` goes back and `C` skips. If a key feels wrong, swap letters in
   `70-binds-shell.toml`.
8. Check the "Desktop capture" scene in OBS. If the preview is blank, open
   the source properties and select the screen or window again.
9. After testing, back up local changes before removing obsolete files.
   Chezmoi does not uninstall packages or remove unmanaged files. Check the
   old compositor and session packages, COPR, custom login entry, portal
   config, helper scripts and session-specific Noctalia link. Keep Umbriel's
   own session link, Xwayland server and GTK portal.

## Approximations, gaps and what was not verified

| Item                              | What to expect                                                                                                                       |
| :-------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------- |
| `Mod+Shift+C`                     | approximation of a niri action that Umbriel does not have, see the keybind table                                                     |
| `Mod+Alt+O`                       | effects menu now; the old per-window opacity toggle was dropped                                                                      |
| `Mod+F4`                          | reports the focused window only, there is no click-to-pick                                                                           |
| Media chords on `Mod+Ctrl`        | picked by reach and by what is free, not tried on your keyboard. If they feel wrong, swap the letters in `70-binds-shell.toml`       |
| Alt+Tab                           | Noctalia uses MRU order and has no niri-style same-app filter (`Alt+Shift+Grave`)                                                    |
| `Mod+F1`                          | dropped; use `Mod+Slash` or `Mod+Shift+Slash`                                                                                        |
| Hot corner                        | On by default, off in niri. See the restore table.                                                                                   |
| Outputs                           | not pinned. `wlr-randr` and `output-scale` change outputs for the session only, so keep a lasting scale in `config.local.toml`       |
| `output-scale`                    | tops out at 4.0 (niri's list went to 5.0)                                                                                            |
| `toggle-umbriel-gaps`             | Flush removes side margins, gaps and rounding. niri also removed vertical margins but kept a 1 px gap.                               |
| `rec-start -r`                    | struts apply to the focused output and workspaces 1 to 9 only                                                                        |
| Window markup in `screen-toolkit` | depends on Noctalia's `screenshot-window`, and falls back to a region capture                                                        |
| `noctalia.toml`                   | keep the relative filename last in `[include.optional]`. Noctalia appends it even if the same file is already included by full path. |
| NVIDIA rule for `umbriel`         | a precaution, not measured                                                                                                           |
| `mpv.conf`                        | The image profile uses X11; the relative memory use of `wlshm` on Umbriel has not been measured.                                     |

## Appendix: every old bind and where it went at migration time

All 176 active binds of the old `config.kdl`, grouped by their old category.
`same` means the action and options carried over, `adapted` means the key stayed
and something else changed, `dropped` means it is gone. Long actions are
shortened with an ellipsis, the full text is in `conf.d/70-` to `conf.d/75-`.
At migration time the 113 extra bindings were in `conf.d/76-binds-umbriel.toml` (104),
`conf.d/70-binds-shell.toml` (8) and `conf.d/73-binds-system.toml` (1).

### Noctalia

| Niri key          | What it did        | Umbriel key       | Umbriel action                                   | Status  | Note                                 |
| :---------------- | :----------------- | :---------------- | :----------------------------------------------- | :------ | :----------------------------------- |
| `Mod+Space`       | Launcher           | `Mod+Space`       | `spawn noctalia msg panel-toggle launcher`       | same    | Later used for the Umbriel layer     |
| `Mod+Alt+N`       | Control center     | `Mod+Alt+N`       | `spawn noctalia msg panel-toggle control-center` | same    |                                      |
| `Mod+Alt+Comma`   | Settings           | `Mod+Alt+Comma`   | `spawn noctalia msg settings-toggle`             | same    |                                      |
| `Mod+V`           | Clipboard          | `Mod+V`           | `spawn noctalia msg panel-toggle clipboard`      | same    |                                      |
| `Mod+Grave`       | Session            | `Mod+Grave`       | `spawn noctalia msg panel-toggle session`        | same    |                                      |
| `Alt+Grave`       | Window switcher    | `Alt+Grave`       | `spawn noctalia msg window-switcher`             | same    |                                      |
| `Mod+Shift+Space` | Bar toggle         | `Mod+Shift+Space` | `spawn noctalia msg bar-toggle`                  | same    | Later moved to `Mod+Space+B`         |
| `Mod+F1`          | Keybind cheatsheet | -                 | -                                                | dropped | Use `Mod+Slash` or `Mod+Shift+Slash` |

### Pointer

| Niri key    | What it did             | Umbriel key | Umbriel action                                         | Status | Note |
| :---------- | :---------------------- | :---------- | :----------------------------------------------------- | :----- | :--- |
| `Mod+J`     | Click a detected target | `Mod+J`     | `spawn wl-kbptr -o modes=floating,click -o mode_floa…` | same   |      |
| `Mod+Alt+J` | Click anywhere (grid)   | `Mod+Alt+J` | `spawn wl-kbptr -o modes=tile,bisect`                  | same   |      |

### Bar

| Niri key      | What it did              | Umbriel key   | Umbriel action                                         | Status | Note |
| :------------ | :----------------------- | :------------ | :----------------------------------------------------- | :----- | :--- |
| `Mod+Shift+A` | Audio                    | `Mod+Shift+A` | `spawn noctalia msg panel-toggle control-center audio` | same   |      |
| `Mod+Shift+I` | Network                  | `Mod+Shift+I` | `spawn noctalia msg panel-toggle control-center netw…` | same   |      |
| `Mod+Shift+B` | Bluetooth                | `Mod+Shift+B` | `spawn noctalia msg panel-toggle control-center blue…` | same   |      |
| `Mod+Shift+P` | Battery and power        | `Mod+Shift+P` | `spawn noctalia msg panel-toggle control-center power` | same   |      |
| `Mod+Shift+D` | Calendar                 | `Mod+Shift+D` | `spawn noctalia msg panel-toggle control-center cale…` | same   |      |
| `Mod+Shift+N` | Notifications            | `Mod+Shift+N` | `spawn noctalia msg panel-toggle control-center noti…` | same   |      |
| `Mod+Shift+E` | Open latest notification | `Mod+Shift+E` | `spawn noctalia msg notification-invoke-latest`        | same   |      |
| `Mod+Alt+X`   | Dismiss notifications    | `Mod+Alt+X`   | `spawn noctalia msg notification-clear-active`         | same   |      |
| `Mod+Shift+T` | Tray drawer              | `Mod+Shift+T` | `spawn noctalia msg panel-toggle tray-drawer`          | same   |      |

### Applications

| Niri key            | What it did                | Umbriel key         | Umbriel action                                          | Status | Note                                                                   |
| :------------------ | :------------------------- | :------------------ | :------------------------------------------------------ | :----- | :--------------------------------------------------------------------- |
| `Mod+Return`        | Terminal                   | `Mod+Return`        | `spawn kitty --single-instance`                         | same   | uwsm-app / niri msg spawn wrappers dropped (Umbriel scopes every spaw… |
| `Mod+Alt+Return`    | Terminal (floating)        | `Mod+Alt+Return`    | `spawn kitty --single-instance --class=dfr.floating.…`  | same   |                                                                        |
| `Mod+Alt+G`         | File manager               | `Mod+Alt+G`         | `spawn thunar`                                          | same   | uwsm-app / niri msg spawn wrappers dropped (Umbriel scopes every spaw… |
| `Mod+Shift+G`       | File manager (floating)    | `Mod+Shift+G`       | `spawn dbus-run-session thunar --name=dfr.floating.t…`  | same   |                                                                        |
| `Mod+G`             | File manager (zoxide)      | `Mod+G`             | `spawn choice=$(zoxide query -l \| noctalia dmenu -p …` | same   | uwsm-app / niri msg spawn wrappers dropped (Umbriel scopes every spaw… |
| `Mod+H`             | Bookmarks panel            | `Mod+H`             | `spawn noctalia msg panel-toggle dunarand/bookmarks:…`  | same   |                                                                        |
| `Mod+Ctrl+P`        | Passwords                  | `Mod+Ctrl+P`        | `spawn dfr-launch-or-focus keepassxc`                   | same   |                                                                        |
| `Mod+B`             | Browser                    | `Mod+B`             | `spawn launch-or-cycle zen:zen-browser`                 | same   |                                                                        |
| `Mod+Alt+B`         | Browser (isolated profile) | `Mod+Alt+B`         | `spawn zen-browser -P ${BROWSER_ISOLATED_PROFILE:-is…`  | same   |                                                                        |
| `Mod+Shift+M`       | Music                      | `Mod+Shift+M`       | `spawn dfr-launch-or-focus-tui kew`                     | same   |                                                                        |
| `Mod+N`             | Notes                      | `Mod+N`             | `spawn noctalia msg panel-toggle noctalia/notes:panel`  | same   |                                                                        |
| `Mod+K`             | Calculator                 | `Mod+K`             | `spawn noctalia msg panel-toggle samuelskovbakke/cal…`  | same   |                                                                        |
| `Ctrl+Shift+Escape` | System health              | `Ctrl+Shift+Escape` | `spawn dfr-launch-or-focus-tui monitor`                 | same   |                                                                        |

### Tools

| Niri key           | What it did                             | Umbriel key        | Umbriel action                                          | Status  | Note                                                                   |
| :----------------- | :-------------------------------------- | :----------------- | :------------------------------------------------------ | :------ | :--------------------------------------------------------------------- |
| `Mod+F4`           | Pick window                             | `Mod+F4`           | `spawn umbriel-window-info`                             | adapted | niri pick-window -> lists windows with their app ids (no interactive … |
| `Mod+P`            | Toggle caffeine                         | `Mod+P`            | `spawn noctalia msg caffeine-toggle`                    | same    |                                                                        |
| `Mod+Semicolon`    | Compose key cheatsheet                  | `Mod+Semicolon`    | `spawn compose-picker`                                  | same    |                                                                        |
| `Mod+I`            | Ask Google AI                           | `Mod+I`            | `spawn sentinel='🔍'; query=$(printf '%s\n' "$sentine…` | same    | uwsm-app / niri msg spawn wrappers dropped (Umbriel scopes every spaw… |
| `Mod+Alt+I`        | Search Google                           | `Mod+Alt+I`        | `spawn sentinel='🔍'; query=$(printf '%s\n' "$sentine…` | same    | uwsm-app / niri msg spawn wrappers dropped (Umbriel scopes every spaw… |
| `Mod+Alt+P`        | Toggle Lid Guard                        | `Mod+Alt+P`        | `spawn noctalia msg plugin 8bury/lid-guard:lid-guard…`  | same    |                                                                        |
| `Ctrl+Grave`       | AI Prompt Bridge: text edit             | `Ctrl+Grave`       | `spawn AIPromptBridge --trigger textedit`               | same    |                                                                        |
| `Ctrl+Shift+Grave` | AI Prompt Bridge: text edit (clipboard) | `Ctrl+Shift+Grave` | `spawn AIPromptBridge --trigger textedit-clipboard`     | same    |                                                                        |
| `Ctrl+Alt+X`       | AI Prompt Bridge: snip                  | `Ctrl+Alt+X`       | `spawn AIPromptBridge --trigger snip`                   | same    |                                                                        |
| `Ctrl+Alt+A`       | AI Prompt Bridge: audio                 | `Ctrl+Alt+A`       | `spawn AIPromptBridge --trigger audio`                  | same    |                                                                        |
| `Mod+Alt+V`        | Type text in clipboard                  | `Mod+Alt+V`        | `spawn autotype -d 3`                                   | same    |                                                                        |
| `Mod+Shift+V`      | Type whatever selected text             | `Mod+Shift+V`      | `spawn autotype -P -d 3`                                | same    |                                                                        |

### Screenshots & Capture

| Niri key           | What it did                            | Umbriel key        | Umbriel action                                         | Status  | Note                                                                  |
| :----------------- | :------------------------------------- | :----------------- | :----------------------------------------------------- | :------ | :-------------------------------------------------------------------- |
| `Print`            | Screenshot (region)                    | `Print`            | `spawn noctalia msg screenshot-region`                 | same    |                                                                       |
| `Mod+Print`        | Save screenshot (region)               | `Mod+Print`        | `spawn noctalia msg screenshot-region --save-to-file…` | same    |                                                                       |
| `Ctrl+Shift+Print` | Screenshot (screen)                    | `Ctrl+Shift+Print` | `spawn noctalia msg screenshot-fullscreen`             | same    |                                                                       |
| `Shift+Print`      | Screenshot (window)                    | `Shift+Print`      | `spawn noctalia msg screenshot-window`                 | adapted | niri's screenshot-window -> Noctalia's screenshot-window              |
| `Ctrl+Print`       | Screenshot and annotate                | `Ctrl+Print`       | `spawn tensaku --capture`                              | same    |                                                                       |
| `Mod+O`            | Annotation tool                        | `Mod+O`            | `spawn wayscriber --active`                            | same    |                                                                       |
| `Mod+Y`            | Cast focused window                    | `Mod+Y`            | `screencast-set-window`                                | adapted | niri set-dynamic-cast-window -> native screencast-set-window          |
| `Mod+M`            | Mirror focused output                  | `Mod+M`            | `spawn output-mirror`                                  | same    |                                                                       |
| `Mod+U`            | Pin to screen (frozen)                 | `Mod+U`            | `spawn pin-to-screen --noctalia`                       | same    |                                                                       |
| `Mod+Alt+U`        | Select region to float / pin to screen | `Mod+Alt+U`        | `spawn pin-to-screen`                                  | same    |                                                                       |
| `Mod+Shift+Print`  | Screenshot: keyboard selection         | `Mod+Shift+Print`  | `spawn noctalia msg screenshot-region --confirm-regi…` | adapted | niri's screenshot UI -> Noctalia region capture with the confirm step |
| `Alt+Print`        | Screen Toolkit                         | `Alt+Print`        | `spawn screen-toolkit`                                 | same    |                                                                       |
| `Mod+Alt+C`        | Open default chat app                  | `Mod+Alt+C`        | `spawn launch-or-cycle zapfast`                        | same    |                                                                       |

### Media & Hardware

| Niri key                 | What it did        | Umbriel key              | Umbriel action                                         | Status  | Note                                                    |
| :----------------------- | :----------------- | :----------------------- | :----------------------------------------------------- | :------ | :------------------------------------------------------ |
| `XF86HangupPhone`        | Previous track     | `XF86HangupPhone`        | `spawn noctalia msg media previous`                    | same    |                                                         |
| `XF86PickupPhone`        | Play / pause track | `XF86PickupPhone`        | `spawn noctalia msg media toggle`                      | same    |                                                         |
| `XF86Favorites`          | Next track         | `XF86Favorites`          | `spawn noctalia msg media next`                        | same    |                                                         |
| `Mod+Shift+H`            | Seek -5 seconds    | `Mod+Shift+H`            | `spawn playerctl position 5-`                          | same    |                                                         |
| `Mod+Shift+L`            | Seek +5 seconds    | `Mod+Shift+L`            | `spawn playerctl position 5+`                          | same    |                                                         |
| `XF86AudioRaiseVolume`   | Volume up          | `XF86AudioRaiseVolume`   | `spawn noctalia msg volume-up`                         | adapted | allow_when_locked added (Umbriel's recommended setting) |
| `XF86AudioLowerVolume`   | Volume down        | `XF86AudioLowerVolume`   | `spawn noctalia msg volume-down`                       | adapted | allow_when_locked added (Umbriel's recommended setting) |
| `XF86AudioMute`          | Volume mute        | `XF86AudioMute`          | `spawn noctalia msg volume-mute`                       | adapted | allow_when_locked added (Umbriel's recommended setting) |
| `XF86AudioMicMute`       | Mic mute           | `XF86AudioMicMute`       | `spawn noctalia msg mic-mute`                          | adapted | allow_when_locked added (Umbriel's recommended setting) |
| `XF86MonBrightnessUp`    | Brightness up      | `XF86MonBrightnessUp`    | `spawn noctalia msg brightness-up`                     | adapted | allow_when_locked added (Umbriel's recommended setting) |
| `XF86MonBrightnessDown`  | Brightness down    | `XF86MonBrightnessDown`  | `spawn noctalia msg brightness-down`                   | adapted | allow_when_locked added (Umbriel's recommended setting) |
| `XF86NotificationCenter` | Toggle touchpad    | `XF86NotificationCenter` | `spawn toggle-umbriel-touchpad toggle`                 | adapted | toggle-niri-touchpad -> toggle-umbriel-touchpad         |
| `XF86Display`            | Display settings   | `XF86Display`            | `spawn noctalia msg panel-toggle control-center moni…` | same    |                                                         |

### Wallpaper

| Niri key                   | What it did                             | Umbriel key                | Umbriel action                                         | Status | Note |
| :------------------------- | :-------------------------------------- | :------------------------- | :----------------------------------------------------- | :----- | :--- |
| `Mod+BackSlash`            | Wallpaper: next                         | `Mod+BackSlash`            | `spawn noctalia msg plugin zaxx-q/drift:service all …` | same   |      |
| `Mod+Shift+BackSlash`      | Wallpaper: previous                     | `Mod+Shift+BackSlash`      | `spawn noctalia msg plugin zaxx-q/drift:service all …` | same   |      |
| `Mod+Ctrl+BackSlash`       | Wallpaper: favorite                     | `Mod+Ctrl+BackSlash`       | `spawn noctalia msg plugin zaxx-q/drift:service all …` | same   |      |
| `Mod+Ctrl+Shift+BackSlash` | Wallpaper: never show again             | `Mod+Ctrl+Shift+BackSlash` | `spawn noctalia msg plugin zaxx-q/drift:service all …` | same   |      |
| `Mod+Alt+BackSlash`        | Wallpaper: browse favorites and history | `Mod+Alt+BackSlash`        | `spawn noctalia msg panel-toggle zaxx-q/drift:browser` | same   |      |
| `Mod+Alt+Shift+BackSlash`  | Wallpaper: open on Wallhaven            | `Mod+Alt+Shift+BackSlash`  | `spawn noctalia msg plugin zaxx-q/drift:service all …` | same   |      |

### System

| Niri key           | What it did                                  | Umbriel key        | Umbriel action                            | Status  | Note                                                               |
| :----------------- | :------------------------------------------- | :----------------- | :---------------------------------------- | :------ | :----------------------------------------------------------------- |
| `Mod+L`            | Lock screen                                  | `Mod+L`            | `spawn noctalia msg session lock`         | same    |                                                                    |
| `Mod+Alt+L`        | Power off monitors                           | `Mod+Alt+L`        | `dpms-off`                                | same    |                                                                    |
| `Mod+Ctrl+Shift+Q` | Exit niri session                            | `Mod+Ctrl+Shift+Q` | `session-quit`                            | adapted | uwsm stop -> session-quit (asks for confirmation, Umbriel default) |
| `Mod+Escape`       | Toggle shortcuts inhibitor (escape hatch)    | `Mod+Escape`       | `shortcuts-inhibit-toggle`                | same    |                                                                    |
| `Mod+F12`          | High-performance gaming and rendering profi… | `Mod+F12`          | `spawn umbriel-mode performance --toggle` | adapted | Standalone desktop preset                                          |

### Windows

| Niri key      | What it did                                 | Umbriel key   | Umbriel action                      | Status  | Note                                      |
| :------------ | :------------------------------------------ | :------------ | :---------------------------------- | :------ | :---------------------------------------- |
| `Mod+X`       | Close window                                | `Mod+X`       | `window-close`                      | same    |                                           |
| `Mod+Z`       | Toggle floating window                      | `Mod+Z`       | `window-toggle-floating`            | same    |                                           |
| `Mod+T`       | Switch focus between floating and tiling    | `Mod+T`       | `window-focus-switch-floating`      | same    |                                           |
| `Mod+Alt+T`   | Toggle tabbed column                        | `Mod+Alt+T`   | `column-toggle-tabbed`              | same    |                                           |
| `Mod+F`       | Maximize column                             | `Mod+F`       | `window-toggle-maximize`            | same    |                                           |
| `Mod+Alt+F`   | Full screen window                          | `Mod+Alt+F`   | `window-toggle-fullscreen`          | same    |                                           |
| `Mod+Shift+F` | Windowed (fake/detached) fullscreen         | `Mod+Shift+F` | `window-toggle-windowed-fullscreen` | same    |                                           |
| `Mod+Alt+O`   | Toggle focused window glass/readability     | -             | -                                   | dropped | no per-window rule toggle in Umbriel      |
| `Mod+Shift+O` | Toggle all window glass styling             | `Mod+Shift+O` | `spawn toggle-umbriel-glass`        | adapted | toggle-niri-glass -> toggle-umbriel-glass |
| `Mod+Alt+Z`   | Toggle zero gaps and borders (flush layout) | `Mod+Alt+Z`   | `spawn toggle-umbriel-gaps`         | adapted | toggle-niri-gaps -> toggle-umbriel-gaps   |

### Layout

| Niri key           | What it did                         | Umbriel key        | Umbriel action                        | Status  | Note                                                                   |
| :----------------- | :---------------------------------- | :----------------- | :------------------------------------ | :------ | :--------------------------------------------------------------------- |
| `Mod+C`            | Center column                       | `Mod+C`            | `column-center`                       | same    |                                                                        |
| `Mod+Shift+C`      | Center all visible columns          | `Mod+Shift+C`      | `window-center`                       | adapted | approximate: niri's center-visible-columns has no equivalent; this ce… |
| `Mod+BracketLeft`  | Consume / expel window to the left  | `Mod+BracketLeft`  | `window-consume-or-expel-left`        | same    |                                                                        |
| `Mod+BracketRight` | Consume / expel window to the right | `Mod+BracketRight` | `window-consume-or-expel-right`       | same    |                                                                        |
| `Mod+Comma`        | Consume window into column          | `Mod+Comma`        | `window-consume-from-right`           | adapted | pulls the right neighbour into this column, like niri                  |
| `Mod+Period`       | Expel window from column            | `Mod+Period`       | `window-consume-or-expel-right`       | adapted | approximate: Umbriel has no pure 'expel'; on a one-window column this… |
| `Mod+R`            | Cycle preset widths                 | `Mod+R`            | `window-cycle-primary-extent`         | same    |                                                                        |
| `Mod+Alt+R`        | Cycle preset heights                | `Mod+Alt+R`        | `window-cycle-secondary-extent`       | same    |                                                                        |
| `Mod+Shift+R`      | Reset window height                 | `Mod+Shift+R`      | `window-cycle-secondary-extent-back`  | adapted | approximate: Umbriel has no reset-height; this steps the height prese… |
| `Mod+Equal`        | Increase column width               | `Mod+Equal`        | `window-modify-primary-extent +0.1`   | same    |                                                                        |
| `Mod+Minus`        | Decrease column width               | `Mod+Minus`        | `window-modify-primary-extent -0.1`   | same    |                                                                        |
| `Mod+Alt+Equal`    | Increase window height              | `Mod+Alt+Equal`    | `window-modify-secondary-extent +0.1` | same    |                                                                        |
| `Mod+Alt+Minus`    | Decrease window height              | `Mod+Alt+Minus`    | `window-modify-secondary-extent -0.1` | same    |                                                                        |

### Focus

| Niri key    | What it did                      | Umbriel key | Umbriel action                   | Status  | Note                              |
| :---------- | :------------------------------- | :---------- | :------------------------------- | :------ | :-------------------------------- |
| `Mod+Slash` | Search keyboard shortcuts        | `Mod+Slash` | `spawn umbriel-keybinds`         | adapted | niri-keybinds -> umbriel-keybinds |
| `Mod+Tab`   | Toggle overview (4-finger swipe) | `Mod+Tab`   | `overview-toggle`                | same    |                                   |
| `Mod+A`     | Focus column left (or monitor)   | `Mod+A`     | `window-focus-or-output-left`    | same    |                                   |
| `Mod+D`     | Focus column right (or monitor)  | `Mod+D`     | `window-focus-or-output-right`   | same    |                                   |
| `Mod+W`     | Focus window up (or workspace)   | `Mod+W`     | `window-focus-or-workspace-up`   | same    |                                   |
| `Mod+S`     | Focus window down (or workspace) | `Mod+S`     | `window-focus-or-workspace-down` | same    |                                   |
| `Mod+Q`     | Focus first column               | `Mod+Q`     | `column-focus-first`             | same    |                                   |
| `Mod+E`     | Focus last column                | `Mod+E`     | `column-focus-last`              | same    |                                   |

### Move

| Niri key    | What it did                        | Umbriel key | Umbriel action                  | Status | Note |
| :---------- | :--------------------------------- | :---------- | :------------------------------ | :----- | :--- |
| `Mod+Alt+A` | Move column left (or to monitor)   | `Mod+Alt+A` | `window-move-or-output-left`    | same   |      |
| `Mod+Alt+D` | Move column right (or to monitor)  | `Mod+Alt+D` | `window-move-or-output-right`   | same   |      |
| `Mod+Alt+W` | Move window up (or to workspace)   | `Mod+Alt+W` | `window-move-or-workspace-up`   | same   |      |
| `Mod+Alt+S` | Move window down (or to workspace) | `Mod+Alt+S` | `window-move-or-workspace-down` | same   |      |
| `Mod+Alt+Q` | Move column to first               | `Mod+Alt+Q` | `column-move-to-first`          | same   |      |
| `Mod+Alt+E` | Move column to last                | `Mod+Alt+E` | `column-move-to-last`           | same   |      |

### Scroll Wheel

| Niri key                        | What it did                       | Umbriel key               | Umbriel action                      | Status | Note              |
| :------------------------------ | :-------------------------------- | :------------------------ | :---------------------------------- | :----- | :---------------- |
| `Mod+WheelScrollDown`           | Focus column right                | `Mod+WheelDown`           | `window-focus-or-output-right`      | same   | wheel key renamed |
| `Mod+WheelScrollUp`             | Focus column left                 | `Mod+WheelUp`             | `window-focus-or-output-left`       | same   | wheel key renamed |
| `Mod+WheelScrollRight`          | Focus column right                | `Mod+WheelRight`          | `window-focus-or-output-right`      | same   | wheel key renamed |
| `Mod+WheelScrollLeft`           | Focus column left                 | `Mod+WheelLeft`           | `window-focus-or-output-left`       | same   | wheel key renamed |
| `Mod+Alt+WheelScrollDown`       | Move column right                 | `Mod+Alt+WheelDown`       | `column-move-right`                 | same   | wheel key renamed |
| `Mod+Alt+WheelScrollUp`         | Move column left                  | `Mod+Alt+WheelUp`         | `column-move-left`                  | same   | wheel key renamed |
| `Mod+Alt+WheelScrollRight`      | Move column right                 | `Mod+Alt+WheelRight`      | `column-move-right`                 | same   | wheel key renamed |
| `Mod+Alt+WheelScrollLeft`       | Move column left                  | `Mod+Alt+WheelLeft`       | `column-move-left`                  | same   | wheel key renamed |
| `Mod+Shift+WheelScrollDown`     | Focus next workspace              | `Mod+Shift+WheelDown`     | `workspace-next`                    | same   | wheel key renamed |
| `Mod+Shift+WheelScrollUp`       | Focus previous workspace          | `Mod+Shift+WheelUp`       | `workspace-previous`                | same   | wheel key renamed |
| `Mod+Shift+Alt+WheelScrollDown` | Move column to next workspace     | `Mod+Shift+Alt+WheelDown` | `column-move-to-workspace-next`     | same   | wheel key renamed |
| `Mod+Shift+Alt+WheelScrollUp`   | Move column to previous workspace | `Mod+Shift+Alt+WheelUp`   | `column-move-to-workspace-previous` | same   | wheel key renamed |

### Monitors

| Niri key           | What it did                    | Umbriel key        | Umbriel action                          | Status | Note |
| :----------------- | :----------------------------- | :----------------- | :-------------------------------------- | :----- | :--- |
| `Mod+Ctrl+A`       | Focus left monitor             | `Mod+Ctrl+A`       | `output-focus-left`                     | same   |      |
| `Mod+Ctrl+S`       | Focus lower monitor            | `Mod+Ctrl+S`       | `output-focus-down`                     | same   |      |
| `Mod+Ctrl+W`       | Focus upper monitor            | `Mod+Ctrl+W`       | `output-focus-up`                       | same   |      |
| `Mod+Ctrl+D`       | Focus right monitor            | `Mod+Ctrl+D`       | `output-focus-right`                    | same   |      |
| `Mod+Ctrl+Alt+A`   | Move column to left monitor    | `Mod+Ctrl+Alt+A`   | `column-move-to-output-left`            | same   |      |
| `Mod+Ctrl+Alt+S`   | Move column to lower monitor   | `Mod+Ctrl+Alt+S`   | `column-move-to-output-down`            | same   |      |
| `Mod+Ctrl+Alt+W`   | Move column to upper monitor   | `Mod+Ctrl+Alt+W`   | `column-move-to-output-up`              | same   |      |
| `Mod+Ctrl+Alt+D`   | Move column to right monitor   | `Mod+Ctrl+Alt+D`   | `column-move-to-output-right`           | same   |      |
| `Mod+Shift+Equal`  | Increase focused monitor scale | `Mod+Shift+Equal`  | `spawn output-scale +`                  | same   |      |
| `Mod+Shift+Minus`  | Decrease focused monitor scale | `Mod+Shift+Minus`  | `spawn output-scale -`                  | same   |      |
| `Mod+Ctrl+M`       | Toggle output mouse hard lock  | `Mod+Ctrl+M`       | `spawn output-toggle-mouse-lock`        | same   |      |
| `Mod+Ctrl+Shift+M` | Toggle output mouse soft lock  | `Mod+Ctrl+Shift+M` | `spawn output-toggle-mouse-lock --soft` | same   |      |

### Workspaces

| Niri key              | What it did                        | Umbriel key           | Umbriel action                      | Status | Note |
| :-------------------- | :--------------------------------- | :-------------------- | :---------------------------------- | :----- | :--- |
| `Mod+Shift+S`         | Focus next workspace               | `Mod+Shift+S`         | `workspace-next`                    | same   |      |
| `Mod+Shift+W`         | Focus previous workspace           | `Mod+Shift+W`         | `workspace-previous`                | same   |      |
| `Mod+Shift+Down`      | Focus next workspace               | `Mod+Shift+Down`      | `workspace-next`                    | same   |      |
| `Mod+Shift+Up`        | Focus previous workspace           | `Mod+Shift+Up`        | `workspace-previous`                | same   |      |
| `Mod+Page_Down`       | Focus next workspace               | `Mod+Page_Down`       | `workspace-next`                    | same   |      |
| `Mod+Page_Up`         | Focus previous workspace           | `Mod+Page_Up`         | `workspace-previous`                | same   |      |
| `Mod+Shift+Alt+S`     | Move column to next workspace      | `Mod+Shift+Alt+S`     | `column-move-to-workspace-next`     | same   |      |
| `Mod+Shift+Alt+W`     | Move column to previous workspace  | `Mod+Shift+Alt+W`     | `column-move-to-workspace-previous` | same   |      |
| `Mod+Shift+Alt+Down`  | Move column to next workspace      | `Mod+Shift+Alt+Down`  | `column-move-to-workspace-next`     | same   |      |
| `Mod+Shift+Alt+Up`    | Move column to previous workspace  | `Mod+Shift+Alt+Up`    | `column-move-to-workspace-previous` | same   |      |
| `Mod+Alt+Page_Down`   | Move column to next workspace      | `Mod+Alt+Page_Down`   | `column-move-to-workspace-next`     | same   |      |
| `Mod+Alt+Page_Up`     | Move column to previous workspace  | `Mod+Alt+Page_Up`     | `column-move-to-workspace-previous` | same   |      |
| `Mod+Shift+Page_Down` | Move workspace down                | `Mod+Shift+Page_Down` | `workspace-move-down`               | same   |      |
| `Mod+Shift+Page_Up`   | Move workspace up                  | `Mod+Shift+Page_Up`   | `workspace-move-up`                 | same   |      |
| `Mod+Ctrl+Page_Down`  | Move workspace to previous monitor | `Mod+Ctrl+Page_Down`  | `workspace-move-to-output-previous` | same   |      |
| `Mod+Ctrl+Page_Up`    | Move workspace to next monitor     | `Mod+Ctrl+Page_Up`    | `workspace-move-to-output-next`     | same   |      |

### Workspace Numbers

| Niri key    | What it did                | Umbriel key | Umbriel action                       | Status | Note |
| :---------- | :------------------------- | :---------- | :----------------------------------- | :----- | :--- |
| `Mod+1`     | Focus workspace 1          | `Mod+1`     | `workspace-switch --index 1`         | same   |      |
| `Mod+2`     | Focus workspace 2          | `Mod+2`     | `workspace-switch --index 2`         | same   |      |
| `Mod+3`     | Focus workspace 3          | `Mod+3`     | `workspace-switch --index 3`         | same   |      |
| `Mod+4`     | Focus workspace 4          | `Mod+4`     | `workspace-switch --index 4`         | same   |      |
| `Mod+5`     | Focus workspace 5          | `Mod+5`     | `workspace-switch --index 5`         | same   |      |
| `Mod+6`     | Focus workspace 6          | `Mod+6`     | `workspace-switch --index 6`         | same   |      |
| `Mod+7`     | Focus workspace 7          | `Mod+7`     | `workspace-switch --index 7`         | same   |      |
| `Mod+8`     | Focus workspace 8          | `Mod+8`     | `workspace-switch --index 8`         | same   |      |
| `Mod+9`     | Focus workspace 9          | `Mod+9`     | `workspace-switch --index 9`         | same   |      |
| `Mod+Alt+1` | Move column to workspace 1 | `Mod+Alt+1` | `column-move-to-workspace --index 1` | same   |      |
| `Mod+Alt+2` | Move column to workspace 2 | `Mod+Alt+2` | `column-move-to-workspace --index 2` | same   |      |
| `Mod+Alt+3` | Move column to workspace 3 | `Mod+Alt+3` | `column-move-to-workspace --index 3` | same   |      |
| `Mod+Alt+4` | Move column to workspace 4 | `Mod+Alt+4` | `column-move-to-workspace --index 4` | same   |      |
| `Mod+Alt+5` | Move column to workspace 5 | `Mod+Alt+5` | `column-move-to-workspace --index 5` | same   |      |
| `Mod+Alt+6` | Move column to workspace 6 | `Mod+Alt+6` | `column-move-to-workspace --index 6` | same   |      |
| `Mod+Alt+7` | Move column to workspace 7 | `Mod+Alt+7` | `column-move-to-workspace --index 7` | same   |      |
| `Mod+Alt+8` | Move column to workspace 8 | `Mod+Alt+8` | `column-move-to-workspace --index 8` | same   |      |
| `Mod+Alt+9` | Move column to workspace 9 | `Mod+Alt+9` | `column-move-to-workspace --index 9` | same   |      |
