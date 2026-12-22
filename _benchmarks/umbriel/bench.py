"""Reconstructed Umbriel / amdgpu benchmark. Run python3 bench.py --help."""

import argparse
import csv
import json
import os
import platform
import random
import select
import shlex
import shutil
import signal
import subprocess as sp
import tempfile
import time
from contextlib import contextmanager, suppress
from datetime import datetime
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
SETTINGS = {
    "current": None,
    "cursor-off": ("effects.cursor", ""),
    "no-corner": ("hot_corners.top_left.enabled", False),
    "no-blur": ("appearance.blur.enabled", False),
    "no-shadow": ("appearance.shadow.enabled", False),
    "live-blur": ("appearance.blur.optimized", False),
    "pulse": None,
    "vignette": None,
    "scanlines": None,
    "glow": ("effects.cursor", "glow"),
    "trail-path": ("effects.cursor", "trail-path"),
}
SLOTS = {"pulse": "border", "vignette": "screen", "scanlines": "window"}
REPEAT = [
    "current",
    "no-blur",
    "live-blur",
    "no-shadow",
    "no-corner",
    "cursor-off",
]


# Test drag tunings on the same Smooth base, separately from preset switches.
DRAGS = {
    "rigid": {},
    "elastic": dict(
        stiffness=36, damping=6.5, coupling=100, pointer_response=2
    ),
    "silky": dict(
        stiffness=100, damping=18, coupling=180, pointer_response=1.2
    ),
    "rubber": dict(
        stiffness=170, damping=15, coupling=220, pointer_response=2
    ),
    "jelly": dict(stiffness=28, damping=5, coupling=60, pointer_response=2.5),
}
PRESETS = {
    "off": "rigid",
    "smooth": "silky",
    "snappy": "rubber",
    "minimal": "silky",
    "bouncy": "jelly",
    "cinematic": "elastic",
    "stock": "rigid",
}
OVERLAY = """
[[window_rule]]
match.app_id = "^bench-overlay$"
default_floating = true
default_floating_size_px = {width=720, height=480}
"""


def build(work):
    def pkg(*args):
        return sp.check_output(["pkg-config", *args], text=True).strip()

    data = Path(pkg("--variable=pkgdatadir", "wayland-protocols"))
    protocols = {
        "vp": HERE / "wlr-virtual-pointer-unstable-v1.xml",
        "layer": HERE / "wlr-layer-shell-unstable-v1.xml",
        "xdg-shell": data / "stable/xdg-shell/xdg-shell.xml",
    }
    for name, xml in protocols.items():
        for mode, suffix in [("client-header", ".h"), ("private-code", ".c")]:
            sp.run(
                ["wayland-scanner", mode, xml, work / (name + suffix)],
                check=True,
            )
    sp.run(
        [
            "cc",
            "-O2",
            "-Wall",
            "-I",
            work,
            HERE / "scene.c",
            *(work / (n + ".c") for n in protocols),
            *shlex.split(pkg("--cflags", "--libs", "wayland-client")),
            "-lm",
            "-o",
            work / "scene",
        ],
        check=True,
    )


def snap(pid):
    proc = Path("/proc") / str(pid)
    ticks = {}
    for f in (proc / "task").glob("*/schedstat"):
        with suppress(FileNotFoundError, ProcessLookupError):
            ticks[f.parent.name] = int(f.read_text().split()[0])

    # Mesa exposes several descriptors for one DRM client. Count that client once.
    clients = {}
    for f in (proc / "fdinfo").iterdir():
        try:
            lines = f.read_text().splitlines()
        except (FileNotFoundError, ProcessLookupError):
            continue
        fields = {
            k: v.split()
            for k, _, v in (line.partition(":") for line in lines)
            if k.startswith("drm-")
        }
        if "drm-engine-gfx" in fields:
            clients[fields["drm-client-id"][0]] = fields
    if len(clients) != 1:
        raise RuntimeError(
            f"Expected one active amdgpu graphics client; got {len(clients)}"
        )
    client, fields = next(iter(clients.items()))
    if (
        fields["drm-driver"] != ["amdgpu"]
        or fields["drm-engine-gfx"][1] != "ns"
    ):
        raise RuntimeError(
            "Requires amdgpu graphics-engine counters in nanoseconds"
        )

    def memory(key):
        parts = fields["drm-total-" + key]
        if parts == ["0"]:
            return 0
        n, unit = parts
        return (
            int(n)
            * {"KiB": 1 / 1024, "MiB": 1, "B": 1 / 1048576, "GiB": 1024}[unit]
        )

    ram = {
        line.split(":")[0]: int(line.split()[1]) / 1024
        for line in (proc / "smaps_rollup").read_text().splitlines()
        if line.startswith(("Pss:", "Rss:", "Pss_Anon:"))
    }
    return dict(
        t=time.monotonic(),
        cpu=ticks,
        gpu=int(fields["drm-engine-gfx"][0]),
        alloc=memory("vram") + memory("gtt"),
        pss=ram["Pss"],
        rss=ram["Rss"],
        anon=ram["Pss_Anon"],
        client=client,
    )


def delta(a, b):
    dt = b["t"] - a["t"]
    if a["client"] != b["client"]:
        raise RuntimeError("DRM client changed during sample")
    # Linux drm-usage-stats: keep the high-water mark until fdinfo catches up.
    b["gpu"] = max(a["gpu"], b["gpu"])
    cpu = sum(v - a["cpu"].get(k, v) for k, v in b["cpu"].items())
    return dict(
        seconds=dt,
        cpu=cpu / dt / 1e7,
        gpu=(b["gpu"] - a["gpu"]) / dt / 1e7,
        **{k: b[k] for k in ("alloc", "pss", "rss", "anon")},
    )


def read_reply(proc, timeout):
    if not select.select([proc.stdout], [], [], timeout)[0]:
        raise TimeoutError("Wayland client did not reply")
    line = proc.stdout.readline().strip()
    if not line:
        raise RuntimeError(
            "Wayland client stopped unexpectedly; see compositor.log"
        )
    return line


@contextmanager
def child(command, env, work, log, **pipes):
    proc = sp.Popen(command, cwd=work, env=env, stderr=log, **pipes)
    try:
        yield proc
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()


class Bench:
    def __init__(self, work, config, device, out):
        self.work, self.config, self.out = work, config, out
        home = work / "home"
        home.mkdir(mode=0o700)
        self.socket = home / "umbriel-wayland-0.sock"
        # Do not inherit WAYLAND_SOCKET, session DBus, DISPLAY or host IPC paths.
        self.env = dict(
            PATH="/usr/bin:/bin",
            HOME=str(home),
            LANG="C.UTF-8",
            XDG_RUNTIME_DIR=str(home),
            XDG_CONFIG_HOME=str(home / ".config"),
            DBUS_SESSION_BUS_ADDRESS=f"unix:path={home}/no-bus",
            WLR_BACKENDS="headless",
            WLR_HEADLESS_OUTPUTS="1",
            WLR_RENDER_DRM_DEVICE=str(device),
            UMBRIEL_SOCKET=str(self.socket),
            WAYLAND_DISPLAY="wayland-0",
        )
        (work / "bench.toml").write_text(
            "[include]\nfiles = ["
            + json.dumps(str(config), ensure_ascii=False)
            + "]\n"
            "[general]\nxwayland = false\nautostart = []\n"
            '[output.HEADLESS-1]\nmode = "1920x1080@60"\n'
        )

    def cli(self, *args):
        return sp.check_output(
            ["umbriel", *args],
            cwd=self.work,
            env=self.env,
            text=True,
            timeout=5,
        ).strip()

    def verify(self, key):
        if SETTINGS[key]:
            path, value = SETTINGS[key]
            actual = self.cli("config", "get", path).strip('"')
            expected = value if isinstance(value, str) else json.dumps(value)
            if actual != expected:
                raise RuntimeError(
                    f"{path}: expected {expected!r}, got {actual!r}"
                )

    @contextmanager
    def scene(self, key, overrides=""):
        cfg = self.work / "run.toml"
        preamble = ""
        if SETTINGS[key]:
            path, value = SETTINGS[key]
            preamble = f"{path} = {json.dumps(value)}\n"
        cfg.write_text(
            preamble + '[include]\nfiles = ["bench.toml"]\n' + overrides
        )
        if "config: ok" not in self.cli("config", "validate", "-c", str(cfg)):
            raise RuntimeError("Configuration did not validate")
        if self.socket.exists():
            raise RuntimeError("Unexpected leftover IPC socket")
        with (
            (self.out / "compositor.log").open("a") as log,
            child(
                ["umbriel", "-c", cfg], self.env, self.work, log, stdout=log
            ) as p,
        ):
            for _ in range(250):
                if self.socket.is_socket():
                    break
                if p.poll() is not None:
                    raise RuntimeError(
                        "Umbriel exited during startup; check compositor.log"
                    )
                time.sleep(0.02)
            else:
                raise TimeoutError("Private Umbriel IPC socket not ready")
            outputs = self.cli("outputs")
            if (
                "HEADLESS-1" not in outputs
                or "1920x1080 @ 60.000" not in outputs
            ):
                raise RuntimeError("Unexpected test output: " + outputs)
            with child(
                ["./scene"],
                self.env,
                self.work,
                log,
                stdin=sp.PIPE,
                stdout=sp.PIPE,
                text=True,
            ) as c:
                if read_reply(c, 5) != "ready":
                    raise RuntimeError("Test scene not ready")
                time.sleep(0.15)
                self.verify(key)
                if key in SLOTS:
                    slot = SLOTS[key]
                    self.cli("msg", f"effect-{slot}-set", key)
                    if (
                        f"\t{slot}\t{key}\t"
                        not in self.cli("effects").split("Owners")[-1]
                    ):
                        raise RuntimeError(f"Effect not applied: {key}")
                windows = json.loads(self.cli("windows", "--json"))
                # The original window was 944px wide. New side struts change its width.
                front = next(
                    (
                        w
                        for w in windows
                        if w["focused"] and w["app_id"] == "bench-front"
                    ),
                    None,
                )
                if not front or not (
                    front["x"] <= 1120
                    and front["x"] + front["w"] > 1760
                    and front["y"] <= 260
                    and front["y"] + front["h"] > 820
                ):
                    raise RuntimeError(
                        "Focused window does not contain the pointer path; check layout"
                    )
                self.geometry = {k: front[k] for k in ("x", "y", "w", "h")}
                if (
                    key == "current"
                    and not (self.out / "baseline.json").exists()
                ):
                    keys = [
                        "effects.cursor",
                        "appearance.blur.enabled",
                        "appearance.blur.radius",
                        "appearance.blur.optimized",
                        "appearance.shadow.enabled",
                        "hot_corners.top_left.enabled",
                        "input.cursor.hide_timeout_ms",
                    ]
                    baseline = {k: self.cli("config", "get", k) for k in keys}
                    baseline["effects"] = self.cli("effects")
                    (self.out / "baseline.json").write_text(
                        json.dumps(baseline, indent=2)
                    )

                self.pid = p.pid

                def phase(mode, seconds):
                    if seconds:
                        a = snap(p.pid)
                    c.stdin.write(f"{mode} {seconds}\n")
                    c.stdin.flush()
                    count = int(read_reply(c, seconds + 4))
                    if not seconds:
                        return
                    b = snap(p.pid)
                    if (
                        abs(
                            count
                            - seconds * dict(m=120, d=120, r=30).get(mode, 10)
                        )
                        >= 2
                    ):
                        raise RuntimeError(
                            f"Missed workload events: {mode} {seconds}s, {count}"
                        )
                    return dict(events=count, **delta(a, b))

                yield phase

    def animation(self, key):
        preset = "smooth" if key in DRAGS or key == "off" else key
        (self.work / "profile/state/animations.toml").write_text(
            f'include.files = ["../animations/{preset}.toml"]\n'
        )
        cfg = OVERLAY
        if key == "rigid":
            cfg += "[animation.windows_drag]\nphysics = false\n"
        elif key in DRAGS:
            cfg += "[animation.windows_drag]\nphysics = true\n"
            for name, value in DRAGS[key].items():
                cfg += f"{name} = {value}\n"
        elif key == "off":
            cfg += (
                "[animation]\nenabled = false\nwindows_drag.physics = false\n"
            )

        def overlay():
            return next(
                (
                    w
                    for w in json.loads(self.cli("windows", "--json"))
                    if w["app_id"] == "bench-overlay"
                ),
                None,
            )

        def switch(index):
            start = snap(self.pid)
            self.cli("msg", "workspace-switch", "--index", str(index))
            time.sleep(0.8)
            sample = delta(start, snap(self.pid))
            workspaces = json.loads(self.cli("workspaces", "--json"))
            if not any(
                w["active"] and w["index"] == index for w in workspaces
            ):
                raise RuntimeError("Workspace did not switch")
            return sample

        with self.scene("current", cfg) as phase:
            drag = PRESETS.get(key, key)
            for path, expected in {
                "enabled": key != "off",
                "windows_drag.physics": drag != "rigid",
                **{f"windows_drag.{k}": v for k, v in DRAGS[drag].items()},
            }.items():
                actual = json.loads(
                    self.cli("config", "get", "animation." + path)
                )
                if actual != expected:
                    raise RuntimeError(f"{key}: unexpected {path} = {actual}")

            time.sleep(0.8)
            samples = {}
            if key in PRESETS:
                # Warm up first-use shader compilation before timing the cycle.
                phase("o", 0.8)
                phase("c", 0.8)
                switch(2)
                switch(1)
                samples["open"] = phase("o", 0.8)
                if not overlay():
                    raise RuntimeError("Test window did not open")
                samples["close"] = phase("c", 0.8)
                if overlay():
                    raise RuntimeError("Test window did not close")
                samples["away"] = switch(2)
                samples["back"] = switch(1)

            phase("o", 0.8)
            before = overlay()
            if (
                not before
                or not before["floating"]
                or (before["w"], before["h"]) != (720, 480)
            ):
                raise RuntimeError("Expected a 720x480 floating test window")
            phase("p", 0)
            samples["drag"] = phase("d", 2.2)
            # Include release, cursor trail and any remaining deformation.
            start = snap(self.pid)
            phase("u", 0)
            prev = start
            trace = []
            for i in range(1, 41):
                time.sleep(max(0, start["t"] + i / 10 - time.monotonic()))
                end = snap(self.pid)
                trace.append(delta(prev, end)["gpu"])
                prev = end
            after = overlay()
            if not after or after["x"] - before["x"] < 250:
                raise RuntimeError("Drag missed the floating window")
            samples["release"] = dict(**delta(start, end), gpu_bins=trace)
            return samples

    def fresh(self, key):
        with self.scene(key) as phase:
            time.sleep(0.65)
            idle = phase("i", 1.2)
            phase("r", 0.4)
            redraw = phase("r", 1.7)
            phase("m", 0.5)
            motion = phase("m", 2)
            return dict(idle=idle, redraw=redraw, motion=motion)

    def follow(self, save):
        for key in ["current", "trail-path", "glow", "pulse", "cursor-off"]:
            with self.scene(key) as phase:
                phase("m", 1.4)
                rows = {
                    f"{i / 2:g}-{(i + 1) / 2:g}s": phase("i", 0.5)
                    for i in range(6)
                }
                rows["3-5s"] = phase("i", 2)
                rows["5-7s"] = phase("i", 2)
                save("settle", key, 0, rows)
        for key in ["current", "no-corner"]:
            with self.scene(key) as phase:
                phase("i", 1)
                save(
                    "corner",
                    key,
                    0,
                    dict(corner=phase("h", 1.2), settled=phase("i", 1.5)),
                )

    def repeat(self, save):
        with self.scene("current") as phase:
            phase("r", 1)
            for rep in range(4):
                keys = REPEAT.copy()
                random.Random(555 + rep).shuffle(keys)
                for key in keys:
                    self.cli("config", "unset", "--all")
                    self.cli("msg", "effect-cursor-reset")
                    if key == "cursor-off":
                        self.cli("msg", "effect-cursor-set", "off")
                    elif SETTINGS[key]:
                        path, value = SETTINGS[key]
                        self.cli("config", "set", path, json.dumps(value))
                        self.verify(key)
                    time.sleep(0.45)
                    phase("r", 0.3)
                    redraw = phase("r", 1.5)
                    phase("m", 0.4)
                    save(
                        "runtime",
                        key,
                        rep,
                        dict(redraw=redraw, motion=phase("m", 1.6)),
                    )


def summarize(out, rows):
    with (out / "summary.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "variant",
                "runs",
                "motion_cpu_pct_one_core",
                "motion_gpu_pct_gfx",
                "redraw_cpu_pct_one_core",
                "redraw_gpu_pct_gfx",
                "post_motion_graphics_allocation_MiB_fresh",
                "post_motion_PSS_MiB_fresh",
            ]
        )
        for key in SETTINGS:
            measurements = [
                r for r in rows if r["key"] == key and "motion" in r
            ]
            if not measurements:
                continue
            fresh = [r for r in measurements if r["stage"] == "fresh"]
            usage = [
                median(r[phase][m] for r in measurements)
                for phase in ("motion", "redraw")
                for m in ("cpu", "gpu")
            ]
            memory = [
                median(r["motion"][m] for r in fresh) for m in ("alloc", "pss")
            ]
            writer.writerow(
                [
                    key,
                    len(measurements),
                    *(round(x, 2) for x in usage + memory),
                ]
            )


def animation_summary(out, rows):
    with (out / "summary.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "variant",
                "phase",
                "runs",
                "cpu_pct",
                "gpu_pct",
                "cpu_ms",
                "gpu_ms",
                "alloc_MiB",
                "pss_MiB",
                "last_busy_bin_s",
            ]
        )
        for key in [*PRESETS, *DRAGS]:
            group = [r for r in rows if r["key"] == key]
            for name in ("open", "close", "away", "back", "drag", "release"):
                phases = [r[name] for r in group if name in r]
                if not phases:
                    continue
                usage = [median(p[k] for p in phases) for k in ("cpu", "gpu")]
                cost = [
                    median(p[k] * p["seconds"] * 10 for p in phases)
                    for k in ("cpu", "gpu")
                ]
                memory = [
                    median(p[k] for p in phases) for k in ("alloc", "pss")
                ]
                tail = ""
                if name == "release":
                    tail = median(
                        max(
                            (
                                i / 10
                                for i, v in enumerate(p["gpu_bins"], 1)
                                if v >= 1
                            ),
                            default=0,
                        )
                        for p in phases
                    )
                writer.writerow(
                    [
                        key,
                        name,
                        len(phases),
                        *(round(x, 2) for x in usage + cost + memory),
                        tail,
                    ]
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "suite",
        choices=["smoke", "full", "fresh", "follow", "animations"],
        nargs="?",
        default="smoke",
    )
    parser.add_argument("--config", type=Path, default=HERE / "reference.toml")
    parser.add_argument(
        "--device", type=Path, default=Path("/dev/dri/renderD128")
    )
    parser.add_argument(
        "--out", type=Path, help="new output directory, must not exist"
    )
    parser.add_argument(
        "--variants", nargs="+", choices=SETTINGS, help="fresh suite only"
    )
    parser.add_argument(
        "--rounds", type=int, help="fresh or animations suite (default 3)"
    )
    args = parser.parse_args()
    if args.suite != "fresh" and args.variants:
        parser.error("--variants requires the fresh suite")
    if args.suite not in ("fresh", "animations") and args.rounds is not None:
        parser.error("--rounds requires fresh or animations")
    if args.rounds is not None and args.rounds < 1:
        parser.error("--rounds must be positive")
    if not args.device.is_char_device() or not os.access(
        args.device, os.R_OK | os.W_OK
    ):
        parser.error(
            "Cannot access the render node; check --device and permissions"
        )
    config = args.config.expanduser().resolve(strict=True)
    if (
        args.suite == "animations"
        and not (config.parent / "animations").is_dir()
    ):
        parser.error("Use --config with the Umbriel dotfiles presets")
    out = (
        args.out or Path(datetime.now().strftime("results-%Y%m%d-%H%M%S"))
    ).resolve()
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    print("Results:", out, flush=True)
    rows = []
    with tempfile.TemporaryDirectory(
        prefix="umbriel-bench.", dir="/tmp"
    ) as tmp:
        work = Path(tmp)
        build(work)
        profile = config
        if args.suite == "animations":
            # Never switch presets in the real profile, even via a symlink.
            root = work / "profile"
            (root / "state").mkdir(parents=True)
            profile = root / config.name
            shutil.copyfile(config, profile)
            for entry in config.parent.iterdir():
                if entry.name not in (config.name, "state"):
                    (root / entry.name).symlink_to(entry)
            for entry in (config.parent / "state").glob("*.toml"):
                if entry.name != "animations.toml":
                    (root / "state" / entry.name).symlink_to(entry)
        bench = Bench(work, profile, args.device.resolve(), out)
        metadata = dict(
            suite=args.suite,
            config=str(config),
            device=str(args.device.resolve()),
            kernel=platform.release(),
            umbriel=bench.cli("--version"),
            started=datetime.now().astimezone().isoformat(),
        )
        (out / "run.json").write_text(json.dumps(metadata, indent=2))
        with (out / "samples.jsonl").open("x") as log:

            def save(stage, key, rep, sample):
                row = dict(
                    stage=stage,
                    key=key,
                    rep=rep,
                    geometry=bench.geometry,
                    **sample,
                )
                print(json.dumps(row), file=log, flush=True)
                rows.append(row)
                print(
                    stage,
                    rep + 1,
                    key,
                    " ".join(
                        f"{k}: {v['cpu']:.2f}% CPU/{v['gpu']:.2f}% GPU"
                        for k, v in sample.items()
                    ),
                    flush=True,
                )

            if args.suite == "animations":
                keys = [*PRESETS, *DRAGS]
                rng = random.Random(4917)
                for rep in range(args.rounds or 3):
                    rng.shuffle(keys)
                    for key in keys:
                        save("animations", key, rep, bench.animation(key))
                animation_summary(out, rows)
                return
            if args.suite == "smoke":
                save("fresh", "current", 0, bench.fresh("current"))
            if args.suite in ("fresh", "full"):
                keys = args.variants or list(SETTINGS)
                rng = random.Random(4917)
                for rep in range(args.rounds or 3):
                    rng.shuffle(keys)
                    for key in keys:
                        save("fresh", key, rep, bench.fresh(key))
            if args.suite in ("full", "follow"):
                bench.follow(save)
            if args.suite == "full":
                bench.repeat(save)
        if args.suite != "follow":
            summarize(out, rows)


if __name__ == "__main__":

    def stop(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    main()
