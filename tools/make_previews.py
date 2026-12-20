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
                 spacing: float, pressure, gain: float = 1.0) -> None:
    """沿 path（點序列）蓋印筆尖；base=最大直徑，spacing=間距比例，
    pressure(t)->0..1，gain=單次印記濃度（<1 時重疊才會像真筆刷慢慢堆疊）。"""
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
        # 疊加合成（over）：新印記蓋上去，重疊處會像真實筆刷一樣慢慢堆疊變濃
        s = stamp[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)] * gain
        np.clip(s + region * (1.0 - s), 0, 1, out=region)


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


def smooth_noise(h: int, w: int, cells: int, seed: int) -> np.ndarray:
    """低頻平滑雜訊 0..1，用來做水彩顆粒沉澱。"""
    rng = np.random.default_rng(seed)
    small = rng.random((max(2, cells), max(2, cells))).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC)
    return np.asarray(img, np.float32) / 255.0


def render(tip: Image.Image, spacing: float, paper: tuple[int, int, int],
           ink: tuple[int, int, int], mottle: float = 0.0,
           edge: float = 0.0, seed: int = 0, gain: float = 1.0) -> Image.Image:
    canvas = np.zeros((H, W), np.float32)

    # 1) 主筆觸：粗細變化的波浪，看體積與濃淡
    stamp_stroke(canvas, tip, wave(120, 46, 1.15, 0.3), base=96, spacing=spacing,
                 pressure=lambda t: pressure(t, 0.30, 1.0, 0.26), gain=gain)
    # 2) 次筆觸：細線，看細節與筆鋒
    stamp_stroke(canvas, tip, wave(250, 30, 0.9, 2.1, x0=90, x1=W - 150), base=44,
                 spacing=spacing, pressure=lambda t: pressure(t, 0.22, 0.85, 0.20),
                 gain=gain)
    # 3) 試塗：短促斜排，看密度與堆疊
    stroke3 = [(120 + i * 5.5, 350 - i * 0.55 + math.sin(i / 8) * 6) for i in range(96)]
    stamp_stroke(canvas, tip, stroke3, base=64, spacing=spacing,
                 pressure=lambda t: 0.55 + 0.45 * math.sin(t * math.pi), gain=gain)

    a = np.clip(canvas, 0, 1)

    # 顆粒沉澱：水彩的顆粒改變的是「顏料濃度」而非透明度，
    # 所以做在顏色上（下方 ink 欄位），即使疊到飽和仍看得見紋理
    field = None
    if mottle > 0:
        m1 = smooth_noise(H, W, 26, seed + 11)
        m2 = smooth_noise(H, W, 70, seed + 12)
        field = 0.55 * m1 + 0.45 * m2

    # 邊緣沉澱（wet edge）：筆觸輪廓一圈顏料變濃，水彩最好認的特徵
    rim = None
    if edge > 0:
        # 用模糊前後的差分抓輪廓帶（比 4a(1-a) 寬且貼合形狀）
        blur = np.asarray(Image.fromarray((a * 255).astype(np.uint8), "L")
                          .filter(ImageFilter.GaussianBlur(6)), np.float32) / 255.0
        rim = np.clip(np.abs(a - blur) * 3.4, 0, 1) * edge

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

    # 顏料濃度：field 越大顏料越聚集（顏色越深），rim 再加深輪廓
    depth = np.ones((H, W), np.float32)
    if field is not None:
        # 以 1 為中心往兩邊擴散，mottle 越大顆粒對比越明顯
        depth *= np.clip(1.0 + mottle * (field - 0.5) * 2.6, 0.25, 1.9)
    if rim is not None:
        depth = np.clip(depth + rim * 0.85, 0, 1.9)

    ink_arr = np.zeros((H, W, 3), np.float32)
    for c, v in enumerate(ink):
        # 顏料濃度以「往黑壓」的方式加深，保持色相；對比拉大讓顆粒沉澱看得見
        ink_arr[..., c] = np.clip(v * (1.28 - 0.62 * depth), 0, 255)
    aa = a[..., None]
    out = base_arr.astype(np.float32) * (1 - aa) + ink_arr * aa
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    # 每支筆刷的試筆設定：間距、墨色、顆粒沉澱、邊緣沉澱
    style = {
        "morning-wash":  dict(spacing=0.05,  ink=(74, 58, 118), mottle=0.42, edge=0.85, gain=0.45),
        "graphite":      dict(spacing=0.018, ink=(58, 55, 60),  mottle=0.30, edge=0.0,  gain=0.16),
        "halftone":      dict(spacing=1.05,  ink=(137, 60, 98), mottle=0.0,  edge=0.0,  gain=0.9),
        "fern":          dict(spacing=1.7,   ink=(56, 88, 66),  mottle=0.10, edge=0.15, gain=0.95),
        "peach-bloom":   dict(spacing=0.06,  ink=(176, 96, 78), mottle=0.34, edge=0.55, gain=0.40),
        "paper-grain":   dict(spacing=0.10,  ink=(96, 86, 124), mottle=0.30, edge=0.20, gain=0.55),
    }
    papers = {"morning-wash": (252, 250, 254), "graphite": (252, 251, 249),
              "halftone": (253, 250, 251), "fern": (251, 253, 250),
              "peach-bloom": (254, 251, 249), "paper-grain": (252, 251, 253)}
    for i, brush in enumerate(sorted(BRUSHES.glob("*.brush"))):
        cfg = style.get(brush.stem, dict(spacing=0.1, ink=INK, mottle=0.0, edge=0.0))
        tip = load_tip(brush)
        img = render(tip, cfg["spacing"],
                     papers.get(brush.stem, PAPER),
                     ink=cfg["ink"], mottle=cfg["mottle"], edge=cfg["edge"],
                     seed=i * 17 + 3, gain=cfg["gain"])
        path = OUT / f"{brush.stem}.png"
        img.save(path, format="PNG", optimize=True)
        print(f"OK {path.relative_to(ROOT)}  {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
