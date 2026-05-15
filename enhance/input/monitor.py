import sys

import mss
import numpy as np
import pygame

from enhance.filters import DEFAULT_SLIDERS, apply_processing
from enhance.sliders import SliderPanel


def _grab_monitor(sct, mon) -> np.ndarray:
    raw = np.array(sct.grab(mon), dtype=np.uint8)
    return raw[:, :, [2, 1, 0]]


def open_screen_capture(exit_on_error: bool = True):
    try:
        return mss.mss()
    except Exception as exc:
        if exit_on_error:
            print(f"Cannot capture screens: {exc}")
            sys.exit(1)
        return None


def screen_tiles(sct) -> list[dict]:
    tiles = []
    monitors = list(enumerate(sct.monitors))[1:] or list(enumerate(sct.monitors))
    for idx, mon in monitors:
        try:
            image = _grab_monitor(sct, mon)
        except Exception:
            image = None
        title = f"Screen {idx}" if idx else "All screens"
        subtitle = f"{mon['width']}x{mon['height']}  {mon['left']},{mon['top']}"
        tiles.append(
            {
                "title": title,
                "subtitle": f"Screen  {subtitle}",
                "image": image,
                "value": {"kind": "screen", "index": idx},
            }
        )
    return tiles


def run_monitor(idx: int, sct=None) -> None:
    if sct is None:
        sct = open_screen_capture()
    if idx >= len(sct.monitors):
        print(f"Monitor {idx} not found. Available: 0-{len(sct.monitors) - 1}")
        sys.exit(1)

    mon = sct.monitors[idx]
    W, H = mon["width"], mon["height"]
    panel = SliderPanel(DEFAULT_SLIDERS, H, W)

    pygame.init()
    screen = pygame.display.set_mode((W, H + SliderPanel.PANEL_H))
    pygame.display.set_caption(f"Monitor {idx} - F=cycle FPS")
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

        img = _grab_monitor(sct, mon)
        img = apply_processing(img, panel.vals())

        screen.blit(pygame.surfarray.make_surface(np.swapaxes(img, 0, 1)), (0, 0))
        panel.draw(screen, font, label=f"Monitor {idx}")
        pygame.display.flip()
        clock.tick(panel.fps)

    pygame.quit()
