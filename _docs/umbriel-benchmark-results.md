# Umbriel effects benchmark

**Tested 21 December 2026** · Umbriel 1.1.0 · Fedora Linux 45 · Ryzen 5 PRO 4650U · Radeon Vega (Renoir)

**Keep the current defaults.** The regular cursor trail is the first thing to switch off if you want to reduce work while moving the mouse. Optimized blur is the first thing to switch off if graphics memory is the priority. Neither kept the GPU busy on a still desktop.

For elastic dragging, opening and closing windows, and switching workspaces, see the [animation benchmark](umbriel-animation-results.md).

[Reconstructed benchmark medians](../_benchmarks/umbriel/historical-summary.csv) · [CPU and GPU](#cpu-and-gpu) · [Idle behavior](#idle-behavior) · [Memory](#memory) · [Methodology](#methodology)

## What matters most

| Priority                                      | Best change                                   | Measured difference                                                                                          |
| --------------------------------------------- | --------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Keep the desktop quiet when idle              | Leave the optional pulse border off           | With pulse on, Umbriel was still using 26.4% of the graphics engine 5–7 seconds after movement stopped.      |
| Reduce work while using the mouse             | Disable the regular cursor trail              | CPU fell from 6.25% to 3.36% of one core. Graphics-engine time fell from 4.60% to 0.00% in the test session. |
| Reduce work during translucent window updates | Keep optimized blur, or disable blur entirely | At 30 redraws/s, GPU time was 9.05% with live blur, 6.72% with optimized blur, and 3.54% without blur.       |
| Free graphics memory                          | Disable blur                                  | Graphics allocations fell by 28.32 MiB, the largest saving measured.                                         |
| Keep shortcuts and convenience features       | Leave the hot corner on                       | No consistent cost while waiting. Opening the overview caused a short burst of work.                         |

**The most expensive effect depends on what you do.** The long trail topped the GPU ranking during movement. Pulse was the most expensive over a long pause because it kept animating. Both are optional and were **off** in the normal session.

## CPU and GPU

Each row changes **one setting** relative to the current configuration. The numbers are total Umbriel usage during that workload, not the isolated cost of the named effect. Do not add rows together.

The baseline used the short `trail` cursor, optimized blur (radius 3), shadows, and the top-left hot corner (500 ms delay). There was no active border, window, or whole-screen effect. The vignette was enabled manually for its test; the normal configuration reserves it for whole-output sharing.

Sorted by GPU use during pointer movement. All usage columns are percentages. Lower is better.

| Configuration               | Runs | Moving: CPU | Moving: GPU | Redrawing: CPU | Redrawing: GPU |
| --------------------------- | ---: | ----------: | ----------: | -------------: | -------------: |
| Long trail instead of short |    3 |        7.02 |       33.24 |           6.91 |           9.50 |
| Pulse border                |    3 |       10.00 |       30.74 |          12.29 |          30.47 |
| Window scanlines            |    3 |        8.42 |       25.78 |           7.36 |          13.73 |
| Screen vignette             |    3 |        7.72 |       24.47 |           6.25 |          11.73 |
| Glow instead of trail       |    3 |        7.07 |        6.97 |           8.84 |          12.37 |
| Live blur instead of cached |    7 |        7.15 |        5.63 |           6.71 |           9.05 |
| Shadows off                 |    7 |        6.45 |        5.20 |           5.83 |           7.27 |
| Hot corner off              |    7 |        6.52 |        4.66 |           6.31 |           6.73 |
| **Current settings**        |    7 |        6.25 |        4.60 |           5.99 |           6.72 |
| Blur off                    |    7 |        5.78 |        4.34 |           5.95 |           3.54 |
| Cursor effect off           |    7 |        3.36 |        0.00 |           5.58 |           6.19 |

- **CPU** is a percentage of one logical CPU, summed across Umbriel's threads. A reading of 10% means roughly one tenth of one core, not 10% of the entire laptop.
- **GPU** is the fraction of elapsed time attributed to Umbriel's AMD graphics engine. It excludes other applications' rendering. A displayed 0.00% means no activity measured at this precision, not zero energy use.
- **Motion** means moving the pointer over otherwise static windows. **Redrawing** means updating a translucent window while the pointer stays still. The two workloads were measured separately.

Scanlines and the screen vignette were expensive when the pointer moved but settled when the scene stopped changing. Keep the vignette if the screen-sharing indicator is useful; this test did not include an encoder or measure the cost of a video call.

## Idle behavior

A separate follow-up moved the pointer for 1.4 seconds, then measured the compositor for seven seconds without input. This distinguishes effects that fade out from effects that keep animating. These are **single-run observations**, not medians.

| Effect                    | GPU, first 0.5 s after stopping | GPU, 5–7 s after stopping | What happened                                                        |
| ------------------------- | ------------------------------: | ------------------------: | -------------------------------------------------------------------- |
| Pulse border              |                          28.44% |                    26.44% | Kept drawing throughout the observation.                             |
| Long trail (`trail-path`) |                          70.39% |                     0.00% | Faded over about 2 seconds.                                          |
| Cursor glow               |                           3.48% |                     0.00% | Kept drawing until the configured 5-second cursor hide timeout.      |
| Regular trail (`trail`)   |                           2.57% |                     0.00% | Settled within the first half-second; the shader lifetime is 300 ms. |
| Cursor effect off         |                           0.00% |                     0.00% | No measurable graphics work after stopping.                          |

The long trail's 70.39% reading is an average over one half-second window, **not** sustained idle consumption. The pulse border also used 7.60% of one CPU core in the final two seconds, compared with 0.17% for the regular trail.

### Hot corner versus overview

Moving the pointer into the top-left corner triggered the overview after 500 ms. Over the first 1.2 seconds, Umbriel averaged 9.10% CPU and 7.98% GPU with the corner enabled, versus 1.38% CPU and 0.72% GPU with it disabled. During the next 1.5 seconds, the open overview settled to 0.09% CPU and 0.00% GPU.

That burst includes the transition into the overview. It is not the cost of simply leaving the hot corner enabled.

## Memory

Medians from **three fresh compositor starts per variant**, sampled at the end of the motion phase. The change column is relative to the current configuration. All values are MiB.

| Configuration               | Graphics allocations | Change | Process RAM (PSS) |
| --------------------------- | -------------------: | -----: | ----------------: |
| Pulse border                |               148.20 | +16.70 |             89.14 |
| Live blur instead of cached |               140.00 |  +8.50 |             87.88 |
| Screen vignette             |               133.63 |  +2.13 |             88.71 |
| Window scanlines            |               133.50 |  +2.00 |             88.61 |
| Hot corner off              |               131.63 |  +0.13 |             89.01 |
| **Current settings**        |               131.50 |   0.00 |             88.73 |
| Long trail instead of short |               126.94 |  -4.56 |             85.39 |
| Cursor effect off           |               125.69 |  -5.81 |             84.45 |
| Shadows off                 |               123.94 |  -7.56 |             88.03 |
| Glow instead of trail       |               120.38 | -11.12 |             84.25 |
| Blur off                    |               103.18 | -28.32 |             87.34 |

Graphics allocations are the rendering client's reported VRAM plus GTT totals. PSS is proportional set size: private RAM plus a proportional share of shared pages. **Do not add the two columns.** This integrated GPU shares system memory, and allocated buffers are not necessarily resident or exclusively owned.

Blur had the clearest memory impact. Disabling it reduced graphics allocations by 28.32 MiB but process PSS by only 1.39 MiB. Smaller differences can reflect buffer reuse and allocator timing rather than a stable saving.

## Real desktop cross-check

The normal desktop was monitored separately for 210 seconds in five-second intervals while the benchmark ran. These are medians from a quiet 95-second stretch, **not the entire session**.

| Process  | CPU, one core | GPU engine |       PSS |
| -------- | ------------: | ---------: | --------: |
| Umbriel  |         0.08% |      0.00% | 19.14 MiB |
| Noctalia |         0.73% |      0.00% | 80.69 MiB |
| Kitty    |         0.42% |      0.00% | 49.99 MiB |

During another 20-second stretch when Kitty was actively drawing, Umbriel rose to 7.77% CPU and 5.66% GPU. This was an observation, not a controlled Kitty test. If usage looks high, check which visible apps are updating before blaming an idle effect.

The real session and the short-lived test compositor had different clients, buffer lifetimes, and memory sharing. Compare memory **within** a table, not between the two environments.

## Methodology

### Test environment

- Fedora Linux 45, kernel `7.3.9-300.fc45.x86_64`, Mesa 26.3.2, AMD `radeonsi` driver. The laptop was connected to AC power.
- A separate Umbriel instance loaded the user's configuration with Xwayland disabled and a 1920 × 1080, 60 Hz headless output at scale 1. It rendered on the actual Radeon GPU via `/dev/dri/renderD128`, not a software renderer.
- A small Wayland test client supplied a patterned background, a 34-pixel-high bar at 40% opacity matching Noctalia's layer rules, and two tiled windows. One window was opaque; the other was translucent and focused. The real Noctalia shell was not part of the simulated scene.
- A virtual pointer replayed the same curved path over the focused window at 120 updates/s. The redraw test alternated two prebuilt buffers at 30 updates/s. The trail and overview were visually verified in the isolated session.

### Run order and sampling

1. **Fresh starts:** 11 configurations × 3 randomized rounds = 33 runs. Each run started a new compositor, checked the selected settings, and allowed the scene to settle. It sampled initial idle for 1.2 seconds, warmed up redraws for 0.4 seconds and measured for 1.7 seconds, then warmed up pointer motion for 0.5 seconds and measured for 2 seconds.
2. **Repeat comparisons:** Six configurations × 4 randomized rounds = 24 more runs in one compositor. The baseline, cursor off, hot corner off, blur off, shadows off, and live blur were retested using runtime overrides. Each round allowed 0.45 seconds to settle, then used 0.3 seconds of redraw warm-up and 1.5 seconds of measurement, followed by 0.4 seconds of motion warm-up and 1.6 seconds of measurement.
3. **Aggregation:** The main table reports per-metric medians across the 57 runs. Six variants have seven samples each; five have three. Only fresh starts were used for memory to reduce the effect of cached allocations. The stop-and-wait and hot-corner tests were separate from these 57 runs.
4. **Counters:** CPU time came from per-thread `/proc/<pid>/task/<tid>/schedstat`. GPU time came from the change in `drm-engine-gfx` in `/proc/<pid>/fdinfo`, counting each DRM client ID once. Both were divided by elapsed monotonic time. Memory came from `smaps_rollup` and the rendering client's `drm-total-vram` and `drm-total-gtt` counters.

### Limits and data provenance

- A headless output does not reproduce physical display scanout or hardware cursor behavior. The results rank these workloads on this machine; they are not frame-rate, battery-life, or wattage measurements.
- The desktop shared the GPU with the benchmark. Clock speeds and background activity varied. With only three to seven samples per case, small differences are not reliable rankings. For example, disabling shadows did not consistently reduce GPU time.
- The audio-reactive border, window open/close animations, workspace transitions, and elastic dragging were not benchmarked individually.
- This report and the [companion CSV](../_benchmarks/umbriel/historical-summary.csv) were reconstructed from the recorded benchmark output after the temporary directory was lost. The CSV contains medians, not individual runs. A [reconstructed harness](../_benchmarks/umbriel/README.md) is now available; the original raw traces are not. No new benchmark was run to recreate this report.

## Try one change without editing files

Press **Mod + Alt + O**, release, then press **Shift + C** to toggle the cursor effect. Repeat to restore it. Alternatively, with the original defaults:

```sh
umbriel msg effect-cursor-set off
# Move the pointer around, then restore the configured trail:
umbriel msg effect-cursor-reset
```

For a fair visual comparison, keep the same windows visible and stop any video or continuous terminal output. The test changes only the running session.
