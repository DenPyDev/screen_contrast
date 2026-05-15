import sys

import numpy as np
import pygame
from Xlib import X, error
from Xlib import display as xdisplay
from Xlib.ext import composite

from enhance.filters import DEFAULT_SLIDERS, apply_processing
from enhance.sliders import SliderPanel


def _open_display(exit_on_error: bool = True):
    try:
        d = xdisplay.Display()
    except error.DisplayError as exc:
        if exit_on_error:
            print(f"Cannot open X11 display: {exc}")
            sys.exit(1)
        return None
    if not d.has_extension("Composite"):
        if exit_on_error:
            print("X Composite extension not available. Is a compositing WM running?")
            sys.exit(1)
        return None
    try:
        composite.query_version(d)
    except TypeError:
        composite.query_version(d, 0, 4)
    return d


def list_windows(d) -> list[tuple[int, str]]:
    root = d.screen().root
    prop = root.get_full_property(d.intern_atom("_NET_CLIENT_LIST"), X.AnyPropertyType)
    if prop is None:
        return []

    utf8 = d.intern_atom("UTF8_STRING")
    name_atom = d.intern_atom("_NET_WM_NAME")
    result = []

    for wid in prop.value:
        try:
            win = d.create_resource_object("window", wid)
            p = win.get_full_property(name_atom, utf8)
            name = p.value.decode("utf-8", errors="replace") if p else (win.get_wm_name() or "")
            if name:
                result.append((wid, name))
        except (AttributeError, UnicodeDecodeError, error.XError):
            continue
    return result


def capture_window(d, win) -> np.ndarray | None:
    pixmap = None
    try:
        pixmap = composite.name_window_pixmap(win)
        geom = win.get_geometry()
        if geom.width <= 0 or geom.height <= 0:
            return None
        raw = pixmap.get_image(0, 0, geom.width, geom.height, X.ZPixmap, 0xFFFFFFFF)
        data = np.frombuffer(raw.data, dtype=np.uint8).copy()
        return data.reshape((geom.height, geom.width, 4))[:, :, 2::-1]
    except (ValueError, error.XError):
        return None
    finally:
        if pixmap is not None:
            pixmap.free()


def _redirect_window(d, win) -> bool:
    try:
        composite.redirect_window(win, composite.RedirectAutomatic)
        d.sync()
        return True
    except error.BadAccess:
        return True
    except error.XError:
        return False


def window_tiles(d, candidates: list[tuple[int, str]] | None = None) -> list[dict]:
    tiles = []
    for wid, title in candidates or list_windows(d):
        try:
            win = d.create_resource_object("window", wid)
            attrs = win.get_attributes()
            if attrs.map_state != X.IsViewable:
                continue
            if not _redirect_window(d, win):
                continue
            image = capture_window(d, win)
            if image is None:
                continue
            tiles.append(
                {
                    "title": title,
                    "subtitle": f"Window  0x{wid:x}",
                    "image": image,
                    "value": {"kind": "window", "id": wid, "title": title, "display": d},
                }
            )
        except error.XError:
            continue
    return tiles


def run_window(d, wid: int, title: str) -> None:
    win = d.create_resource_object("window", wid)
    _redirect_window(d, win)

    first = capture_window(d, win)
    if first is None:
        print(f"Could not capture 0x{wid:x}. Is the window mapped/visible?")
        sys.exit(1)

    src_h, src_w = first.shape[:2]
    panel = SliderPanel(DEFAULT_SLIDERS, src_h, src_w)

    pygame.init()
    screen = pygame.display.set_mode((src_w, src_h + SliderPanel.PANEL_H))
    pygame.display.set_caption(f"{title} - F=cycle FPS")
    font = pygame.font.SysFont("arial", 14)
    clock = pygame.time.Clock()

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_q, pygame.K_ESCAPE):
                running = False
            panel.handle_event(event)

        frame = capture_window(d, win)
        if frame is not None:
            fh, fw = frame.shape[:2]
            if fw != src_w or fh != src_h:
                src_h, src_w = fh, fw
                panel.update_size(src_h, src_w)
                screen = pygame.display.set_mode((src_w, src_h + SliderPanel.PANEL_H))

            frame = apply_processing(frame, panel.vals())
            screen.blit(pygame.surfarray.make_surface(np.swapaxes(frame, 0, 1)), (0, 0))

        panel.draw(screen, font, label=title)
        pygame.display.flip()
        clock.tick(panel.fps)

    pygame.quit()
