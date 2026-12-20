"""為每支筆刷產生「畫出來的效果」預覽圖 → brushes/previews/<id>.png

讀取 .brush 內真實的 Shape.png 筆尖，沿多條路徑模擬筆壓蓋印，
輸出在淺色紙面背景上的試筆圖，供網站詳情頁顯示。

用法： python tools/make_previews.py
"""
from __future__ import annotations

import io
import math
import plistlib
import zipfile
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
BRUSHES = ROOT / "brushes"
OUT = BRUSHES / "previews"

W, H = 900, 420
INK = (43, 36, 54)        # 深墨紫
PAPER = (253, 252, 250)   # 紙面


def load_tip(brush_path: Path) -> Image.Image:
    with zipfile.ZipFile(brush_path) as z:
        return Image.open(io.BytesIO(z.read("Shape.png"))).convert("L")


def place(canvas: np.ndarray, tip: Image.Image, cx: float, cy: float,
          size: int, gain: float = 1.0) -> None:
    """在 (cx, cy) 蓋一個 size×size 的印記（over 疊加）。"""
    h, w = canvas.shape
    size = int(round(size))
    if size < 2:
        return
    stamp = np.asarray(tip.resize((size, size), Image.LANCZOS), np.float32) / 255.0
    x0, y0 = int(round(cx)) - size // 2, int(round(cy)) - size // 2
    sx0, sy0 = max(0, -x0), max(0, -y0)
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w, x0 + size - sx0), min(h, y0 + size - sy0)
    if x1 <= x0 or y1 <= y0:
        return
    region = canvas[y0:y1, x0:x1]
    s = stamp[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)] * gain
    np.clip(s + region * (1.0 - s), 0, 1, out=region)


def stamp_stroke(canvas: np.ndarray, tip: Image.Image, path, base: float,
                 spacing: float, pressure, gain: float = 1.0) -> None:
    """沿 path（點序列）蓋印筆尖；base=最大直徑，spacing=間距比例，
    pressure(t)->0..1，gain=單次印記濃度（<1 時重疊才會像真筆刷慢慢堆疊）。"""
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
        place(canvas, tip, x, y, d, gain)


def layout_tile(canvas: np.ndarray, tip: Image.Image, pitch: float,
                gain: float) -> None:
    """規律方格排列：用來展示網格、花邊、纖維這類「片狀」筆刷。"""
    h, w = canvas.shape
    y = pitch * 0.5
    while y < h:
        x = pitch * 0.5
        while x < w:
            place(canvas, tip, x, y, pitch * 1.06, gain)
            x += pitch
        y += pitch


def layout_scatter(canvas: np.ndarray, tip: Image.Image, seed: int,
                   count: int, lo: float, hi: float, gain: float) -> None:
    """散落排列：大小不一的獨立印記，用來展示印章型筆刷。"""
    h, w = canvas.shape
    rng = np.random.default_rng(seed)
    for _ in range(count):
        cx = rng.uniform(40, w - 40)
        cy = rng.uniform(40, h - 40)
        size = rng.uniform(lo, hi)
        place(canvas, tip, cx, cy, size, gain)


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
           edge: float = 0.0, seed: int = 0, gain: float = 1.0,
           mode: str = "stroke", pitch: float = 90.0,
           count: int = 14, lo: float = 70.0, hi: float = 150.0) -> Image.Image:
    canvas = np.zeros((H, W), np.float32)

    if mode == "tile":
        layout_tile(canvas, tip, pitch, gain)
    elif mode == "scatter":
        layout_scatter(canvas, tip, seed, count, lo, hi, gain)
    else:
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


def load_spacing(brush_path: Path) -> float:
    """從 .brush 讀回真實的 plotSpacing，讓試筆密度與實際筆刷一致。"""
    with zipfile.ZipFile(brush_path) as z:
        root = plistlib.loads(z.read("Brush.archive"))
    return float(root["$objects"][1].get("plotSpacing", 0.1))


# 每支筆刷的試筆設定：墨色、顆粒沉澱、邊緣沉澱、單次濃度、排列方式
STYLE: dict[str, dict] = {
    # 水彩
    "morning-wash": dict(ink=(74, 58, 118), mottle=0.42, edge=0.85, gain=0.45),
    "peach-bloom":  dict(ink=(176, 96, 78), mottle=0.34, edge=0.55, gain=0.40),
    "tidal-wash":   dict(ink=(44, 86, 130), mottle=0.46, edge=0.95, gain=0.42),
    "ink-bloom":    dict(ink=(40, 38, 52),  mottle=0.38, edge=0.80, gain=0.40),
    "pond-ripple":  dict(ink=(46, 96, 110), mottle=0.30, edge=0.45, gain=0.50),
    "dawn-mist":    dict(ink=(124, 112, 152), mottle=0.26, edge=0.20, gain=0.34),
    "salt-bloom":   dict(ink=(96, 78, 142), mottle=0.44, edge=0.70, gain=0.42),
    "cloud-veil":   dict(ink=(140, 132, 170), mottle=0.30, edge=0.15, gain=0.34),
    # 鉛筆素描
    "graphite":       dict(ink=(58, 55, 60), mottle=0.30, edge=0.0, gain=0.16),
    "soft-lead":      dict(ink=(74, 72, 80), mottle=0.26, edge=0.0, gain=0.20),
    "chalk-pastel":   dict(ink=(162, 96, 124), mottle=0.34, edge=0.10, gain=0.40),
    "crayon-doodle":  dict(ink=(204, 104, 56), mottle=0.30, edge=0.0, gain=0.45),
    "charcoal-smudge": dict(ink=(46, 44, 50), mottle=0.34, edge=0.0, gain=0.34),
    "cross-hatch":  dict(ink=(64, 60, 72), mode="tile", pitch=94, gain=0.62),
    "conte-sketch": dict(ink=(122, 78, 66), mottle=0.34, edge=0.0, gain=0.40),
    # 漫畫網點
    "halftone":      dict(ink=(137, 60, 98), mode="scatter", count=22, lo=54, hi=96, gain=0.95),
    "halftone-fine": dict(ink=(96, 74, 128), mode="tile", pitch=44, gain=0.95),
    "star-sparkle":  dict(ink=(198, 146, 44), mode="scatter", count=9, lo=110, hi=200, gain=1.0),
    "spray-mist":    dict(ink=(66, 92, 146), mode="scatter", count=18, lo=110, hi=190, gain=0.85),
    "ink-splatter":  dict(ink=(38, 34, 44),  mode="scatter", count=10, lo=100, hi=190, gain=1.0),
    "glitter-dust":  dict(ink=(148, 110, 56), mode="scatter", count=46, lo=40, hi=96, gain=0.9),
    "speed-lines":   dict(ink=(70, 74, 96), mode="tile", pitch=150, gain=0.72),
    # 植物印章
    "fern":          dict(ink=(56, 88, 66), mottle=0.10, edge=0.15, gain=0.95),
    "fern-sprig":    dict(ink=(46, 74, 58), mode="scatter", count=11, lo=90, hi=170, gain=0.95),
    "blossom-stamp": dict(ink=(198, 92, 122), mode="scatter", count=13, lo=80, hi=150, gain=0.95),
    "leaf-stamp":    dict(ink=(66, 112, 70), mode="scatter", count=14, lo=90, hi=165, gain=0.95),
    "moss-dots":     dict(ink=(98, 122, 70), mode="scatter", count=40, lo=44, hi=96, gain=0.75),
    "clover-stamp":  dict(ink=(74, 118, 78), mode="scatter", count=9, lo=95, hi=170, gain=0.95),
    "petal-fall":    dict(ink=(206, 120, 150), mode="scatter", count=13, lo=85, hi=165, gain=0.92),
    # 其他
    "paper-grain":   dict(ink=(96, 86, 124), mottle=0.30, edge=0.20, gain=0.55),
    "round-pen":     dict(ink=(44, 60, 112), gain=0.85),
    "marker-bold":   dict(ink=(38, 66, 120), gain=0.95),
    "flat-brush":    dict(ink=(58, 92, 124), gain=0.36),
    "acrylic-knife": dict(ink=(196, 78, 58), mottle=0.20, edge=0.25, gain=0.44),
    "spiral-doodle": dict(ink=(116, 72, 156), mode="scatter", count=12, lo=90, hi=170, gain=0.95),
    "grid-paper":    dict(ink=(118, 130, 164), mode="tile", pitch=156, gain=0.9),
    "washi-tape":    dict(ink=(124, 104, 86), mode="tile", pitch=170, gain=0.85),
    "lace-scallop":  dict(ink=(174, 92, 132), mode="tile", pitch=112, gain=0.95),
    "marble-vein":   dict(ink=(108, 104, 116), mode="tile", pitch=230, gain=0.62),
    "rain-streak":   dict(ink=(74, 96, 134), mode="tile", pitch=140, gain=0.70),
    "chevron-weave": dict(ink=(150, 96, 72), mode="tile", pitch=150, gain=0.78),
    "torn-paper":    dict(ink=(152, 132, 112), mode="tile", pitch=190, gain=0.78),
}

def make_web_assets() -> None:
    thumbs = BRUSHES / "thumbs"
    thumbs.mkdir(exist_ok=True)
    for brush in sorted(BRUSHES.glob("*.brush")):
        with Image.open(OUT / f"{brush.stem}.png") as image:
            image.thumbnail((600, 280), Image.Resampling.LANCZOS)
            image.save(thumbs / f"{brush.stem}.webp", quality=80, method=6)

    cover = Image.new("RGB", (1200, 630), "#e4d8ef")
    for (x, y), brush_id in zip(((18, 18), (609, 18), (18, 324), (609, 324)),
                                ("salt-bloom", "star-sparkle", "leaf-stamp", "cross-hatch")):
        with Image.open(OUT / f"{brush_id}.png") as image:
            cover.paste(ImageOps.fit(image, (573, 288), Image.Resampling.LANCZOS), (x, y))
    cover.save(BRUSHES / "share.jpg", quality=88, optimize=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    known: set[str] = set()
    for brush in sorted(BRUSHES.glob("*.brush")):
        cfg = dict(ink=INK, mottle=0.0, edge=0.0, gain=0.6, mode="stroke",
                   pitch=90.0, count=14, lo=70.0, hi=150.0)
        cfg.update(STYLE.get(brush.stem, {}))
        tip = load_tip(brush)
        spacing = load_spacing(brush)
        img = render(tip, spacing, PAPER, ink=cfg["ink"], mottle=cfg["mottle"],
                     edge=cfg["edge"], seed=zlib.crc32(brush.stem.encode()), gain=cfg["gain"],
                     mode=cfg["mode"], pitch=cfg["pitch"], count=cfg["count"],
                     lo=cfg["lo"], hi=cfg["hi"])
        path = OUT / f"{brush.stem}.png"
        img.save(path, format="PNG", optimize=True)
        known.add(path.name)
        tag = "" if brush.stem in STYLE else "  （預設配色，建議補 STYLE）"
        print(f"OK {path.relative_to(ROOT)}  {path.stat().st_size:,} bytes{tag}")

    for old in OUT.glob("*.png"):
        if old.name not in known:
            old.unlink()
            print(f"– 已移除過期 {old.name}")

    make_web_assets()

if __name__ == "__main__":
    main()
