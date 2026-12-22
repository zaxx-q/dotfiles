# Umbriel benchmark harness

Reconstructed from the December 21, 2026 run and extended to test animations.
No agent history, network access, Python packages or dotfiles checkout needed.
Use as an ordinary user on Linux with Umbriel 1.1.0 and AMDGPU.

## Quick start

From the dotfiles repository root:

```bash
cd _benchmarks/umbriel
python3 bench.py smoke --config "$HOME/.config/umbriel/config.toml" --out "$HOME/downloads/umbriel-smoke"
```

Allow ~10 seconds. Check the printed results directory for `summary.csv` and
`baseline.json`. The smoke test runs one baseline only, not a ranking.

```bash
# December-style comparison, ~7–10 minutes. Allow a 900+ second command timeout.
python3 bench.py full --out results-reference

# A shorter A/B on the installed config (same test scene, your shaders).
python3 bench.py fresh --config "$HOME/.config/umbriel/config.toml" \
  --rounds 3 --variants current pulse cursor-off no-blur --out results-local

# Or measure only the decay and hot corner behavior.
python3 bench.py follow --out results-decay
```

Each output directory must be new. If omitted, the name is timestamped.
Do not run two benchmarks at once: they share the GPU. Plug in the laptop,
keep power settings consistent and avoid screen capture, games, or changing
the config during a run. Use Ctrl+C to stop. Partial samples are flushed
after each completed variant. A failure should be investigated, not counted as zero.

## Requirements and isolation

- Fedora packages: `umbriel` (including its stock effects), `python3`, `gcc`,
  `pkgconf-pkg-config`, `wayland-devel`, `wayland-protocols-devel`, `unzip`.
  Verify `cc`, `pkg-config`, `wayland-scanner` and `/usr/bin/umbriel` exist.
- Requires a readable/writable AMD render node (default `/dev/dri/renderD128`;
  use `--device /dev/dri/renderD129` if appropriate), amdgpu DRM fdinfo counters,
  readable per-thread schedstat and smaps_rollup, and executable temporary storage in /tmp.
  The counter reader is AMD-specific; do not interpret this as portable to Intel/NVIDIA.
- The runner compiles the Wayland client into a private temporary directory.
  It launches a headless Umbriel with its own HOME, runtime directory, display,
  IPC socket, no host DBus address, no Xwayland and an empty autostart list.
  Commands and virtual pointer events target that instance only. No host reset,
  relogin, or config edits are required. The GPU is real, not emulated.
- Default `reference.toml` reproduces the relevant settings from the original
  migration (dotfiles revision 99e9f78), not a full personal config snapshot.
  It uses the installed stock effects and omits private settings, keybinds and
  Noctalia theme colors. `--config` uses another profile instead. Only load trusted
  configs: session isolation is not a security sandbox. Tilde paths resolve under
  the temporary HOME; prefer absolute or config-relative includes.
- The newer local config has custom shaders and side struts. Its focused window
  may be 880px wide vs 944px in the reference. Check `geometry` in the JSONL.
  Compare variants within one profile. To isolate a new shader, use two copies
  of the same profile with only that shader changed. Record the config revision
  and shader versions: preset names alone do not identify shader contents.

## Animation suite

Use the installed dotfiles. The historical reference lacks the six presets.
The runner writes its own preset selector in a temporary profile, leaving
your current selection alone.

```bash
python3 bench.py animations --config "$HOME/.config/umbriel/config.toml" \
  --rounds 5 --out "$HOME/downloads/umbriel-animations-$(date +%Y%m%d-%H%M%S)"
```

Allow about 14 minutes for five rounds. This suite is separate from `full`.
Each round shuffles seven preset cases and five drag-only cases (seed 4917).
Every case uses a fresh headless compositor. The runner checks animation and
drag tuning values via private IPC against the current preset mapping in
`PRESETS`. The published results predate the new drag defaults and Stock
preset. Their “original” is now Cinematic; their drag-only “stock” is now
called “elastic” to distinguish it from the unmodified Stock preset.

- **Presets:** Off, Smooth, Snappy, Minimal, Bouncy, Cinematic and Stock. Warm up one
  cycle, then time opening and closing a 720×480 translucent floating window,
  switching to empty workspace 2 and returning to workspace 1. Each action
  gets 0.8 s to settle. Check the window and workspace via IPC. Then run a drag.
- **Drag only:** compare rigid, stock elastic and three test tunings in
  `DRAGS` on the same Smooth base. The client opens the float, presses the
  virtual pointer at the centre and requests `xdg_toplevel.move` with the
  button serial. Send 264 figure-eight motions over 2.2 s, release, sample
  40 × 100 ms, then verify the float moved at least 250 px to the right.
- **Output:** `summary.csv` gives per-phase medians, including CPU and GPU
  milliseconds of work (not latency), end-of-phase memory and the end of
  the last release interval with ≥1% GPU time. `samples.jsonl` includes the
  40 GPU percentages in `release.gpu_bins`. Check for sustained activity at
  the 4 s cutoff before interpreting settling times.

[Results and tuning values](../../_docs/umbriel-animation-results.md)

## Effects suites

`scene.c` creates a patterned wallpaper, a simulated 40%-opaque 34px
Noctalia bar, an opaque tile and a focused translucent tile. These are not
the actual Noctalia shell or Kitty. The test output is 1920×1080 at 60 Hz.
The client alternates prebuilt shared-memory buffers on the focused window
at 30 updates/s and independently moves a virtual pointer at 120 updates/s
along a repeatable curved path inside that tile. These are requested updates,
not measured presentation FPS.

- **fresh**: three shuffled rounds by default, new compositor per variant.
  After startup and settling: 1.2s early idle, 0.4s redraw warm-up, 1.7s
  measured redraw, 0.5s motion warm-up, 2s measured motion. Early idle may
  include a fading effect. Select variants with `--variants` and repetitions
  with `--rounds`. Seed 4917.
- **follow**: one stop-and-wait trace each for current, trail-path, glow,
  pulse, cursor-off. Move for 1.4s, sample for 7s after stopping. Two more
  traces move to (1,1) for 1.2s, then stay still for 1.5s with and without
  the hot corner. The overview transition is not the cost of waiting for input.
- **full**: 33 fresh measurements, 7 follow-up traces, then 24 runtime
  comparisons in one compositor. The six `REPEAT` variants run in four
  shuffled rounds (seeds 555–558). Allow 0.45s after each change, then
  0.3s + 1.5s redraw and 0.4s + 1.6s motion (warm-up + measurement).
  Expect 64 JSONL records, but only 57 comparisons in 11 CSV rows. Follow-up
  traces do not enter the medians. The optional real desktop monitoring
  from the original report is not part of this isolated suite.

### Variants

`current` means the selected profile unchanged apart from session isolation.
The reference uses the short trail, radius-3 optimized blur, shadows, and
a 500ms top-left overview corner. `cursor-off`, `no-corner`, `no-blur` and
`no-shadow` disable the corresponding setting. `live-blur` disables blur
optimization. `trail-path` and `glow` replace the cursor preset. `pulse`
selects the focused border, `scanlines` the focused window effect, and
`vignette` the screen effect without actually sharing the screen. Other
settings are retained. Verify that the selected baseline does not already
apply the tested change.

To add a case, edit `SETTINGS` in `bench.py` with a new (TOML key, value)
pair, or add a preset name with value None and its target slot in `SLOTS`.
Ensure that preset is included by the selected profile. Start with
`python3 bench.py fresh --rounds 1 --variants current YOUR_CASE`.
Keep `REPEAT` limited to cases supported by runtime overrides.

## Reading the artifacts

- Effects suites’ `summary.csv`: per-variant medians. CPU and GPU use all fresh and runtime
  comparisons. Memory uses only the end of motion in fresh processes.
  `follow` writes no summary. `historical-summary.csv` is the prior report's
  reconstructed medians for context, not expected pass/fail thresholds.
- `samples.jsonl`: one object per case with stage, key, zero-based round,
  geometry and workload objects. `seconds` is elapsed monotonic time.
  `events`, where present, counts client loop iterations (not frames; idle is a timer).
  `cpu` = thread scheduler runtime as % of one logical CPU; `gpu` = AMD
  graphics-engine time as % of elapsed time, deduplicated by DRM client ID.
  Both measure the compositor, not total system utilization or the test client.
  A temporary GPU counter dip retains the prior reading per the
  [kernel accounting rules](https://docs.kernel.org/gpu/drm-usage-stats.html).
  `alloc` = rendering client's DRM total VRAM + GTT; `pss`, `rss`, `anon`
  = process PSS, RSS, anonymous PSS, all in MiB. Do not add GPU allocation
  and RAM figures together on an integrated GPU.
- `run.json`, `baseline.json` (when current runs), `compositor.log`: environment,
  active baseline settings, renderer and startup diagnostics. Check
  `rg 'GL renderer:' results-reference/compositor.log | head -1`.
  Review logs for personal paths before sharing.
- Compare like workloads and report spread from the raw samples. Shared GPU
  activity, clocks, temperature, allocator state and kernel versions can move
  the results. Headless rendering cannot reproduce physical direct scanout,
  hardware cursor planes or energy consumption. No watts or battery-life
  claims can be inferred directly.

Source: the C workload and Python measurement logic were recovered from the
conversation and repackaged, not restored byte-for-byte. The original raw
samples are unavailable. The two XML files are from swaywm/wlr-protocols,
unstable/wlr-{virtual-pointer,layer-shell}-unstable-v1.xml, with their licenses
included. XDG shell XML comes from the installed wayland-protocols package.
