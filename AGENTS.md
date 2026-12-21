# AGENTS.md

Chezmoi-managed dotfiles and machine bootstrap for Fedora, Arch, Debian, and macOS.
Full human docs live in `README.md`; read only the sections and files your task touches.

## Core Model

- **Source root**: `.chezmoiroot` is `home/`. Targets in `~` map under `home/` (`~/.config/foo` → `home/dot_config/foo`).
- **Real files in `~`**: `chezmoi apply` copies files rather than symlinking into the repo (except `symlink_*.tmpl`). Repo-only docs/tools belong at repo root (e.g. `_docs/`, `run`) or inside dot-dirs ignored by chezmoi (`home/.system/`) so `chezmoi apply` never deploys them to `~`.
- **Public repo**: Keep secrets and runtime state out of `home/` via `home/.chezmoiignore` (section 3) and `.gitignore`.

## Navigation

| Task                                                | Read first                                                          |
| :-------------------------------------------------- | :------------------------------------------------------------------ |
| Workflow, chezmoi prefixes, troubleshooting         | `README.md` (`#how-it-fits-together`, `#day-to-day-workflow`)       |
| Packages per distro (`<list>`, `_extras`, `_skip`)  | `home/.chezmoidata/packages.yaml`, `_docs/packages.md`              |
| Mise tools, fonts, services, XDG dirs, target skips | `home/.chezmoidata/system.yaml`, `home/.chezmoidata/defaults.yaml`  |
| Machine detection, hooks, `[diff]`/`[merge]` config | `home/.chezmoi.toml.tmpl`                                           |
| Install/setup scripts & shared shell helpers        | `home/.chezmoiscripts/`, `home/.chezmoitemplates/prelude`           |
| Ignored targets, GUI-only filter, runtime secrets   | `home/.chezmoiignore`                                               |
| Upstream git repos, archives, shaders, scripts      | `home/.chezmoiexternal.toml.tmpl`                                   |
| Umbriel session, bindings and window rules          | `home/dot_config/umbriel/conf.d/`, `_docs/umbriel-migration.md`     |
| Noctalia defaults, GUI sync and private settings    | [Backup and sync](README.md#noctalia-defaults-and-gui-overrides)    |
| App rewrites (`pi`, `xarchiver`, `fsearch`, OBS)    | `home/.chezmoidata/keep.yaml`, `home/.chezmoitemplates/modify-keep` |
| Root-owned files outside `~` (`/etc`, `/usr/share`) | `home/.chezmoitemplates/system-files`, `home/.system/`              |
| Repo tasks, linting, formatting, `sys:*` helpers    | `run`, `.github/workflows/ci.yml`                                   |

## Cross-File Couplings & Gotchas

- **Noctalia**: Unmanaged `~/.local/state/noctalia/settings.toml` overrides the defaults in `~/.config/noctalia/`. Sync only reviewed portable keys to `home/dot_config/noctalia/` and keep private settings encrypted. Never import or log the GUI file or a merged export: even `--credentials omit` can expose passwords and API keys.
- **App-rewritten configs (`keep.yaml`)**: Edit the hidden base file next to the `modify_` file (e.g. `home/dot_pi/agent/.settings.json`, `home/dot_config/fsearch/.fsearch.conf`), not the `modify_` template. Use `chezmoi re-add` to pull changes from `~`; `home/.system/keep-readd.sh` preserves machine-local regexes and blocks `chezmoi add` from overwriting the `modify_` file.
- **Externals ↔ `.chezmoiignore`**: Any target added to `home/.chezmoiexternal.toml.tmpl` must also be listed in section 4 (`{{ if eq .chezmoi.command "add" }}`) of `home/.chezmoiignore`. Putting externals outside that `if` stops `chezmoi apply` from deploying them; omitting them lets `chezmoi add <dir>` copy fetched third-party files into the repo.
- **System files outside `~`**: Add new `/etc` or `/usr/share` files with `./run sys:add [--scope <scope>] <abs-path>` (scopes: `all`, `gui`, `<distro>`, `<distro>-gui`), or add conditional rules to `home/.chezmoitemplates/system-files`. Compare with `./run sys:diff`.
- **Per-machine overrides**: Put machine-specific settings in `~/.config/chezmoi/chezmoi.toml` under `[data]` (lists replace, not merge). `chezmoi init` rewrites everything outside `[data]` from `home/.chezmoi.toml.tmpl`.
- **Encrypted targets (`age` + `secrets`)**: Encrypted files (`encrypted_*.age`) and `home/.system/secrets/` require `secrets = true` in `chezmoi.toml` (which emits `encryption = "age"` and `[age]`) and `~/.config/chezmoi/key.txt` (decrypted from `home/.system/key.txt.age` by `run_onchange_before_01-decrypt-age-key.sh.tmpl`). Every encrypted target must also be listed **both** without `.age` and with `.age` inside `{{ if not .secrets }}` in `home/.chezmoiignore`, otherwise `chezmoi diff` fails on machines or CI profiles where `secrets` is `false`. `home/.system/sync-encrypted-ignore.sh` (run via `hooks.add.post` / `hooks.chattr.post`) updates that block automatically, and `./run chezmoi:check` enforces it.
- **Templates vs plain configs**: Keep app configs out of `.tmpl` when an app or `chezmoi re-add` edits them (`re-add` skips templates; templates use `chezmoi merge <target>`).

## Verification

Run from repo root:

- `./run chezmoi:check` — renders `.tmpl` shell scripts across 7 profiles (`bash -n` + `shellcheck`) and verifies `.chezmoiexternal.toml.tmpl` ↔ `.chezmoiignore` sync and `keep.yaml` invariants.
- `./run ci:test` — full CI suite (`lint`, `format --check --diff`, `chezmoi:check`); skips `ruff` unless Python files exist.
- `chezmoi diff --no-pager` / `chezmoi status` — inspect resulting home and `/etc` state (`home/.system/system-diff.sh` hook).
- `chezmoi cat <target>` — inspect rendered template output without applying.
