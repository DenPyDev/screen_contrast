from collections.abc import Callable

import cv2
import numpy as np
import pygame

from enhance.filters import DEFAULT_SLIDERS, apply_processing
from enhance.sliders import SliderPanel


def tune_image(
    img: np.ndarray,
    label: str,
    save_callback: Callable[[dict], None] | None = None,
    return_on_save: bool = False,
) -> dict | None:
    h, w = img.shape[:2]

    pygame.init()
    info = pygame.display.Info()
    display_w = info.current_w if info.current_w > 0 else w + 40
    display_h = info.current_h if info.current_h > 0 else h + SliderPanel.PANEL_H + 80
    max_w = max(320, display_w - 80)
    max_h = max(220, display_h - SliderPanel.PANEL_H - 100)
    scale = min(1.0, max_w / max(w, 1), max_h / max(h, 1))
    view_w = max(1, int(w * scale))
    view_h = max(1, int(h * scale))

    panel = SliderPanel(DEFAULT_SLIDERS, view_h, view_w)
    screen = pygame.display.set_mode((view_w, view_h + SliderPanel.PANEL_H))
    pygame.display.set_caption(label)
    font = pygame.font.SysFont("arial", 14)
    clock = pygame.time.Clock()

    try:
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return None
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_q, pygame.K_ESCAPE):
                        return None
                    if event.key in (pygame.K_s, pygame.K_RETURN, pygame.K_KP_ENTER):
                        vals = panel.vals()
                        if save_callback is not None:
                            save_callback(vals)
                        if return_on_save:
                            return vals
                panel.handle_event(event)

            result = apply_processing(img, panel.vals())
            if scale < 1.0:
                result = cv2.resize(result, (view_w, view_h), interpolation=cv2.INTER_AREA)

            screen.blit(pygame.surfarray.make_surface(np.swapaxes(result, 0, 1)), (0, 0))
            panel.draw(screen, font, label=label)
            pygame.display.flip()
            clock.tick(30)
    finally:
        pygame.quit()
