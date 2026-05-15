import sys
from pathlib import Path

import cv2
import numpy as np
import pygame

from enhance.sliders import SliderPanel
from enhance.tile_picker import pick_tile


CAMERA_SLIDERS = [
    ("CLAHE clip", 0.5, 10.0, 3.0),
    ("Brightness", 0.0, 100.0, 50.0),
    ("Contrast", 0.0, 100.0, 50.0),
]
OUTPUT_ROW_H = 24
OUTPUT_W = 260


def _camera_indices() -> list[int]:
    indices = []
    for path in sorted(Path("/dev").glob("video*")):
        suffix = path.name.removeprefix("video")
        if suffix.isdigit():
            indices.append(int(suffix))
    return indices


def _camera_name(index: int) -> str:
    name_path = Path(f"/sys/class/video4linux/video{index}/name")
    try:
        name = name_path.read_text(encoding="utf-8").strip()
    except OSError:
        name = ""
    return name or f"Camera {index}"


def _device_path(index: int) -> str:
    return f"/dev/video{index}"


def _is_loopback(index: int) -> bool:
    name = _camera_name(index).lower()
    return any(token in name for token in ("loopback", "dummy video", "v4l2loopback"))


def _output_devices(input_index: int, selected: str | None = None) -> list[dict]:
    devices = [{"label": "Display only", "path": None}]
    for index in _camera_indices():
        if index == input_index or not _is_loopback(index):
            continue
        path = _device_path(index)
        devices.append({"label": f"{_camera_name(index)}", "path": path})

    if selected and all(item["path"] != selected for item in devices):
        devices.append({"label": selected, "path": selected})

    return devices


def _open_camera(index: int):
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        cap.release()
        return None
    return cap


def camera_tiles() -> list[dict]:
    tiles = []
    for index in _camera_indices():
        if _is_loopback(index):
            continue
        cap = _open_camera(index)
        if cap is None:
            continue

        ret, frame = cap.read()
        if ret and frame is not None:
            fh, fw = frame.shape[:2]
            image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            size = f"{fw}x{fh}"
        else:
            fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            image = None
            size = f"{fw}x{fh}" if fw and fh else "No preview"
        cap.release()

        tiles.append(
            {
                "title": _camera_name(index),
                "subtitle": f"Camera  /dev/video{index}  {size}",
                "image": image,
                "value": {"kind": "camera", "index": index},
            }
        )
    return tiles


def _select_output_device(cam_id: int, selected: str | None) -> str | None:
    devices = _output_devices(cam_id, selected)
    if len(devices) == 1:
        return selected

    tiles = [
        {
            "title": item["label"],
            "subtitle": item["path"] or "No virtual camera output",
            "image": None,
            "value": item["path"],
        }
        for item in devices
    ]
    picked = pick_tile("Select output device", tiles)
    return picked


def _open_virtual_camera(vdev: str | None, width: int, height: int):
    if not vdev:
        return None
    try:
        import pyfakewebcam
    except ImportError:
        print(
            "Virtual camera output requires pyfakewebcam:\n"
            "  pip install pyfakewebcam\n"
            "Running in display-only mode."
        )
        return None
    try:
        virtual_cam = pyfakewebcam.FakeWebcam(vdev, width, height)
        print(f"Streaming to {vdev}  ({width}x{height})")
        return virtual_cam
    except Exception as exc:
        print(f"Cannot open virtual camera {vdev}: {exc}\nRunning in display-only mode.")
        return None


def run_camera(cam_id: int, vdev: str | None = None) -> None:
    cap = _open_camera(cam_id)
    if cap is None:
        print(f"Cannot open camera {cam_id}")
        sys.exit(1)

    ret, frame = cap.read()
    if not ret:
        cap.release()
        print("Cannot read from camera")
        sys.exit(1)

    fh, fw = frame.shape[:2]

    vdev = _select_output_device(cam_id, vdev)
    output_devices = _output_devices(cam_id, vdev)
    virtual_cam = _open_virtual_camera(vdev, fw, fh)

    view_w, view_h = fw * 2, fh
    panel = SliderPanel(CAMERA_SLIDERS, view_h, view_w)

    pygame.init()
    screen = pygame.display.set_mode((view_w, view_h + SliderPanel.PANEL_H))
    pygame.display.set_caption(f"Camera {cam_id} - Q=quit")
    font = pygame.font.SysFont("arial", 14)
    clock = pygame.time.Clock()

    running = True
    dropdown_open = False
    while running:
        for event in pygame.event.get():
            consumed, dropdown_open, new_vdev = _handle_output_event(
                event,
                output_devices,
                dropdown_open,
                vdev,
                view_w,
                view_h,
            )
            if new_vdev != vdev:
                _close_virtual_camera(virtual_cam)
                vdev = new_vdev
                virtual_cam = _open_virtual_camera(vdev, fw, fh)
            if consumed:
                continue

            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_q, pygame.K_ESCAPE):
                running = False
            panel.handle_event(event)

        ret, frame = cap.read()
        if not ret:
            break

        vals = panel.vals()
        enhanced = _apply(
            frame,
            vals["CLAHE clip"],
            vals["Brightness"],
            vals["Contrast"],
        )

        original_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        enhanced_rgb = cv2.cvtColor(enhanced, cv2.COLOR_BGR2RGB)
        screen.blit(pygame.surfarray.make_surface(np.swapaxes(original_rgb, 0, 1)), (0, 0))
        screen.blit(pygame.surfarray.make_surface(np.swapaxes(enhanced_rgb, 0, 1)), (fw, 0))
        panel.draw(screen, font, label=f"Camera {cam_id}")
        _draw_output_dropdown(screen, font, output_devices, dropdown_open, vdev, view_w, view_h)
        pygame.display.flip()

        if virtual_cam is not None:
            try:
                virtual_cam.schedule_frame(enhanced_rgb)
            except Exception as exc:
                print(f"Virtual camera stopped ({exc}). Display only.")
                virtual_cam = None

        clock.tick(30)

    cap.release()
    _close_virtual_camera(virtual_cam)
    pygame.quit()


def _output_rect(view_w: int, view_h: int) -> pygame.Rect:
    return pygame.Rect(max(20, view_w - OUTPUT_W - 20), view_h + 6, OUTPUT_W, OUTPUT_ROW_H)


def _close_virtual_camera(virtual_cam) -> None:
    if virtual_cam is not None and hasattr(virtual_cam, "close"):
        try:
            virtual_cam.close()
        except Exception:
            pass


def _output_option_rects(view_w: int, view_h: int, count: int) -> list[pygame.Rect]:
    base = _output_rect(view_w, view_h)
    return [
        pygame.Rect(base.x, base.y + OUTPUT_ROW_H * (idx + 1), base.w, OUTPUT_ROW_H)
        for idx in range(count)
    ]


def _output_label(devices: list[dict], path: str | None) -> str:
    for item in devices:
        if item["path"] == path:
            return item["label"]
    return path or "Display only"


def _handle_output_event(
    event,
    devices: list[dict],
    dropdown_open: bool,
    current: str | None,
    view_w: int,
    view_h: int,
) -> tuple[bool, bool, str | None]:
    if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
        return False, dropdown_open, current

    if _output_rect(view_w, view_h).collidepoint(event.pos):
        return True, not dropdown_open, current

    if dropdown_open:
        for rect, item in zip(_output_option_rects(view_w, view_h, len(devices)), devices):
            if rect.collidepoint(event.pos):
                return True, False, item["path"]
        return True, False, current

    return False, dropdown_open, current


def _draw_output_dropdown(
    screen,
    font,
    devices: list[dict],
    dropdown_open: bool,
    current: str | None,
    view_w: int,
    view_h: int,
) -> None:
    rect = _output_rect(view_w, view_h)
    pygame.draw.rect(screen, (42, 42, 42), rect, border_radius=4)
    pygame.draw.rect(screen, (120, 120, 120), rect, width=1, border_radius=4)
    label = f"Output: {_output_label(devices, current)} v"
    screen.blit(font.render(label, True, (230, 230, 230)), (rect.x + 8, rect.y + 4))

    if not dropdown_open:
        return

    for opt_rect, item in zip(_output_option_rects(view_w, view_h, len(devices)), devices):
        active = item["path"] == current
        pygame.draw.rect(screen, (64, 64, 64) if active else (36, 36, 36), opt_rect)
        pygame.draw.rect(screen, (120, 120, 120), opt_rect, width=1)
        screen.blit(font.render(item["label"], True, (230, 230, 230)), (opt_rect.x + 8, opt_rect.y + 4))


def _apply(bgr: np.ndarray, clip: float, brightness: int, contrast: int) -> np.ndarray:
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    cl = cv2.createCLAHE(clipLimit=max(clip, 0.5), tileGridSize=(8, 8))
    out = cv2.cvtColor(cv2.merge((cl.apply(l), a, b)), cv2.COLOR_LAB2BGR)

    bv = int((brightness - 50) / 50 * 255)
    cv_val = int((contrast - 50) / 50 * 127)

    if bv != 0:
        shadow = max(bv, 0)
        hi = min(255 + bv, 255) if bv < 0 else 255
        out = cv2.addWeighted(out, (hi - shadow) / 255, out, 0, shadow)
    if cv_val != 0:
        f = 131 * (cv_val + 127) / (127 * (131 - cv_val))
        out = cv2.addWeighted(out, f, out, 0, 127 * (1 - f))

    return out
