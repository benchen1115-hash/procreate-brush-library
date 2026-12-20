#!/usr/bin/env python3
"""產生可匯入 Procreate 的真實筆刷檔（.brush / .brushset）。

用法：
    python tools/make_brushes.py

作法：以 tools/Seed.brush（CSP2PC 專案提供的真實 Procreate 範本，MIT 授權）為模板，
替換 Shape.png 筆刷尖端、QuickLook 縮圖，並修改 Brush.archive 內的名稱與參數，
最後重新打包成 .brush；6 支合併成一個 .brushset。

輸出到 brushes/ 目錄。
"""
from __future__ import annotations

import io
import math
import plistlib
import random
import time
import uuid
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SEED = Path(__file__).resolve().parent / "Seed.brush"
OUT = ROOT / "brushes"

SHAPE = 1024          # 筆刷尖端解析度（Procreate 上限 2048）
THUMB = (1060, 324)   # QuickLook 縮圖尺寸，與範本一致
MAC_EPOCH = 978307200  # Apple 時間：2001-01-01 的 Unix 秒數


# ---------------------------------------------------------------------------
# 程序化紋理
# ---------------------------------------------------------------------------

def smooth_noise(h: int, w: int, cells: int, seed: int) -> np.ndarray:
    """低頻平滑雜訊，0..1。"""
    rng = np.random.default_rng(seed)
    small = rng.random((max(2, cells), max(2, cells))).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC)
    return np.asarray(img, np.float32) / 255.0


def fine_noise(h: int, w: int, seed: int) -> np.ndarray:
    """高頻顆粒雜訊，0..1。"""
    rng = np.random.default_rng(seed)
    return rng.random((h, w)).astype(np.float32)


def to_mask(alpha: np.ndarray) -> Image.Image:
    """0..1 float → 灰階 L 圖（白=著墨）。"""
    alpha = np.clip(alpha, 0.0, 1.0)
    return Image.fromarray((alpha * 255).astype(np.uint8), "L")


def radial_grid(size: int):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    r = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / c
    ang = np.arctan2(yy - c, xx - c)
    return r, ang


def shape_watercolor(size: int, seed: int) -> Image.Image:
    """水彩：濃實色塊 + 明顯的邊緣沉澱（wet edge）+ 顆粒紋理。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 5, seed) - 0.5
    warp2 = smooth_noise(size, size, 11, seed + 5) - 0.5
    r_eff = np.clip(r + warp * 0.40 + warp2 * 0.16, 0, 2)
    body = np.clip((0.84 - r_eff) / 0.34, 0, 1)
    body = body * body * (3 - 2 * body)  # smoothstep
    # 邊緣沉澱：靠近輪廓一圈加深，這是水彩最好認的特徵
    rim = np.exp(-((r_eff - 0.78) ** 2) / 0.010) * 0.95
    # 顆粒沉澱：中頻紋理讓色塊內部有深淺變化
    granul = 0.84 + 0.32 * smooth_noise(size, size, 42, seed + 1)
    speck = 1.0 - 0.30 * (fine_noise(size, size, seed + 2) > 0.990)
    alpha = np.clip((body * 0.78 + rim) * granul * speck, 0, 1)
    alpha = np.clip(alpha * 1.12, 0, 1)  # 整體濃度再拉高
    return to_mask(alpha).filter(ImageFilter.GaussianBlur(1.0))


def shape_pencil(size: int, seed: int) -> Image.Image:
    """鉛筆：顆粒感橢圓筆尖。"""
    r, _ = radial_grid(size)
    core = np.clip((0.72 - r) / 0.30, 0, 1)
    core = core * core * (3 - 2 * core)
    grain = fine_noise(size, size, seed)
    speckle = np.clip((grain - 0.34) * 2.4, 0, 1)
    alpha = core * (0.35 + 0.75 * speckle)
    # 少量散點讓筆觸更像石墨
    scatter = (fine_noise(size, size, seed + 3) > 0.994).astype(np.float32)
    alpha = np.clip(alpha + scatter * core, 0, 1)
    return to_mask(alpha)


def shape_halftone(size: int, seed: int) -> Image.Image:
    """漫畫網點：清晰圓點。"""
    scale = 4
    big = size * scale
    img = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(img)
    rad = big * 0.33
    c = big / 2
    d.ellipse([c - rad, c - rad, c + rad, c + rad], fill=255)
    img = img.resize((size, size), Image.LANCZOS)
    return img.filter(ImageFilter.GaussianBlur(0.6))


def shape_fern(size: int, seed: int) -> Image.Image:
    """植物印章：蕨葉剪影。"""
    scale = 4
    big = size * scale
    img = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(img)
    rng = random.Random(seed)

    # 主莖：由左下彎向右上
    def stem_point(t: float):
        x = big * (0.16 + 0.66 * t)
        y = big * (0.88 - 0.74 * t + 0.10 * math.sin(t * math.pi))
        return x, y

    pts = [stem_point(i / 60) for i in range(61)]
    for i in range(60):
        w = big * (0.016 - 0.011 * (i / 60))
        d.line([pts[i], pts[i + 1]], fill=255, width=max(2, int(w)))

    # 葉小片：沿莖兩側生長，越往尖端越小
    for i in range(4, 58, 2):
        t = i / 60
        x, y = pts[i]
        nx, ny = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        base_ang = math.atan2(ny, nx)
        length = big * (0.30 - 0.24 * t) * rng.uniform(0.9, 1.08)
        for side in (-1, 1):
            ang = base_ang + side * math.radians(52 - 18 * t)
            leaf = Image.new("L", (int(length) + 4, int(length * 0.42) + 4), 0)
            ld = ImageDraw.Draw(leaf)
            lw, lh = leaf.size
            ld.ellipse([0, 0, lw - 1, lh - 1], fill=255)
            leaf = leaf.rotate(math.degrees(ang), expand=True, resample=Image.BICUBIC)
            px = int(x - leaf.size[0] / 2 + math.cos(ang) * length / 2)
            py = int(y - leaf.size[1] / 2 + math.sin(ang) * length / 2)
            img.paste(255, (px, py), leaf)

    img = img.resize((size, size), Image.LANCZOS)
    return img.filter(ImageFilter.GaussianBlur(0.8))


def shape_peach(size: int, seed: int) -> Image.Image:
    """蜜桃暈染：濃實核心 + 柔順暈開 + 細顆粒，边缘一圈淡沉澱。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 5, seed) - 0.5
    warp2 = smooth_noise(size, size, 9, seed + 4) - 0.5
    r_eff = np.clip(r + warp * 0.18 + warp2 * 0.07, 0, 2)
    # 核心：前 60% 半徑幾乎全濃，之後才開始暈開
    core = np.clip((0.62 - r_eff) / 0.20, 0, 1)
    core = core * core * (3 - 2 * core)
    # 外圍暈染：平緩衰減但保持一定濃度，不是一碰就透明
    halo = np.clip((0.95 - r_eff) / 0.55, 0, 1) ** 0.75
    alpha = np.clip(core + halo * 0.62, 0, 1)
    # 淡沉澱邊 + 細顆粒讓它有水彩感而不是純噴槍
    rim = np.exp(-((r_eff - 0.90) ** 2) / 0.014) * 0.22
    grain = 0.90 + 0.16 * smooth_noise(size, size, 36, seed + 1)
    speck = 1.0 - 0.22 * (fine_noise(size, size, seed + 2) > 0.992)
    alpha = np.clip((alpha + rim) * grain * speck, 0, 1)
    return to_mask(alpha).filter(ImageFilter.GaussianBlur(1.4))


def shape_grain(size: int, seed: int) -> Image.Image:
    """柔光紙紋：細緻顆粒面。"""
    r, _ = radial_grid(size)
    base = fine_noise(size, size, seed)
    clump = smooth_noise(size, size, 96, seed + 1)
    alpha = np.clip(0.58 + 0.5 * base * (0.7 + 0.7 * clump), 0, 1)
    falloff = np.clip((1.06 - r) / 0.42, 0, 1)
    alpha *= falloff ** 0.55
    return to_mask(alpha)


SHAPES = {
    "watercolor": shape_watercolor,
    "pencil": shape_pencil,
    "halftone": shape_halftone,
    "fern": shape_fern,
    "peach": shape_peach,
    "grain": shape_grain,
}


# ---------------------------------------------------------------------------
# 筆刷定義（對應網站上的 6 筆資料）
# ---------------------------------------------------------------------------

BRUSHES = [
    {
        "id": "morning-wash",
        "name": "晨霧水彩",
        "shape": "watercolor",
        "params": {
            "plotSpacing": 0.05, "plotJitter": 0.08,
            "dynamicsPressureSize": 0.55, "dynamicsPressureOpacity": 0.30,
            "dynamicsGlazedFlow": 1.0, "dynamicsMix": 0.0,
            "dynamicsLoad": 0.0, "maxOpacity": 1.0, "minOpacity": 0.15,
            "wetEdgesAmount": 0.65,
            "shapeRandomise": True, "shapeScatter": 0.35,
            "plotSmoothing": 0.25, "paintSize": 0.7,
        },
    },
    {
        "id": "graphite",
        "name": "石墨手稿",
        "shape": "pencil",
        "params": {
            "plotSpacing": 0.018, "plotJitter": 0.22,
            "dynamicsPressureSize": 0.85, "dynamicsPressureOpacity": 0.60,
            "dynamicsGlazedFlow": 0.75, "maxOpacity": 1.0,
            "shapeRandomise": True, "shapeScatter": 0.55,
            "plotSmoothing": 0.45, "paintSize": 0.35,
            "dynamicsJitterSize": 0.18, "dynamicsJitterOpacity": 0.15,
        },
    },
    {
        "id": "halftone",
        "name": "復古漫畫網點",
        "shape": "halftone",
        "params": {
            "plotSpacing": 1.05, "plotJitter": 0.0,
            "dynamicsPressureSize": 0.0, "dynamicsPressureOpacity": 0.0,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0,
            "shapeRandomise": False, "shapeScatter": 0.0,
            "plotSmoothing": 0.15, "paintSize": 0.45,
        },
    },
    {
        "id": "fern",
        "name": "林間蕨葉",
        "shape": "fern",
        "params": {
            "plotSpacing": 1.7, "plotJitter": 0.12,
            "dynamicsPressureSize": 0.45, "dynamicsPressureOpacity": 0.20,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0,
            "shapeRandomise": False, "shapeScatter": 0.25,
            "plotSmoothing": 0.30, "paintSize": 0.75,
        },
    },
    {
        "id": "peach-bloom",
        "name": "蜜桃暈染",
        "shape": "peach",
        "params": {
            "plotSpacing": 0.06, "plotJitter": 0.10,
            "dynamicsPressureSize": 0.50, "dynamicsPressureOpacity": 0.35,
            "dynamicsGlazedFlow": 1.0, "dynamicsMix": 0.0,
            "dynamicsLoad": 0.0, "maxOpacity": 1.0, "minOpacity": 0.2,
            "wetEdgesAmount": 0.35,
            "shapeRandomise": True, "shapeScatter": 0.40,
            "plotSmoothing": 0.35, "paintSize": 0.6,
        },
    },
    {
        "id": "paper-grain",
        "name": "柔光紙紋",
        "shape": "grain",
        "params": {
            "plotSpacing": 0.10, "plotJitter": 0.45,
            "dynamicsPressureSize": 0.30, "dynamicsPressureOpacity": 0.30,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.35,
            "shapeRandomise": True, "shapeScatter": 0.85,
            "plotSmoothing": 0.10, "paintSize": 0.70,
        },
    },
]


# ---------------------------------------------------------------------------
# Brush.archive 修改
# ---------------------------------------------------------------------------

def build_archive(template_zip: bytes, name: str, params: dict) -> bytes:
    with zipfile.ZipFile(io.BytesIO(template_zip)) as z:
        root = plistlib.loads(z.read("Brush.archive"))
    objs = root["$objects"]
    brush = objs[1]

    # 名稱：$objects 中唯一被 name 指向的字串，直接覆寫
    name_uid = brush["name"]
    assert isinstance(name_uid, plistlib.UID), "範本缺少 name 欄位"
    objs[name_uid.data] = name

    # 建立時間
    date = objs[brush["creationDate"].data]
    date["NS.time"] = float(time.time()) - MAC_EPOCH

    # 參數（只寫入範本已存在的鍵，避免結構不符）
    for key, value in params.items():
        if key in brush:
            brush[key] = value

    return plistlib.dumps(root, fmt=plistlib.FMT_BINARY)


# ---------------------------------------------------------------------------
# 縮圖：沿波浪路徑蓋印筆尖
# ---------------------------------------------------------------------------

def build_thumbnail(tip: Image.Image, spacing: float, seed: int) -> Image.Image:
    w, h = THUMB
    canvas = np.zeros((h, w), np.float32)
    tip_arr = np.asarray(tip.resize((256, 256), Image.LANCZOS), np.float32) / 255.0
    rng = random.Random(seed)

    x = 40.0
    while x < w - 40:
        t = x / w
        y = h / 2 + math.sin(t * math.pi * 2.2 + 0.4) * h * 0.24
        size = int(h * (0.42 + 0.30 * math.sin(t * math.pi)))
        size = max(24, size + rng.randint(-6, 6))
        half = size // 2
        stamp = np.asarray(
            Image.fromarray((tip_arr * 255).astype(np.uint8), "L").resize((size, size), Image.LANCZOS),
            np.float32,
        ) / 255.0
        x0, y0 = int(x) - half, int(y) - half
        sx0, sy0 = max(0, -x0), max(0, -y0)
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(w, x0 + size - sx0), min(h, y0 + size - sy0)
        if x1 <= x0 or y1 <= y0:
            x += max(6.0, size * spacing)
            continue
        region = canvas[y0:y1, x0:x1]
        s = stamp[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
        np.clip(s + region * (1.0 - s), 0, 1, out=region)
        x += max(6.0, size * spacing)

    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = (np.clip(canvas, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


# ---------------------------------------------------------------------------
# 打包
# ---------------------------------------------------------------------------

def pack_brush(archive: bytes, tip: Image.Image, thumb: Image.Image,
               signature: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Brush.archive", archive)
        b = io.BytesIO()
        tip.save(b, format="PNG", optimize=True)
        z.writestr("Shape.png", b.getvalue())
        z.writestr("QuickLook/Thumbnail.png", _png_bytes(thumb))
        z.writestr("Signature/SignaturePicture.png", signature)
    return buf.getvalue()


def _png_bytes(img: Image.Image) -> bytes:
    b = io.BytesIO()
    img.save(b, format="PNG", optimize=True)
    return b.getvalue()


def main() -> None:
    template = SEED.read_bytes()
    # 取出範本內的 Signature 圖（保留原結構）
    with zipfile.ZipFile(io.BytesIO(template)) as z:
        signature = z.read("Signature/SignaturePicture.png")

    OUT.mkdir(parents=True, exist_ok=True)
    built: list[tuple[str, bytes]] = []

    for spec in BRUSHES:
        seed = abs(hash(spec["id"])) % 100000
        tip = SHAPES[spec["shape"]](SHAPE, seed)
        spacing = float(spec["params"].get("plotSpacing", 0.1))
        thumb = build_thumbnail(tip, min(0.5, max(0.08, spacing)), seed)
        archive = build_archive(template, spec["name"], spec["params"])
        data = pack_brush(archive, tip, thumb, signature)
        path = OUT / f"{spec['id']}.brush"
        path.write_bytes(data)
        built.append((spec["id"], data))
        print(f"✓ {path.name}  {len(data):,} bytes")

    # 合輯：6 支裝成一個 .brushset
    set_name = "筆刷小室精選六款"
    folders = []
    entries = []
    for brush_id, data in built:
        folder = str(uuid.uuid4()).upper()
        folders.append(folder)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist():
                entries.append((f"{folder}/{info.filename}", z.read(info.filename)))
    plist = plistlib.dumps({"name": set_name, "brushes": folders}, fmt=plistlib.FMT_BINARY)
    entries.insert(0, ("brushset.plist", plist))

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, payload in entries:
            z.writestr(name, payload)
    set_path = OUT / "brushroom-collection.brushset"
    set_path.write_bytes(buf.getvalue())
    print(f"✓ {set_path.name}  {len(buf.getvalue()):,} bytes  （{len(built)} 支）")


if __name__ == "__main__":
    main()
