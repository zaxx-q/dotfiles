# Umbriel animation benchmark

**23 December 2026 · Umbriel 1.1.0 · Fedora 45 · Radeon Vega (Renoir) · 1080p/60 Hz**

**For elastic dragging, try Silky first.** It used about as much GPU time as stock
elastic while moving, but stopped drawing much sooner after release. Rigid dragging
still does the least work. None of the options kept drawing indefinitely.

[All medians (CSV)](umbriel-animation-results.csv) · [Run the harness](../_benchmarks/umbriel/README.md#animation-suite) · [Earlier effects benchmark](umbriel-benchmark-results.md)

## What dragging costs

These five tests used the same Smooth configuration, window and pointer path.
Only the drag physics changed. CPU and GPU percentages cover **movement only**.
The last column combines movement and four seconds after release.

| Drag          | CPU (% of one core) | GPU (% busy, median and range) | Last busy interval ends | GPU ms after release | Total GPU ms |
| ------------- | ------------------: | -----------------------------: | ----------------------: | -------------------: | -----------: |
| Rigid         |                16.6 |                  9.8 (9.6–9.9) |                   0.3 s |                   13 |          228 |
| Stock elastic |                19.0 |               20.9 (20.1–21.0) |                   2.0 s |                  354 |          819 |
| Silky         |                19.3 |               20.5 (20.3–20.6) |                   0.7 s |                  123 |          578 |
| Rubber        |                19.0 |               20.5 (20.2–20.7) |                   0.9 s |                  150 |          604 |
| Jelly         |                19.0 |               20.9 (20.9–21.1) |                   2.3 s |                  410 |          873 |

- Stock elastic added **2.4 percentage points of one CPU core** and **11.1 points
  of graphics-engine time** while moving. The GPU ranges did not overlap with rigid.
- Silky saved **65% of stock's post-release GPU work**, or **29% across the
  whole gesture**. That's a better reason to tune it than the small differences
  between elastic variants during motion.
- Even rigid has a short tail with the regular cursor trail enabled. The last
  busy interval means the last 100 ms bin with at least 1% GPU time, not the
  last visible wobble. The final second had zero GPU time in all 55 runs.
- At drag end, median DRM allocation was 129 MiB rigid, 145 MiB stock and
  140 MiB Silky. Process PSS was 97, 99 and 99 MiB respectively. These are
  snapshots, not peaks. Don't add them together on this integrated GPU.

After these tests, Smooth and Minimal adopted Silky, Snappy adopted Rubber,
and Bouncy adopted Jelly. Original is now **Cinematic**. “Stock” in the
measurements means stock elastic tuning, not the new Stock animation preset
(which uses rigid dragging). The preset table and CSV describe the **pre-change** runs. The tested values for
`[animation.windows_drag]` with `physics = true` are:

| Tuning | stiffness | damping | coupling | pointer_response |
| ------ | --------: | ------: | -------: | ---------------: |
| Stock  |        36 |     6.5 |      100 |                2 |
| Silky  |       100 |      18 |      180 |              1.2 |
| Rubber |       170 |      15 |      220 |                2 |
| Jelly  |        28 |       5 |       60 |              2.5 |

## Window and workspace transitions

**Smooth is a reasonable default.** Minimal and Snappy cut some close and switch
work, but neither made opening cheaper on the GPU. Original's wipe was the
costliest workspace transition in both directions. Switching to the empty
workspace took 78–82 GPU ms on Original versus 17–22 on Smooth.

Each cell is **CPU ms / GPU ms** per action, not elapsed time, input latency or
frame time. The CPU and GPU can work simultaneously. Away switches from the
two tiles to an empty workspace; back restores the tiles.

| Preset   |    Open |   Close |    Away |    Back | Drag physics |
| -------- | ------: | ------: | ------: | ------: | ------------ |
| Off      |  13 / 6 |   7 / 3 |   3 / 1 |   2 / 2 | Rigid        |
| Smooth   | 58 / 63 | 33 / 57 | 25 / 21 | 28 / 43 | Rigid        |
| Snappy   | 51 / 65 | 27 / 48 | 19 / 14 | 25 / 40 | Rigid        |
| Minimal  | 41 / 65 | 28 / 45 | 16 / 11 | 26 / 40 | Rigid        |
| Bouncy   | 63 / 76 | 33 / 55 | 23 / 14 | 27 / 46 | Stock        |
| Original | 45 / 90 | 30 / 69 | 27 / 79 | 28 / 91 | Stock        |

The CSV includes drag and release for these presets too. Compare the dedicated
drag cases above to isolate physics: preset runs also warmed up other effects
and retained some of their graphics allocations.

## Measurement notes

- Five shuffled rounds, 11 fresh private compositors per round. Medians use
  five samples each; gesture totals are medians of per-run sums. Smoke tests,
  screenshots and the incomplete pilot are excluded.
- Installed Smooth configuration at dotfiles revision `7290a65`, including
  the regular cursor trail, optimized radius-3 blur and shadows. Mesa 26.3.2,
  kernel 7.3.10-300.fc45.x86_64, AC power. No real session windows or input.
- A translucent 720×480 floating window over two tiles. A virtual pointer
  initiated a real XDG move, then followed a figure eight for 2.2 seconds.
  All drags delivered 264 motions and passed the displacement check.
  Private screenshots during setup confirmed deformation with physics on.
- Transition samples followed one warm-up cycle. Each includes the action and
  about 0.8 seconds to settle. These are synthetic surfaces, not application
  startup times. Opening and closing a float doesn't measure tiled reflow.
- CPU is scheduler time across Umbriel threads; GPU is the AMD graphics engine
  attributed to that compositor, not whole-machine utilization. Headless
  rendering shares the physical GPU. Results don't measure FPS, battery life,
  hardware cursor planes, or direct scanout on the laptop panel.
