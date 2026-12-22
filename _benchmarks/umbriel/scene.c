// Minimal Wayland workload for a PRIVATE Umbriel instance, never the host seat.
#define _GNU_SOURCE
#include "layer.h"
#include "vp.h"
#include "xdg-shell.h"
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include <wayland-client.h>

static struct wl_display *d;
static struct wl_seat *seat;
static struct wl_surface *cs;
static struct wl_compositor *comp;
static struct wl_shm *shm;
static struct xdg_wm_base *wm;
static struct zwlr_layer_shell_v1 *layers;
static struct zwlr_virtual_pointer_manager_v1 *pm;
static struct zwlr_virtual_pointer_v1 *vp;

static void enter(void *p, struct wl_pointer *ptr, uint32_t n,
                  struct wl_surface *s, wl_fixed_t x, wl_fixed_t y) {
  wl_pointer_set_cursor(ptr, n, cs, 1, 1);
}
static void leave(void *p, struct wl_pointer *ptr, uint32_t n,
                  struct wl_surface *s) {}
static void motion(void *p, struct wl_pointer *ptr, uint32_t t, wl_fixed_t x,
                   wl_fixed_t y) {}
static struct xdg_surface *overlay_xdg;
static struct xdg_toplevel *floating;
static void button(void *p, struct wl_pointer *ptr, uint32_t serial,
                   uint32_t time, uint32_t btn, uint32_t state) {
  if (floating && state == WL_POINTER_BUTTON_STATE_PRESSED)
    xdg_toplevel_move(floating, seat, serial);
}
static const struct wl_pointer_listener pl = {
    .enter = enter, .leave = leave, .motion = motion, .button = button};

static void global(void *p, struct wl_registry *r, uint32_t n, const char *s,
                   uint32_t v) {
#define BIND(x, t, k)                                                          \
  if (!strcmp(s, #t))                                                          \
  x = wl_registry_bind(r, n, &t##_interface, k)
  BIND(seat, wl_seat, 1);
  BIND(comp, wl_compositor, 4);
  BIND(shm, wl_shm, 1);
  BIND(wm, xdg_wm_base, 1);
  BIND(layers, zwlr_layer_shell_v1, 1);
  BIND(pm, zwlr_virtual_pointer_manager_v1, 1);
}
static void ignore(void *p, struct wl_registry *r, uint32_t n) {}
static const struct wl_registry_listener reg = {global, ignore};
static void ping(void *p, struct xdg_wm_base *b, uint32_t n) {
  xdg_wm_base_pong(b, n);
}
static const struct xdg_wm_base_listener wl = {ping};

typedef struct {
  struct wl_surface *s;
  struct wl_buffer *buf[2];
  int w, h, index;
} Surface;
static Surface views[4], overlay = {.index = 3};

// 0 = wallpaper, 1 = translucent bar, 2 = opaque window, 3 = translucent
// window.
static struct wl_buffer *build(Surface *a, int alt) {
  int w = a->w, h = a->h, size = w * h * 4;
  int fd = memfd_create("scene", MFD_CLOEXEC);
  assert(!ftruncate(fd, size));
  uint32_t *pix = mmap(NULL, size, PROT_WRITE | PROT_READ, MAP_SHARED, fd, 0);
  assert(pix != MAP_FAILED);
  int opaque = a->index == 0 || a->index == 2;
  for (int y = 0; y < h; y++)
    for (int x = 0; x < w; x++) {
      int flag = ((x / 12 + ((y + alt * 7) / 12)) % 2);
      uint32_t val = a->index == 0   ? (flag ? 0xff438b90 : 0xffa26020)
                     : a->index == 1 ? 0x66111a23
                     : a->index == 2 ? 0xff2f3440
                     : flag          ? 0xc0283750
                                     : 0xc0394861;
      pix[y * w + x] = val;
    }
  struct wl_shm_pool *pool = wl_shm_create_pool(shm, fd, size);
  struct wl_buffer *b = wl_shm_pool_create_buffer(
      pool, 0, w, h, w * 4,
      opaque ? WL_SHM_FORMAT_XRGB8888 : WL_SHM_FORMAT_ARGB8888);
  wl_shm_pool_destroy(pool);
  munmap(pix, size);
  close(fd);
  return b;
}
static void draw(Surface *a, int alt) {
  if (!a->buf[0]) {
    assert(a->w > 0 && a->h > 0);
    a->buf[0] = build(a, 0);
    if (a->index == 3)
      a->buf[1] = build(a, 1);
  }
  wl_surface_attach(a->s, a->buf[alt], 0, 0);
  wl_surface_damage_buffer(a->s, 0, 0, a->w, a->h);
  wl_surface_commit(a->s);
}
static void lconf(void *p, struct zwlr_layer_surface_v1 *l, uint32_t n,
                  uint32_t w, uint32_t h) {
  Surface *a = p;
  a->w = w;
  a->h = h;
  zwlr_layer_surface_v1_ack_configure(l, n);
  draw(a, 0);
}
static void lclose(void *p, struct zwlr_layer_surface_v1 *l) { exit(1); }
static const struct zwlr_layer_surface_v1_listener ll = {lconf, lclose};
static void xconf(void *p, struct xdg_surface *s, uint32_t n) {
  xdg_surface_ack_configure(s, n);
  draw(p, 0);
}
static const struct xdg_surface_listener xl = {xconf};
static void tconf(void *p, struct xdg_toplevel *t, int w, int h,
                  struct wl_array *arr) {
  Surface *a = p;
  a->w = w ? w : 944;
  a->h = h ? h : 1026;
}
static void closewin(void *p, struct xdg_toplevel *t) { exit(1); }
static const struct xdg_toplevel_listener tl = {.configure = tconf,
                                                .close = closewin};
static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec + t.tv_nsec * 1e-9;
}
static void move(double t) {
  zwlr_virtual_pointer_v1_motion_absolute(
      vp, (uint32_t)(uint64_t)(now() * 1000.0), 1440 + 320 * sin(t * 5.0),
      540 + 280 * sin(t * 7.0), 1920, 1080);
  zwlr_virtual_pointer_v1_frame(vp);
}
// A third, translucent window, floated by the animation suite's window rule.
static void show_overlay(void) {
  assert(!floating);
  overlay.s = wl_compositor_create_surface(comp);
  overlay_xdg = xdg_wm_base_get_xdg_surface(wm, overlay.s);
  xdg_surface_add_listener(overlay_xdg, &xl, &overlay);
  floating = xdg_surface_get_toplevel(overlay_xdg);
  xdg_toplevel_add_listener(floating, &tl, &overlay);
  xdg_toplevel_set_app_id(floating, "bench-overlay");
  wl_surface_commit(overlay.s);
  for (int k = 0; k < 3; k++)
    assert(wl_display_roundtrip(d) >= 0);
}
static void drag_motion(double t) {
  zwlr_virtual_pointer_v1_motion_absolute(
      vp, (uint32_t)(uint64_t)(now() * 1000.0),
      960 + 300 * sin(2 * M_PI * t), 540 + 150 * sin(4 * M_PI * t), 1920, 1080);
  zwlr_virtual_pointer_v1_frame(vp);
}
static void drag_button(uint32_t state) {
  zwlr_virtual_pointer_v1_button(vp, (uint32_t)(uint64_t)(now() * 1000.0),
                                 272, state);
  zwlr_virtual_pointer_v1_frame(vp);
  // Receive the serial, then let the compositor process xdg_toplevel.move.
  assert(wl_display_roundtrip(d) >= 0);
  assert(wl_display_roundtrip(d) >= 0);
}

int main() {
  const char *dir = getenv("XDG_RUNTIME_DIR"),
             *display = getenv("WAYLAND_DISPLAY");
  if (!dir ||
      strncmp(dir, "/tmp/umbriel-bench.", strlen("/tmp/umbriel-bench.")) ||
      !display || strcmp(display, "wayland-0") || getenv("WAYLAND_SOCKET"))
    return 2;
  d = wl_display_connect(NULL);
  assert(d);
  struct wl_registry *r = wl_display_get_registry(d);
  wl_registry_add_listener(r, &reg, NULL);
  wl_display_roundtrip(d);
  assert(pm && layers && wm && shm && comp);
  xdg_wm_base_add_listener(wm, &wl, NULL);
  vp = zwlr_virtual_pointer_manager_v1_create_virtual_pointer(pm, NULL);
  wl_display_roundtrip(d);
  assert(seat);
  struct wl_pointer *ptr = wl_seat_get_pointer(seat);
  Surface cursor = {
      .s = wl_compositor_create_surface(comp), .w = 16, .h = 16, .index = 2};
  cs = cursor.s;
  draw(&cursor, 0);
  wl_pointer_add_listener(ptr, &pl, NULL);
  for (int i = 0; i < 4; i++) {
    Surface *a = &views[i];
    a->index = i;
    a->s = wl_compositor_create_surface(comp);
    if (i < 2) {
      struct zwlr_layer_surface_v1 *l = zwlr_layer_shell_v1_get_layer_surface(
          layers, a->s, NULL, i ? 2 : 0, i ? "noctalia-bar-test" : "wallpaper");
      zwlr_layer_surface_v1_add_listener(l, &ll, a);
      zwlr_layer_surface_v1_set_anchor(l, i ? 13 : 15);
      zwlr_layer_surface_v1_set_size(l, 0, i ? 34 : 0);
      zwlr_layer_surface_v1_set_exclusive_zone(l, i ? 34 : -1);
    } else {
      struct xdg_surface *xs = xdg_wm_base_get_xdg_surface(wm, a->s);
      xdg_surface_add_listener(xs, &xl, a);
      struct xdg_toplevel *t = xdg_surface_get_toplevel(xs);
      xdg_toplevel_add_listener(t, &tl, a);
      xdg_toplevel_set_app_id(t, i == 3 ? "bench-front" : "bench-back");
    }
    wl_surface_commit(a->s);
    for (int k = 0; k < 3; k++)
      assert(wl_display_roundtrip(d) >= 0);
  }
  move(0);
  wl_display_roundtrip(d);
  puts("ready");
  fflush(stdout);
  // i=idle, m=motion, r=redraw, h=corner, o/c=open/close, p/d/u=press/drag/up.
  char line[128];
  while (fgets(line, sizeof line, stdin)) {
    char mode;
    double sec;
    assert(sscanf(line, "%c %lf", &mode, &sec) == 2);
    if (mode == 'o')
      show_overlay();
    if (mode == 'c') {
      xdg_toplevel_destroy(floating);
      xdg_surface_destroy(overlay_xdg);
      wl_surface_destroy(overlay.s);
      floating = NULL;
    }
    if (mode == 'p') {
      drag_motion(0);
      assert(wl_display_roundtrip(d) >= 0);
      drag_button(WL_POINTER_BUTTON_STATE_PRESSED);
    }
    if (mode == 'u')
      drag_button(WL_POINTER_BUTTON_STATE_RELEASED);
    int hz = (mode == 'm' || mode == 'd') ? 120 : mode == 'r' ? 30 : 10;
    double start = now();
    int i = 0;
    while (now() < start + sec - 0.0005) {
      if (mode == 'd')
        drag_motion(i / (double)hz);
      if (mode == 'm')
        move(now() - start);
      if (mode == 'r')
        draw(&views[3], i % 2);
      if (mode == 'h' && i == 0) {
        zwlr_virtual_pointer_v1_motion_absolute(
            vp, (uint32_t)(uint64_t)(now() * 1000), 1, 1, 1920, 1080);
        zwlr_virtual_pointer_v1_frame(vp);
      }
      if (mode != 'i')
        assert(wl_display_roundtrip(d) >= 0);
      double dt = start + (++i) / (double)hz - now();
      if (dt > 0)
        usleep(dt * 1000000.0);
    }
    printf("%d\n", i);
    fflush(stdout);
  }
}
