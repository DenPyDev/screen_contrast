from __future__ import annotations

from typing import Any

import numpy as np
import pygame


BG = (18, 18, 18)
CARD = (38, 38, 38)
CARD_HOVER = (56, 56, 56)
BORDER = (85, 85, 85)
BORDER_HOVER = (150, 150, 150)
TEXT = (230, 230, 230)
MUTED = (165, 165, 165)
PREVIEW_BG = (26, 26, 26)


def pick_tile(window_title: str, items: list[dict[str, Any]]) -> Any | None:
    if not items:
        return None

    pygame.init()
    info = pygame.display.Info()
    display_w = info.current_w if info.current_w > 0 else 1024
    display_h = info.current_h if info.current_h > 0 else 768
    win_w = min(1180, max(760, display_w - 160))
    win_h = min(760, max(520, display_h - 140))

    screen = pygame.display.set_mode((win_w, win_h))
    pygame.display.set_caption(window_title)
    font = pygame.font.SysFont("arial", 16)
    small_font = pygame.font.SysFont("arial", 13)
    title_font = pygame.font.SysFont("arial", 22)
    clock = pygame.time.Clock()

    tile_w = 260
    tile_h = 205
    preview_w = tile_w - 24
    preview_h = 136
    gap = 18
    header_h = 58
    columns = max(1, (win_w - gap) // (tile_w + gap))
    grid_w = columns * tile_w + (columns - 1) * gap
    start_x = max(gap, (win_w - grid_w) // 2)
    rows = (len(items) + columns - 1) // columns
    max_scroll = max(0, rows * (tile_h + gap) - (win_h - header_h - gap))
    scroll = 0

    prepared = []
    for item in items:
        prepared.append(
            {
                **item,
                "surface": _preview_surface(item.get("image"), preview_w, preview_h, small_font),
            }
        )

    try:
        while True:
            mouse_pos = pygame.mouse.get_pos()
            rects = _tile_rects(prepared, columns, start_x, header_h, tile_w, tile_h, gap, scroll)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return None
                if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_q):
                    return None
                if event.type == pygame.MOUSEWHEEL:
                    scroll = max(0, min(max_scroll, scroll - event.y * 48))
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 4:
                        scroll = max(0, scroll - 48)
                    elif event.button == 5:
                        scroll = min(max_scroll, scroll + 48)
                    elif event.button == 1:
                        for rect, item in rects:
                            if rect.collidepoint(event.pos):
                                return item["value"]

            screen.fill(BG)
            header = f"{window_title} ({len(items)})"
            screen.blit(title_font.render(header, True, TEXT), (24, 18))

            for rect, item in rects:
                if rect.bottom < header_h or rect.top > win_h:
                    continue
                hover = rect.collidepoint(mouse_pos)
                pygame.draw.rect(screen, CARD_HOVER if hover else CARD, rect, border_radius=6)
                pygame.draw.rect(screen, BORDER_HOVER if hover else BORDER, rect, width=1, border_radius=6)

                preview_rect = pygame.Rect(rect.x + 12, rect.y + 12, preview_w, preview_h)
                screen.blit(item["surface"], preview_rect)

                title = _fit_text(font, str(item.get("title", "")), tile_w - 24)
                subtitle = _fit_text(small_font, str(item.get("subtitle", "")), tile_w - 24)
                screen.blit(font.render(title, True, TEXT), (rect.x + 12, rect.y + preview_h + 20))
                if subtitle:
                    screen.blit(small_font.render(subtitle, True, MUTED), (rect.x + 12, rect.y + preview_h + 44))

            pygame.display.flip()
            clock.tick(30)
    finally:
        pygame.quit()


def _tile_rects(
    items: list[dict[str, Any]],
    columns: int,
    start_x: int,
    header_h: int,
    tile_w: int,
    tile_h: int,
    gap: int,
    scroll: int,
) -> list[tuple[pygame.Rect, dict[str, Any]]]:
    rects = []
    for i, item in enumerate(items):
        row = i // columns
        col = i % columns
        x = start_x + col * (tile_w + gap)
        y = header_h + gap + row * (tile_h + gap) - scroll
        rects.append((pygame.Rect(x, y, tile_w, tile_h), item))
    return rects


def _preview_surface(image: np.ndarray | None, width: int, height: int, font: pygame.font.Font) -> pygame.Surface:
    surface = pygame.Surface((width, height))
    surface.fill(PREVIEW_BG)

    if image is None:
        label = font.render("No preview", True, MUTED)
        surface.blit(label, label.get_rect(center=(width // 2, height // 2)))
        return surface

    arr = np.asarray(image)
    if arr.ndim != 3 or arr.shape[0] <= 0 or arr.shape[1] <= 0 or arr.shape[2] < 3:
        return surface

    arr = arr[:, :, :3]
    if arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)

    src = pygame.surfarray.make_surface(np.ascontiguousarray(np.swapaxes(arr, 0, 1)))
    src_w, src_h = src.get_size()
    scale = min(width / max(src_w, 1), height / max(src_h, 1))
    dst_w = max(1, int(src_w * scale))
    dst_h = max(1, int(src_h * scale))
    scaled = pygame.transform.smoothscale(src, (dst_w, dst_h))
    surface.blit(scaled, ((width - dst_w) // 2, (height - dst_h) // 2))
    return surface


def _fit_text(font: pygame.font.Font, text: str, max_width: int) -> str:
    if font.size(text)[0] <= max_width:
        return text

    suffix = "..."
    while text and font.size(text + suffix)[0] > max_width:
        text = text[:-1]
    return text + suffix if text else suffix
