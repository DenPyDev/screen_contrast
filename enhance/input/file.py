import os
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

from enhance.filters import apply_processing
from enhance.tile_picker import pick_tile
from enhance.tuning import tune_image


IMAGE_EXTS = {
    ".bmp",
    ".jpeg",
    ".jpg",
    ".png",
    ".tif",
    ".tiff",
    ".webp",
}
PDF_EXTS = {".pdf"}
SUPPORTED_EXTS = IMAGE_EXTS | PDF_EXTS


def run(args) -> None:
    src = _pick_file()
    if not src:
        sys.exit(0)

    ext = os.path.splitext(src)[1].lower()
    if ext not in SUPPORTED_EXTS:
        print(f"Unsupported file type: {ext or '(none)'}. Choose an image or PDF.")
        sys.exit(1)

    if ext in PDF_EXTS:
        _run_pdf(src)
        return

    _run_image(src)


def _run_image(src: str, output: str | None = None) -> None:
    if not os.path.isfile(src):
        print(f"File not found: {src}")
        sys.exit(1)

    img_bgr = cv2.imread(src)
    if img_bgr is None:
        print(f"Cannot read image: {src}")
        sys.exit(1)

    img = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)

    _interactive(img, src, output)


def _run_pdf(src: str, output: str | None = None) -> None:
    if not os.path.isfile(src):
        print(f"File not found: {src}")
        sys.exit(1)

    from enhance.input.pdf import choose_pdf_settings, process_pdf, require_pdf_dependencies

    require_pdf_dependencies()
    dest = output or _default_out(src)
    vals = choose_pdf_settings(src)
    if vals is None:
        sys.exit(0)
    process_pdf(src, dest, vals=vals)
    print(f"Saved: {dest}")


def _default_out(path: str) -> str:
    base, ext = os.path.splitext(path)
    return f"{base}_enhanced{ext or '.jpg'}"


def _pick_file() -> str | None:
    title = "Select image or PDF"
    patterns = [f"*{ext}" for ext in sorted(SUPPORTED_EXTS)]
    if shutil.which("zenity"):
        return _pick_file_zenity(title, patterns)
    if shutil.which("kdialog"):
        return _pick_file_kdialog(title, patterns)
    path = _pick_file_tk(title, patterns)
    if path:
        return path
    try:
        return _pick_file_pygame(title)
    except Exception as exc:
        print(f"Cannot open file picker: {exc}")
        return None


def _pick_file_zenity(title: str, patterns: list[str]) -> str | None:
    result = subprocess.run(
        [
            "zenity",
            "--file-selection",
            f"--title={title}",
            f"--file-filter=Images and PDFs | {' '.join(patterns)}",
        ],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def _pick_file_kdialog(title: str, patterns: list[str]) -> str | None:
    result = subprocess.run(
        [
            "kdialog",
            "--title",
            title,
            "--getopenfilename",
            ".",
            f"{' '.join(patterns)}|Images and PDFs",
        ],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def _pick_file_tk(title: str, patterns: list[str]) -> str | None:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        return None

    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askopenfilename(
            title=title,
            filetypes=[
                ("Images and PDFs", " ".join(patterns)),
                ("Images", " ".join(f"*{ext}" for ext in sorted(IMAGE_EXTS))),
                ("PDF", "*.pdf"),
            ],
        )
        root.destroy()
    except Exception:
        return None

    return path or None


def _pick_file_pygame(title: str) -> str | None:
    if sys.platform.startswith("linux") and not (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        print("Cannot open file picker: DISPLAY/WAYLAND_DISPLAY is not set.")
        return None

    current = Path.cwd()
    while True:
        items = _file_tiles(current)
        if not items:
            print(f"No image/PDF files found in {current}")
            return None

        selected = pick_tile(f"{title}: {current}", items)
        if selected is None:
            return None
        if selected["kind"] == "dir":
            current = selected["path"]
            continue
        return str(selected["path"])


def _file_tiles(directory: Path) -> list[dict]:
    items = []
    parent = directory.parent
    if parent != directory:
        items.append(
            {
                "title": "..",
                "subtitle": str(parent),
                "image": None,
                "value": {"kind": "dir", "path": parent},
            }
        )

    try:
        children = sorted(directory.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except OSError as exc:
        print(f"Cannot read directory {directory}: {exc}")
        return items

    for child in children:
        if child.is_dir():
            items.append(
                {
                    "title": child.name,
                    "subtitle": "Folder",
                    "image": None,
                    "value": {"kind": "dir", "path": child},
                }
            )
        elif child.suffix.lower() in SUPPORTED_EXTS:
            items.append(
                {
                    "title": child.name,
                    "subtitle": "PDF" if child.suffix.lower() in PDF_EXTS else "Image",
                    "image": _file_preview(child),
                    "value": {"kind": "file", "path": child},
                }
            )
    return items


def _file_preview(path: Path) -> np.ndarray | None:
    if path.suffix.lower() not in IMAGE_EXTS:
        return None
    img = cv2.imread(str(path))
    if img is None:
        return None
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def _interactive(img: np.ndarray, src_path: str, out_path: str | None) -> None:
    def save(vals: dict) -> None:
        dest = out_path or _default_out(src_path)
        result = apply_processing(img, vals)
        cv2.imwrite(dest, cv2.cvtColor(result, cv2.COLOR_RGB2BGR))
        print(f"Saved: {dest}")

    tune_image(img, os.path.basename(src_path), save_callback=save)
