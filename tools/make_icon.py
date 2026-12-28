# -*- coding: utf-8 -*-
"""按现有应用图标几何与配色比例，用 SDF 抗锯齿在纯 Python 下高清重绘商店大图标（1024/512/192/144）。"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from pull_shot import write_png

OUT_DIR = os.path.join(ROOT, "发布材料", "图标素材")
os.makedirs(OUT_DIR, exist_ok=True)


def sd_round_box(px, py, x0, y0, x1, y1, r):
    cx = (x0 + x1) * 0.5
    cy = (y0 + y1) * 0.5
    hw = (x1 - x0) * 0.5 - r
    hh = (y1 - y0) * 0.5 - r
    qx = abs(px - cx) - hw
    qy = abs(py - cy) - hh
    ox = max(qx, 0.0)
    oy = max(qy, 0.0)
    return math.sqrt(ox * ox + oy * oy) + min(max(qx, qy), 0.0) - r


def blend(canvas, size, x, y, cr, cg, cb, alpha):
    o = (y * size + x) * 4
    inv = 1.0 - alpha
    canvas[o] = int(round(canvas[o] * inv + cr * alpha))
    canvas[o + 1] = int(round(canvas[o + 1] * inv + cg * alpha))
    canvas[o + 2] = int(round(canvas[o + 2] * inv + cb * alpha))
    canvas[o + 3] = 255


def render(size, transparent_corners=False):
    buf = bytearray(size * size * 4)
    for i in range(size * size):
        buf[i * 4 + 3] = 0 if transparent_corners else 255

    k = size / 192.0
    bg_r = 38.0 * k
    margin_bg = 0.0 if transparent_corners else 0.0
    # 背景：深蓝黑渐变 (#0e1622 -> #131d2d)
    for y in range(size):
        py = y + 0.5
        t = py / float(size)
        br = 14.0 + (19.0 - 14.0) * t
        bg_g = 22.0 + (29.0 - 22.0) * t
        bb = 34.0 + (45.0 - 34.0) * t
        if transparent_corners:
            y0, y1 = 0.0, size
        else:
            y0, y1 = 0.0, size
        for x in range(size):
            px = x + 0.5
            d = sd_round_box(px, py, margin_bg, 0, size, size, bg_r)
            a = min(max(0.5 - d, 0.0), 1.0)
            if a <= 0:
                continue
            if not transparent_corners:
                # 不透明商店标准方图：背景直接满铺
                o = (y * size + x) * 4
                buf[o] = int(round(br))
                buf[o + 1] = int(round(bg_g))
                buf[o + 2] = int(round(bb))
                buf[o + 3] = 255
            else:
                blend(buf, size, x, y, br, bg_g, bb, a)

    # 四张翻页卡片：192 设计稿中 x=[22,91] / [100,170]，y=[42,92] / [99,150]，中线 y=top+16..22
    cards = [(22, 42, 92, 92), (100, 42, 170, 92), (22, 99, 92, 150), (100, 99, 170, 150)]
    for cx0, cy0, cx1, cy1 in cards:
        x0, y0, x1, y1 = cx0 * k, cy0 * k, cx1 * k, cy1 * k
        r_card = 6.5 * k
        # 中线横条：占卡宽 56% 居中，高 6/192，位于 top+16..22
        cw = x1 - x0
        bw = cw * 0.56
        bx0 = (x0 + x1 - bw) * 0.5
        bx1 = bx0 + bw
        by0 = y0 + 16.5 * k
        by1 = y0 + 22.0 * k

        ix0, ix1 = max(0, int(x0 - 3)), min(size, int(x1 + 4))
        iy0, iy1 = max(0, int(y0 - 3)), min(size, int(y1 + 4))
        for y in range(iy0, iy1):
            py = y + 0.5
            for x in range(ix0, ix1):
                px = x + 0.5
                d = sd_round_box(px, py, x0, y0, x1, y1, r_card)
                a = min(max(0.5 - d, 0.0), 1.0)
                if a <= 0:
                    continue
                # 卡片上下浅蓝白渐变：顶部 #eef4fd -> 底部 #d2e0f2
                ty = min(max((py - y0) / (y1 - y0), 0.0), 1.0)
                cr = 238.0 + (210.0 - 238.0) * ty
                cg = 244.0 + (224.0 - 244.0) * ty
                cb = 253.0 + (242.0 - 253.0) * ty
                # 翻牌中线暗条
                db = sd_round_box(px, py, bx0, by0, bx1, by1, 1.2 * k)
                ab = min(max(0.5 - db, 0.0), 1.0)
                if ab > 0:
                    cr = cr * (1 - ab) + 68.0 * ab
                    cg = cg * (1 - ab) + 88.0 * ab
                    cb = cb * (1 - ab) + 114.0 * ab
                blend(buf, size, x, y, cr, cg, cb, a)
    return buf


def main():
    os.makedirs(os.path.join(ROOT, "发布材料", "官网落地页"), exist_ok=True)
    for s in [1024, 512, 192, 144]:
        # 商店通用不透明方图（应用市场自行裁切圆角）
        sq = render(s, transparent_corners=False)
        p1 = os.path.join(OUT_DIR, "icon-%dx%d.png" % (s, s))
        write_png(p1, s, s, sq)
        print("wrote", p1)
    # 四角透明圆角版（部分渠道需要）
    tr = render(1024, transparent_corners=True)
    p2 = os.path.join(OUT_DIR, "icon-1024x1024-transparent-rounded.png")
    write_png(p2, 1024, 1024, tr)
    print("wrote", p2)
    # 官网落地页 favicon/图标
    web_icon = render(192, transparent_corners=True)
    write_png(os.path.join(ROOT, "发布材料", "官网落地页", "icon-192.png"), 192, 192, web_icon)
    print("done")


if __name__ == "__main__":
    main()
