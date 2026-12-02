---
name: sync-dotfriedrice
description: Review and selectively adapt new commits from nickjj/dotfriedrice (nickjj/master) into this chezmoi repo. Use when checking for upstream dotfriedrice updates, syncing with nickjj, or advancing the upstream sync watermark.
---

# Sync `nickjj/dotfriedrice`

Adapt applicable upstream changes from `nickjj/master` into `home/` without pulling `nickjj` commit history into `origin`.

## Steps

1. **Fetch and list new upstream commits**:
   Run `./run upstream:diff`. If there are no commits after the watermark in `_docs/upstream-sync.md`, stop and report up to date.

2. **Triage against local stack**:
   Read `_docs/upstream-sync.md` for permanent skips, then inspect each new commit (`git show <sha>`). Group commits into:
   - **Integrate** — applicable fixes, scripts, packages, or configs.
   - **Already present / superseded** — already ported or replaced locally.
   - **Skip** — matches permanent skips or non-applicable tooling.
     Present the grouped summary and wait for user confirmation before editing files.

3. **Adapt confirmed changes into `home/`**:
   Map upstream paths to this chezmoi repo (`AGENTS.md` has the layout and cross-file rules):
   - `~` targets live under `home/` with chezmoi prefixes (`dot_`, `executable_`, `private_`, `.tmpl`).
   - GUI-only scripts added under `home/dot_local/bin/` also belong in the `{{ if not .gui }}` section of `home/.chezmoiignore`.
   - New packages go into `home/.chezmoidata/packages.yaml` and `_docs/packages.md`.
   - System files outside `~` go under `home/.system/` via `./run sys:add` or `home/.chezmoitemplates/system-files`.
   - Replace `walker --dmenu` prompts with `noctalia dmenu --prompt`.
   - For files in `home/.chezmoidata/keep.yaml`, edit the hidden base file rather than the `modify_` template.

4. **Verify**:
   Run `./run ci:test` and `chezmoi diff --no-pager` (plus tool-specific checks like `niri validate` when touching `private_config.kdl`). Every modified target must render cleanly and pass CI before finishing.

5. **Advance watermark**:
   Run `./run upstream:mark` once the reviewed commits are processed (pass a specific SHA if stopping before `nickjj/master`), so `_docs/upstream-sync.md` tracks the new baseline.
