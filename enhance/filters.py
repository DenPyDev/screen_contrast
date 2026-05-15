import cv2
import numpy as np

DEFAULT_SLIDERS = [
    ("Brightness", -80, 80, 0),
    ("Contrast", 0.6, 3.0, 1.6),
    ("Gamma", 0.4, 3.0, 0.9),
    ("Saturation", 0.0, 3.0, 1.2),
    ("Sharpness", 0.0, 1.5, 0.6),
    ("BlackPoint", 0, 120, 20),
    ("WhitePoint", 135, 255, 235),
    ("CLAHE", 0.0, 2.5, 1.0),
]


def apply_processing(img: np.ndarray, vals: dict) -> np.ndarray:
    img = img.astype(np.float32)
    img = (img - 128) * vals["Contrast"] + 128 + vals["Brightness"]
    img = np.clip(img, 0, 255).astype(np.uint8)

    bp = int(vals["BlackPoint"])
    wp = max(int(vals["WhitePoint"]), bp + 1)
    img = np.clip((img.astype(np.float32) - bp) * 255 / (wp - bp), 0, 255).astype(np.uint8)

    img = gamma(img, vals["Gamma"])

    if vals["CLAHE"] > 0:
        img = clahe(img, clip_limit=vals["CLAHE"])

    img = saturation(img, vals["Saturation"])

    if vals["Sharpness"] > 0:
        img = sharpen(img, vals["Sharpness"])

    return img


def gamma(img: np.ndarray, value: float = 1.0) -> np.ndarray:
    inv = 1.0 / max(value, 1e-6)
    lut = np.array([(i / 255) ** inv * 255 for i in range(256)], dtype=np.uint8)
    return cv2.LUT(img, lut)


def clahe(img: np.ndarray, clip_limit: float = 2.0, tile_size: int = 8) -> np.ndarray:
    lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
    l, a, b = cv2.split(lab)
    cl = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_size, tile_size))
    lab = cv2.merge((cl.apply(l), a, b))
    return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)


def saturation(img: np.ndarray, factor: float = 1.0) -> np.ndarray:
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * factor, 0, 255)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def sharpen(img: np.ndarray, strength: float = 0.5) -> np.ndarray:
    blur = cv2.GaussianBlur(img, (0, 0), 1.0)
    return cv2.addWeighted(img, 1 + strength, blur, -strength, 0)


def auto_levels(img: np.ndarray, low_pct: float = 5, high_pct: float = 95) -> np.ndarray:
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
    lo = float(np.percentile(gray, low_pct))
    hi = float(np.percentile(gray, high_pct))
    out = (img.astype(np.float32) - lo) * 255.0 / max(hi - lo, 1)
    return np.clip(out, 0, 255).astype(np.uint8)


def quantize_bins(img: np.ndarray, n_bins: int = 25) -> np.ndarray:
    bins = [(256 // n_bins) * x for x in range(1, n_bins + 1)]
    out = np.digitize(img, bins).astype(np.float32)
    lo, hi = out.min(), out.max()
    if hi > lo:
        out = (out - lo) / (hi - lo) * 255
    return out.astype(np.uint8)


