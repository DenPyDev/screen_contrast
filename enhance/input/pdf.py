import io
import os
import sys
import tempfile

import cv2
import numpy as np

try:
    import fitz
    from PIL import Image
except ImportError:
    fitz = None
    Image = None

from enhance.filters import apply_processing, auto_levels, quantize_bins
from enhance.tile_picker import pick_tile
from enhance.tuning import tune_image


def require_pdf_dependencies() -> None:
    if fitz is None or Image is None:
        print("PDF mode requires: pip install PyMuPDF Pillow")
        sys.exit(1)


def _enhance(img_rgb: np.ndarray, vals: dict | None = None) -> np.ndarray:
    if vals is not None:
        return apply_processing(img_rgb, vals)

    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    gray = gray * gray
    rng = gray.max() - gray.min()
    if rng > 0:
        gray = (gray - gray.min()) / rng
    img = cv2.cvtColor((gray * 255).astype(np.uint8), cv2.COLOR_GRAY2RGB)

    img = auto_levels(img)

    gray_d = cv2.fastNlMeansDenoising(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), None, 10, 7, 21)
    img = cv2.cvtColor(gray_d, cv2.COLOR_GRAY2RGB)

    return quantize_bins(img, n_bins=25)


def choose_pdf_settings(in_path: str, page_limit: int = 0) -> dict | None:
    doc = fitz.open(in_path)
    try:
        n = doc.page_count if page_limit == 0 else min(page_limit, doc.page_count)
        if n <= 0:
            print("PDF has no pages to process.")
            return None

        selected = pick_tile("Select PDF page", _page_tiles(doc, n))
        if selected is None:
            return None

        preview = _render_page(doc, selected["page"])
        return tune_image(
            preview,
            f"Page {selected['page'] + 1}/{n}",
            return_on_save=True,
        )
    finally:
        doc.close()


def process_pdf(in_path: str, out_path: str, page_limit: int = 0, vals: dict | None = None) -> None:
    doc = fitz.open(in_path)
    n = doc.page_count if page_limit == 0 else min(page_limit, doc.page_count)

    with tempfile.TemporaryDirectory() as tmpdir:
        for page_idx in range(n):
            page = doc.load_page(page_idx)
            print(f"Page {page_idx + 1}/{n}")
            inserts = []

            for img_idx, item in enumerate(_page_images(page)):
                try:
                    xref = item[0]
                    rects = _image_rects(page, item)
                    if not rects:
                        print(f"  Image {img_idx} skipped: no page bbox")
                        continue
                    raw_img = Image.open(io.BytesIO(doc.extract_image(xref)["image"]))
                    enhanced = _enhance(np.array(raw_img.convert("RGB")), vals)
                    tmp_path = os.path.join(tmpdir, f"{page_idx}_{img_idx}.jpg")
                    cv2.imwrite(tmp_path, cv2.cvtColor(enhanced, cv2.COLOR_RGB2BGR))
                    inserts.extend((rect, tmp_path) for rect in rects)
                except Exception as exc:
                    print(f"  Image {img_idx} skipped: {exc}")

            for rect, path in inserts:
                page.draw_rect(rect, color=None, fill=(1, 1, 1), overlay=True)
                page.insert_image(rect, filename=path)

    doc.save(out_path, garbage=5, deflate=False)


def _page_tiles(doc, n: int) -> list[dict]:
    tiles = []
    for page_idx in range(n):
        try:
            image = _render_page(doc, page_idx, max_dim=420)
        except Exception:
            image = None
        page = doc.load_page(page_idx)
        tiles.append(
            {
                "title": f"Page {page_idx + 1}",
                "subtitle": f"{page.rect.width:.0f}x{page.rect.height:.0f}",
                "image": image,
                "value": {"page": page_idx},
            }
        )
    return tiles


def _render_page(doc, page_idx: int, max_dim: int = 1400) -> np.ndarray:
    page = doc.load_page(page_idx)
    rect = page.rect
    scale = min(max_dim / max(rect.width, rect.height, 1), 2.0)
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    return arr[:, :, :3].copy()


def _page_images(page) -> list[tuple]:
    if hasattr(page, "get_images"):
        return page.get_images(full=True)
    if hasattr(page, "get_image_list"):
        return page.get_image_list()
    return []


def _image_rects(page, item: tuple) -> list:
    if hasattr(page, "get_image_rects"):
        rects = page.get_image_rects(item)
    else:
        name = item[7] if len(item) > 7 else ""
        rects = [page.get_image_bbox(name)]
    return [rect for rect in rects if not _bad_rect(rect)]


def _bad_rect(rect) -> bool:
    is_empty = rect.is_empty() if callable(rect.is_empty) else rect.is_empty
    is_infinite = rect.is_infinite() if callable(rect.is_infinite) else rect.is_infinite
    return bool(is_empty or is_infinite)
