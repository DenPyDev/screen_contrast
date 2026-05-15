import sys

from enhance.input.camera import camera_tiles, run_camera
from enhance.input.monitor import open_screen_capture, run_monitor, screen_tiles
from enhance.input.window import _open_display, run_window, window_tiles
from enhance.tile_picker import pick_tile


def run_source_picker(camera_output: str | None = None) -> None:
    tiles = []

    sct = open_screen_capture(exit_on_error=False)
    if sct is not None:
        tiles.extend(screen_tiles(sct))

    d = _open_display(exit_on_error=False)
    if d is not None:
        tiles.extend(window_tiles(d))

    tiles.extend(camera_tiles())

    if not tiles:
        print("No capturable sources found.")
        sys.exit(1)

    selected = pick_tile("Select source", tiles)
    if selected is None:
        sys.exit(0)

    if selected["kind"] == "screen":
        run_monitor(selected["index"], sct=sct)
    elif selected["kind"] == "window":
        run_window(selected["display"], selected["id"], selected["title"])
    elif selected["kind"] == "camera":
        run_camera(selected["index"], camera_output)
    else:
        print(f"Unknown source type: {selected['kind']}")
        sys.exit(1)


def run(_args) -> None:
    run_source_picker()
