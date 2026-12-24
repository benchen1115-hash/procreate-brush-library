"""為每支筆刷產生「畫出來的效果」預覽圖 → brushes/previews/<id>.png

讀取 .brush 內真實的 Shape.png 筆尖，沿多條路徑模擬筆壓蓋印，
輸出在淺色紙面背景上的試筆圖，供網站詳情頁顯示。

用法： python tools/make_previews.py
"""
from __future__ import annotations

import argparse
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


def spec_path(points):
    """以三個控制點排出一條弧形試筆，座標以畫布比例表示。"""
    (ax, ay), (bx, by), (cx, cy) = points
    return [
        (W * (ax * (1-t)**2 + 2 * bx * t * (1-t) + cx * t**2),
         H * (ay * (1-t)**2 + 2 * by * t * (1-t) + cy * t**2))
        for t in np.linspace(0, 1, 220)
    ]


# 首頁用的試筆構圖：全尺寸詳情圖仍保留原本的對照排法。
STUDIES = {
    "morning-wash": "sweep", "peach-bloom": "bloom", "tidal-wash": "tide",
    "ink-bloom": "slash", "pond-ripple": "paired", "dawn-mist": "veil",
    "salt-bloom": "bloom", "cloud-veil": "cluster",
    "graphite": "pencil", "soft-lead": "arc", "chalk-pastel": "swatches",
    "crayon-doodle": "scribble", "charcoal-smudge": "smudge",
    "cross-hatch": "pattern", "conte-sketch": "slash",
    "halftone": "band", "halftone-fine": "pattern", "star-sparkle": "constellation",
    "spray-mist": "sweep", "ink-splatter": "paired", "glitter-dust": "veil",
    "speed-lines": "band", "fern": "hero", "fern-sprig": "cluster",
    "blossom-stamp": "constellation", "leaf-stamp": "paired", "moss-dots": "veil",
    "clover-stamp": "hero", "petal-fall": "sweep",
    "paper-grain": "veil", "round-pen": "arc", "marker-bold": "scribble",
    "flat-brush": "swatches", "acrylic-knife": "slash", "spiral-doodle": "paired",
    "grid-paper": "pattern", "washi-tape": "band", "lace-scallop": "band",
    "marble-vein": "pattern", "rain-streak": "veil", "chevron-weave": "pattern",
    "torn-paper": "swatches",
    "backrun-wash": "bloom", "matte-gouache": "swatches",
    "mechanical-pencil": "pencil", "stipple-pen": "veil",
    "lightning-stamp": "hero", "focus-burst": "solo",
    "pine-sprig": "paired", "eucalyptus-stamp": "hero",
    "dry-brush-rake": "slash", "denim-weave": "pattern",
    "postmark-stamp": "paired", "cobble-pattern": "pattern",
    "blotted-watercolor": "bloom", "water-bead-stamp": "constellation", "ricepaper-wash": "tide",
    "broken-pencil": "pencil", "fine-pen-hatch": "band", "broad-chalk": "swatches",
    "speech-balloon": "solo", "impact-frame": "solo", "line-screentone": "pattern",
    "ginkgo-stamp": "paired", "reed-stamp": "hero", "camellia-stamp": "constellation",
    "calligraphy-chisel": "scribble", "square-marker": "arc", "rough-burlap": "pattern",
    "checkerboard": "pattern", "bamboo-basketry": "pattern", "hand-stitches": "band",
    "sponge-wash": "bloom", "glow-ring": "paired", "twin-lead": "arc",
    "graphite-rubbing": "smudge", "exclaim-stamp": "hero", "comic-puff": "solo",
    "maple-stamp": "paired", "wheat-stamp": "hero", "split-quill": "scribble",
    "dash-dot": "band", "leather-grain": "pattern", "hex-tile": "pattern",
    "coffee-ring": "paired", "indigo-dip": "tide", "wet-on-wet": "veil",
    "aurora": "band", "iridescent": "constellation",
    "silverpoint": "pencil", "charcoal-block": "swatches", "tri-hatch": "pattern",
    "eraser": "smudge", "contour-lead": "arc",
    "dot-gradient": "pattern", "heart-burst": "constellation", "motion-swish": "band",
    "panel-frame": "paired", "wave-tone": "pattern",
    "lotus-stamp": "solo", "rose-stamp": "hero", "cactus-stamp": "paired",
    "acorn-stamp": "cluster", "vine-corner": "arc",
    "gold-leaf": "veil", "seal-stamp": "solo", "seigaiha": "pattern",
    "music-note": "constellation",
    "tea-stain": "paired", "alcohol-ink": "hero", "granulation": "veil",
    "lift-edge": "slash", "bloom-burst": "bloom", "mist-layer": "tide",
    "wet-edge-arc": "arc", "pigment-pool": "solo", "wash-gradient": "swatches",
    "sun-bleach": "cluster",
    "carbon-pencil": "pencil", "colored-pencil": "scribble", "hatch-fan": "pattern",
    "cross-stipple": "veil", "wood-grain-lead": "smudge", "sketch-flick": "slash",
    "soft-blend": "arc", "charcoal-dust": "veil", "graphite-sharpen": "pencil",
    "paper-tooth": "swatches",
    "question-stamp": "constellation", "bang-word": "solo", "sweat-drop": "cluster",
    "sleep-z": "band", "dot-mesh": "pattern", "halftone-ring": "constellation",
    "comic-cross": "paired", "speed-dash": "band", "burst-star": "hero",
    "tone-mist": "veil",
    "monstera": "hero", "lavender": "paired", "sunflower": "solo",
    "tulip": "cluster", "pine-cone": "pattern", "mushroom": "constellation",
    "ivy-leaf": "paired", "bamboo-leaf": "arc", "berry-branch": "slash",
    "lotus-pod": "bloom",
    "washi-tape-stripe": "band", "postage-stamp": "paired", "folder-tab": "solo",
    "arrow-sketch": "constellation", "constellation-map": "pattern",
    "cork-texture": "pattern", "terrazzo": "constellation", "chain-link": "band",
    "fabric-pleat": "pattern", "clip-paper": "paired",
    "snow-wash": "tide", "mulled-wine": "bloom", "fir-wash": "swatches",
    "candle-glow": "solo", "frost-pencil": "pencil", "knit-sketch": "pattern",
    "charcoal-snow": "smudge", "ribbon-leads": "arc",
    "snowflake-stamp": "constellation", "ornament-bauble": "cluster",
    "jingle-bell": "paired", "candy-cane": "band",
    "holly-sprig": "hero", "mistletoe": "paired", "fir-branch": "cluster",
    "poinsettia": "solo", "gingerbread": "constellation", "gift-box": "solo",
    "bethlehem-star": "hero", "stocking": "band",
}


def layout_study(canvas, tip, spacing, style, seed, gain):
    def stroke(a, b, c, size, strength=1, start=.38, end=.23):
        stamp_stroke(canvas, tip, spec_path((a, b, c)), size, spacing,
                     lambda t: pressure(t, start, 1, end), gain * strength)

    def stamp(x, y, size, strength=1):
        place(canvas, tip, x * W, y * H, size, min(1, gain * strength))

    if style == "solo":
        stamp(.50,.50,400)
    elif style in {"bloom", "hero", "paired", "cluster", "constellation"}:
        marks = {
            "bloom": [(.42,.56,360),(.63,.43,285),(.75,.68,95),(.22,.34,75)],
            "hero": [(.48,.52,390),(.26,.64,170),(.73,.42,165)],
            "paired": [(.35,.58,300),(.65,.40,255),(.81,.65,100),(.17,.34,92)],
            "cluster": [(.34,.54,255),(.47,.49,285),(.63,.59,215),(.75,.39,165),(.21,.65,100)],
            "constellation": [(.48,.49,285),(.28,.32,105),(.66,.31,125),(.76,.58,170),(.32,.70,155),(.59,.73,86)],
        }[style]
        for x, y, size in marks:
            stamp(x, y, size, 1.9 if style == "bloom" else 1.18)
    elif style == "pattern":
        layout_tile(canvas, tip, 153, gain)
    elif style == "band":
        for x, y in ((.19,.62),(.36,.55),(.53,.48),(.70,.41),(.87,.34)):
            stamp(x,y,225,1.3)
    elif style == "tide":
        for y, size in ((.31,90),(.48,126),(.66,66)):
            stroke((.13,y+.12),(.55,y-.36),(.88,y),size)
    elif style == "pencil":
        for i in range(12):
            x = .25 + .041 * i
            stroke((x-.09,.78),(x+.09,.46),(x+.08,.24),22+(i%4)*7,.60+i*.035)
        stroke((.15,.75),(.43,.92),(.81,.73),21,.6)
    elif style == "arc":
        stroke((.15,.70),(.50,-.24),(.85,.66),65,1,.66,.46)
        stroke((.20,.76),(.49,.99),(.75,.68),29,.70)
    elif style == "swatches":
        for i, size in enumerate((115,145,87)):
            x = .24+i*.22
            stroke((x-.06,.72),(x+.02,.61),(x+.12,.30),size,.85, .80,.70)
    elif style == "scribble":
        points = [(W*(.17 + .66*t), H*(.51+.22*math.sin(t*6*math.pi)))
                  for t in np.linspace(0,1,420)]
        stamp_stroke(canvas, tip, points, 66, spacing, lambda t: pressure(t,.5,1,.4), gain)
    elif style == "smudge":
        for i, size in enumerate((164,132,84)):
            stroke((.20+i*.05,.68-i*.13),(.45,.59-i*.08),(.80,.41-i*.06),size,.51)
    elif style == "slash":
        stroke((.15,.76),(.51,.62),(.84,.22),143,.85,.6,.28)
        stroke((.36,.78),(.60,.67),(.80,.51),44,.50)
    elif style == "veil":
        rng = np.random.default_rng(seed)
        for t in np.linspace(0,1,23):
            stamp(.09+.82*t, .56-.18*math.sin(t*math.pi)+rng.uniform(-.25,.25),
                  rng.uniform(110,265), .52)
    else:
        stroke((.13,.57),(.49,1.03),(.85,.28),155)
        stroke((.21,.76),(.44,.83),(.76,.64),50,.59)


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
           count: int = 14, lo: float = 70.0, hi: float = 150.0,
           study: str | None = None) -> Image.Image:
    canvas = np.zeros((H, W), np.float32)

    if study:
        layout_study(canvas, tip, spacing, study, seed, gain)
    elif mode == "tile":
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
    "backrun-wash": dict(ink=(95, 54, 143), mottle=.56, edge=.82, gain=.70),
    "matte-gouache": dict(ink=(164, 59, 87), mottle=.08, edge=.05, gain=.85),
    "mechanical-pencil": dict(ink=(56, 58, 68), mottle=.15, gain=.49),
    "stipple-pen": dict(ink=(92, 62, 57), mode="scatter", count=15, lo=95, hi=175, gain=.92),
    "lightning-stamp": dict(ink=(164, 100, 26), mode="scatter", count=10, lo=80, hi=175, gain=.94),
    "focus-burst": dict(ink=(58, 47, 82), mode="scatter", count=4, lo=185, hi=275, gain=.94),
    "pine-sprig": dict(ink=(37, 85, 68), mode="scatter", count=9, lo=125, hi=210, gain=.93),
    "eucalyptus-stamp": dict(ink=(73, 114, 91), mode="scatter", count=9, lo=120, hi=195, gain=.93),
    "dry-brush-rake": dict(ink=(105, 67, 48), gain=.62),
    "denim-weave": dict(ink=(54, 79, 132), mode="tile", pitch=170, gain=.90),
    "postmark-stamp": dict(ink=(150, 53, 57), mode="scatter", count=7, lo=130, hi=200, gain=.92),
    "cobble-pattern": dict(ink=(90, 91, 105), mode="tile", pitch=208, gain=.81),
    "blotted-watercolor": dict(ink=(151,76,48), mottle=.58,edge=.55,gain=.43),
    "water-bead-stamp": dict(ink=(57,116,149),mode="scatter",count=13,lo=84,hi=155,edge=.36,gain=.85),
    "ricepaper-wash": dict(ink=(56,108,102),mottle=.46,edge=.38,gain=.41),
    "broken-pencil": dict(ink=(66,56,57),mottle=.24,gain=.65),
    "fine-pen-hatch": dict(ink=(82,56,51),mode="tile",pitch=150,gain=.87),
    "broad-chalk": dict(ink=(170,99,123),mottle=.27,gain=.50),
    "speech-balloon": dict(ink=(67,76,112),mode="scatter",count=5,lo=155,hi=245,gain=1),
    "impact-frame": dict(ink=(187,83,47),mode="scatter",count=5,lo=145,hi=229,gain=1),
    "line-screentone": dict(ink=(104,71,145),mode="tile",pitch=165,gain=.88),
    "ginkgo-stamp": dict(ink=(153,110,48),mode="scatter",count=10,lo=90,hi=190,gain=.99),
    "reed-stamp": dict(ink=(103,105,66),mode="scatter",count=8,lo=140,hi=230,gain=.98),
    "camellia-stamp": dict(ink=(168,75,107),mode="scatter",count=11,lo=100,hi=172,gain=.97),
    "calligraphy-chisel": dict(ink=(68,50,95),gain=.84),
    "square-marker": dict(ink=(39,99,132),gain=.91),
    "rough-burlap": dict(ink=(142,104,69),mode="tile",pitch=199,gain=.92),
    "checkerboard": dict(ink=(87,91,134),mode="tile",pitch=144,gain=.97),
    "bamboo-basketry": dict(ink=(133,103,55),mode="tile",pitch=188,gain=.88),
    "hand-stitches": dict(ink=(123,73,87),mode="tile",pitch=165,gain=.97),
    "sponge-wash": dict(ink=(126,80,155),mottle=.40,edge=.37,gain=.55),
    "glow-ring": dict(ink=(52,119,154),mode="scatter",count=8,lo=112,hi=195,edge=.45,gain=.91),
    "twin-lead": dict(ink=(67,54,79),gain=.63),
    "graphite-rubbing": dict(ink=(68,68,79),mottle=.39,gain=.49),
    "exclaim-stamp": dict(ink=(199,88,44),mode="scatter",count=11,lo=100,hi=185,gain=.98),
    "comic-puff": dict(ink=(84,92,130),mode="scatter",count=5,lo=155,hi=240,gain=.98),
    "maple-stamp": dict(ink=(160,74,49),mode="scatter",count=9,lo=105,hi=205,gain=.98),
    "wheat-stamp": dict(ink=(144,107,46),mode="scatter",count=9,lo=106,hi=210,gain=.98),
    "split-quill": dict(ink=(58,54,116),gain=.79),
    "dash-dot": dict(ink=(56,115,120),mode="tile",pitch=173,gain=.96),
    "leather-grain": dict(ink=(107,64,40),mode="tile",pitch=182,mottle=.35,gain=.84),
    "hex-tile": dict(ink=(57,106,87),mode="tile",pitch=184,gain=.94),
    "coffee-ring": dict(ink=(120,74,52),mottle=.32,edge=.55,gain=.72),
    "indigo-dip": dict(ink=(38,66,132),mottle=.38,edge=.32,gain=.48),
    "wet-on-wet": dict(ink=(86,72,146),mottle=.45,edge=.25,gain=.30),
    "aurora": dict(ink=(52,132,136),mottle=.28,edge=.20,gain=.36),
    "iridescent": dict(ink=(128,86,148),mottle=.42,edge=.18,gain=.68),
    "silverpoint": dict(ink=(62,68,84),gain=.58),
    "charcoal-block": dict(ink=(48,46,54),mottle=.32,gain=.42),
    "tri-hatch": dict(ink=(70,62,78),mode="tile",pitch=150,gain=.80),
    "eraser": dict(ink=(110,102,116),mottle=.22,gain=.36),
    "contour-lead": dict(ink=(72,62,66),mottle=.25,gain=.54),
    "dot-gradient": dict(ink=(142,58,96),mode="tile",pitch=166,gain=.96),
    "heart-burst": dict(ink=(196,72,104),mode="scatter",count=9,lo=100,hi=190,gain=.98),
    "motion-swish": dict(ink=(58,72,110),mode="tile",pitch=168,gain=.88),
    "panel-frame": dict(ink=(44,42,64),mode="scatter",count=5,lo=150,hi=240,gain=.98),
    "wave-tone": dict(ink=(54,104,116),mode="tile",pitch=160,gain=.88),
    "lotus-stamp": dict(ink=(176,90,118),gain=.98),
    "rose-stamp": dict(ink=(158,62,78),mode="scatter",count=8,lo=110,hi=200,gain=.98),
    "cactus-stamp": dict(ink=(56,112,80),mode="scatter",count=8,lo=110,hi=195,gain=.98),
    "acorn-stamp": dict(ink=(118,76,46),mode="scatter",count=10,lo=95,hi=175,gain=.98),
    "vine-corner": dict(ink=(64,100,72),mode="scatter",count=7,lo=130,hi=215,gain=.96),
    "gold-leaf": dict(ink=(176,132,42),mottle=.25,edge=.22,gain=.78),
    "seal-stamp": dict(ink=(184,58,48),gain=1.0),
    "seigaiha": dict(ink=(48,82,136),mode="tile",pitch=190,gain=.92),
    "music-note": dict(ink=(96,64,138),mode="scatter",count=10,lo=95,hi=175,gain=.98),
    "tea-stain": dict(ink=(126,88,52),mottle=.32,edge=.62,gain=.72),
    "alcohol-ink": dict(ink=(58,82,138),mottle=.42,edge=.72,gain=.46),
    "granulation": dict(ink=(92,70,118),mottle=.55,edge=.25,gain=.62),
    "lift-edge": dict(ink=(176,98,64),mottle=.28,edge=.40,gain=.48),
    "bloom-burst": dict(ink=(152,62,112),mottle=.38,edge=.78,gain=.52),
    "mist-layer": dict(ink=(118,132,164),mottle=.30,edge=.12,gain=.32),
    "wet-edge-arc": dict(ink=(46,104,120),mottle=.30,edge=.88,gain=.70),
    "pigment-pool": dict(ink=(64,60,118),mottle=.46,edge=.80,gain=.58),
    "wash-gradient": dict(ink=(62,104,88),mottle=.34,edge=.30,gain=.42),
    "sun-bleach": dict(ink=(148,128,86),mottle=.48,edge=.34,gain=.44),
    "carbon-pencil": dict(ink=(42,40,48),mottle=.26,gain=.52),
    "colored-pencil": dict(ink=(196,98,74),mottle=.30,gain=.48),
    "hatch-fan": dict(ink=(78,66,92),mode="tile",pitch=145,gain=.82),
    "cross-stipple": dict(ink=(68,72,84),mode="tile",pitch=120,gain=.78),
    "wood-grain-lead": dict(ink=(98,72,52),mottle=.25,gain=.48),
    "sketch-flick": dict(ink=(54,52,68),gain=.78),
    "soft-blend": dict(ink=(96,86,104),mottle=.18,gain=.34),
    "charcoal-dust": dict(ink=(52,50,58),mottle=.35,gain=.60),
    "graphite-sharpen": dict(ink=(60,62,74),gain=.66),
    "paper-tooth": dict(ink=(84,78,72),mottle=.38,gain=.46),
    "question-stamp": dict(ink=(62,108,148),mode="scatter",count=9,lo=100,hi=180,gain=.98),
    "bang-word": dict(ink=(194,82,44),gain=1.0),
    "sweat-drop": dict(ink=(56,114,158),mode="scatter",count=10,lo=85,hi=160,gain=.96),
    "sleep-z": dict(ink=(104,84,144),mode="scatter",count=6,lo=120,hi=210,gain=.98),
    "dot-mesh": dict(ink=(130,62,104),mode="tile",pitch=132,gain=.92),
    "halftone-ring": dict(ink=(48,92,124),mode="scatter",count=8,lo=115,hi=200,gain=.96),
    "comic-cross": dict(ink=(186,64,58),mode="scatter",count=8,lo=100,hi=180,gain=.98),
    "speed-dash": dict(ink=(62,74,102),mode="tile",pitch=158,gain=.86),
    "burst-star": dict(ink=(198,132,36),mode="scatter",count=7,lo=110,hi=200,gain=.98),
    "tone-mist": dict(ink=(96,78,132),mottle=.36,gain=.66),
    "monstera": dict(ink=(42,96,68),gain=.98),
    "lavender": dict(ink=(110,82,152),mode="scatter",count=9,lo=110,hi=195,gain=.97),
    "sunflower": dict(ink=(190,138,36),gain=.99),
    "tulip": dict(ink=(188,74,104),mode="scatter",count=8,lo=110,hi=195,gain=.98),
    "pine-cone": dict(ink=(116,76,48),mode="scatter",count=8,lo=105,hi=185,gain=.97),
    "mushroom": dict(ink=(162,72,62),mode="scatter",count=9,lo=95,hi=175,gain=.98),
    "ivy-leaf": dict(ink=(48,104,72),mode="scatter",count=10,lo=90,hi=170,gain=.97),
    "bamboo-leaf": dict(ink=(66,118,78),gain=.96),
    "berry-branch": dict(ink=(138,52,82),mode="scatter",count=8,lo=115,hi=200,gain=.97),
    "lotus-pod": dict(ink=(74,110,82),gain=.98),
    "washi-tape-stripe": dict(ink=(176,124,144),mode="tile",pitch=180,gain=.84),
    "postage-stamp": dict(ink=(64,92,136),mode="scatter",count=7,lo=120,hi=200,gain=.96),
    "folder-tab": dict(ink=(82,88,120),gain=.98),
    "arrow-sketch": dict(ink=(176,92,52),mode="scatter",count=8,lo=110,hi=195,gain=.96),
    "constellation-map": dict(ink=(62,68,124),mode="tile",pitch=205,gain=.90),
    "cork-texture": dict(ink=(148,104,66),mode="tile",pitch=186,gain=.86),
    "terrazzo": dict(ink=(108,86,138),mode="tile",pitch=196,gain=.94),
    "chain-link": dict(ink=(78,86,96),mode="tile",pitch=170,gain=.90),
    "fabric-pleat": dict(ink=(112,92,124),mode="tile",pitch=150,gain=.84),
    "clip-paper": dict(ink=(66,98,118),mode="scatter",count=9,lo=100,hi=185,gain=.96),
    # 聖誕特輯
    "snow-wash": dict(ink=(84,116,158),mottle=.34,edge=.42,gain=.40),
    "mulled-wine": dict(ink=(142,42,58),mottle=.44,edge=.80,gain=.44),
    "fir-wash": dict(ink=(38,94,68),mottle=.28,edge=.35,gain=.40),
    "candle-glow": dict(ink=(204,138,48),mottle=.24,edge=.18,gain=.36),
    "frost-pencil": dict(ink=(84,114,146),mottle=.28,gain=.50),
    "knit-sketch": dict(ink=(148,72,84),mode="tile",pitch=148,gain=.84),
    "charcoal-snow": dict(ink=(44,46,58),mottle=.36,gain=.48),
    "ribbon-leads": dict(ink=(166,54,70),gain=.74),
    "snowflake-stamp": dict(ink=(62,112,158),mode="scatter",count=9,lo=100,hi=185,gain=.98),
    "ornament-bauble": dict(ink=(166,48,62),gain=.98),
    "jingle-bell": dict(ink=(188,134,42),mode="scatter",count=8,lo=105,hi=185,gain=.98),
    "candy-cane": dict(ink=(182,58,68),mode="scatter",count=7,lo=115,hi=205,gain=.98),
    "holly-sprig": dict(ink=(42,102,62),mode="scatter",count=8,lo=115,hi=205,gain=.98),
    "mistletoe": dict(ink=(56,104,76),mode="scatter",count=8,lo=110,hi=195,gain=.98),
    "fir-branch": dict(ink=(34,88,66),mode="scatter",count=8,lo=115,hi=205,gain=.98),
    "poinsettia": dict(ink=(182,52,66),gain=.99),
    "gingerbread": dict(ink=(146,90,52),mode="scatter",count=8,lo=110,hi=195,gain=.98),
    "gift-box": dict(ink=(164,56,76),gain=.98),
    "bethlehem-star": dict(ink=(198,146,44),gain=1.0),
    "stocking": dict(ink=(156,56,64),mode="scatter",count=8,lo=110,hi=195,gain=.98),
}

def make_web_assets(missing_only: bool = False) -> None:
    thumbs = BRUSHES / "thumbs"
    thumbs.mkdir(exist_ok=True)
    tips = BRUSHES / "tips"
    tips.mkdir(exist_ok=True)
    masks = BRUSHES / "masks"
    masks.mkdir(exist_ok=True)
    for brush in sorted(BRUSHES.glob("*.brush")):
        thumb_path = thumbs / f"{brush.stem}.webp"
        tip_path = tips / f"{brush.stem}.webp"
        mask_path = masks / f"{brush.stem}.webp"
        has_previews = missing_only and thumb_path.exists() and tip_path.exists()
        if has_previews and mask_path.exists():
            continue
        tip = load_tip(brush)
        if not missing_only or not mask_path.exists():
            dab = Image.new("RGBA", (384, 384))
            dab.putalpha(tip.resize(dab.size, Image.Resampling.LANCZOS))
            dab.save(mask_path, format="WEBP", lossless=True, method=6)
        if has_previews:
            continue
        cfg = STYLE[brush.stem]
        ink = cfg["ink"]
        paper = tuple(round(254*.92 + v*.08) for v in ink)
        spacing = load_spacing(brush)
        seed = zlib.crc32(brush.stem.encode())
        image = render(tip, spacing, paper, ink=ink, mottle=cfg.get("mottle", 0),
                       edge=cfg.get("edge", 0), seed=seed, gain=cfg["gain"],
                       study=STUDIES[brush.stem])
        image.thumbnail((600, 280), Image.Resampling.LANCZOS)
        image.save(thumb_path, quality=84, method=6)

        # 只顯示一枚實際筆尖，方便辨認形狀；不使用示意插畫代替。
        sample = Image.new("RGB", (600, 280), paper)
        mask = ImageOps.contain(tip.crop(tip.getbbox()), (425, 210), Image.Resampling.LANCZOS)
        sample.paste(ink, ((600-mask.width)//2, (280-mask.height)//2,
                           (600+mask.width)//2, (280+mask.height)//2), mask)
        sample.save(tip_path, quality=84, method=6)

    if missing_only and (BRUSHES / "share.jpg").exists():
        return
    cover = Image.new("RGB", (1200, 630), "#e4d8ef")
    for (x, y), brush_id in zip(((18, 18), (609, 18), (18, 324), (609, 324)),
                                ("salt-bloom", "star-sparkle", "leaf-stamp", "cross-hatch")):
        with Image.open(thumbs / f"{brush_id}.webp") as image:
            cover.paste(ImageOps.fit(image, (573, 288), Image.Resampling.LANCZOS), (x, y))
    cover.save(BRUSHES / "share.jpg", quality=88, optimize=True)


def main(missing_only: bool = False) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    known: set[str] = set()
    for brush in sorted(BRUSHES.glob("*.brush")):
        path = OUT / f"{brush.stem}.png"
        known.add(path.name)
        if missing_only and path.exists():
            continue
        cfg = dict(ink=INK, mottle=0.0, edge=0.0, gain=0.6, mode="stroke",
                   pitch=90.0, count=14, lo=70.0, hi=150.0)
        cfg.update(STYLE.get(brush.stem, {}))
        tip = load_tip(brush)
        spacing = load_spacing(brush)
        img = render(tip, spacing, PAPER, ink=cfg["ink"], mottle=cfg["mottle"],
                     edge=cfg["edge"], seed=zlib.crc32(brush.stem.encode()), gain=cfg["gain"],
                     mode=cfg["mode"], pitch=cfg["pitch"], count=cfg["count"],
                     lo=cfg["lo"], hi=cfg["hi"])
        img.save(path, format="PNG", optimize=True)
        tag = "" if brush.stem in STYLE else "  （預設配色，建議補 STYLE）"
        print(f"OK {path.relative_to(ROOT)}  {path.stat().st_size:,} bytes{tag}")

    for old in OUT.glob("*.png"):
        if not missing_only and old.name not in known:
            old.unlink()
            print(f"– 已移除過期 {old.name}")

    make_web_assets(missing_only)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--missing", action="store_true", help="只補尚未產生的預覽")
    main(parser.parse_args().missing)
