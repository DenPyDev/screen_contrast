import numpy as np
import pygame


class SliderPanel:
    PANEL_H = 200
    SLIDER_X = 200
    SLIDER_H = 6
    SLIDER_GAP = 22
    KNOB_R = 8
    FPS_LIST = [5, 15, 30]

    def __init__(self, sliders: list, view_h: int, win_w: int):
        self.sliders = [list(s) for s in sliders]
        self.view_h = view_h
        self.win_w = win_w
        self._fps_idx = 1
        self.fps = self.FPS_LIST[self._fps_idx]
        self._dragging = None

    @property
    def _slider_w(self) -> int:
        return self.win_w - 240

    def vals(self) -> dict:
        return {n: v for n, _, _, v in self.sliders}

    def update_size(self, view_h: int, win_w: int) -> None:
        self.view_h = view_h
        self.win_w = win_w

    def handle_event(self, event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_f:
            self._fps_idx = (self._fps_idx + 1) % len(self.FPS_LIST)
            self.fps = self.FPS_LIST[self._fps_idx]

        elif event.type == pygame.MOUSEBUTTONDOWN:
            for i, _ in enumerate(self.sliders):
                y = self.view_h + 28 + i * self.SLIDER_GAP
                if abs(event.pos[1] - y) < 10:
                    self._dragging = i

        elif event.type == pygame.MOUSEBUTTONUP:
            self._dragging = None

        elif event.type == pygame.MOUSEMOTION and self._dragging is not None:
            _, mn, mx, _ = self.sliders[self._dragging]
            t = max(0.0, min(1.0, (event.pos[0] - self.SLIDER_X) / max(self._slider_w, 1)))
            self.sliders[self._dragging][3] = mn + t * (mx - mn)

    def draw(self, screen, font, label: str = "") -> None:
        pygame.draw.rect(screen, (25, 25, 25), (0, self.view_h, self.win_w, self.PANEL_H))

        info = f"{label}  |  FPS: {self.fps} (F)" if label else f"FPS: {self.fps} (F)"
        screen.blit(font.render(info, True, (180, 180, 180)), (20, self.view_h + 6))

        for i, (name, mn, mx, val) in enumerate(self.sliders):
            y = self.view_h + 28 + i * self.SLIDER_GAP
            screen.blit(font.render(f"{name}: {val:.2f}", True, (210, 210, 210)), (20, y - 7))
            pygame.draw.rect(screen, (80, 80, 80), (self.SLIDER_X, y, self._slider_w, self.SLIDER_H))
            kx = self.SLIDER_X + int((val - mn) / max(mx - mn, 1e-9) * self._slider_w)
            pygame.draw.circle(screen, (240, 240, 240), (kx, y + self.SLIDER_H // 2), self.KNOB_R)
