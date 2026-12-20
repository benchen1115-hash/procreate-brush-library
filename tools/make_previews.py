"""為每支筆刷產生「畫出來的效果」預覽圖 → brushes/previews/<id>.png

讀取 .brush 內真實的 Shape.png 筆尖，沿多條路徑模擬筆壓蓋印，
輸出在淺色紙面背景上的試筆圖，供網站詳情頁顯示。

用法： python tools/make_previews.py
"""
from __future__ import annotations

import io
import math
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
BRUSHES = ROOT / "brushes"
OUT = BRUSHES / "previews"

W, H = 900, 420
INK = (43, 36, 54)        # 深墨紫
PAPER = (253, 252, 250)   # 紙面


def load_tip(brush_path: Path) -> Image.Image:
    with zipfile.ZipFile(brush_path) as z:
        return Image.open(io.BytesIO(z.read("Shape.png"))).convert("L")


def stamp_stroke(canvas: np.ndarray, tip: Image.Image, path, base: float,
                 spacing: float, pressure) -> None:
    """沿 path（點序列）蓋印筆尖；base=最大直徑，spacing=間距比例，pressure(t)->0..1"""
    h, w = canvas.shape
    n = len(path) - 1
    acc = 0.0
    prev = None
    for i, (x, y) in enumerate(path):
        if prev is not None:
            acc += math.hypot(x - prev[0], y - prev[1])
        prev = (x, y)
        t = i / max(1, n)
        d = max(6.0, base * pressure(t))
        step = max(2.0, d * spacing)
        if i != 0 and acc < step:
            continue
        acc = 0.0
        size = int(round(d))
        stamp = np.asarray(tip.resize((size, size), Image.LANCZOS), np.float32) / 255.0
        x0, y0 = int(round(x)) - size // 2, int(round(y)) - size // 2
        sx0, sy0 = max(0, -x0), max(0, -y0)
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(w, x0 + size - sx0), min(h, y0 + size - sy0)
        if x1 <= x0 or y1 <= y0:
            continue
        region = canvas[y0:y1, x0:x1]
        np.maximum(region, stamp[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)], out=region)


def wave(y0: float, amp: float, freq: float, phase: float, x0=60, x1=None, steps=420):
    x1 = x1 if x1 is not None else W - 60
    return [(x0 + (x1 - x0) * i / steps,
             y0 + math.sin(i / steps * math.pi * 2 * freq + phase) * amp)
            for i in range(steps + 1)]


def pressure(t: float, start=0.35, peak=1.0, end=0.30) -> float:
    """起筆細→中段飽滿→收筆細。"""
    if t < 0.18:
        return start + (peak - start) * (t / 0.18) ** 0.7
    if t > 0.78:
        return end + (peak - end) * ((1 - t) / 0.22) ** 0.7
    return peak


def render(tip: Image.Image, spacing: float, paper: tuple[int, int, int]) -> Image.Image:
    canvas = np.zeros((H, W), np.float32)

    # 1) 主筆觸：粗細變化的波浪，看體積與濃淡
    stamp_stroke(canvas, tip, wave(120, 46, 1.15, 0.3), base=96, spacing=spacing,
                 pressure=lambda t: pressure(t, 0.30, 1.0, 0.26))
    # 2) 次筆觸：細線，看細節與筆鋒
    stamp_stroke(canvas, tip, wave(250, 30, 0.9, 2.1, x0=90, x1=W - 150), base=44,
                 spacing=spacing, pressure=lambda t: pressure(t, 0.22, 0.85, 0.20))
    # 3) 試塗：短促斜排，看密度與堆疊
    stroke3 = [(120 + i * 5.5, 350 - i * 0.55 + math.sin(i / 8) * 6) for i in range(96)]
    stamp_stroke(canvas, tip, stroke3, base=64, spacing=spacing,
                 pressure=lambda t: 0.55 + 0.45 * math.sin(t * math.pi))

    # 紙面：淡格線 + 極輕微顆粒
    paper_img = Image.new("RGB", (W, H), paper)
    gd = np.zeros((H, W), np.uint8)
    gd[::44, :] = 26
    gd[:, ::44] = 26
    grid = Image.fromarray(gd).filter(ImageFilter.GaussianBlur(0.4))
    paper_img = Image.composite(Image.new("RGB", (W, H), (226, 222, 232)),
                                paper_img, grid)
    grain = np.random.default_rng(7).integers(0, 14, (H, W), dtype=np.uint8)
    base_arr = np.asarray(paper_img, np.int16) - grain[..., None].astype(np.int16)

    ink = np.zeros((H, W, 3), np.float32)
    for c, v in enumerate(INK):
        ink[..., c] = v
    a = np.clip(canvas, 0, 1)[..., None]
    out = base_arr.astype(np.float32) * (1 - a) + ink * a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    spacing_of = {"morning-wash": 0.055, "graphite": 0.018, "halftone": 1.05,
                  "fern": 1.7, "peach-bloom": 0.07, "paper-grain": 0.10}
    papers = {"morning-wash": (252, 250, 254), "graphite": (252, 251, 249),
              "halftone": (253, 250, 251), "fern": (251, 253, 250),
              "peach-bloom": (254, 251, 249), "paper-grain": (252, 251, 253)}
    for brush in sorted(BRUSHES.glob("*.brush")):
        tip = load_tip(brush)
        img = render(tip, spacing_of.get(brush.stem, 0.1),
                     papers.get(brush.stem, PAPER))
        path = OUT / f"{brush.stem}.png"
        img.save(path, format="PNG", optimize=True)
        print(f"OK {path.relative_to(ROOT)}  {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
