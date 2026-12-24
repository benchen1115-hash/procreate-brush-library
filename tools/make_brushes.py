#!/usr/bin/env python3
"""產生可匯入 Procreate 的真實筆刷檔（.brush / .brushset）。

用法：
    python tools/make_brushes.py

作法：以 tools/Seed.brush（CSP2PC 專案提供的真實 Procreate 範本，MIT 授權）為模板，
替換 Shape.png 筆刷尖端、QuickLook 縮圖，並修改 Brush.archive 內的名稱與參數，
最後重新打包成 .brush；並依分類各打包一個 .brushset，另有一個全集。

輸出到 brushes/ 目錄。
"""
from __future__ import annotations

import argparse
import io
import json
import math
import plistlib
import random
import time
import uuid
import zipfile
import zlib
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


def _ss(t) -> np.ndarray:
    """smoothstep：把 0..1 的過渡變得柔順。"""
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def noise_along(coords: np.ndarray, lo: float, hi: float,
                cells: int, seed: int) -> np.ndarray:
    """沿單一座標軸變化的一維平滑雜訊，用來做刷毛／刀痕條紋。"""
    rng = np.random.default_rng(seed)
    v = rng.random(max(2, cells)).astype(np.float32)
    xp = np.linspace(lo, hi, max(2, cells))
    return np.interp(coords, xp, v).astype(np.float32)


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


def shape_round(size: int, seed: int) -> Image.Image:
    """圓頭筆：邊緣乾淨的實心圓，中鋒用筆的基礎。"""
    r, _ = radial_grid(size)
    edge = smooth_noise(size, size, 180, seed)
    r_eff = r + (edge - 0.5) * 0.012
    alpha = _ss((0.94 - r_eff) / 0.05)
    return to_mask(alpha)


def shape_brush_fiber(size: int, seed: int) -> Image.Image:
    """扁平刷：橫向寬刷，帶縱向刷毛條紋與不規則筆鋒。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx / (size - 1) - 0.5) * 2.0
    ny = (yy / (size - 1) - 0.5) * 2.0
    # 刷毛方向要垂直於筆觸（沿 y 變化），否則沿 x 蓋印時會被平均掉；
    # 用少一點的條數＋高對比，縮小後才看得見刷痕
    fibers = noise_along(np.linspace(-1.0, 1.0, size), -1.0, 1.0, 15, seed)
    fibers = np.clip((fibers - 0.46) * 2.6 + 0.5, 0, 1)
    fibers = np.repeat(fibers[:, None], size, axis=1)
    # 主體：縱向較寬（垂直於水平筆觸），橫向略窄
    body = _ss((0.97 - np.sqrt((nx / 0.62) ** 2 + (ny / 0.92) ** 2)) / 0.10)
    # 刷毛：條紋削掉部分濃度，越靠筆鋒（下方）越明顯
    bristle = 0.15 + 0.85 * fibers
    tip = np.clip((ny + 0.15) / 1.1, 0, 1)          # 0 上方 → 1 下方
    bristle = 1.0 - (1.0 - bristle) * (0.30 + 0.70 * tip)
    # 筆鋒邊緣：刷毛末端會分叉，讓輪廓不是光滑一條
    split = np.clip((ny - 0.30) / 0.7, 0, 1)
    bristle = np.clip(bristle - split * (1.0 - fibers) * 0.55, 0, 1)
    edge = smooth_noise(size, size, 90, seed + 1)
    alpha = np.clip(body * bristle + (edge - 0.62) * 0.5 * body, 0, 1)
    return to_mask(alpha)


def shape_chalk(size: int, seed: int) -> Image.Image:
    """粉彩：粗糙顆粒塊，邊緣破碎、內部有孔隙。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 7, seed) - 0.5
    r_eff = np.clip(r + warp * 0.13, 0, 2)
    body = _ss((0.92 - r_eff) / 0.14)
    coarse = fine_noise(size, size, seed + 1)
    clump = smooth_noise(size, size, 40, seed + 2)
    # 顆粒感：粗雜訊決定是否附著，形成粉狀破洞
    alpha = body * np.clip((coarse * 0.75 + clump * 0.55) * 1.5 - 0.42, 0, 1)
    alpha = np.clip(alpha * 1.55, 0, 1)
    return to_mask(alpha)


def shape_star(size: int, seed: int) -> Image.Image:
    """星芒印章：四道光芒 + 核心。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    dx = (xx - c) / c
    dy = (yy - c) / c
    r = np.sqrt(dx * dx + dy * dy)
    # 沿座標軸的光芒：横向、縱向各一道
    horiz = np.exp(-np.abs(dy) * 30.0) * np.exp(-np.abs(dx) * 3.0)
    vert = np.exp(-np.abs(dx) * 30.0) * np.exp(-np.abs(dy) * 3.0)
    # 斜向副光芒（較短）
    u = (dx + dy) * 0.7071
    v = (dy - dx) * 0.7071
    diag = (np.exp(-np.abs(v) * 34.0) * np.exp(-np.abs(u) * 6.0)
            + np.exp(-np.abs(u) * 34.0) * np.exp(-np.abs(v) * 6.0)) * 0.6
    core = np.exp(-(r * 7.0) ** 2)
    glow = np.exp(-(r * 2.8) ** 2) * 0.26
    alpha = np.clip(horiz + vert + diag + core * 1.15 + glow, 0, 1)
    return to_mask(alpha)


def shape_blossom(size: int, seed: int) -> Image.Image:
    """花瓣印章：五瓣花剪影。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    dx = (xx - c) / c
    dy = (yy - c) / c
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    # 五瓣：極座標下的波峰
    lobe = 0.58 + 0.34 * np.cos(5 * ang + 0.4)
    warp = smooth_noise(size, size, 9, seed) - 0.5
    alpha = _ss((lobe - r + warp * 0.07) / 0.10)
    # 中心花蕊略深
    alpha = np.clip(alpha + np.exp(-(r * 7.5) ** 2) * 0.35, 0, 1)
    return to_mask(alpha)


def shape_leaf(size: int, seed: int) -> Image.Image:
    """葉片印章：水滴形葉子 + 中肋與葉脈。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    dx = (xx - c) / c
    dy = (yy - c) / c
    # 旋轉 45 度，讓葉子斜放
    u = (dx + dy) * 0.7071
    v = (dy - dx) * 0.7071
    # 水滴形：u 為長軸，寬度先漲後收
    half_w = 0.46 * np.sqrt(np.clip(1 - ((u - 0.05) / 0.92) ** 2, 0, 1)) \
        * (1.0 - 0.35 * np.clip(u, 0, 1))
    alpha = _ss((half_w - np.abs(v)) / 0.06)
    alpha *= _ss((0.95 - np.abs(u)) / 0.10)
    # 中肋 + 側脈：挖淡，讓葉脈在蓋印時透出紙色
    midrib = np.exp(-(v * 40.0) ** 2) * 0.85
    phase = np.abs(((u * 6.5 + np.abs(v) * 7.5) % 1.0) - 0.5)
    secondary = np.clip((0.5 - phase) / 0.5, 0, 1) ** 3 * 0.5
    veins = np.clip(midrib + secondary, 0, 1) * np.clip(alpha * 1.5, 0, 1)
    alpha = np.clip(alpha * (1.0 - veins * 0.7), 0, 1)
    return to_mask(alpha)


def shape_spray(size: int, seed: int) -> Image.Image:
    """噴濺：中心密集、外圍散開的隨機點群。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    dx = (xx - c) / c
    dy = (yy - c) / c
    r = np.sqrt(dx * dx + dy * dy)
    density = np.exp(-(r * 1.9) ** 2)          # 越靠中心越密
    rnd = fine_noise(size, size, seed)
    rnd2 = fine_noise(size, size, seed + 7)
    # 兩種大小的點
    dots = (rnd > 1.0 - 0.055 * density * 1.0).astype(np.float32)
    dots2 = (rnd2 > 1.0 - 0.020 * density).astype(np.float32) * 0.8
    alpha = np.clip(dots + dots2, 0, 1)
    alpha = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8), "L")
                       .filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255.0
    # 中心再加一團淡霧，讓它有噴漆感
    alpha = np.clip(alpha + np.exp(-(r * 3.2) ** 2) * 0.34, 0, 1)
    return to_mask(alpha)


def shape_ink(size: int, seed: int) -> Image.Image:
    """墨水：濃實中心 + 飛白破口 + 邊緣毛細滲出。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 6, seed) - 0.5
    warp2 = smooth_noise(size, size, 14, seed + 3) - 0.5
    r_eff = np.clip(r + warp * 0.30 + warp2 * 0.12, 0, 2)
    body = _ss((0.86 - r_eff) / 0.24)
    # 飛白：沿筆觸方向的乾擦破口（紋理沿 y 變化）
    streak = noise_along(np.linspace(-1.0, 1.0, size), -1.0, 1.0, 40, seed + 5)
    streak = np.repeat(streak[:, None], size, axis=1)
    dry = np.clip((streak - 0.34) * 2.4, 0, 1) * 0.55 + 0.45
    # 毛細滲出：輪廓外圈的細碎突起
    wick = (fine_noise(size, size, seed + 2) > 0.986).astype(np.float32)
    wick = np.asarray(Image.fromarray((wick * 255).astype(np.uint8), "L")
                      .filter(ImageFilter.GaussianBlur(1.4)), np.float32) / 255.0
    halo = np.clip((0.99 - r_eff) / 0.16, 0, 1) * wick * 0.9
    alpha = np.clip(body * dry + halo, 0, 1)
    alpha = np.clip(alpha * 1.2, 0, 1)
    return to_mask(alpha)


def shape_ripple(size: int, seed: int) -> Image.Image:
    """漣漪：同心圓波紋，水紋筆刷。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 8, seed) - 0.5
    r_eff = np.clip(r + warp * 0.09, 0, 2)
    waves = 0.5 + 0.5 * np.cos(r_eff * math.pi * 7.0)
    waves = waves ** 2.2
    falloff = _ss((1.0 - r_eff) / 0.55)
    alpha = np.clip(waves * falloff * 1.15, 0, 1)
    alpha *= 0.85 + 0.2 * smooth_noise(size, size, 40, seed + 1)
    return to_mask(alpha)


def shape_spiral(size: int, seed: int) -> Image.Image:
    """渦旋：單線螺旋。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    dx = (xx - c) / c
    dy = (yy - c) / c
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    t = r * 3.0 + ang / (2 * math.pi)          # 螺旋相位
    band = np.abs((t % 1.0) - 0.5)             # 距離線心
    line = _ss((0.16 - band) / 0.10)
    line *= _ss((0.94 - r) / 0.14)             # 外圈淡出
    line *= _ss((r - 0.06) / 0.10)             # 內圈淡入
    line = np.clip(line * 1.15, 0, 1)
    return to_mask(line)


def shape_crayon(size: int, seed: int) -> Image.Image:
    """蠟筆：粗糙顆粒 + 明顯紙紋跳筆。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 10, seed) - 0.5
    r_eff = np.clip(r + warp * 0.11, 0, 2)
    body = _ss((0.93 - r_eff) / 0.12)
    coarse = fine_noise(size, size, seed + 1)
    tooth = smooth_noise(size, size, 120, seed + 2)   # 紙紋
    # 蠟筆只在紙的凸點附著 → 高對比顆粒
    alpha = body * np.clip((coarse * 0.6 + tooth * 0.8) * 1.7 - 0.68, 0, 1)
    alpha = np.clip(alpha * 2.0, 0, 1)
    return to_mask(alpha)


def shape_splatter(size: int, seed: int) -> Image.Image:
    """墨點飛濺：大小不一的實心飛沫。"""
    rng = np.random.default_rng(seed)
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    c = size / 2
    # 主墨團
    for _ in range(160):
        ang = rng.uniform(0, 2 * math.pi)
        dist = abs(rng.normal(0, 0.30)) * size * 0.55
        x = c + math.cos(ang) * dist
        y = c + math.sin(ang) * dist
        rad = max(1.2, rng.normal(5.5, 4.0) * (1.0 - dist / (size * 0.6)))
        if rad <= 1.0:
            continue
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=255)
    # 小飛沫
    for _ in range(320):
        ang = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(0.1, 0.5) * size
        x = c + math.cos(ang) * dist
        y = c + math.sin(ang) * dist
        rad = rng.uniform(0.8, 2.4)
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=255)
    img = img.filter(ImageFilter.GaussianBlur(0.5))
    return img


def shape_acrylic(size: int, seed: int) -> Image.Image:
    """壓克力：厚塗塊 + 刮刀痕。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx / (size - 1) - 0.5) * 2.0
    ny = (yy / (size - 1) - 0.5) * 2.0
    warp = smooth_noise(size, size, 7, seed) - 0.5
    body = _ss((0.96 - np.sqrt((nx / 0.95) ** 2 + (ny / 0.72) ** 2) + warp * 0.10) / 0.12)
    # 刮刀：垂直於筆觸方向的條狀濃淡（沿 y 變化才不會被疊加平均掉）
    ridge = 0.5 + 0.5 * np.cos(ny * 22.0 + smooth_noise(size, size, 6, seed + 1) * 6.0)
    texture = 0.62 + 0.48 * ridge
    # 厚塗邊緣會堆料 → 輪廓略深
    edge = np.clip(4.0 * body * (1.0 - body), 0, 1)
    alpha = np.clip(body * texture + edge * 0.35, 0, 1)
    return to_mask(alpha)


def shape_airbrush(size: int, seed: int) -> Image.Image:
    """噴槍：非常柔的高斯暈開。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 6, seed) - 0.5
    r_eff = np.clip(r + warp * 0.05, 0, 2)
    alpha = np.exp(-(r_eff * 1.75) ** 2)
    alpha = np.clip(alpha * 1.05, 0, 1)
    return to_mask(alpha)


def shape_smudge(size: int, seed: int) -> Image.Image:
    """抹擦：方向性的柔霧，帶拖尾。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx / (size - 1) - 0.5) * 2.0
    ny = (yy / (size - 1) - 0.5) * 2.0
    # 沿 x 拉長（拖尾方向），紋理沿 y 變化才不會被疊加平均掉
    body = np.exp(-((nx / 0.86) ** 2 + (ny / 0.36) ** 2))
    grain1d = noise_along(np.linspace(-1.0, 1.0, size), -1.0, 1.0, 26, seed)
    grain = np.repeat(grain1d[:, None], size, axis=1)
    alpha = np.clip(body * (0.78 + 0.34 * grain) * 1.3, 0, 1)
    return to_mask(alpha)


def shape_scallop(size: int, seed: int) -> Image.Image:
    """扇貝邊：半圓波浪印章（蕾絲／花邊）。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx / (size - 1) - 0.5) * 2.0
    ny = (yy / (size - 1) - 0.5) * 2.0
    # 下方一條帶，上緣為波浪
    wave_top = -0.18 + 0.34 * np.abs(np.cos(nx * math.pi * 3.0))
    band = _ss((ny - wave_top) / 0.07) * _ss((0.88 - ny) / 0.10)
    band *= _ss((0.95 - np.abs(nx)) / 0.10)
    return to_mask(np.clip(band, 0, 1))


def shape_grid(size: int, seed: int) -> Image.Image:
    """方格紙：細線格紋。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cells = 6
    fx = np.abs(((xx / size * cells) % 1.0) - 0.5)
    fy = np.abs(((yy / size * cells) % 1.0) - 0.5)
    line = np.maximum(_ss((0.5 - fx) / 0.5 * 0.06), _ss((0.5 - fy) / 0.5 * 0.06))
    # 上式產生細線：fx 接近 0.5 即格線
    line = np.maximum(
        np.clip((fx - 0.46) / 0.04, 0, 1),
        np.clip((fy - 0.46) / 0.04, 0, 1),
    )
    alpha = line * 0.92
    return to_mask(alpha)


def shape_washi(size: int, seed: int) -> Image.Image:
    """和紙：交織纖維。"""
    rng = np.random.default_rng(seed)
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    for _ in range(340):
        x0 = rng.uniform(0, size)
        y0 = rng.uniform(0, size)
        ang = rng.uniform(0, math.pi)
        ln = rng.uniform(size * 0.06, size * 0.34)
        w = rng.uniform(0.8, 2.6)
        x1 = x0 + math.cos(ang) * ln
        y1 = y0 + math.sin(ang) * ln
        d.line([x0, y0, x1, y1], fill=int(rng.integers(120, 256)),
               width=int(max(1, w)))
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    base = np.asarray(img, np.float32) / 255.0
    # 加一層淡的紙面底
    r, _ = radial_grid(size)
    fog = np.clip(0.30 + 0.30 * fine_noise(size, size, seed + 1), 0, 1)
    alpha = np.clip(base + fog * 0.55 * np.clip((1.05 - r) / 0.3, 0, 1), 0, 1)
    return to_mask(alpha)


def shape_salt(size: int, seed: int) -> Image.Image:
    """鹽花渲染：水彩底 + 撒鹽後被推開的斑塊與濃邊。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 6, seed) - 0.5
    warp2 = smooth_noise(size, size, 13, seed + 2) - 0.5
    r_eff = np.clip(r + warp * 0.34 + warp2 * 0.13, 0, 2)
    body = _ss((0.88 - r_eff) / 0.30)
    rim = np.exp(-((r_eff - 0.80) ** 2) / 0.012) * 0.75
    alpha = np.clip(body * 0.78 + rim, 0, 1)

    rng = np.random.default_rng(seed + 5)
    blot = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(blot)
    for _ in range(70):
        cx = rng.uniform(0.10, 0.90) * size
        cy = rng.uniform(0.10, 0.90) * size
        rad = rng.uniform(size * 0.020, size * 0.075)
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=255)
    salt = np.asarray(blot.filter(ImageFilter.GaussianBlur(size * 0.012)),
                      np.float32) / 255.0
    ring = np.clip(4.0 * salt * (1.0 - salt), 0, 1)      # 斑塊邊緣的濃邊
    alpha = np.clip(alpha * (1.0 - 0.72 * salt) + ring * alpha * 0.65, 0, 1)
    return to_mask(alpha).filter(ImageFilter.GaussianBlur(0.8))


def shape_cloud(size: int, seed: int) -> Image.Image:
    """雲霧：低頻團塊，邊界柔軟、沒有硬邊。"""
    r, _ = radial_grid(size)
    n1 = smooth_noise(size, size, 5, seed)
    n2 = smooth_noise(size, size, 11, seed + 1)
    field = 0.62 * n1 + 0.38 * n2
    falloff = np.clip((1.04 - r) / 0.52, 0, 1)
    alpha = np.clip((field - 0.44) * 2.8, 0, 1) * falloff ** 0.7
    blur = Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8), "L") \
        .filter(ImageFilter.GaussianBlur(size * 0.018))
    return to_mask(np.asarray(blur, np.float32) / 255.0)


def shape_hatch(size: int, seed: int) -> Image.Image:
    """交叉排線：兩組對角細線。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx + yy) * 0.7071
    v = (xx - yy) * 0.7071
    p = size / 11.0
    b1 = np.abs((u / p) % 1.0 - 0.5)
    b2 = np.abs((v / (p * 1.35)) % 1.0 - 0.5)
    l1 = _ss((0.11 - b1) / 0.11)
    l2 = _ss((0.10 - b2) / 0.10) * 0.72
    nx = (xx / (size - 1) - 0.5) * 2
    ny = (yy / (size - 1) - 0.5) * 2
    edge = smooth_noise(size, size, 40, seed)
    mask = _ss((0.96 - np.maximum(np.abs(nx), np.abs(ny)) + (edge - 0.5) * 0.10) / 0.14)
    return to_mask(np.clip(np.maximum(l1, l2) * mask, 0, 1))


def shape_conte(size: int, seed: int) -> Image.Image:
    """孔版色粉：實心橢圓但顆粒密集均勻。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 8, seed) - 0.5
    r_eff = np.clip(r + warp * 0.10, 0, 2)
    body = _ss((0.93 - r_eff) / 0.12)
    grit = fine_noise(size, size, seed + 1)
    clump = smooth_noise(size, size, 70, seed + 2)
    alpha = body * np.clip(0.55 + 0.85 * (grit * 0.6 + clump * 0.7) - 0.42, 0, 1)
    return to_mask(np.clip(alpha * 1.45, 0, 1))


def shape_glitter(size: int, seed: int) -> Image.Image:
    """亮粉：密集的小星點。"""
    rng = np.random.default_rng(seed)
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    c = size / 2
    for _ in range(420):
        ang = rng.uniform(0, 2 * math.pi)
        dist = abs(rng.normal(0, 0.26)) * size * 0.6
        x = c + math.cos(ang) * dist
        y = c + math.sin(ang) * dist
        if not (0 <= x < size and 0 <= y < size):
            continue
        rad = rng.uniform(1.0, 3.4)
        d.ellipse([x - rad, y - rad, x + rad, y + rad],
                  fill=int(rng.integers(140, 256)))
    img = img.filter(ImageFilter.GaussianBlur(0.5))
    a = np.asarray(img, np.float32) / 255.0
    r, _ = radial_grid(size)
    a *= np.clip((1.0 - r) / 0.5, 0, 1) ** 0.4
    return to_mask(a)


def shape_speed(size: int, seed: int) -> Image.Image:
    """速度線：由左向右的細長線，尾端漸細。"""
    rng = np.random.default_rng(seed)
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    for _ in range(34):
        y0 = rng.uniform(0.06, 0.94) * size
        x0 = rng.uniform(0.0, 0.30) * size
        ln = rng.uniform(0.50, 0.98) * size
        w = rng.uniform(1.4, 5.0)
        steps = 14
        for i in range(steps):
            t0, t1 = i / steps, (i + 1) / steps
            ww = max(1, int(w * (1.0 - t1) ** 1.4))
            d.line([x0 + ln * t0, y0, x0 + ln * t1, y0],
                   fill=int(255 * (1.0 - t1 * 0.30)), width=ww)
    return img.filter(ImageFilter.GaussianBlur(0.7))


def shape_clover(size: int, seed: int) -> Image.Image:
    """四葉草：四片帶心形凹口的葉。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (size - 1) / 2.0
    dx = (xx - u) / (size * 0.26)
    dy = (yy - u) / (size * 0.26)
    alpha = np.zeros((size, size), np.float32)
    for k in range(4):
        ang = math.pi / 4 + k * math.pi / 2
        cx, cy = math.cos(ang) * 1.05, math.sin(ang) * 1.05
        rr = np.sqrt((dx - cx) ** 2 + (dy - cy) ** 2)
        lobe = _ss((1.0 - rr) / 0.18)
        # 外端挖一個凹口 → 心形
        rn = np.sqrt((dx - cx * 1.95) ** 2 + (dy - cy * 1.95) ** 2)
        lobe = lobe * (1.0 - _ss((0.46 - rn) / 0.14))
        alpha = np.maximum(alpha, lobe)
    r0 = np.sqrt(dx ** 2 + dy ** 2)
    alpha = np.maximum(alpha, _ss((0.78 - r0) / 0.26) * 0.95)
    # 莖
    stem = _ss((0.07 - np.abs(dx)) / 0.06) * _ss((0.9 - dy) / 0.3) * (dy > 0.4)
    alpha = np.maximum(alpha, stem * 0.85)
    return to_mask(np.clip(alpha, 0, 1))


def shape_petal(size: int, seed: int) -> Image.Image:
    """花瓣：水滴形，上端尖、下端圓，帶中肋。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx / (size - 1) - 0.5) * 2
    ny = (yy / (size - 1) - 0.5) * 2
    warp = smooth_noise(size, size, 7, seed) - 0.5
    w = 0.52 * np.sqrt(np.clip(1 - ((ny + 0.12) / 0.95) ** 2, 0, 1)) \
        * (1 - 0.62 * np.clip(-ny, 0, 1))
    alpha = _ss((w - np.abs(nx + warp * 0.10)) / 0.07)
    alpha *= _ss((0.95 - np.abs(ny)) / 0.10)
    alpha = np.clip(alpha - np.exp(-(nx * 34) ** 2) * 0.42 * alpha, 0, 1)
    return to_mask(alpha)


def shape_marble(size: int, seed: int) -> Image.Image:
    """大理石紋：扭曲的脈絡線（填滿整格，當紋理章用）。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    warp = smooth_noise(size, size, 6, seed) - 0.5
    warp2 = smooth_noise(size, size, 14, seed + 1) - 0.5
    field = (xx + yy) / size * 6.0 + warp * 5.5 + warp2 * 2.0
    vein = np.abs(np.sin(field * math.pi))
    alpha = _ss((0.15 - vein) / 0.15)
    vein2 = np.abs(np.sin(field * math.pi * 2.7 + 1.1))
    alpha = np.maximum(alpha, _ss((0.06 - vein2) / 0.06) * 0.55)
    nx = (xx / (size - 1) - 0.5) * 2
    ny = (yy / (size - 1) - 0.5) * 2
    edge = np.clip((0.99 - np.maximum(np.abs(nx), np.abs(ny))) / 0.12, 0, 1)
    return to_mask(np.clip(alpha * edge, 0, 1))


def shape_rain(size: int, seed: int) -> Image.Image:
    """雨絲：垂直細線，長短粗細不一。"""
    rng = np.random.default_rng(seed)
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    for _ in range(120):
        x = rng.uniform(0, size)
        y0 = rng.uniform(-size * 0.20, size * 0.90)
        ln = rng.uniform(size * 0.15, size * 0.70)
        w = rng.uniform(0.8, 2.6)
        d.line([x, y0, x + rng.uniform(-5, 5), y0 + ln],
               fill=int(rng.integers(120, 256)), width=int(max(1, w)))
    return img.filter(ImageFilter.GaussianBlur(0.6))


def shape_chevron(size: int, seed: int) -> Image.Image:
    """人字紋：V 形重複的織紋。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx / (size - 1) - 0.5) * 2
    ny = (yy / (size - 1) - 0.5) * 2
    tri = np.abs(((ny * 4.0 + np.abs(nx) * 3.0) % 1.0) - 0.5)
    line = _ss((0.16 - tri) / 0.16)
    edge = np.clip((0.98 - np.maximum(np.abs(nx), np.abs(ny))) / 0.10, 0, 1)
    return to_mask(np.clip(line * edge, 0, 1))


def shape_torn(size: int, seed: int) -> Image.Image:
    """撕紙邊：長條，上下緣破損、帶纖維。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (xx / (size - 1) - 0.5) * 2
    ny = (yy / (size - 1) - 0.5) * 2
    jag1 = smooth_noise(size, size, 24, seed) - 0.5
    jag2 = smooth_noise(size, size, 24, seed + 7) - 0.5
    top = -0.60 + jag1 * 0.44
    bot = 0.60 + jag2 * 0.44
    alpha = _ss((ny - top) / 0.05) * _ss((bot - ny) / 0.05)
    alpha *= _ss((0.96 - np.abs(nx)) / 0.06)
    grain = 0.86 + 0.22 * fine_noise(size, size, seed + 3)
    return to_mask(np.clip(alpha * grain, 0, 1))


def shape_backrun(size, seed):
    """回流水痕：扇貝狀水界，淡中心加濃邊。"""
    r, theta = radial_grid(size)
    rim_at = .70 + .08*np.cos(theta*7) + .05*np.sin(theta*11)
    rim_at += (smooth_noise(size, size, 14, seed) - .5) * .10
    rim = np.exp(-((r-rim_at)/.045)**2)
    inside = _ss((rim_at-r)/.19)
    return to_mask(np.clip(.38*inside + .74*rim, 0, 1))


def shape_gouache(size, seed):
    """不透明色面，保留乾燥的短碎邊。"""
    yy, xx = np.mgrid[0:size, 0:size] / (size-1) * 2 - 1
    d = (np.abs(xx/.82)**4 + np.abs(yy/.68)**4)**.25
    edge = smooth_noise(size, size, 35, seed) - .5
    body = _ss((1-d+.15*edge)/.09)
    return to_mask(body*(.85+.15*smooth_noise(size, size, 90, seed+1)))


def shape_needletip(size, seed):
    """窄圓實芯，邊緣帶極輕微紙齒。"""
    r, _ = radial_grid(size)
    rough = smooth_noise(size, size, 65, seed)-.5
    return to_mask(_ss((.51-r+.035*rough)/.10)*(.88+.12*fine_noise(size,size,seed+1)))


def shape_stipple(size, seed):
    """手繪點描：疏密漸變與不同大小的實點。"""
    rng = np.random.default_rng(seed)
    image = Image.new("L", (size, size))
    pen = ImageDraw.Draw(image)
    for _ in range(150):
        a = rng.uniform(0, 2*math.pi)
        r = rng.uniform(.03,.43)
        x,y = (.5+r*math.cos(a))*size,(.5+r*math.sin(a))*size
        d = rng.uniform(.002,.014)*size*(1-r)
        pen.ellipse((x-d,y-d,x+d,y+d), fill=int(rng.integers(145,256)))
    return image


def draw_stamp(size, strokes, polygons=()):
    """使用統一的 0–100 座標繪製可縮放印章。"""
    image = Image.new("L", (size, size))
    d = ImageDraw.Draw(image)
    points = lambda p: [(round(x*size/100), round(y*size/100)) for x,y in p]
    for polygon in polygons:
        d.polygon(points(polygon), fill=255)
    for path, width in strokes:
        d.line(points(path), fill=255, width=max(1, round(width*size/100)), joint="curve")
    return image


def shape_lightning(size, seed):
    bolt = [(58,6),(21,53),(45,53),(34,93),(79,42),(56,42),(69,6)]
    return draw_stamp(size, [([(12,29),(21,35)],2.6), ([(78,72),(88,67)],2.6)], [bolt])


def shape_focusburst(size, seed):
    rng = np.random.default_rng(seed)
    wedges = []
    for i in range(44):
        a = 2*math.pi*(i+rng.uniform(-.25,.25))/44
        outer = rng.uniform(43,52)
        inner = rng.uniform(18,35)
        p = lambda r,t: (50+r*math.cos(t),50+r*math.sin(t))
        wedges.append([p(outer,a-.017),p(inner,a),p(outer,a+.017)])
    return draw_stamp(size, [], wedges)


def shape_pine(size, seed):
    rng = np.random.default_rng(seed)
    strokes = [([(19,88),(83,12)],1.6)]
    for i in range(20):
        t = i/21
        x,y = 25+55*t, 81-66*t
        length = (1-.65*t)*rng.uniform(11,25)
        strokes += [([(x,y),(x-length*.90,y-length*.85)], .64),
                    ([(x,y),(x+length,y-length*.1)], .68)]
    return draw_stamp(size, strokes)


def shape_eucalyptus(size, seed):
    stem = [([(46,93),(49,70),(51,45),(49,21),(52,8)],1.1)]
    leaves = []
    for i,(y,extent) in enumerate([(78,25),(65,30),(52,27),(39,24),(26,17),(15,12)]):
        sign = (-1)**i
        x = 50+sign*extent*.52
        cy = y-extent*.20
        angle = -sign*.46
        pts = []
        for t in np.linspace(0,2*math.pi,45):
            u,v = extent*.58*math.cos(t),extent*.32*math.sin(t)
            pts.append((x+u*math.cos(angle)-v*math.sin(angle),
                        cy+u*math.sin(angle)+v*math.cos(angle)))
        leaves.append(pts)
    return draw_stamp(size, stem, leaves)


def shape_dry_rake(size, seed):
    rng = np.random.default_rng(seed)
    strokes = []
    for y in np.linspace(16,84,19):
        start,end = rng.uniform(10,36),rng.uniform(64,94)
        mid = rng.uniform(40,72)
        width = rng.uniform(.5,2.8)
        strokes.append(([(start,y),(mid,y+1.1)],width))
        if end>mid+4:
            strokes.append(([(mid+3,y+1),(end,y+.4)],width*.85))
    return draw_stamp(size, strokes)


def shape_denim(size, seed):
    yy,xx = np.mgrid[0:size,0:size]/size
    warp = np.maximum(0, np.cos(xx*math.tau*33))**4
    weft = np.maximum(0, np.cos(yy*math.tau*35))**3
    diagonal = .5+.5*np.cos((xx+yy)*math.tau*10)
    mask = _ss((.49-np.maximum(abs(xx-.5),abs(yy-.5)))/.06)
    return to_mask(np.maximum(warp*(.38+.61*diagonal),weft*.38)*mask)


def shape_postmark(size, seed):
    r, _ = radial_grid(size)
    ring = np.maximum(_ss((.024-abs(r-.81))/.013),_ss((.017-abs(r-.66))/.012))
    texture = .60+.40*smooth_noise(size,size,47,seed)
    lines = np.asarray(draw_stamp(size, [([(26,44),(74,44)],2.1),
                                         ([(26,51),(74,51)],2.1),
                                         ([(26,58),(74,58)],2.1)]), np.float32)/255
    return to_mask(np.maximum(ring,lines)*texture)


def shape_cobble(size, seed):
    rng = np.random.default_rng(seed)
    yy,xx = np.mgrid[0:size,0:size].astype(np.float32)/size
    closest = np.full_like(xx, 2)
    second = np.full_like(xx, 2)
    for y in np.linspace(.01,.99,6):
        for x in np.linspace(.01,.99,7):
            d = (xx-x-rng.uniform(-.05,.05))**2 + (yy-y-rng.uniform(-.06,.06))**2
            second = np.minimum(second,np.maximum(d,closest))
            closest = np.minimum(closest,d)
    seams = _ss((.042-(np.sqrt(second)-np.sqrt(closest)))/.032)
    mask = _ss((.49-np.maximum(abs(xx-.5),abs(yy-.5)))/.07)
    return to_mask(seams*mask*(.7+.3*smooth_noise(size,size,28,seed)))


def shape_blotted_wash(size, seed):
    r, theta = radial_grid(size)
    rng = np.random.default_rng(seed)
    distortion = .10*np.sin(7*theta) + .05*np.cos(13*theta)
    body = _ss((.82-r+distortion)/.20)
    pixels = np.asarray(shape_watercolor(size, seed), np.float32)/255
    mottled = .55 + .32*smooth_noise(size,size,28,seed) + .13*rng.random((size,size))
    return to_mask(np.maximum(body*.53,pixels*.62)*mottled)


def shape_water_drops(size, seed):
    r, _ = radial_grid(size)
    core = np.clip((.77-r)/.77,0,1)*.52
    ring = .59*np.exp(-((r-.75)/.052)**2)
    yy,xx = np.mgrid[0:size,0:size]/(size-1)*2-1
    glint = np.exp(-(((xx+.27)/.32)**2+((yy+.27)/.13)**2))
    return to_mask(np.clip((core+ring)*(1-.88*glint),0,1))


def shape_ricepaper(size, seed):
    r, theta = radial_grid(size)
    wrinkles = smooth_noise(size,size,53,seed)
    wash = _ss((.90-r+.05*np.sin(theta*15)+.22*(wrinkles-.5))/.21)
    fibers = np.clip(smooth_noise(size,size,90,seed+5)*1.45-.17,0,1)
    return to_mask(wash*(.30+.63*fibers))


def shape_broken_lead(size, seed):
    rng = np.random.default_rng(seed)
    strokes = []
    for y in np.linspace(26,75,14):
        for x in np.arange(17,83,14):
            if rng.uniform() > .35:
                end = min(93, x+rng.uniform(5,12))
                strokes.append(([(x,y),(end,y-rng.uniform(0,3))], rng.uniform(.65,2.4)))
    return draw_stamp(size, strokes)


def shape_pen_hatch(size, seed):
    return draw_stamp(size, [
        ([(x,77),(x+24,23)], .75+(i%4)*.22)
        for i,x in enumerate(range(13,68,5))
    ])


def shape_chalk_block(size, seed):
    y,x = np.mgrid[0:size,0:size]/(size-1)*2-1
    wobble = smooth_noise(size,size,55,seed)-.5
    dist = (abs(x/.83)**5+abs(y/.49)**5)**.2
    block = _ss((1-dist+.23*wobble)/.13)
    tooth = np.clip(.17+1.2*fine_noise(size,size,seed+1)+.82*wobble,0,1)
    return to_mask(block*tooth)


def shape_speech_balloon(size, seed):
    outline = [(50+39*math.cos(t),45+30*math.sin(t))
               for t in np.linspace(2.59,2.20+math.tau,160)]
    return draw_stamp(size, [(outline+[(21,89),outline[0]],2.4)])


def shape_impact_frame(size, seed):
    rng = np.random.default_rng(seed)
    outline = []
    for i in range(24):
        a = i*math.tau/24
        r = rng.uniform(41,48) if i%2==0 else rng.uniform(27,34)
        outline.append((50+r*math.cos(a),50+r*math.sin(a)))
    return draw_stamp(size, [(outline+[outline[0]],2.5)])


def shape_tone_stripe(size, seed):
    yy,xx = np.mgrid[0:size,0:size]/(size-1)
    t = np.clip((xx+.08)*1.10,0,1)
    bar = abs(((xx+yy)*14)%1-.5)
    return to_mask(_ss((bar-.44+.32*t)/.035)*_ss((.49-np.maximum(abs(xx-.5),abs(yy-.5)))/.06))


def shape_ginkgo(size, seed):
    rim = []
    for i,t in enumerate(np.linspace(-1.20,1.20,87)):
        r = 42 + math.cos(i*.78)*.62 - 6*math.exp(-(t/.095)**2)
        rim.append((50+r*math.sin(t),60-r*math.cos(t)))
    base = (50,64)
    img = draw_stamp(size, [([base,(47,81),(42,94)],1.4)], [[base,*rim]])
    d = ImageDraw.Draw(img)
    for x,y in rim[4:-4:7]:
        d.line((50*size/100,60*size/100,x*size/100,y*size/100),
               fill=80,width=max(1,int(size*.004)))
    return img


def shape_reed(size, seed):
    line = [([(37,94),(44,67),(49,40),(55,19)],1.3),
            ([(40,78),(31,67),(13,56)],1.1), ([(44,65),(53,53),(69,47)],1.2),
            ([(39,86),(50,78),(73,72),(83,65)],1.0)]
    head = [(57+5*math.cos(t)+4*math.sin(t),22+17*math.sin(t))
            for t in np.linspace(0,math.tau,55)]
    return draw_stamp(size,line,[head])


def shape_camellia(size, seed):
    r, theta = radial_grid(size)
    edge = .73 + .065*np.cos(5*theta) + .023*np.sin(10*theta)
    body = _ss((edge-r)/.07)
    curves = np.maximum.reduce([
        np.exp(-((r-(rr+.055*np.cos(5*theta+phase)))/.014)**2)
        for rr,phase in ((.25,0),(.43,1.2),(.59,2.2))
    ])
    center = .70*np.exp(-(r/.12)**2)
    return to_mask(np.clip(body*(.88-.55*curves)+center,0,1))


def shape_chisel(size, seed):
    return draw_stamp(size, [], [[(19,62),(64,25),(80,40),(35,78)]])


def shape_squaretip(size, seed):
    yy,xx = np.mgrid[0:size,0:size]/(size-1)*2-1
    d = (abs(xx/.68)**12+abs(yy/.68)**12)**(1/12)
    return to_mask(_ss((1-d)/.045))


def shape_burlap(size, seed):
    yy,xx = np.mgrid[0:size,0:size]/(size-1)
    warp = _ss((np.cos(xx*math.tau*10+.78*np.sin(yy*19))-.13)/.72)
    weft = _ss((np.cos(yy*math.tau*10+.68*np.sin(xx*23))-.15)/.70)
    alternating = (np.floor(xx*20)+np.floor(yy*20))%2
    mask = _ss((.48-np.maximum(abs(xx-.5),abs(yy-.5)))/.05)
    return to_mask(np.maximum(warp*(.55+.32*alternating),weft*(.87-.32*alternating))*mask)


def shape_checker(size, seed):
    yy,xx = np.mgrid[0:size,0:size]/(size-1)
    checks = (np.floor((xx-.06)/.11)+np.floor((yy-.06)/.11))%2 == 0
    return to_mask(checks*_ss((.44-np.maximum(abs(xx-.5),abs(yy-.5)))/.018))


def shape_basketry(size, seed):
    yy,xx = np.mgrid[0:size,0:size]/(size-1)
    u,v = (xx*.98+yy*.26)*5, (yy*.98-xx*.26)*5
    h = (np.floor(u)+np.floor(v))%2
    stripe = .27+.73*_ss(np.cos(np.where(h==0,u,v)*math.tau*4)/.83)
    cross = _ss((.48-abs(np.where(h==0,v,u)%1-.5))/.10)
    return to_mask(stripe*cross*_ss((.49-np.maximum(abs(xx-.5),abs(yy-.5)))/.09))


def shape_stitches(size, seed):
    return draw_stamp(size, [
        ([(x,48),(x+11,52)],2.2) for x in (12,34,56,78)
    ])


def shape_sponge(size, seed):
    r, theta = radial_grid(size)
    coarse = smooth_noise(size,size,17,seed)
    pores = smooth_noise(size,size,60,seed+1)
    border = _ss((.81-r+.09*np.cos(5*theta)+.21*(coarse-.5))/.12)
    return to_mask(border*_ss((.72*coarse+.60*pores-.36)/.48))


def shape_glow_ring(size, seed):
    r, theta = radial_grid(size)
    ring = .70+.047*np.sin(7*theta)+.026*np.cos(13*theta)
    sharp = np.exp(-((r-ring)/.028)**2)
    halo = np.exp(-((r-ring)/.12)**2)
    return to_mask(np.clip((.66*sharp+.37*halo)*(.72+.28*np.cos(theta+.4)**2),0,1))


def shape_twin_lead(size, seed):
    y,x = np.mgrid[0:size,0:size]/(size-1)*2-1
    tip = _ss((.56-np.sqrt((x/.82)**2+((abs(y)-.29)/.46)**2))/.13)
    return to_mask(tip*(.72+.28*fine_noise(size,size,seed)))


def shape_graphite_rub(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    d = np.sqrt(((x+y*.23)/.65)**2+((y-x*.28)/.90)**2)
    rough = smooth_noise(size,size,38,seed)
    tooth = fine_noise(size,size,seed+7)
    return to_mask(_ss((.92-d+.14*(rough-.5))/.4)*np.clip(.14+.75*rough+.51*tooth-.20,0,1))


def shape_exclaim(size, seed):
    return draw_stamp(size, [([(50,75),(50,81)],9)], [[(44,16),(56,16),(54,62),(47,62)]])


def shape_comic_puff(size, seed):
    t = np.linspace(0,math.tau,181)
    r = 36+5*np.cos(7*t)+2.0*np.sin(4*t)
    p = [(48+rad*math.cos(a),49+.82*rad*math.sin(a)) for a,rad in zip(t,r)]
    return draw_stamp(size, [(p,2.5), ([(72,78),(76,86)],2), ([(82,74),(90,78)],2)])


def shape_maple(size, seed):
    half = [(50,6),(56,24),(65,19),(64,38),(84,24),(80,43),(95,45),
            (79,58),(85,64),(60,73),(50,87)]
    leaf = [*half, *((100-x,y) for x,y in reversed(half[1:-1]))]
    image = draw_stamp(size, [([(50,73),(47,95)],1.3)], [leaf])
    d = ImageDraw.Draw(image)
    for x,y in ((50,16),(25,42),(77,41),(20,58),(80,58)):
        d.line((size*.50,size*.79,size*x/100,size*y/100),fill=96,width=max(1,int(size*.006)))
    return image


def shape_wheat(size, seed):
    strokes = [([(45,93),(49,66),(53,39),(54,14)],1.3)]
    grains = []
    for i in range(9):
        y = 69-i*6
        x = 51+(1 if i%2 else -1)*(8-i*.3)
        sign = 1 if i%2 else -1
        coords = []
        for t in np.linspace(0,math.tau,32):
            u,v = 5*math.cos(t),8.4*math.sin(t)
            coords.append((x+u+.53*sign*v,y+v))
        grains.append(coords)
        strokes.append(([(x,y),(x+sign*6,y-14)],.65))
    return draw_stamp(size, strokes, grains)


def shape_quill(size, seed):
    image = draw_stamp(size, [], [[(12,67),(63,26),(90,40),(30,73)]])
    d = ImageDraw.Draw(image)
    d.line((.12*size,.67*size,.61*size,.48*size),fill=70,width=max(1,int(.015*size)))
    return image


def shape_dash_dot(size, seed):
    image = draw_stamp(size, [([(15,52),(36,52)],4.1), ([(59,52),(79,52)],4.1)])
    d = ImageDraw.Draw(image)
    for x in (.47,.88):
        d.ellipse(((x-.018)*size,.502*size,(x+.018)*size,.538*size), fill=255)
    return image


def shape_leather(size, seed):
    base = np.asarray(shape_cobble(size,seed), np.float32)/255
    rough = smooth_noise(size,size,67,seed+2)
    yy,xx = np.mgrid[0:size,0:size]/(size-1)*2-1
    crop = _ss((.94-np.maximum(abs(xx),abs(yy)))/.18)
    return to_mask(crop*np.clip(rough*.78 + (1-base)*.46-.20,0,1))


def shape_hex_tile(size, seed):
    strokes = []
    for j in range(4):
        for i in range(5):
            x,y = 9+i*19+j%2*9.5, 14+j*23
            poly = [(x+10.5*math.cos(t),y+10.5*math.sin(t)) for t in np.linspace(0,math.tau,7)]
            strokes.append((poly,.79))
    return draw_stamp(size, strokes)


# --- 第四批：紙藝、天象、手感媒材與印花 -------------------------------------

def shape_coffee_ring(size, seed):
    r, theta = radial_grid(size)
    warp = .055*np.sin(3*theta+seed*.01)+.032*np.cos(7*theta)+.07*(smooth_noise(size,size,8,seed)-.5)
    rr = r + warp
    outer = np.exp(-((rr-.78)/.075)**2)
    inner = np.exp(-((rr-.60)/.045)**2)*.55
    pool = _ss((.82-rr)/.16)*.16
    speck = np.clip(.55+.9*fine_noise(size,size,seed+3),0,1)
    return to_mask(np.clip((outer*1.05+inner+pool)*speck,0,1))


def shape_indigo_dip(size, seed):
    r, theta = radial_grid(size)
    warp = .22*(smooth_noise(size,size,5,seed)-.5)+.09*(smooth_noise(size,size,14,seed+2)-.5)
    rr = r+warp
    level = np.floor(np.clip((.92-rr)/.21,0,4))
    steps = .34 + .16*level
    u = np.linspace(-1,1,size, dtype=np.float32)
    weave = .90+.10*np.cos(u*95)[None,:]*np.cos(u*95)[:,None]
    grain = .82+.32*smooth_noise(size,size,44,seed+4)
    return to_mask(steps*weave*grain*_ss((1.02-rr)/.10))


def shape_wet_on_wet(size, seed):
    r, _ = radial_grid(size)
    n = smooth_noise(size,size,4,seed)
    field = np.exp(-(r/(.50+.34*n))**2)
    alpha = np.clip((field-.10)*1.28,0,1)*(.55+.70*smooth_noise(size,size,16,seed+4))
    return to_mask(alpha).filter(ImageFilter.GaussianBlur(size*.032))


def shape_aurora(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    wave = np.sin(x*4.2+np.sin(y*2.5)*.9+seed*.001)
    band = np.exp(-((y-.28*wave)/.30)**2)
    soft = np.exp(-(x/.92)**2)*np.exp(-(y/.82)**2)
    streak = .65+.35*np.sin(x*26+y*3)
    return to_mask(np.clip(band*soft*streak*1.05,0,1))


def shape_iridescent(size, seed):
    r, theta = radial_grid(size)
    rings = (.5+.5*np.cos(r*46+.6*np.sin(5*theta)))**2
    fall = _ss((.92-r)/.32)
    sparkle = (fine_noise(size,size,seed)>.975).astype(np.float32)
    return to_mask(np.clip(fall*(.18+.60*rings)+sparkle*fall,0,1))


def shape_silverpoint(size, seed):
    r, _ = radial_grid(size)
    core = _ss((.24-r)/.14)
    glint = (fine_noise(size,size,seed)>.62).astype(np.float32)
    return to_mask(np.clip(core*(.42+.80*glint),0,1))


def shape_charcoal_block(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    edge = smooth_noise(size,size,24,seed)-.5
    body = _ss((.92-np.maximum(abs(x/.88),abs(y/.56))+edge*.14)/.07)
    grit = np.clip(.35+.85*fine_noise(size,size,seed+1),0,1)
    crack = np.clip((np.sin((x+y*.6)*21+edge*5)-.72)/.28,0,1)
    return to_mask(body*np.clip(grit*(1-.55*crack),0,1))


def shape_tri_hatch(size, seed):
    yy,xx = np.mgrid[0:size,0:size].astype(np.float32)
    p = size/9.0
    axes = [(xx+yy*.58)/p, (xx-yy*.58)/p, yy/(p*.82)]
    lines = [np.clip((np.abs((a)%1.0-.5)-.42)/.08,0,1) for a in axes]
    r,_ = radial_grid(size)
    return to_mask(np.maximum.reduce(lines)*_ss((.94-r)/.10)*.90)


def shape_eraser(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    body = np.exp(-((x/.72)**2+(y/.42)**2))
    crumb = (fine_noise(size,size,seed)>.84).astype(np.float32)*np.exp(-((x/.9)**2+(y/.66)**2))
    return to_mask(np.clip(body*.85+crumb*.50,0,1))


def shape_contour_lead(size, seed):
    r, theta = radial_grid(size)
    rr = np.sqrt((r*np.cos(theta)/.82)**2+(r*np.sin(theta)/.52)**2)
    core = _ss((.86-rr)/.22)
    tooth = smooth_noise(size,size,52,seed)
    return to_mask(core*np.clip(.42+.92*tooth,0,1))


def shape_dot_gradient(size, seed):
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for j in range(6):
        for i in range(6):
            x,y = (i+.5)*size/6, (j+.5)*size/6
            rad = size/6*(.44-.34*(i/5))
            d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=255)
    return img.filter(ImageFilter.GaussianBlur(.7))


def shape_heart_burst(size, seed):
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    t = np.linspace(0,math.tau,240)
    hx = 16*np.sin(t)**3
    hy = -(13*np.cos(t)-5*np.cos(2*t)-2*np.cos(3*t)-np.cos(4*t))
    pts = [(size*(.5+hx*.0168),size*(.49+hy*.0168)) for hx,hy in zip(hx,hy)]
    d.line(pts+[pts[0]],fill=255,width=max(2,round(size*.024)),joint="curve")
    for x,y,r in ((.16,.24,.020),(.85,.26,.016),(.20,.76,.014),(.82,.74,.021)):
        d.ellipse(((x-r)*size,(y-r)*size,(x+r)*size,(y+r)*size),fill=255)
    return img


def shape_motion_swish(size, seed):
    strokes = []
    for j,w in enumerate((1.4,2.4,1.1,1.8)):
        y = 22+j*18
        strokes.append(([(10,y+6),(38,y-4),(70,y-3),(92,y+7)],w))
    return draw_stamp(size,strokes)


def shape_panel_frame(size, seed):
    return draw_stamp(size,[
        ([(14,14),(86,14)],3.2), ([(86,14),(86,86)],3.2),
        ([(86,86),(14,86)],3.2), ([(14,86),(14,14)],3.2),
        ([(22,22),(40,22)],1.1), ([(60,78),(78,78)],1.1),
    ])


def shape_wave_tone(size, seed):
    yy,xx = np.mgrid[0:size,0:size]/(size-1)
    d = np.abs(((yy*7+np.sin(xx*math.tau*2)*.18)%1.0)-.5)
    lines = _ss((.13-d)/.13)
    r,_ = radial_grid(size)
    return to_mask(lines*_ss((.94-r)/.09))


def shape_lotus(size, seed):
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    half = [(50,86),(42,60),(44,36),(50,20),(56,36),(58,60)]
    for ang in (-58,-32,-10,10,32,58):
        rad = math.radians(ang)
        pts = [(50+(x-50)*math.cos(rad)-(y-80)*math.sin(rad),
                80+(x-50)*math.sin(rad)+(y-80)*math.cos(rad)) for x,y in half]
        d.line([(round(x*size/100),round(y*size/100)) for x,y in pts+[pts[0]]],
               fill=255,width=max(2,round(size*.015)),joint="curve")
    d.ellipse((.44*size,.50*size,.56*size,.60*size),fill=255)
    d.line((.18*size,.87*size,.82*size,.87*size),fill=255,width=max(2,round(size*.010)))
    return img


def shape_rose(size, seed):
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    pts = []
    for i in range(240):
        t = i/239*math.tau*2.6
        rad = 3+30*(i/239)
        pts.append((size*(.5+rad*math.cos(t)/100),size*(.5+rad*math.sin(t)/100)))
    d.line(pts,fill=255,width=max(2,round(size*.026)),joint="curve")
    return img


def shape_cactus(size, seed):
    img = draw_stamp(size,[],[[(40,24),(60,24),(63,88),(37,88)],
                              [(20,44),(32,44),(32,70),(20,70)],
                              [(68,36),(80,36),(80,66),(68,66)]])
    d = ImageDraw.Draw(img)
    for x in (.42,.50,.58):
        for y in (.35,.52,.70):
            d.line(((x-.022)*size,y*size,(x+.022)*size,y*size),fill=60,
                   width=max(1,round(size*.006)))
    for x,y in ((.12,.34),(.88,.28),(.24,.16),(.76,.14)):
        d.ellipse(((x-.012)*size,(y-.012)*size,(x+.012)*size,(y+.012)*size),fill=255)
    return img


def shape_acorn(size, seed):
    fruit = [(34,42),(66,42),(64,70),(56,86),(44,86),(36,70)]
    cap = [(28,42),(34,24),(66,24),(72,42)]
    img = draw_stamp(size,[([(50,16),(50,26)],3.0)],[fruit,cap])
    d = ImageDraw.Draw(img)
    for x in (.36,.46,.56,.66):
        d.line((x*size,.26*size,(x-.03)*size,.40*size),fill=70,
               width=max(1,round(size*.007)))
    return img


def shape_vine_corner(size, seed):
    t = np.linspace(0,1,120)
    spine = [(14+70*v+9*math.sin(v*math.tau*1.3),82-62*v+6*math.cos(v*math.tau*1.1)) for v in t]
    strokes = [(spine,1.5)]
    for i in range(6,114,18):
        x,y = spine[i]
        strokes.append(([(x,y),(x+11,y-9),(x+16,y-3)],1.0))
        strokes.append(([(x,y),(x-9,y+7),(x-15,y+2)],.9))
    return draw_stamp(size,strokes)


def shape_gold_leaf(size, seed):
    rng = np.random.default_rng(seed)
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for _ in range(16):
        cx,cy = rng.uniform(.14,.86)*size, rng.uniform(.14,.86)*size
        n = int(rng.integers(5,9))
        rad = rng.uniform(.05,.16)*size
        pts = [(cx+rad*rng.uniform(.65,1.25)*math.cos(2*math.pi*k/n),
                cy+rad*rng.uniform(.65,1.25)*math.sin(2*math.pi*k/n)) for k in range(n)]
        d.polygon([(round(x),round(y)) for x,y in pts],fill=int(rng.integers(150,256)))
    return img


def shape_seal(size, seed):
    return draw_stamp(size,[
        ([(16,16),(84,16),(84,84),(16,84),(16,16)],3.6),
        ([(30,30),(70,30)],2.6), ([(30,30),(30,70)],2.6),
        ([(50,30),(50,70)],2.4), ([(30,50),(70,50)],2.4),
        ([(70,50),(70,70)],2.6), ([(30,70),(70,70)],2.6),
    ])


def shape_seigaiha(size, seed):
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for row in range(3):
        for col in range(3):
            cx = (col*38+19+row%2*19)*size/100
            cy = (row*30+30)*size/100
            for rad in (30,21,12):
                r = rad*size/100
                d.arc((cx-r,cy-r,cx+r,cy+r),start=180,end=360,fill=255,
                      width=max(1,round(size*.008)))
    return img


def shape_music_note(size, seed):
    return draw_stamp(size,[
        ([(38,74),(38,24),(78,16),(78,66)],3.0),
        ([(38,24),(78,16)],4.8),
    ], [[(24,74),(40,68),(48,78),(34,88)],[(64,66),(80,60),(88,70),(74,80)]])


# --- 第五批：50 支圖鑑新作 ---------------------------------------------------

def shape_tea_stain(size, seed):
    r,theta = radial_grid(size)
    warp = .14*(smooth_noise(size,size,6,seed)-.5)+.05*np.cos(5*theta+seed*.01)
    rr = r+warp
    rim = np.exp(-((rr-.76)/.065)**2)
    tail = np.exp(-((rr-.58)/.22)**2)*.22
    dots = (fine_noise(size,size,seed+2)>.985).astype(np.float32)*_ss((.92-r)/.2)
    return to_mask(np.clip((rim+tail)*(.65+.55*smooth_noise(size,size,20,seed+1))+dots*.7,0,1))


def shape_alcohol_ink(size, seed):
    r,theta = radial_grid(size)
    n = smooth_noise(size,size,9,seed)
    cells = np.abs(np.sin(7*theta+8*r+n*5))
    body = _ss((.88-r+.14*(n-.5))/.14)*(.55+.45*cells)
    veins = np.exp(-((cells-.06)/.05)**2)*_ss((.85-r)/.2)
    return to_mask(np.clip(body*(.72+.35*n)+veins*.45,0,1))


def shape_granulation(size, seed):
    r,_ = radial_grid(size)
    fall = _ss((.90-r)/.25)
    n1 = smooth_noise(size,size,80,seed)
    n2 = fine_noise(size,size,seed+1)
    grit = np.clip((n1*.65+n2*.35-.30)/.42,0,1)
    return to_mask(fall*np.clip(grit*1.25,0,1))


def shape_lift_edge(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    warp = .16*(smooth_noise(size,size,7,seed)-.5)
    body = _ss((.92-np.sqrt((x/.86)**2+(y/.72)**2)+warp)/.14)
    grad = np.clip(.18+.92*(.5-x*.5),0,1.1)
    return to_mask(body*grad*np.clip(.72+.45*smooth_noise(size,size,30,seed+1),0,1))


def shape_bloom_burst(size, seed):
    r,theta = radial_grid(size)
    petal = .66+.20*np.cos(7*theta+.3)+.08*np.sin(13*theta)
    edge = np.exp(-((r-petal)/.085)**2)
    core = _ss((.46-r)/.22)*.55
    return to_mask(np.clip(edge*.95+core,0,1)*(.70+.45*smooth_noise(size,size,18,seed)))


def shape_mist_layer(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    n = smooth_noise(size,size,6,seed)
    band = np.exp(-((y+.12*np.sin(x*3.4+n*2))/.34)**2)
    fade = np.exp(-(x/.94)**2)
    return to_mask(np.clip(band*fade*(.38+.75*n),0,1))


def shape_wet_edge_arc(size, seed):
    r,theta = radial_grid(size)
    arc = np.exp(-((r-.74)/.095)**2)*_ss((np.sin(theta)+.35)/.45)
    inner = np.exp(-((r-.60)/.20)**2)*_ss((np.sin(theta)+.2)/.4)*.28
    return to_mask(np.clip((arc+inner)*(.75+.35*smooth_noise(size,size,12,seed)),0,1))


def shape_pigment_pool(size, seed):
    r,theta = radial_grid(size)
    warp = .18*(smooth_noise(size,size,5,seed)-.5)+.06*np.cos(4*theta)
    rr = r+warp
    pool = _ss((.84-rr)/.20)*.60
    edge = np.exp(-((rr-.78)/.06)**2)*.85
    grain = .78+.38*smooth_noise(size,size,38,seed+2)
    return to_mask(np.clip((pool+edge)*grain,0,1))


def shape_wash_gradient(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    body = _ss((.94-np.maximum(abs(x),abs(y)/.66))/.12)
    grad = np.clip(.78-.58*x+.12*(smooth_noise(size,size,12,seed)-.5),0,1)
    bristle = .86+.20*np.cos(y*34+2*np.sin(x*3))
    return to_mask(body*grad*bristle)


def shape_sun_bleach(size, seed):
    r,_ = radial_grid(size)
    base = _ss((.92-r)/.22)*.62
    n = smooth_noise(size,size,14,seed)
    holes = _ss((n-.56)/.14)
    return to_mask(np.clip(base*(1-.88*holes)+.12*base,0,1))


def shape_carbon_pencil(size, seed):
    r,_ = radial_grid(size)
    core = _ss((.68-r)/.26)
    grit = np.clip(.45+.85*fine_noise(size,size,seed),0,1)
    return to_mask(core*grit)


def shape_colored_pencil(size, seed):
    r,_ = radial_grid(size)
    core = _ss((.74-r)/.22)
    wax = smooth_noise(size,size,46,seed)
    clump = _ss((wax-.42)/.24)
    return to_mask(core*(.30+.78*clump))


def shape_hatch_fan(size, seed):
    yy,xx = np.mgrid[0:size,0:size].astype(np.float32)
    ang = np.arctan2(yy-size*.92,xx-size*.5)
    lines = np.clip((np.abs(((ang/math.pi*11)%1.0)-.5)-.40)/.10,0,1)
    r,_ = radial_grid(size)
    return to_mask(lines*_ss((.94-r)/.08)*_ss((r-.08)/.08))


def shape_cross_stipple(size, seed):
    yy,xx = np.mgrid[0:size,0:size].astype(np.float32)
    p = size/13
    a = np.abs(((xx+yy)/p)%1.0-.5)
    b = np.abs(((xx-yy)/p)%1.0-.5)
    dots = np.maximum(_ss((.10-a)/.10),_ss((.10-b)/.10)*.8)
    r,_ = radial_grid(size)
    return to_mask(dots*_ss((.92-r)/.10))


def shape_wood_grain_lead(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    streak = .55+.45*np.sin(x*26+np.sin(y*4)*1.8+smooth_noise(size,size,8,seed)*4)
    body = np.exp(-((x/.52)**2+(y/.86)**2))
    return to_mask(np.clip(body*streak*1.15,0,1))


def shape_sketch_flick(size, seed):
    return draw_stamp(size,[],[[(14,50),(66,32),(90,44),(66,68)]])


def shape_soft_blend(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    return to_mask(np.exp(-((x/.84)**2+(y/.30)**2))*
                   np.clip(.70+.40*smooth_noise(size,size,12,seed),0,1))


def shape_charcoal_dust(size, seed):
    rng = np.random.default_rng(seed)
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for _ in range(520):
        ang = rng.uniform(0,math.tau)
        dist = abs(rng.normal(0,.27))*size*.7
        x = size*.5+math.cos(ang)*dist
        y = size*.5+math.sin(ang)*dist
        if 0 <= x < size and 0 <= y < size:
            rad = rng.uniform(.8,3.0)
            d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=int(rng.integers(110,255)))
    return img.filter(ImageFilter.GaussianBlur(.6))


def shape_graphite_sharpen(size, seed):
    r,theta = radial_grid(size)
    core = _ss((.28-r)/.12)
    rings = (.5+.5*np.cos(r*34+.4*np.sin(6*theta)))*_ss((.80-r)/.22)*.40
    return to_mask(np.clip(core+rings,0,1))


def shape_paper_tooth(size, seed):
    x,y = np.mgrid[0:size,0:size]/(size-1)*2-1
    body = _ss((.90-np.maximum(abs(x/.86),abs(y/.58)))/.10)
    tooth = np.clip(.28+.95*smooth_noise(size,size,62,seed)+.30*fine_noise(size,size,seed+1)-.42,0,1)
    return to_mask(body*tooth)


def shape_question_stamp(size, seed):
    q = [(34,28),(42,18),(60,18),(70,28),(68,42),(52,52),(50,64)]
    return draw_stamp(size,[(q,7.5), ([(50,78),(50,80)],8.5)])


def shape_bang_word(size, seed):
    rng = np.random.default_rng(seed)
    pts = []
    for i in range(20):
        t = math.tau*i/20
        rad = 44 if i%2 == 0 else rng.uniform(22,31)
        pts.append((50+rad*math.cos(t),50+rad*.86*math.sin(t)))
    return draw_stamp(size,[(pts+[pts[0]],2.6)])


def shape_sweat_drop(size, seed):
    return draw_stamp(size,[([(74,18),(86,34)],2.2)],
                      [[(48,24),(62,48),(62,64),(48,74),(34,64),(34,48)]])


def shape_sleep_z(size, seed):
    z = lambda x,y,s,w: ([(x,y),(x+18*s,y),(x,y+18*s),(x+18*s,y+18*s)],w)
    return draw_stamp(size,[z(16,58,1.0,3.0),z(42,34,1.1,3.4),z(70,10,1.0,3.0)])


def shape_dot_mesh(size, seed):
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for j in range(6):
        for i in range(6):
            x = (i+.5+(j%2)*.5)*size/6.5
            y = (j+.5)*size/6.5
            rad = size*.030
            d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=255)
    return img


def shape_halftone_ring(size, seed):
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for rad,count in ((42,26),(30,18),(18,11),(8,6)):
        for i in range(count):
            a = math.tau*i/count
            x = size*(.5+rad*math.cos(a)/100)
            y = size*(.5+rad*math.sin(a)/100)
            r = size*.018
            d.ellipse((x-r,y-r,x+r,y+r),fill=255)
    return img


def shape_comic_cross(size, seed):
    return draw_stamp(size,[
        ([(22,22),(78,78)],8.0), ([(78,22),(22,78)],8.0),
        ([(12,42),(20,50)],2.2), ([(80,50),(88,42)],2.2),
    ])


def shape_speed_dash(size, seed):
    strokes = []
    for i,(y,ln) in enumerate(((16,44),(30,72),(44,56),(58,80),(72,40),(86,64))):
        strokes.append(([(12+i*3,y),(12+i*3+ln,y-8)],1.6+i%2*.8))
    return draw_stamp(size,strokes)


def shape_burst_star(size, seed):
    rng = np.random.default_rng(seed)
    pts = []
    for i in range(28):
        a = math.tau*i/28
        rad = 48 if i%2 == 0 else rng.uniform(14,24)
        pts.append((50+rad*math.cos(a),50+rad*math.sin(a)))
    return draw_stamp(size,[],[pts])


def shape_tone_mist(size, seed):
    rng = np.random.default_rng(seed)
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for _ in range(340):
        ang = rng.uniform(0,math.tau)
        dist = abs(rng.normal(0,.24))*size*.65
        x = size*.5+math.cos(ang)*dist
        y = size*.5+math.sin(ang)*dist
        rad = rng.uniform(1.0,4.5)
        d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=int(rng.integers(140,256)))
    return img


def shape_monstera(size, seed):
    leaf = [(50,10),(68,16),(82,32),(86,54),(74,76),(50,90),(26,76),(14,54),(18,32),(32,16)]
    img = draw_stamp(size,[([(50,88),(50,97)],2.0)],[leaf])
    d = ImageDraw.Draw(img)
    for y,side in ((34,-1),(50,-1),(66,-1),(40,1),(56,1),(72,1)):
        d.polygon([(round(size*(.5+side*.05)),round(size*y/100)),
                   (round(size*(.5+side*.40)),round(size*(y-5)/100)),
                   (round(size*(.5+side*.40)),round(size*(y+5)/100))],fill=0)
    for x,y in ((.42,.30),(.58,.30),(.44,.48),(.56,.48)):
        d.ellipse(((x-.015)*size,(y-.02)*size,(x+.015)*size,(y+.02)*size),fill=0)
    return img


def shape_lavender(size, seed):
    strokes = [([(50,96),(50,38)],1.4)]
    for i in range(10):
        y = 20+i*5.5
        side = 1 if i%2 else -1
        strokes.append(([(50,y+4),(50+side*9,y)],1.5))
        strokes.append(([(50+side*9,y),(50+side*13,y-3)],1.2))
    return draw_stamp(size,strokes)


def shape_sunflower(size, seed):
    petals = []
    for i in range(12):
        a = math.tau*i/12
        cx,cy = 50+27*math.cos(a),50+27*math.sin(a)
        petals.append([(cx+8*math.cos(a-.5),cy+8*math.sin(a-.5)),
                       (cx+14*math.cos(a),cy+14*math.sin(a)),
                       (cx+8*math.cos(a+.5),cy+8*math.sin(a+.5))])
    center = [(50+16*math.cos(math.tau*i/20),50+16*math.sin(math.tau*i/20)) for i in range(20)]
    return draw_stamp(size,[],petals+[center])


def shape_tulip(size, seed):
    cup = [(30,24),(42,36),(50,20),(58,36),(70,24),(68,60),(50,74),(32,60)]
    return draw_stamp(size,[([(50,74),(50,94)],2.2),([(50,84),(32,70),(30,58)],2.0),
                            ([(50,84),(68,70),(70,58)],2.0)],[cup])


def shape_pine_cone(size, seed):
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for row in range(5):
        for col in range(3-row%2):
            x = (26+col*20+row%2*10)*size/100
            y = (22+row*15)*size/100
            r = size*.09
            d.arc((x-r,y-r,x+r,y+r),start=10,end=170,fill=255,
                  width=max(2,round(size*.012)))
    return img


def shape_mushroom(size, seed):
    cap = [(14,52),(18,32),(34,18),(50,14),(66,18),(82,32),(86,52)]
    stem = [(40,52),(60,52),(62,82),(38,82)]
    img = draw_stamp(size,[([(50,52),(50,80)],1.5)],[cap,stem])
    d = ImageDraw.Draw(img)
    for x in (.30,.40,.50,.60,.70):
        d.line((x*size,.50*size,x*size,.38*size),fill=70,width=max(1,round(size*.008)))
    return img


def shape_ivy_leaf(size, seed):
    leaf = [(50,12),(62,28),(78,24),(70,42),(88,54),(66,60),
            (50,84),(34,60),(12,54),(30,42),(22,24),(38,28)]
    return draw_stamp(size,[([(50,84),(50,96)],1.6)],[leaf])


def shape_bamboo_leaf(size, seed):
    return draw_stamp(size,[([(20,80),(54,50),(82,22)],1.6)],
                      [[(26,76),(52,62),(70,40),(42,54)],
                       [(48,52),(76,40),(88,18),(62,32)]])


def shape_berry_branch(size, seed):
    berries = [[(x+r*math.cos(math.tau*i/16),y+r*math.sin(math.tau*i/16)) for i in range(16)]
               for x,y,r in ((36,36,8),(56,28,7),(64,48,8),(44,54,7))]
    return draw_stamp(size,[([(22,84),(40,62),(56,50),(78,26)],1.5),
                            ([(40,62),(26,50),(22,38)],1.2)],berries)


def shape_lotus_pod(size, seed):
    img = draw_stamp(size,[([(50,68),(50,94)],2.0)],
                     [[(50,18),(76,28),(82,52),(68,70),(32,70),(18,52),(24,28)]])
    d = ImageDraw.Draw(img)
    for x,y in ((.38,.38),(.50,.34),(.62,.38),(.42,.54),(.58,.54),(.50,.46)):
        d.ellipse(((x-.035)*size,(y-.04)*size,(x+.035)*size,(y+.04)*size),fill=0)
    return img


def shape_washi_tape_stripe(size, seed):
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    d.polygon([(round(size*x/100),round(size*y/100)) for x,y in
               [(8,28),(88,20),(92,72),(12,80)]],fill=225)
    n = smooth_noise(size,size,42,seed)
    return to_mask(np.asarray(img,np.float32)/255*np.clip(.75+.45*n,0,1))


def shape_postage_stamp(size, seed):
    return draw_stamp(size,[
        ([(18,18),(82,18)],3.4), ([(82,18),(82,82)],3.4),
        ([(82,82),(18,82)],3.4), ([(18,82),(18,18)],3.4),
        ([(28,28),(72,28),(72,72),(28,72),(28,28)],1.2),
    ])


def shape_folder_tab(size, seed):
    return draw_stamp(size,[],[[(10,24),(40,24),(48,34),(90,34),(90,82),(10,82)]])


def shape_arrow_sketch(size, seed):
    return draw_stamp(size,[
        ([(14,74),(38,52),(56,44),(84,30)],3.4),
        ([(84,30),(68,28)],3.0), ([(84,30),(80,46)],3.0),
        ([(24,66),(30,56)],1.6), ([(42,50),(46,40)],1.6),
    ])


def shape_constellation_map(size, seed):
    stars = [(20,64),(38,38),(56,50),(74,24),(84,60),(46,76)]
    links = [([stars[a],stars[b]],1.0) for a,b in
             ((0,1),(1,2),(2,3),(3,4),(4,5),(5,2),(1,5))]
    return draw_stamp(size,links,
                      [[(x-3,y-3),(x+3,y-3),(x+3,y+3),(x-3,y+3)] for x,y in stars])


def shape_cork_texture(size, seed):
    rng = np.random.default_rng(seed)
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for _ in range(210):
        x = rng.uniform(.06,.94)*size
        y = rng.uniform(.06,.94)*size
        w = rng.uniform(.02,.08)*size
        h = rng.uniform(.012,.04)*size
        fill = int(rng.integers(110,255)) if rng.random()>.35 else 0
        d.ellipse((x-w,y-h,x+w,y+h),fill=fill)
    r,_ = radial_grid(size)
    return to_mask(np.asarray(img,np.float32)/255*_ss((.96-r)/.10))


def shape_terrazzo(size, seed):
    rng = np.random.default_rng(seed)
    img = Image.new("L",(size,size),0)
    d = ImageDraw.Draw(img)
    for _ in range(46):
        cx,cy = rng.uniform(.08,.92)*size,rng.uniform(.08,.92)*size
        n = int(rng.integers(3,7))
        rad = rng.uniform(.025,.075)*size
        pts = [(cx+rad*rng.uniform(.55,1.2)*math.cos(math.tau*k/n),
                cy+rad*rng.uniform(.55,1.2)*math.sin(math.tau*k/n)) for k in range(n)]
        d.polygon([(round(x),round(y)) for x,y in pts],fill=int(rng.integers(150,255)))
    return img


def shape_chain_link(size, seed):
    strokes = []
    for x,y in ((28,32),(52,50),(76,68),(52,86),(28,68)):
        strokes.append(([(x+16*math.cos(t),y+10*math.sin(t)) for t in np.linspace(0,math.tau,36)],1.6))
    return draw_stamp(size,strokes)


def shape_fabric_pleat(size, seed):
    yy,xx = np.mgrid[0:size,0:size]/(size-1)
    d = np.abs(((xx*6+np.sin(yy*math.tau)*.14)%1.0)-.5)
    lines = _ss((.16-d)/.16)
    r,_ = radial_grid(size)
    return to_mask(lines*_ss((.94-r)/.10))


def shape_clip_paper(size, seed):
    return draw_stamp(size,[([(34,76),(34,28),(46,18),(62,18),(70,28),(70,66),
                              (58,78),(46,78),(42,70),(42,36),(52,30),(60,36),(60,62)],2.6)])


# ── 聖誕特輯：20 種節慶筆尖 ──────────────────────────────────────────────

def shape_snow_wash(size, seed):
    """雪地暈染：柔白水色圓塊摻細雪粒與零星冰晶。"""
    r, ang = radial_grid(size)
    warp = smooth_noise(size, size, 6, seed) - .5
    grain = smooth_noise(size, size, 17, seed + 11)
    alpha = (1 - _ss((r - .74 - warp * .16) / .24)) * (.52 + .48 * grain)
    _, xx = np.mgrid[0:size, 0:size]
    dots = np.zeros((size, size), np.float32)
    rng = np.random.default_rng(seed)
    for _ in range(36):
        cx, cy = rng.uniform(.08, .92, 2)
        rad = rng.uniform(.004, .014)
        d = np.sqrt((xx / size - cx) ** 2 + (np.arange(size)[:, None] / size - cy) ** 2)
        dots += (1 - _ss((d - rad) / rad)) * rng.uniform(.25, .7)
    return to_mask(np.clip(alpha + dots * .35, 0, 1))


def shape_mulled_wine(size, seed):
    """熱紅酒染：深濕邊酒漬摻香料碎粒。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 7, seed) - .5
    edge = np.exp(-((r - .74 - warp * .10) / .085) ** 2) * .95
    pool = (1 - _ss((r - .78 - warp * .10) / .12)) * (.24 + .26 * smooth_noise(size, size, 13, seed + 3))
    yy, xx = np.mgrid[0:size, 0:size]
    rng = np.random.default_rng(seed + 7)
    spice = np.zeros((size, size), np.float32)
    for _ in range(42):
        cx, cy = rng.uniform(.14, .86, 2)
        rad = rng.uniform(.005, .013)
        d = np.sqrt((xx / size - cx) ** 2 + (yy / size - cy) ** 2)
        spice += (1 - _ss((d - rad) / rad)) * .6
    return to_mask(np.clip(edge + pool + spice * (r < .88), 0, 1))


def shape_fir_wash(size, seed):
    """松針淡彩：柔綠斜刷底＋平行細松針絲紋。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    u = (xx + yy) / math.sqrt(2)
    v = (xx - yy) / math.sqrt(2)
    warp = smooth_noise(size, size, 9, seed) - .5
    body = np.exp(-((v - .50 + warp * .05) / .16) ** 2) * (1 - _ss((np.abs(u - .50) - .34) / .15))
    needles = .5 + .5 * np.sin(v * 190 + noise_along(v.ravel(), 0, 1, 24, seed + 4).reshape(v.shape) * 5)
    return to_mask(np.clip(body * (.38 + .62 * needles ** 3), 0, 1))


def shape_candle_glow(size, seed):
    """燭光暖暈：雙層柔光加上中央焰形核心。"""
    r, _ = radial_grid(size)
    halo = np.exp(-(r / .62) ** 2) * .48 + np.exp(-(r / .30) ** 2) * .34
    flame = draw_stamp(size, [], [[(50, 12), (60, 38), (65, 58), (60, 74), (50, 82),
                                   (40, 74), (35, 58), (40, 38)]])
    base = np.asarray(flame.filter(ImageFilter.GaussianBlur(size * .018)), np.float32) / 255
    return to_mask(np.clip(np.maximum(halo, base * .96), 0, 1))


def shape_frost_pencil(size, seed):
    """霜花鉛筆：六向結晶分枝摻細粉，像結霜玻璃。"""
    strokes = []
    for i in range(6):
        a = i * math.pi / 3
        p = lambda r: (50 + r * math.cos(a), 50 + r * math.sin(a))
        strokes.append(([p(3), p(45)], 2.0))
        for r0 in (19, 31):
            for sign in (-1, 1):
                b = a + sign * .72
                q = lambda r: (50 + r0 * math.cos(a) + r * math.cos(b),
                               50 + r0 * math.sin(a) + r * math.sin(b))
                strokes.append(([q(0), q(13 - r0 * .18)], 1.35))
    img = draw_stamp(size, strokes)
    powder = np.asarray(img, np.float32) / 255
    grain = fine_noise(size, size, seed + 9)
    r, _ = radial_grid(size)
    dust = (1 - _ss((r - .50) / .20)) * (grain > .72) * .55
    return to_mask(np.clip(powder + dust, 0, 1))


def shape_knit_sketch(size, seed):
    """毛衣織紋：交錯排列的 V 形針目。"""
    strokes = []
    for row in range(6):
        y = 16 + row * 13.5
        for col in range(6):
            x = 10 + col * 15 + (7.5 if row % 2 else 0)
            strokes.append(([(x, y), (x + 7, y + 12), (x + 14, y)], 2.3))
    return draw_stamp(size, strokes)


def shape_charcoal_snow(size, seed):
    """炭筆雪夜：粗粒炭塊中散落留白雪點。"""
    r, _ = radial_grid(size)
    warp = smooth_noise(size, size, 8, seed) - .5
    alpha = (1 - _ss((r - .80 - warp * .12) / .14)) * (.48 + .52 * fine_noise(size, size, seed))
    img = to_mask(alpha)
    d = ImageDraw.Draw(img)
    rng = random.Random(seed + 13)
    for _ in range(34):
        cx, cy = rng.uniform(.12, .88), rng.uniform(.12, .88)
        rad = rng.uniform(.008, .022) * size
        d.ellipse((cx * size - rad, cy * size - rad, cx * size + rad, cy * size + rad), fill=0)
    return img


def shape_ribbon_leads(size, seed):
    """緞帶鉛線：兩道平行波浪線＋斜向縫線。"""
    strokes = []
    for offset in (-6, 6):
        strokes.append(([(x, 50 + offset + 9 * math.sin(x * .095))
                         for x in range(6, 96, 3)], 2.2))
    for x in range(10, 92, 9):
        y = 50 + 9 * math.sin(x * .095)
        strokes.append(([(x, y - 5), (x + 3, y + 5)], .85))
    return draw_stamp(size, strokes)


def shape_snowflake(size, seed):
    """雪花印章：六角對稱結晶，主軸帶兩組分叉。"""
    strokes = []
    for i in range(6):
        a = i * math.pi / 3
        p = lambda r: (50 + r * math.cos(a), 50 + r * math.sin(a))
        strokes.append(([p(0), p(45)], 2.6))
        for r0, arm in ((22, 13), (34, 9)):
            for sign in (-1, 1):
                b = a + sign * .78
                q = lambda r: (50 + r0 * math.cos(a) + r * math.cos(b),
                               50 + r0 * math.sin(a) + r * math.sin(b))
                strokes.append(([q(0), q(arm)], 1.8))
    hex_pts = [(50 + 9 * math.cos(i * math.pi / 3), 50 + 9 * math.sin(i * math.pi / 3))
               for i in range(6)]
    return draw_stamp(size, strokes, [hex_pts])


def shape_bauble(size, seed):
    """聖誕球印：圓球留高光、吊帽與吊環一次蓋齊。"""
    img = draw_stamp(size,
                     [([(43, 15), (43, 7), (57, 7), (57, 15)], 2.8),
                      ([(38, 55), (50, 42), (62, 55)], 1.8)],
                     [[(43, 15), (57, 15), (57, 22), (43, 22)],
                      [(50 + 34 * math.cos(2 * math.pi * i / 48),
                        59 + 34 * math.sin(2 * math.pi * i / 48)) for i in range(48)]])
    d = ImageDraw.Draw(img)
    d.ellipse((34 * size / 100, 42 * size / 100, 43 * size / 100, 54 * size / 100), fill=0)
    d.ellipse((59 * size / 100, 78 * size / 100, 65 * size / 100, 84 * size / 100), fill=0)
    return img


def shape_jingle_bell(size, seed):
    """鈴鐺印：圓頂鈴身、腰帶與搖鈴舌。"""
    outline = [(50 + 36 * math.cos(math.pi + math.pi * i / 28),
                61 - 36 * math.sin(math.pi + math.pi * i / 28)) for i in range(29)]
    outline += [(86, 76), (14, 76)]
    strokes = [([(43, 22), (43, 14), (57, 14), (57, 22)], 2.8),
               ([(17, 66), (83, 66)], 2.4)]
    polygons = [outline,
                [(50 + 8 * math.cos(2 * math.pi * i / 18),
                  86 + 8 * math.sin(2 * math.pi * i / 18)) for i in range(18)]]
    return draw_stamp(size, strokes, polygons)


def shape_candy_cane(size, seed):
    """拐杖糖印：J 形杖身配 45° 斜向留白條紋。"""
    path = [(28, 10)] + [(28, 10 + i * 3.2) for i in range(1, 17)]
    path += [(30 + 20 * (1 - math.cos(t)), 62 + 20 * math.sin(t))
             for t in np.linspace(math.pi, 0, 22)]
    path += [(70 - i * 3.0, 62) for i in range(1, 9)]
    img = draw_stamp(size, [(path, 13.5)])
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    stripe = np.sin((xx + yy) * 34 * math.pi) > -.18
    return to_mask(np.asarray(img, np.float32) / 255 * stripe)


def shape_holly(size, seed):
    """冬青枝印：三片鋸齒葉＋中央漿果與短莖。"""
    polygons, strokes = [], [([(50, 62), (50, 90)], 2.4),
                             ([(50, 62), (32, 52)], 1.4), ([(50, 62), (68, 52)], 1.4)]
    for angle in (-math.pi / 2, -math.pi / 6, -5 * math.pi / 6):
        pts = []
        for side, seq in ((1, range(13)), (-1, range(12, -1, -1))):
            for i in seq:
                t = i / 12
                r = 38 * t
                a = angle + side * (.22 if i % 2 == 0 else .09) * math.sin(t * math.pi)
                pts.append((50 + r * math.cos(a), 62 + r * math.sin(a)))
        polygons.append(pts)
        strokes.append(([(50, 62), (50 + 30 * math.cos(angle), 62 + 30 * math.sin(angle))], 1.1))
    for cx, cy in ((42, 56), (58, 56), (50, 68)):
        polygons.append([(cx + 6 * math.cos(2 * math.pi * i / 16),
                          cy + 6 * math.sin(2 * math.pi * i / 16)) for i in range(16)])
    return draw_stamp(size, strokes, polygons)


def shape_mistletoe(size, seed):
    """槲寄生印：兩對圓葉簇生三粒漿果。"""
    polygons = []
    for cx, cy, a in ((29, 37, -2.3), (71, 37, -.8), (26, 65, 2.3), (74, 65, .8)):
        pts = []
        for i in range(24):
            t = 2 * math.pi * i / 24
            pts.append((cx + 15 * math.cos(t) * math.cos(a) - 7 * math.sin(t) * math.sin(a),
                        cy + 15 * math.cos(t) * math.sin(a) + 7 * math.sin(t) * math.cos(a)))
        polygons.append(pts)
    for cx, cy in ((43, 51), (57, 51), (50, 61)):
        polygons.append([(cx + 6 * math.cos(2 * math.pi * i / 16),
                          cy + 6 * math.sin(2 * math.pi * i / 16)) for i in range(16)])
    return draw_stamp(size, [([(50, 26), (50, 88)], 2.0)], polygons)


def shape_fir_branch(size, seed):
    """冷杉枝印：主枝兩側層層張開的松針，輪廓呈錐形。"""
    strokes = [([(50, 7), (50, 93)], 2.4)]
    for i in range(12):
        y = 15 + i * 6.3
        reach = 10 + i * 2.5
        for sign in (-1, 1):
            for k in range(3):
                strokes.append(([(50, y + k * 1.8),
                                 (50 + sign * reach * (.75 + k * .14), y - 5 + k * 3.5)], 1.35))
    return draw_stamp(size, strokes)


def shape_poinsettia(size, seed):
    """一品紅印：外八內六交錯尖瓣與花蕊。"""
    polygons = []
    for count, length, width, phase in ((8, 46, 12, 0), (6, 31, 9, math.pi / 8)):
        for i in range(count):
            a = phase + 2 * math.pi * i / count
            p = lambda r, s: (50 + r * math.cos(a) - s * math.sin(a),
                              50 + r * math.sin(a) + s * math.cos(a))
            polygons.append([p(6, 0), p(length * .55, width * .85), p(length, 0),
                             p(length * .55, -width * .85)])
    polygons.append([(50 + 6 * math.cos(2 * math.pi * i / 14),
                      50 + 6 * math.sin(2 * math.pi * i / 14)) for i in range(14)])
    return draw_stamp(size, [], polygons)


def shape_gingerbread(size, seed):
    """薑餅人印：圓頭張手站立輪廓，留白糖霜扣子與表情。"""
    head = [(50 + 15 * math.cos(2 * math.pi * i / 28),
             23 + 15 * math.sin(2 * math.pi * i / 28)) for i in range(28)]
    body = [(37, 41), (63, 41), (67, 68), (59, 68), (62, 88), (52, 88),
            (50, 72), (48, 88), (38, 88), (41, 68), (33, 68)]
    strokes = [([(38, 48), (15, 60)], 10), ([(62, 48), (85, 60)], 10)]
    img = draw_stamp(size, strokes, [head, body])
    d = ImageDraw.Draw(img)
    for x, y, rad in ((44, 21, 2.1), (56, 21, 2.1), (50, 54, 2.6), (50, 64, 2.6)):
        r = rad * size / 100
        d.ellipse((x * size / 100 - r, y * size / 100 - r,
                   x * size / 100 + r, y * size / 100 + r), fill=0)
    return img


def shape_gift_box(size, seed):
    """禮物盒印：方盒十字留白緞帶與雙耳蝴蝶結。"""
    img = draw_stamp(size,
                     [([(30, 28), (20, 20), (36, 17), (50, 30), (64, 17), (80, 20), (70, 28)], 3.4)],
                     [[(22, 32), (78, 32), (78, 88), (22, 88)]])
    d = ImageDraw.Draw(img)
    s = size / 100
    d.rectangle((45 * s, 32 * s, 55 * s, 88 * s), fill=0)
    d.rectangle((22 * s, 55 * s, 78 * s, 64 * s), fill=0)
    return img


def shape_bethlehem_star(size, seed):
    """伯利恒星印：八道長短交替星芒與中心亮點。"""
    polygons, strokes = [], []
    for i in range(8):
        a = -math.pi / 2 + i * math.pi / 4
        length = 47 if i % 2 == 0 else 30
        half = .14 if i % 2 == 0 else .17
        p = lambda r, t: (50 + r * math.cos(t), 50 + r * math.sin(t))
        polygons.append([p(7, a - half * 1.4), p(length, a), p(7, a + half * 1.4)])
        strokes.append(([p(length + 2, a), p(min(50, length + 11), a)], 1.0))
    polygons.append([(50 + 9 * math.cos(2 * math.pi * i / 20),
                      50 + 9 * math.sin(2 * math.pi * i / 20)) for i in range(20)])
    return draw_stamp(size, strokes, polygons)


def shape_stocking(size, seed):
    """聖誕襪印：寬襪口、彎襪身與翹起的襪尖。"""
    body = [(30, 18), (66, 18), (66, 56), (74, 66), (84, 74), (80, 85),
            (63, 88), (44, 82), (38, 70), (34, 56)]
    cuff = [(26, 12), (70, 12), (70, 24), (26, 24)]
    img = draw_stamp(size, [([(62, 14), (72, 7), (80, 12), (72, 18)], 2.6)], [body, cuff])
    d = ImageDraw.Draw(img)
    s = size / 100
    for x in (36, 46, 56, 66):
        d.line((x * s, 13 * s, (x - 4) * s, 23 * s), fill=0, width=max(1, round(1.6 * s)))
    return img


SHAPES = {
    "sponge": shape_sponge, "glow-ring": shape_glow_ring,
    "twin-lead": shape_twin_lead, "graphite-rub": shape_graphite_rub,
    "exclaim": shape_exclaim, "comic-puff": shape_comic_puff,
    "maple": shape_maple, "wheat": shape_wheat,
    "quill": shape_quill, "dash-dot": shape_dash_dot, "leather": shape_leather,
    "hex-tile": shape_hex_tile,
    "blotted-wash": shape_blotted_wash, "water-drops": shape_water_drops, "ricepaper": shape_ricepaper,
    "broken-lead": shape_broken_lead, "pen-hatch": shape_pen_hatch, "chalk-block": shape_chalk_block,
    "speech-balloon": shape_speech_balloon, "impact-frame": shape_impact_frame, "tone-stripe": shape_tone_stripe,
    "ginkgo": shape_ginkgo, "reed": shape_reed, "camellia": shape_camellia,
    "chisel": shape_chisel, "squaretip": shape_squaretip, "burlap": shape_burlap,
    "checker": shape_checker, "basketry": shape_basketry, "stitches": shape_stitches,
    "backrun": shape_backrun, "gouache": shape_gouache,
    "needletip": shape_needletip, "stipple": shape_stipple,
    "lightning": shape_lightning, "focusburst": shape_focusburst,
    "pine": shape_pine, "eucalyptus": shape_eucalyptus,
    "dry-rake": shape_dry_rake, "denim": shape_denim,
    "postmark": shape_postmark, "cobble": shape_cobble,
    # 原有
    "watercolor": shape_watercolor,
    "pencil": shape_pencil,
    "halftone": shape_halftone,
    "fern": shape_fern,
    "peach": shape_peach,
    "grain": shape_grain,
    # 新增
    "round": shape_round,
    "fiber": shape_brush_fiber,
    "chalk": shape_chalk,
    "star": shape_star,
    "blossom": shape_blossom,
    "leaf": shape_leaf,
    "spray": shape_spray,
    "ink": shape_ink,
    "ripple": shape_ripple,
    "spiral": shape_spiral,
    "crayon": shape_crayon,
    "splatter": shape_splatter,
    "acrylic": shape_acrylic,
    "airbrush": shape_airbrush,
    "smudge": shape_smudge,
    "scallop": shape_scallop,
    "grid": shape_grid,
    "washi": shape_washi,
    "salt": shape_salt,
    "cloud": shape_cloud,
    "hatch": shape_hatch,
    "conte": shape_conte,
    "glitter": shape_glitter,
    "speed": shape_speed,
    "clover": shape_clover,
    "petal": shape_petal,
    "marble": shape_marble,
    "rain": shape_rain,
    "chevron": shape_chevron,
    "torn": shape_torn,
    "coffee-ring": shape_coffee_ring, "indigo-dip": shape_indigo_dip,
    "wet-on-wet": shape_wet_on_wet, "aurora": shape_aurora,
    "iridescent": shape_iridescent,
    "silverpoint": shape_silverpoint, "charcoal-block": shape_charcoal_block,
    "tri-hatch": shape_tri_hatch, "eraser": shape_eraser,
    "contour-lead": shape_contour_lead,
    "dot-gradient": shape_dot_gradient, "heart-burst": shape_heart_burst,
    "motion-swish": shape_motion_swish, "panel-frame": shape_panel_frame,
    "wave-tone": shape_wave_tone,
    "lotus": shape_lotus, "rose": shape_rose, "cactus": shape_cactus,
    "acorn": shape_acorn, "vine-corner": shape_vine_corner,
    "gold-leaf": shape_gold_leaf, "seal": shape_seal,
    "seigaiha": shape_seigaiha, "music-note": shape_music_note,
    "tea-stain": shape_tea_stain, "alcohol-ink": shape_alcohol_ink,
    "granulation": shape_granulation, "lift-edge": shape_lift_edge,
    "bloom-burst": shape_bloom_burst, "mist-layer": shape_mist_layer,
    "wet-edge-arc": shape_wet_edge_arc, "pigment-pool": shape_pigment_pool,
    "wash-gradient": shape_wash_gradient, "sun-bleach": shape_sun_bleach,
    "carbon-pencil": shape_carbon_pencil, "colored-pencil": shape_colored_pencil,
    "hatch-fan": shape_hatch_fan, "cross-stipple": shape_cross_stipple,
    "wood-grain-lead": shape_wood_grain_lead, "sketch-flick": shape_sketch_flick,
    "soft-blend": shape_soft_blend, "charcoal-dust": shape_charcoal_dust,
    "graphite-sharpen": shape_graphite_sharpen, "paper-tooth": shape_paper_tooth,
    "question-stamp": shape_question_stamp, "bang-word": shape_bang_word,
    "sweat-drop": shape_sweat_drop, "sleep-z": shape_sleep_z,
    "dot-mesh": shape_dot_mesh, "halftone-ring": shape_halftone_ring,
    "comic-cross": shape_comic_cross, "speed-dash": shape_speed_dash,
    "burst-star": shape_burst_star, "tone-mist": shape_tone_mist,
    "monstera": shape_monstera, "lavender": shape_lavender,
    "sunflower": shape_sunflower, "tulip": shape_tulip,
    "pine-cone": shape_pine_cone, "mushroom": shape_mushroom,
    "ivy-leaf": shape_ivy_leaf, "bamboo-leaf": shape_bamboo_leaf,
    "berry-branch": shape_berry_branch, "lotus-pod": shape_lotus_pod,
    "washi-tape-stripe": shape_washi_tape_stripe, "postage-stamp": shape_postage_stamp,
    "folder-tab": shape_folder_tab, "arrow-sketch": shape_arrow_sketch,
    "constellation-map": shape_constellation_map, "cork-texture": shape_cork_texture,
    "terrazzo": shape_terrazzo, "chain-link": shape_chain_link,
    "fabric-pleat": shape_fabric_pleat, "clip-paper": shape_clip_paper,
    # 聖誕特輯
    "snow-wash": shape_snow_wash, "mulled-wine": shape_mulled_wine,
    "fir-wash": shape_fir_wash, "candle-glow": shape_candle_glow,
    "frost-pencil": shape_frost_pencil, "knit-sketch": shape_knit_sketch,
    "charcoal-snow": shape_charcoal_snow, "ribbon-leads": shape_ribbon_leads,
    "snowflake-stamp": shape_snowflake, "ornament-bauble": shape_bauble,
    "jingle-bell": shape_jingle_bell, "candy-cane": shape_candy_cane,
    "holly-sprig": shape_holly, "mistletoe": shape_mistletoe,
    "fir-branch": shape_fir_branch, "poinsettia": shape_poinsettia,
    "gingerbread": shape_gingerbread, "gift-box": shape_gift_box,
    "bethlehem-star": shape_bethlehem_star, "stocking": shape_stocking,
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

    # ------------------------------------------------------------------
    # 水彩（+4）
    # ------------------------------------------------------------------
    {
        "id": "tidal-wash",
        "name": "潮汐渲染",
        "shape": "watercolor",
        "params": {
            "plotSpacing": 0.038, "plotJitter": 0.14,
            "dynamicsPressureSize": 0.70, "dynamicsPressureOpacity": 0.35,
            "dynamicsGlazedFlow": 1.0, "dynamicsMix": 0.0,
            "dynamicsLoad": 0.0, "maxOpacity": 1.0, "minOpacity": 0.18,
            "wetEdgesAmount": 0.88,
            "shapeRandomise": True, "shapeScatter": 0.55,
            "plotSmoothing": 0.20, "paintSize": 0.85,
        },
    },
    {
        "id": "ink-bloom",
        "name": "墨韻渲染",
        "shape": "ink",
        "params": {
            "plotSpacing": 0.05, "plotJitter": 0.16,
            "dynamicsPressureSize": 0.75, "dynamicsPressureOpacity": 0.40,
            "dynamicsGlazedFlow": 1.0, "dynamicsMix": 0.0,
            "dynamicsLoad": 0.0, "maxOpacity": 1.0, "minOpacity": 0.16,
            "wetEdgesAmount": 0.70,
            "shapeRandomise": True, "shapeScatter": 0.45,
            "plotSmoothing": 0.30, "paintSize": 0.80,
        },
    },
    {
        "id": "pond-ripple",
        "name": "池塘漣漪",
        "shape": "ripple",
        "params": {
            "plotSpacing": 0.07, "plotJitter": 0.05,
            "dynamicsPressureSize": 0.60, "dynamicsPressureOpacity": 0.25,
            "dynamicsGlazedFlow": 1.0, "dynamicsMix": 0.0,
            "dynamicsLoad": 0.0, "maxOpacity": 1.0, "minOpacity": 0.25,
            "wetEdgesAmount": 0.30,
            "shapeRandomise": True, "shapeScatter": 0.20,
            "plotSmoothing": 0.40, "paintSize": 0.75,
        },
    },
    {
        "id": "dawn-mist",
        "name": "破曉薄霧",
        "shape": "airbrush",
        "params": {
            "plotSpacing": 0.03, "plotJitter": 0.10,
            "dynamicsPressureSize": 0.65, "dynamicsPressureOpacity": 0.55,
            "dynamicsGlazedFlow": 0.92, "dynamicsMix": 0.0,
            "dynamicsLoad": 0.0, "maxOpacity": 0.92, "minOpacity": 0.10,
            "wetEdgesAmount": 0.15,
            "shapeRandomise": True, "shapeScatter": 0.30,
            "plotSmoothing": 0.50, "paintSize": 0.95,
        },
    },

    # ------------------------------------------------------------------
    # 鉛筆素描（+4）
    # ------------------------------------------------------------------
    {
        "id": "chalk-pastel",
        "name": "粉彩筆",
        "shape": "chalk",
        "params": {
            "plotSpacing": 0.055, "plotJitter": 0.35,
            "dynamicsPressureSize": 0.55, "dynamicsPressureOpacity": 0.45,
            "dynamicsGlazedFlow": 0.95, "maxOpacity": 1.0, "minOpacity": 0.20,
            "shapeRandomise": True, "shapeScatter": 0.75,
            "plotSmoothing": 0.15, "paintSize": 0.75,
            "dynamicsJitterSize": 0.20, "dynamicsJitterOpacity": 0.18,
        },
    },
    {
        "id": "crayon-doodle",
        "name": "蠟筆塗鴉",
        "shape": "crayon",
        "params": {
            "plotSpacing": 0.05, "plotJitter": 0.40,
            "dynamicsPressureSize": 0.45, "dynamicsPressureOpacity": 0.40,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.25,
            "shapeRandomise": True, "shapeScatter": 0.70,
            "plotSmoothing": 0.10, "paintSize": 0.70,
            "dynamicsJitterSize": 0.25,
        },
    },
    {
        "id": "charcoal-smudge",
        "name": "炭筆抹擦",
        "shape": "smudge",
        "params": {
            "plotSpacing": 0.035, "plotJitter": 0.20,
            "dynamicsPressureSize": 0.70, "dynamicsPressureOpacity": 0.50,
            "dynamicsGlazedFlow": 0.90, "maxOpacity": 0.98, "minOpacity": 0.12,
            "shapeRandomise": True, "shapeScatter": 0.45,
            "plotSmoothing": 0.35, "paintSize": 0.85,
        },
    },
    {
        "id": "soft-lead",
        "name": "柔芯鉛筆",
        "shape": "pencil",
        "params": {
            "plotSpacing": 0.022, "plotJitter": 0.16,
            "dynamicsPressureSize": 0.90, "dynamicsPressureOpacity": 0.50,
            "dynamicsGlazedFlow": 0.88, "maxOpacity": 1.0, "minOpacity": 0.14,
            "shapeRandomise": True, "shapeScatter": 0.45,
            "plotSmoothing": 0.55, "paintSize": 0.45,
            "dynamicsJitterSize": 0.12, "dynamicsJitterOpacity": 0.12,
        },
    },

    # ------------------------------------------------------------------
    # 漫畫網點（+4）
    # ------------------------------------------------------------------
    {
        "id": "star-sparkle",
        "name": "星芒高光",
        "shape": "star",
        "params": {
            "plotSpacing": 1.4, "plotJitter": 0.25,
            "dynamicsPressureSize": 0.55, "dynamicsPressureOpacity": 0.0,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 1.0,
            "shapeRandomise": True, "shapeScatter": 0.60,
            "plotSmoothing": 0.30, "paintSize": 0.55,
        },
    },
    {
        "id": "spray-mist",
        "name": "噴濺霧點",
        "shape": "spray",
        "params": {
            "plotSpacing": 0.45, "plotJitter": 0.55,
            "dynamicsPressureSize": 0.40, "dynamicsPressureOpacity": 0.30,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.30,
            "shapeRandomise": True, "shapeScatter": 0.95,
            "plotSmoothing": 0.10, "paintSize": 0.90,
        },
    },
    {
        "id": "ink-splatter",
        "name": "墨點飛濺",
        "shape": "splatter",
        "params": {
            "plotSpacing": 1.1, "plotJitter": 0.70,
            "dynamicsPressureSize": 0.65, "dynamicsPressureOpacity": 0.0,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 1.0,
            "shapeRandomise": True, "shapeScatter": 0.85,
            "plotSmoothing": 0.20, "paintSize": 0.70,
        },
    },
    {
        "id": "halftone-fine",
        "name": "細密網點",
        "shape": "halftone",
        "params": {
            "plotSpacing": 0.62, "plotJitter": 0.0,
            "dynamicsPressureSize": 0.0, "dynamicsPressureOpacity": 0.0,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0,
            "shapeRandomise": False, "shapeScatter": 0.0,
            "plotSmoothing": 0.15, "paintSize": 0.22,
        },
    },

    # ------------------------------------------------------------------
    # 植物印章（+4）
    # ------------------------------------------------------------------
    {
        "id": "blossom-stamp",
        "name": "五瓣花印",
        "shape": "blossom",
        "params": {
            "plotSpacing": 1.25, "plotJitter": 0.30,
            "dynamicsPressureSize": 0.50, "dynamicsPressureOpacity": 0.15,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.45,
            "shapeRandomise": True, "shapeScatter": 0.55,
            "plotSmoothing": 0.35, "paintSize": 0.60,
        },
    },
    {
        "id": "leaf-stamp",
        "name": "葉片印",
        "shape": "leaf",
        "params": {
            "plotSpacing": 1.5, "plotJitter": 0.28,
            "dynamicsPressureSize": 0.45, "dynamicsPressureOpacity": 0.15,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.45,
            "shapeRandomise": True, "shapeScatter": 0.65,
            "plotSmoothing": 0.35, "paintSize": 0.80,
        },
    },
    {
        "id": "fern-sprig",
        "name": "細葉枝影",
        "shape": "fern",
        "params": {
            "plotSpacing": 1.05, "plotJitter": 0.35,
            "dynamicsPressureSize": 0.40, "dynamicsPressureOpacity": 0.25,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.35,
            "shapeRandomise": True, "shapeScatter": 0.70,
            "plotSmoothing": 0.30, "paintSize": 0.42,
        },
    },
    {
        "id": "moss-dots",
        "name": "苔蘚點印",
        "shape": "grain",
        "params": {
            "plotSpacing": 0.42, "plotJitter": 0.85,
            "dynamicsPressureSize": 0.50, "dynamicsPressureOpacity": 0.35,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.30,
            "shapeRandomise": True, "shapeScatter": 1.10,
            "plotSmoothing": 0.10, "paintSize": 0.55,
        },
    },

    # ------------------------------------------------------------------
    # 其他（+8）
    # ------------------------------------------------------------------
    {
        "id": "round-pen",
        "name": "圓頭筆",
        "shape": "round",
        "params": {
            "plotSpacing": 0.045, "plotJitter": 0.02,
            "dynamicsPressureSize": 0.85, "dynamicsPressureOpacity": 0.35,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.35,
            "shapeRandomise": False, "shapeScatter": 0.0,
            "plotSmoothing": 0.55, "paintSize": 0.45,
        },
    },
    {
        "id": "flat-brush",
        "name": "扁平刷",
        "shape": "fiber",
        "params": {
            "plotSpacing": 0.06, "plotJitter": 0.06,
            "dynamicsPressureSize": 0.75, "dynamicsPressureOpacity": 0.30,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.30,
            "shapeRandomise": False, "shapeScatter": 0.10,
            "plotSmoothing": 0.45, "paintSize": 0.80,
        },
    },
    {
        "id": "acrylic-knife",
        "name": "壓克力刮刀",
        "shape": "acrylic",
        "params": {
            "plotSpacing": 0.11, "plotJitter": 0.18,
            "dynamicsPressureSize": 0.65, "dynamicsPressureOpacity": 0.25,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.45,
            "shapeRandomise": True, "shapeScatter": 0.35,
            "plotSmoothing": 0.30, "paintSize": 0.90,
        },
    },
    {
        "id": "spiral-doodle",
        "name": "渦旋塗鴉",
        "shape": "spiral",
        "params": {
            "plotSpacing": 0.55, "plotJitter": 0.25,
            "dynamicsPressureSize": 0.50, "dynamicsPressureOpacity": 0.20,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.45,
            "shapeRandomise": True, "shapeScatter": 0.60,
            "plotSmoothing": 0.35, "paintSize": 0.70,
        },
    },
    {
        "id": "grid-paper",
        "name": "方格紙",
        "shape": "grid",
        "params": {
            "plotSpacing": 0.92, "plotJitter": 0.0,
            "dynamicsPressureSize": 0.0, "dynamicsPressureOpacity": 0.0,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0,
            "shapeRandomise": False, "shapeScatter": 0.0,
            "plotSmoothing": 0.10, "paintSize": 0.95,
        },
    },
    {
        "id": "washi-tape",
        "name": "和紙纖維",
        "shape": "washi",
        "params": {
            "plotSpacing": 0.30, "plotJitter": 0.60,
            "dynamicsPressureSize": 0.35, "dynamicsPressureOpacity": 0.25,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.35,
            "shapeRandomise": True, "shapeScatter": 1.00,
            "plotSmoothing": 0.15, "paintSize": 0.95,
        },
    },
    {
        "id": "lace-scallop",
        "name": "蕾絲花邊",
        "shape": "scallop",
        "params": {
            "plotSpacing": 0.75, "plotJitter": 0.04,
            "dynamicsPressureSize": 0.25, "dynamicsPressureOpacity": 0.0,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 1.0,
            "shapeRandomise": False, "shapeScatter": 0.05,
            "plotSmoothing": 0.40, "paintSize": 0.85,
        },
    },
    {
        "id": "marker-bold",
        "name": "粗頭馬克筆",
        "shape": "round",
        "params": {
            "plotSpacing": 0.10, "plotJitter": 0.03,
            "dynamicsPressureSize": 0.35, "dynamicsPressureOpacity": 0.15,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.75,
            "shapeRandomise": False, "shapeScatter": 0.0,
            "plotSmoothing": 0.60, "paintSize": 0.95,
        },
    },

    # ------------------------------------------------------------------
    # 第二批（+12）：水彩 +2、鉛筆 +2、網點 +2、植物 +2、其他 +4
    # ------------------------------------------------------------------
    {
        "id": "salt-bloom",
        "name": "鹽花渲染",
        "shape": "salt",
        "params": {
            "plotSpacing": 0.05, "plotJitter": 0.18,
            "dynamicsPressureSize": 0.65, "dynamicsPressureOpacity": 0.35,
            "dynamicsGlazedFlow": 1.0, "dynamicsMix": 0.0,
            "dynamicsLoad": 0.0, "maxOpacity": 1.0, "minOpacity": 0.18,
            "wetEdgesAmount": 0.75,
            "shapeRandomise": True, "shapeScatter": 0.50,
            "plotSmoothing": 0.25, "paintSize": 0.85,
        },
    },
    {
        "id": "cloud-veil",
        "name": "雲霧面紗",
        "shape": "cloud",
        "params": {
            "plotSpacing": 0.04, "plotJitter": 0.22,
            "dynamicsPressureSize": 0.75, "dynamicsPressureOpacity": 0.45,
            "dynamicsGlazedFlow": 0.95, "dynamicsMix": 0.0,
            "dynamicsLoad": 0.0, "maxOpacity": 0.95, "minOpacity": 0.10,
            "wetEdgesAmount": 0.25,
            "shapeRandomise": True, "shapeScatter": 0.70,
            "plotSmoothing": 0.45, "paintSize": 1.0,
        },
    },
    {
        "id": "cross-hatch",
        "name": "交叉排線",
        "shape": "hatch",
        "params": {
            "plotSpacing": 0.30, "plotJitter": 0.15,
            "dynamicsPressureSize": 0.55, "dynamicsPressureOpacity": 0.35,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.30,
            "shapeRandomise": True, "shapeScatter": 0.30,
            "plotSmoothing": 0.30, "paintSize": 0.95,
        },
    },
    {
        "id": "conte-sketch",
        "name": "孔版色粉",
        "shape": "conte",
        "params": {
            "plotSpacing": 0.055, "plotJitter": 0.30,
            "dynamicsPressureSize": 0.60, "dynamicsPressureOpacity": 0.45,
            "dynamicsGlazedFlow": 0.95, "maxOpacity": 1.0, "minOpacity": 0.20,
            "shapeRandomise": True, "shapeScatter": 0.65,
            "plotSmoothing": 0.20, "paintSize": 0.80,
            "dynamicsJitterSize": 0.18,
        },
    },
    {
        "id": "glitter-dust",
        "name": "亮粉塵埃",
        "shape": "glitter",
        "params": {
            "plotSpacing": 0.55, "plotJitter": 0.60,
            "dynamicsPressureSize": 0.45, "dynamicsPressureOpacity": 0.20,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.40,
            "shapeRandomise": True, "shapeScatter": 1.15,
            "plotSmoothing": 0.15, "paintSize": 0.85,
        },
    },
    {
        "id": "speed-lines",
        "name": "速度線",
        "shape": "speed",
        "params": {
            "plotSpacing": 0.85, "plotJitter": 0.20,
            "dynamicsPressureSize": 0.35, "dynamicsPressureOpacity": 0.0,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 1.0,
            "shapeRandomise": True, "shapeScatter": 0.45,
            "plotSmoothing": 0.35, "paintSize": 0.95,
        },
    },
    {
        "id": "clover-stamp",
        "name": "四葉草印",
        "shape": "clover",
        "params": {
            "plotSpacing": 1.35, "plotJitter": 0.30,
            "dynamicsPressureSize": 0.50, "dynamicsPressureOpacity": 0.15,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.45,
            "shapeRandomise": True, "shapeScatter": 0.55,
            "plotSmoothing": 0.35, "paintSize": 0.75,
        },
    },
    {
        "id": "petal-fall",
        "name": "花瓣雨",
        "shape": "petal",
        "params": {
            "plotSpacing": 1.1, "plotJitter": 0.40,
            "dynamicsPressureSize": 0.45, "dynamicsPressureOpacity": 0.20,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.40,
            "shapeRandomise": True, "shapeScatter": 0.85,
            "plotSmoothing": 0.30, "paintSize": 0.70,
        },
    },
    {
        "id": "marble-vein",
        "name": "大理石紋",
        "shape": "marble",
        "params": {
            "plotSpacing": 0.24, "plotJitter": 0.12,
            "dynamicsPressureSize": 0.35, "dynamicsPressureOpacity": 0.20,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.55,
            "shapeRandomise": True, "shapeScatter": 0.35,
            "plotSmoothing": 0.25, "paintSize": 1.0,
        },
    },
    {
        "id": "rain-streak",
        "name": "雨絲",
        "shape": "rain",
        "params": {
            "plotSpacing": 0.55, "plotJitter": 0.25,
            "dynamicsPressureSize": 0.55, "dynamicsPressureOpacity": 0.30,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.35,
            "shapeRandomise": True, "shapeScatter": 0.55,
            "plotSmoothing": 0.30, "paintSize": 1.0,
        },
    },
    {
        "id": "chevron-weave",
        "name": "人字織紋",
        "shape": "chevron",
        "params": {
            "plotSpacing": 0.50, "plotJitter": 0.08,
            "dynamicsPressureSize": 0.30, "dynamicsPressureOpacity": 0.15,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.60,
            "shapeRandomise": True, "shapeScatter": 0.25,
            "plotSmoothing": 0.30, "paintSize": 1.0,
        },
    },
    {
        "id": "torn-paper",
        "name": "撕紙邊",
        "shape": "torn",
        "params": {
            "plotSpacing": 0.70, "plotJitter": 0.35,
            "dynamicsPressureSize": 0.45, "dynamicsPressureOpacity": 0.25,
            "dynamicsGlazedFlow": 1.0, "maxOpacity": 1.0, "minOpacity": 0.45,
            "shapeRandomise": True, "shapeScatter": 0.75,
            "plotSmoothing": 0.35, "paintSize": 1.0,
        },
    },
]


# 第三批：分類、筆尖與覆寫參數集中在一起。
NEW_BRUSHES = [
    ("backrun-wash", "回流水痕", "水彩", "backrun", .23, .54, .31, .85),
    ("matte-gouache", "厚刷水粉", "水彩", "gouache", .10, .58, .18, 0),
    ("mechanical-pencil", "精描鉛筆", "鉛筆素描", "needletip", .042, .24, .54, 0),
    ("stipple-pen", "點描筆", "鉛筆素描", "stipple", .63, .37, .32, 0),
    ("lightning-stamp", "雷光印章", "漫畫網點", "lightning", 1.30, .30, .10, 0),
    ("focus-burst", "放射集中線", "漫畫網點", "focusburst", 1.38, .25, .10, 0),
    ("pine-sprig", "松針枝印", "植物印章", "pine", 1.20, .40, .18, 0),
    ("eucalyptus-stamp", "尤加利枝印", "植物印章", "eucalyptus", 1.28, .40, .18, 0),
    ("dry-brush-rake", "乾刷飛白", "其他", "dry-rake", .18, .50, .32, 0),
    ("denim-weave", "丹寧織紋", "其他", "denim", .75, .25, .16, 0),
    ("postmark-stamp", "復古郵戳", "其他", "postmark", 1.35, .25, .10, 0),
    ("cobble-pattern", "卵石拼紋", "其他", "cobble", .83, .27, .15, 0),
]

STUDIO_BRUSHES = [
    ("blotted-watercolor","吸水紙暈染","水彩","blotted-wash",.075,.58,.36,.43),
    ("water-bead-stamp","水珠點染","水彩","water-drops",1.02,.52,.37,.49),
    ("ricepaper-wash","宣紙淡染","水彩","ricepaper",.10,.63,.49,.35),
    ("broken-pencil","斷續草稿","鉛筆素描","broken-lead",.29,.46,.46,0),
    ("fine-pen-hatch","鋼筆細排","鉛筆素描","pen-hatch",.85,.32,.16,0),
    ("broad-chalk","寬面粉筆","鉛筆素描","chalk-block",.12,.59,.45,0),
    ("speech-balloon","對話泡泡印","漫畫網點","speech-balloon",1.35,.28,.10,0),
    ("impact-frame","驚訝爆框印","漫畫網點","impact-frame",1.35,.28,.10,0),
    ("line-screentone","半色調斜線","漫畫網點","tone-stripe",.93,.25,.12,0),
    ("ginkgo-stamp","銀杏葉印","植物印章","ginkgo",1.25,.44,.17,0),
    ("reed-stamp","蘆葦枝印","植物印章","reed",1.26,.43,.14,0),
    ("camellia-stamp","山茶花印","植物印章","camellia",1.30,.42,.20,0),
    ("calligraphy-chisel","斜尖書法筆","其他","chisel",.064,.70,.08,0),
    ("square-marker","實心方頭筆","其他","squaretip",.054,.42,.10,0),
    ("rough-burlap","粗麻布紋","其他","burlap",.85,.27,.17,0),
    ("checkerboard","棋盤格印","其他","checker",1.05,.20,.10,0),
    ("bamboo-basketry","竹編斜紋","其他","basketry",.92,.26,.16,0),
    ("hand-stitches","手縫虛線","其他","stitches",.88,.34,.13,0),
]
STUDIO = [row[0] for row in STUDIO_BRUSHES]

LAB_BRUSHES = [
    ("sponge-wash","海綿拓染","水彩","sponge",.36,.50,.40,.39),
    ("glow-ring","逆光暈環","水彩","glow-ring",1.08,.54,.36,.42),
    ("twin-lead","雙線素描","鉛筆素描","twin-lead",.075,.43,.42,0),
    ("graphite-rubbing","石墨拓擦","鉛筆素描","graphite-rub",.135,.41,.48,0),
    ("exclaim-stamp","驚嘆符印","漫畫網點","exclaim",1.30,.29,.10,0),
    ("comic-puff","漫畫煙團","漫畫網點","comic-puff",1.33,.28,.12,0),
    ("maple-stamp","楓葉印","植物印章","maple",1.33,.36,.17,0),
    ("wheat-stamp","麥穗印","植物印章","wheat",1.28,.37,.18,0),
    ("split-quill","飛白羽毛筆","其他","quill",.11,.61,.30,0),
    ("dash-dot","長短虛線","其他","dash-dot",.92,.30,.13,0),
    ("leather-grain","皮革細紋","其他","leather",.79,.35,.20,0),
    ("hex-tile","六角磁磚","其他","hex-tile",.91,.22,.13,0),
]
LAB = [row[0] for row in LAB_BRUSHES]

ATELIER_BRUSHES = [
    ("coffee-ring","咖啡漬圈","水彩","coffee-ring",1.06,.50,.34,.48),
    ("indigo-dip","藍染浸暈","水彩","indigo-dip",.14,.56,.38,.55),
    ("wet-on-wet","濕上加濕","水彩","wet-on-wet",.11,.60,.44,.68),
    ("aurora","極光薄染","水彩","aurora",.17,.52,.36,.50),
    ("iridescent","珠光暈染","水彩","iridescent",.32,.48,.34,.28),
    ("silverpoint","銀尖筆","鉛筆素描","silverpoint",.038,.22,.50,0),
    ("charcoal-block","炭條側鋒","鉛筆素描","charcoal-block",.13,.55,.42,0),
    ("tri-hatch","三向排線","鉛筆素描","tri-hatch",.86,.26,.14,0),
    ("eraser","橡皮提亮","鉛筆素描","eraser",.14,.46,.34,0),
    ("contour-lead","輪廓軟芯","鉛筆素描","contour-lead",.072,.38,.44,0),
    ("dot-gradient","漸層網點","漫畫網點","dot-gradient",1.28,.30,.10,0),
    ("heart-burst","愛心泡泡印","漫畫網點","heart-burst",1.34,.28,.10,0),
    ("motion-swish","速度弧線","漫畫網點","motion-swish",.94,.28,.13,0),
    ("panel-frame","分鏡框印","漫畫網點","panel-frame",1.38,.26,.10,0),
    ("wave-tone","波浪網點","漫畫網點","wave-tone",.90,.24,.13,0),
    ("lotus-stamp","蓮花印","植物印章","lotus",1.30,.38,.17,0),
    ("rose-stamp","玫瑰印","植物印章","rose",1.28,.36,.17,0),
    ("cactus-stamp","仙人掌印","植物印章","cactus",1.34,.36,.16,0),
    ("acorn-stamp","橡果印","植物印章","acorn",1.32,.35,.16,0),
    ("vine-corner","藤蔓角花","植物印章","vine-corner",1.22,.40,.18,0),
    ("gold-leaf","金箔貼片","其他","gold-leaf",.70,.40,.30,0),
    ("seal-stamp","朱印方章","其他","seal",1.36,.26,.10,0),
    ("seigaiha","青海波","其他","seigaiha",1.00,.22,.12,0),
    ("music-note","音符印","其他","music-note",1.32,.30,.10,0),
]
ATELIER = [row[0] for row in ATELIER_BRUSHES]

ATLAS_BRUSHES = [
    ("tea-stain","茶漬染","水彩","tea-stain",1.04,.46,.32,.44),
    ("alcohol-ink","酒精墨流","水彩","alcohol-ink",.22,.52,.36,.58),
    ("granulation","礦物顆粒","水彩","granulation",.28,.48,.40,.30),
    ("lift-edge","吸邊提色","水彩","lift-edge",.18,.55,.38,.52),
    ("bloom-burst","開花水痕","水彩","bloom-burst",1.02,.48,.34,.55),
    ("mist-layer","薄霧疊染","水彩","mist-layer",.14,.58,.40,.62),
    ("wet-edge-arc","新月水痕","水彩","wet-edge-arc",1.06,.44,.34,.48),
    ("pigment-pool","顏料積池","水彩","pigment-pool",.20,.54,.38,.60),
    ("wash-gradient","漸層刷染","水彩","wash-gradient",.12,.56,.30,.45),
    ("sun-bleach","日曬退色","水彩","sun-bleach",.30,.50,.36,.32),
    ("carbon-pencil","碳精筆","鉛筆素描","carbon-pencil",.048,.28,.44,0),
    ("colored-pencil","色鉛筆","鉛筆素描","colored-pencil",.075,.38,.40,0),
    ("hatch-fan","扇形排線","鉛筆素描","hatch-fan",.88,.28,.16,0),
    ("cross-stipple","交叉點描","鉛筆素描","cross-stipple",.82,.26,.20,0),
    ("wood-grain-lead","木紋鉛芯","鉛筆素描","wood-grain-lead",.11,.44,.36,0),
    ("sketch-flick","挑筆勾線","鉛筆素描","sketch-flick",.09,.62,.26,0),
    ("soft-blend","棉棒暈擦","鉛筆素描","soft-blend",.14,.46,.28,0),
    ("charcoal-dust","炭粉撲","鉛筆素描","charcoal-dust",.42,.50,.38,0),
    ("graphite-sharpen","削尖鉛芯","鉛筆素描","graphite-sharpen",.040,.22,.48,0),
    ("paper-tooth","紙齒擦痕","鉛筆素描","paper-tooth",.16,.48,.42,0),
    ("question-stamp","問號印","漫畫網點","question-stamp",1.34,.28,.10,0),
    ("bang-word","擬聲爆框","漫畫網點","bang-word",1.38,.26,.10,0),
    ("sweat-drop","汗滴印","漫畫網點","sweat-drop",1.30,.28,.10,0),
    ("sleep-z","睡眠 Z 印","漫畫網點","sleep-z",1.36,.26,.10,0),
    ("dot-mesh","菱格網點","漫畫網點","dot-mesh",.92,.22,.12,0),
    ("halftone-ring","圓環網點","漫畫網點","halftone-ring",1.20,.24,.12,0),
    ("comic-cross","注意力叉印","漫畫網點","comic-cross",1.34,.28,.10,0),
    ("speed-dash","斜向速度線","漫畫網點","speed-dash",.90,.26,.14,0),
    ("burst-star","銳角星爆","漫畫網點","burst-star",1.32,.28,.10,0),
    ("tone-mist","霧面網點","漫畫網點","tone-mist",.46,.30,.20,0),
    ("monstera","龜背葉印","植物印章","monstera",1.32,.38,.17,0),
    ("lavender","薰衣草枝","植物印章","lavender",1.24,.40,.17,0),
    ("sunflower","向日葵印","植物印章","sunflower",1.32,.38,.16,0),
    ("tulip","鬱金香印","植物印章","tulip",1.30,.38,.17,0),
    ("pine-cone","松果印","植物印章","pine-cone",1.26,.36,.17,0),
    ("mushroom","蘑菇印","植物印章","mushroom",1.30,.36,.16,0),
    ("ivy-leaf","常春藤葉","植物印章","ivy-leaf",1.30,.38,.17,0),
    ("bamboo-leaf","竹葉印","植物印章","bamboo-leaf",1.22,.40,.17,0),
    ("berry-branch","漿果枝印","植物印章","berry-branch",1.28,.38,.17,0),
    ("lotus-pod","蓮蓬印","植物印章","lotus-pod",1.30,.36,.17,0),
    ("washi-tape-stripe","紙膠帶條","其他","washi-tape-stripe",1.02,.30,.16,0),
    ("postage-stamp","郵票齒孔","其他","postage-stamp",1.36,.26,.10,0),
    ("folder-tab","標籤頁框","其他","folder-tab",1.34,.28,.10,0),
    ("arrow-sketch","手繪箭頭","其他","arrow-sketch",1.28,.32,.12,0),
    ("constellation-map","星座連線","其他","constellation-map",1.28,.28,.12,0),
    ("cork-texture","軟木紋","其他","cork-texture",.86,.30,.20,0),
    ("terrazzo","水磨石","其他","terrazzo",1.04,.28,.18,0),
    ("chain-link","鐵鍊紋","其他","chain-link",.92,.26,.14,0),
    ("fabric-pleat","布料褶皺","其他","fabric-pleat",.88,.26,.14,0),
    ("clip-paper","迴紋針印","其他","clip-paper",1.30,.28,.10,0),
]
ATLAS = [row[0] for row in ATLAS_BRUSHES]

# 聖誕特輯：雪景、暖光、針織、節慶印章與冬日植物，五類各 4 支
CHRISTMAS_BRUSHES = [
    ("snow-wash","雪地暈染","水彩","snow-wash",.42,.46,.22,.55),
    ("mulled-wine","熱紅酒染","水彩","mulled-wine",.34,.50,.26,.78),
    ("fir-wash","松針淡彩","水彩","fir-wash",.28,.40,.20,.42),
    ("candle-glow","燭光暖暈","水彩","candle-glow",.30,.48,.22,.28),
    ("frost-pencil","霜花鉛筆","鉛筆素描","frost-pencil",.24,.38,.24,0),
    ("knit-sketch","毛衣織紋","鉛筆素描","knit-sketch",.90,.26,.12,0),
    ("charcoal-snow","炭筆雪夜","鉛筆素描","charcoal-snow",.38,.48,.32,0),
    ("ribbon-leads","緞帶鉛線","鉛筆素描","ribbon-leads",.26,.42,.18,0),
    ("snowflake-stamp","雪花印章","漫畫網點","snowflake-stamp",1.28,.34,.10,0),
    ("ornament-bauble","聖誕球印","漫畫網點","ornament-bauble",1.32,.34,.10,0),
    ("jingle-bell","鈴鐺印","漫畫網點","jingle-bell",1.34,.32,.10,0),
    ("candy-cane","拐杖糖印","漫畫網點","candy-cane",1.26,.30,.10,0),
    ("holly-sprig","冬青枝印","植物印章","holly-sprig",1.28,.38,.17,0),
    ("mistletoe","槲寄生印","植物印章","mistletoe",1.30,.38,.17,0),
    ("fir-branch","冷杉枝印","植物印章","fir-branch",1.26,.38,.17,0),
    ("poinsettia","一品紅印","植物印章","poinsettia",1.32,.38,.16,0),
    ("gingerbread","薑餅人印","其他","gingerbread",1.36,.28,.10,0),
    ("gift-box","禮物盒印","其他","gift-box",1.34,.28,.10,0),
    ("bethlehem-star","伯利恒星印","其他","bethlehem-star",1.32,.28,.10,0),
    ("stocking","聖誕襪印","其他","stocking",1.34,.30,.10,0),
]
CHRISTMAS = [row[0] for row in CHRISTMAS_BRUSHES]
CHRISTMAS_STAMPS = {row[0] for row in CHRISTMAS_BRUSHES if row[4] > 1}
ADDITIONAL_BRUSHES = (NEW_BRUSHES + STUDIO_BRUSHES + LAB_BRUSHES + ATELIER_BRUSHES
                      + ATLAS_BRUSHES + CHRISTMAS_BRUSHES)

for brush_id, name, cat, shape, spacing, size_pressure, opacity_pressure, wet in ADDITIONAL_BRUSHES:
    BRUSHES.append({
        "id": brush_id, "name": name, "shape": shape,
        "params": {
            # Brush Studio 的間距以 0–1 表示。節慶印章保留寬間距，但不超出滑桿範圍。
            "plotSpacing": min(spacing, 1.0) if brush_id in CHRISTMAS_STAMPS else spacing,
            "plotJitter": 0.0 if brush_id in CHRISTMAS_STAMPS else (0.02 if spacing < .3 else .12),
            "plotSmoothing": .55 if spacing < .3 else .26,
            "dynamicsPressureSize": size_pressure, "dynamicsPressureOpacity": opacity_pressure,
            "dynamicsGlazedFlow": 1.0, "dynamicsMix": 0.0, "dynamicsLoad": 0.0,
            "maxOpacity": 1.0, "minOpacity": .50 if spacing > 1 else .18,
            "paintSize": .38 if shape == "needletip" else .93,
            "wetEdgesAmount": wet, "shapeRandomise": False, "shapeScatter": 0.0,
        },
    })


# 入門合輯：挑 10 支最通用的
STARTER = ["morning-wash", "graphite", "halftone", "fern", "peach-bloom",
           "round-pen", "flat-brush", "star-sparkle", "blossom-stamp",
           "paper-grain"]


# 分類（與網站 brushes.js 的 category 一致）
CATS = {
    "morning-wash": "水彩", "peach-bloom": "水彩",
    "tidal-wash": "水彩", "ink-bloom": "水彩",
    "pond-ripple": "水彩", "dawn-mist": "水彩",

    "graphite": "鉛筆素描",
    "chalk-pastel": "鉛筆素描", "crayon-doodle": "鉛筆素描",
    "charcoal-smudge": "鉛筆素描", "soft-lead": "鉛筆素描",

    "halftone": "漫畫網點",
    "star-sparkle": "漫畫網點", "spray-mist": "漫畫網點",
    "ink-splatter": "漫畫網點", "halftone-fine": "漫畫網點",

    "fern": "植物印章",
    "blossom-stamp": "植物印章", "leaf-stamp": "植物印章",
    "fern-sprig": "植物印章", "moss-dots": "植物印章",

    "paper-grain": "其他",
    "round-pen": "其他", "flat-brush": "其他", "acrylic-knife": "其他",
    "spiral-doodle": "其他", "grid-paper": "其他", "washi-tape": "其他",
    "lace-scallop": "其他", "marker-bold": "其他",

    # 第二批
    "salt-bloom": "水彩", "cloud-veil": "水彩",
    "cross-hatch": "鉛筆素描", "conte-sketch": "鉛筆素描",
    "glitter-dust": "漫畫網點", "speed-lines": "漫畫網點",
    "clover-stamp": "植物印章", "petal-fall": "植物印章",
    "marble-vein": "其他", "rain-streak": "其他",
    "chevron-weave": "其他", "torn-paper": "其他",
    **{row[0]: row[2] for row in ADDITIONAL_BRUSHES},
}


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


def _compact_png(payload: bytes, kind: str) -> bytes:
    """縮小全集合輯內的 PNG，讓單檔維持在 Cloudflare Pages 的 25 MiB 上限內。

    只降低筆尖灰階與 QuickLook 縮圖的透明度階數，Brush.archive 參數完全不變；
    單支 .brush 檔案不受影響。
    """
    with Image.open(io.BytesIO(payload)) as src:
        if kind == "Shape.png" and src.mode == "L":
            img = src.point(lambda v: round(v * 63 / 255) * 255 // 63)
        elif kind == "Thumbnail.png" and src.mode == "RGBA":
            alpha = src.getchannel("A").point(lambda v: round(v * 31 / 255) * 255 // 31)
            img = src.copy()
            img.putalpha(alpha)
        else:
            return payload
        b = io.BytesIO()
        img.save(b, format="PNG", optimize=True, compress_level=9)
        return b.getvalue()


PARAM_FIELDS = {
    "spacing": "plotSpacing", "jitter": "plotJitter",
    "pressureSize": "dynamicsPressureSize", "pressureOpacity": "dynamicsPressureOpacity",
    "wet": "wetEdgesAmount", "scatter": "shapeScatter",
    "max": "maxOpacity", "min": "minOpacity", "size": "paintSize",
    "smoothing": "plotSmoothing",
}


def export_params() -> None:
    values = {}
    for spec in BRUSHES:
        brush_id = spec["id"]
        with zipfile.ZipFile(OUT / f"{brush_id}.brush") as z:
            archive = plistlib.loads(z.read("Brush.archive"))["$objects"][1]
        values[brush_id] = {
            field: archive[key] for field, key in PARAM_FIELDS.items()
            if isinstance(archive.get(key), (int, float))
        }
    (OUT / "params.js").write_text(
        "// Generated by tools/make_brushes.py\nconst brushParams = "
        + json.dumps(values, indent=2) + ";\n", encoding="utf-8")


def main(keep_existing: bool = False, rebuild: frozenset[str] = frozenset()) -> None:
    template = SEED.read_bytes()
    # 取出範本內的 Signature 圖（保留原結構）
    with zipfile.ZipFile(io.BytesIO(template)) as z:
        signature = z.read("Signature/SignaturePicture.png")

    OUT.mkdir(parents=True, exist_ok=True)
    built: list[tuple[str, bytes]] = []

    for spec in BRUSHES:
        path = OUT / f"{spec['id']}.brush"
        if keep_existing and path.exists() and spec["id"] not in rebuild:
            built.append((spec["id"], path.read_bytes()))
            continue
        # 用穩定雜湊（hash() 每次執行都會變，會導致重跑產生不同筆尖）
        seed = zlib.crc32(spec["id"].encode("utf-8")) % 100000
        tip = SHAPES[spec["shape"]](SHAPE, seed)
        spacing = float(spec["params"].get("plotSpacing", 0.1))
        thumb = build_thumbnail(tip, min(0.5, max(0.08, spacing)), seed)
        archive = build_archive(template, spec["name"], spec["params"])
        data = pack_brush(archive, tip, thumb, signature)
        path.write_bytes(data)
        built.append((spec["id"], data))
        print(f"✓ {path.name}  {len(data):,} bytes")

    # 清掉已不在定義中的舊筆刷，避免殘留
    known = {f"{s['id']}.brush" for s in BRUSHES}
    for old in OUT.glob("*.brush"):
        if not keep_existing and old.name not in known:
            old.unlink()
            print(f"– 已移除過期 {old.name}")

    # 打包 .brushset：全集 + 入門 + 每個分類各一包
    all_ids = [b for b, _ in built]
    groups: list[tuple[str, str, list[str]]] = [
        ("brushroom-collection.brushset",
         f"Nib 筆刷全集（{len(built)} 支）",
         all_ids),
        ("brushroom-starter.brushset",
         "筆刷小室・入門十支",
         [b for b in STARTER if b in all_ids]),
        ("nib-studio.brushset", f"Nib・新作合輯（{len(STUDIO)} 支）", STUDIO),
        ("nib-lab.brushset", f"Nib・試畫合輯（{len(LAB)} 支）", LAB),
        ("nib-atelier.brushset", f"Nib・工坊合輯（{len(ATELIER)} 支）", ATELIER),
        ("nib-atlas.brushset", f"Nib・圖鑑合輯（{len(ATLAS)} 支）", ATLAS),
        ("nib-christmas.brushset", f"Nib・聖誕特輯（{len(CHRISTMAS)} 支）", CHRISTMAS),
    ]
    order = ["水彩", "鉛筆素描", "漫畫網點", "植物印章", "其他"]
    slug = {"水彩": "watercolor", "鉛筆素描": "pencil", "漫畫網點": "halftone",
            "植物印章": "botanical", "其他": "misc"}
    for cat in order:
        cat_ids = [b for b in all_ids if CATS.get(b) == cat]
        if cat_ids:
            groups.append((f"brushroom-{slug[cat]}.brushset",
                           f"Nib・{cat}（{len(cat_ids)} 支）", cat_ids))

    known_sets = {g[0] for g in groups}
    for old in OUT.glob("*.brushset"):
        if not keep_existing and old.name not in known_sets:
            old.unlink()
            print(f"– 已移除過期 {old.name}")

    data_of = dict(built)
    for filename, set_name, set_ids in groups:
        if (keep_existing and (OUT / filename).exists() and rebuild.isdisjoint(set_ids)
                and (rebuild or filename in {"brushroom-starter.brushset", "nib-studio.brushset",
                                             "nib-lab.brushset", "nib-atelier.brushset",
                                             "nib-atlas.brushset", "nib-christmas.brushset"})):
            continue
        folders, entries = [], []
        for brush_id in set_ids:
            folder = str(uuid.uuid4()).upper()
            folders.append(folder)
            with zipfile.ZipFile(io.BytesIO(data_of[brush_id])) as z:
                for info in z.infolist():
                    payload = z.read(info.filename)
                    if filename == "brushroom-collection.brushset":
                        leaf = info.filename.rsplit("/", 1)[-1]
                        if leaf in ("Shape.png", "Thumbnail.png"):
                            payload = _compact_png(payload, leaf)
                    entries.append((f"{folder}/{info.filename}", payload))
        plist = plistlib.dumps({"name": set_name, "brushes": folders},
                               fmt=plistlib.FMT_BINARY)
        entries.insert(0, ("brushset.plist", plist))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for name, payload in entries:
                z.writestr(name, payload)
        out_path = OUT / filename
        out_path.write_bytes(buf.getvalue())
        print(f"✓ {out_path.name}  {len(buf.getvalue()):,} bytes  （{len(set_ids)} 支）{set_name}")

    export_params()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep-existing", action="store_true", help="保留現有單支筆刷與入門合輯，只補新筆刷並重打包全集和分類包")
    parser.add_argument("--rebuild", action="append", default=[], choices=[b["id"] for b in BRUSHES],
                        metavar="ID", help="只重建指定筆刷及包含它的合輯，可重複指定")
    args = parser.parse_args()
    main(args.keep_existing or bool(args.rebuild), frozenset(args.rebuild))
