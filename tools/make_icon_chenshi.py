# -*- coding: utf-8 -*-
"""
辰时主题图标第三轮设计（纯 Pillow 程序绘制，色值取自 app/assets/clock/clock.json）。
产出：1024 原图、512 预览图、对比总览 JPG。
"""
import os
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "发布材料", "图标设计候选")
PREVIEW_DIR = os.path.join(OUT_DIR, "预览小图")
os.makedirs(PREVIEW_DIR, exist_ok=True)

S = 2048  # 超采样画布，最终降到 1024
FONT_KAI = "C:/Windows/Fonts/STKAITI.TTF"
FONT_YAHEI_B = "C:/Windows/Fonts/msyhbd.ttc"
FONT_YAHEI = "C:/Windows/Fonts/msyh.ttc"
FONT_NUM = "C:/Windows/Fonts/arialbd.ttf"

# clock.json 原色
BG = (5, 8, 12)
CARD = (19, 27, 36)      # #131b24
FLAP = (22, 32, 43)      # #16202b
DIGIT = (234, 243, 255)  # #eaf3ff
WEAK = (127, 151, 171)   # #7f97ab
STATUS = (69, 96, 111)   # #45606f
GOLD = (251, 191, 36)    # #fbbf24


def font(path, size):
    return ImageFont.truetype(path, size)


def hex_mix(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def draw_centered_text(draw, cx, cy, text, fnt, fill, tracking=0, stroke_width=0, stroke_fill=None):
    """精确 bbox 居中；tracking 为额外字距(px)。"""
    if tracking and len(text) > 1:
        widths = []
        bboxes = []
        for ch in text:
            bb = draw.textbbox((0, 0), ch, font=fnt)
            bboxes.append(bb)
            widths.append(bb[2] - bb[0])
        total_w = sum(widths) + tracking * (len(text) - 1)
        # 整体高度取最大 bbox
        top = min(bb[1] for bb in bboxes)
        bot = max(bb[3] for bb in bboxes)
        x = cx - total_w / 2
        for ch, bb, w in zip(text, bboxes, widths):
            draw.text((x - bb[0], cy - (bb[1] + bb[3]) / 2), ch, font=fnt, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill)
            x += w + tracking
    else:
        bb = draw.textbbox((0, 0), text, font=fnt)
        draw.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), text, font=fnt, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill)


def text_with_glow(base, cx, cy, text, fnt, fill, glow_color, glow_radius=28, glow_alpha=70, tracking=0, stroke_width=0):
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    draw_centered_text(d, cx, cy, text, fnt, fill, tracking, stroke_width=stroke_width, stroke_fill=fill)
    if glow_color and glow_alpha > 0:
        glow_mask = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow_mask)
        draw_centered_text(gd, cx, cy, text, fnt, glow_color + (glow_alpha,), tracking)
        glow_mask = glow_mask.filter(ImageFilter.GaussianBlur(glow_radius))
        base.alpha_composite(glow_mask)
    base.alpha_composite(layer)


def make_background():
    """深底 + 中央轻微径向微光。"""
    img = Image.new("RGBA", (S, S), BG + (255,))
    # 用低分辨率径向渐变放大，速度快且平滑
    small = 128
    grad = Image.new("RGBA", (small, small))
    gp = grad.load()
    for y in range(small):
        for x in range(small):
            dx, dy = (x - 64) / 64.0, (y - 64) / 64.0
            dist = min(1.0, math.sqrt(dx * dx + dy * dy))
            c = hex_mix((13, 21, 30), BG, dist)
            gp[x, y] = c + (255,)
    grad = grad.resize((S, S), Image.Resampling.BICUBIC)
    img.alpha_composite(grad)
    return img


def draw_card_body(draw, box, r=48, top_color=FLAP, bottom_color=CARD, border=True):
    x0, y0, x1, y1 = box
    ymid = (y0 + y1) // 2
    # 整牌底
    draw.rounded_rectangle(box, radius=r, fill=bottom_color)
    # 上半牌（顶部圆角、底部直角）
    h_top = ymid - y0
    half_img = Image.new("RGBA", (int(x1 - x0) + 4, int(h_top) + 4), (0, 0, 0, 0))
    hd = ImageDraw.Draw(half_img)
    hd.rounded_rectangle((2, 2, x1 - x0 + 2, h_top + r + 2), radius=r, fill=top_color)
    # 只取 y0..ymid 区域（圆角上沿已含）
    draw._image.paste(half_img.crop((0, 0, half_img.width, int(ymid - y0))), (int(x0) - 2, int(y0)), half_img.crop((0, 0, half_img.width, int(ymid - y0))))
    if border:
        draw.rounded_rectangle(box, radius=r, outline=STATUS + (150,), width=3)


def finish_card(base, box, r=48, top_color=FLAP, bottom_color=CARD):
    """在独立图层画上下牌底并合成，避免 paste 细节误差。"""
    x0, y0, x1, y1 = [int(v) for v in box]
    w, h = x1 - x0, y1 - y0
    ymid = h // 2
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=bottom_color + (255,))
    top_part = Image.new("RGBA", (w, ymid), (0, 0, 0, 0))
    tpd = ImageDraw.Draw(top_part)
    tpd.rectangle((0, 0, w - 1, ymid - 1), fill=top_color + (255,))
    mask_top = Image.new("L", (w, ymid), 0)
    ImageDraw.Draw(mask_top).rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=255)
    card.paste(top_part, (0, 0), mask_top)
    # 外框细描边
    cd.rounded_rectangle((1, 1, w - 2, h - 2), radius=r - 1, outline=STATUS + (130,), width=3)
    base.alpha_composite(card, (x0, y0))


def draw_hinge_and_seam(base, box, seam_alpha=215, hinges=True):
    x0, y0, x1, y1 = box
    ymid = (y0 + y1) / 2
    overlay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # 下半张牌轻微压暗，模拟真实翻牌层次
    od.rounded_rectangle((x0, ymid, x1, y1), radius=48, fill=(0, 0, 0, 18))
    # 中缝暗线
    od.rectangle((x0, ymid - 5, x1, ymid + 5), fill=BG + (seam_alpha,))
    od.line((x0 + 8, ymid + 6, x1 - 8, ymid + 6), fill=STATUS + (70,), width=2)
    if hinges:
        for hx in (x0, x1):
            od.rounded_rectangle((hx - 12, ymid - 34, hx + 12, ymid + 34), radius=6, fill=(12, 19, 27, 255), outline=STATUS + (180,), width=3)
    base.alpha_composite(overlay)


def draw_capsule(base, cx, cy, text, fnt, fg, bg_fill=None, outline=GOLD, pad_x=64, height=150, tracking=6, stroke_width=0):
    tmp = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    bb = td.textbbox((0, 0), text, font=fnt)
    tw = (bb[2] - bb[0]) + tracking * (len(text) - 1)
    w = tw + pad_x * 2
    x0, y0, x1, y1 = cx - w / 2, cy - height / 2, cx + w / 2, cy + height / 2
    d = ImageDraw.Draw(base)
    if bg_fill:
        d.rounded_rectangle((x0, y0, x1, y1), radius=height / 2, fill=bg_fill)
    else:
        # 半透明金底 + 金边
        ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.rounded_rectangle((x0, y0, x1, y1), radius=height / 2, fill=fg + (26,))
        od.rounded_rectangle((x0, y0, x1, y1), radius=height / 2, outline=outline + (220,), width=4)
        base.alpha_composite(ov)
    draw_centered_text(d, cx, cy + 2, text, fnt, fg, tracking, stroke_width=stroke_width, stroke_fill=fg)
    return w


def squircle_mask(size=1024, radius_ratio=0.221):
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    r = int(size * radius_ratio)
    d.rounded_rectangle((0, 0, size - 1, size - 1), radius=r, fill=255)
    return m


def finalize(img, filename):
    out = img.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
    rgba = out.convert("RGBA")
    rgba.putalpha(squircle_mask(1024))
    # 圆角外背景透明
    path = os.path.join(OUT_DIR, filename)
    rgba.save(path)
    p512 = rgba.resize((512, 512), Image.Resampling.LANCZOS)
    code = filename.split("-")[0].replace("方案", "")
    p512.save(os.path.join(PREVIEW_DIR, f"{code}-{filename.split('-')[1].split('.')[0]}-512.png"))
    return rgba


# ---------------------------------------------------------------------------
# 方案 I：「辰时」双翻牌（金辰 + 冰白时）
# ---------------------------------------------------------------------------
def build_I():
    img = make_background()
    # 顶部干支年月
    draw_centered_text(ImageDraw.Draw(img), S / 2, 345, "丙午年 · 庚子月", font(FONT_KAI, 92), WEAK + (255,), tracking=8)
    # 双牌
    w, h, gap = 670, 800, 90
    total = w * 2 + gap
    x_start = (S - total) / 2
    cy = 990
    left_box = (x_start, cy - h / 2, x_start + w, cy + h / 2)
    right_box = (x_start + w + gap, cy - h / 2, x_start + 2 * w + gap, cy + h / 2)
    for box in (left_box, right_box):
        finish_card(img, box, r=56)
    # 大字（先画字后压中缝）
    text_with_glow(img, (left_box[0] + left_box[2]) / 2, cy + 10, "辰", font(FONT_KAI, 560), GOLD + (255,), GOLD, glow_radius=40, glow_alpha=60, stroke_width=3)
    text_with_glow(img, (right_box[0] + right_box[2]) / 2, cy + 10, "时", font(FONT_KAI, 560), DIGIT + (255,), (120, 190, 255), glow_radius=36, glow_alpha=40)
    draw_hinge_and_seam(img, left_box)
    draw_hinge_and_seam(img, right_box)
    # 农历行
    draw_centered_text(ImageDraw.Draw(img), S / 2, 1545, "农历十一月二十日", font(FONT_KAI, 92), DIGIT + (255,), tracking=8)
    # 金色时段胶囊
    draw_capsule(img, S / 2, 1735, "食时 · 07:00–09:00", font(FONT_KAI, 82), GOLD, height=146, pad_x=58, stroke_width=1)
    return finalize(img, "方案I-辰时双牌翻页.png")


# ---------------------------------------------------------------------------
# 方案 J：主界面 08:00 辰正翻牌浓缩
# ---------------------------------------------------------------------------
def build_J():
    img = make_background()
    draw_centered_text(ImageDraw.Draw(img), S / 2, 315, "农历十一月二十 · 庚子月", font(FONT_YAHEI, 80), WEAK + (255,), tracking=4)

    digits = "08:00"
    cw, ch = 352, 610
    gap_card = 42
    colon_w = 104
    total_w = cw * 4 + gap_card * 3 + colon_w * 2 + gap_card * 2  # 牌:牌:牌 间距略紧
    # 简化均匀排布：4 张数字牌，两个冒号位，牌间净距 44，冒号位 110
    cw, ch = 340, 600
    pitch_gap = 42
    colon_slot = 88
    total_w = cw * 4 + pitch_gap * 3 + colon_slot * 2 + 40  # 微调
    # 直接按精确位置计算
    positions = []
    x = 0
    seq = ["card", "card", "colon", "card", "card"]
    items = []
    for s in seq:
        w_item = cw if s == "card" else colon_slot
        items.append((s, x, w_item))
        x += w_item + 44
    total_w = x - 44
    start_x = (S - total_w) / 2
    cy = 880
    boxes = []
    for s, ox, w_item in items:
        bx0 = start_x + ox
        if s == "card":
            box = (bx0, cy - ch / 2, bx0 + w_item, cy + ch / 2)
            boxes.append(box)
            finish_card(img, box, r=34)

    f_num = font(FONT_NUM, 420)
    for s, ox, w_item in items:
        bx0 = start_x + ox
        if s == "card":
            # 逐牌放数字
            pass
    # 取数字字符序列对应四张牌
    num_chars = ["0", "8", "0", "0"]
    for box, ch_text in zip(boxes, num_chars):
        cx_card = (box[0] + box[2]) / 2
        text_with_glow(img, cx_card, cy + 4, ch_text, f_num, DIGIT + (255,), (120, 190, 255), glow_radius=24, glow_alpha=35)
    for s, ox, w_item in items:
        if s == "colon":
            cx_col = start_x + ox + w_item / 2
            d = ImageDraw.Draw(img)
            for dy in (-115, 115):
                d.ellipse((cx_col - 26, cy + dy - 26, cx_col + 26, cy + dy + 26), fill=DIGIT + (255,))
    for box in boxes:
        draw_hinge_and_seam(img, box, seam_alpha=210, hinges=False)

    # 金色实底「辰时」大胶囊
    draw_capsule(img, S / 2, 1370, "辰时", font(FONT_KAI, 112), BG, bg_fill=GOLD + (255,), height=184, pad_x=96, tracking=14, stroke_width=2)
    # 底部时段行
    draw_centered_text(ImageDraw.Draw(img), S / 2, 1635, "食时 · 07:00–09:00", font(FONT_KAI, 86), DIGIT + (255,), tracking=6)
    return finalize(img, "方案J-辰正0800主界面浓缩.png")


# ---------------------------------------------------------------------------
# 方案 K：「卯 → 辰」翻牌瞬间
# ---------------------------------------------------------------------------
def build_K():
    img = make_background()
    draw_centered_text(ImageDraw.Draw(img), S / 2, 245, "卯时  →  辰时", font(FONT_KAI, 108), (200, 216, 232, 255), tracking=8, stroke_width=1, stroke_fill=(200, 216, 232, 255))

    box = (464, 370, 1584, 1710)
    x0, y0, x1, y1 = box
    ymid = (y0 + y1) / 2.0  # 1040
    w_card = x1 - x0

    # 牌体
    finish_card(img, box, r=64)

    cy_text = ymid
    f_big = font(FONT_KAI, 840)

    # 1) 下静牌保持干净深色牌底，让金色「辰」与透视叶片成为绝对焦点

    # 2) 上静牌：新字「辰」上半（金色，裁在 ymid 以上）
    full_chen = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw_centered_text(ImageDraw.Draw(full_chen), S / 2, cy_text, "辰", f_big, GOLD + (255,), stroke_width=3, stroke_fill=GOLD + (255,))

    m_upper = Image.new("L", (S, S), 0)
    md_u = ImageDraw.Draw(m_upper)
    md_u.rounded_rectangle(box, radius=64, fill=255)
    md_u.rectangle((0, ymid, S, S), fill=0)
    upper_clipped = Image.composite(full_chen, Image.new("RGBA", (S, S)), m_upper)
    glow_u = upper_clipped.filter(ImageFilter.GaussianBlur(36))
    glow_u.putalpha(glow_u.split()[3].point(lambda a: int(a * 0.25)))
    img.alpha_composite(glow_u)
    img.alpha_composite(upper_clipped)

    # 3) 翻落叶片：把「辰」下半映射到透视梯形（NW, SW, SE, NE 顺序的源坐标）
    leaf_tip_y = ymid + 330
    inset_top, inset_bot = 4, 72
    # 源区域：牌内 x0..x1, ymid..ymid+430 映射到目标梯形
    src_h = 440
    quad_data = (
        x0 + 2, ymid,                 # NW
        x0 + inset_bot, ymid + src_h, # SW
        x1 - inset_bot, ymid + src_h, # SE
        x1 - 2, ymid,                 # NE
    )
    # 先在源图层里把「辰」下半单独提取（超出 ymid+src_h 的部分用透明）
    leaf_src = full_chen.copy()
    # 给叶片上的字略加暖金高光感
    arr_alpha = leaf_src.split()[3]
    leaf_bg = Image.new("RGBA", (S, S), (28, 42, 57, 255))
    leaf_base = Image.alpha_composite(leaf_bg, leaf_src)

    # 构建目标梯形蒙版并做 QUAD 变换（在目标坐标系求逆变换由 PIL 自动完成）
    # 注意：transform 的 data 是输出图像四个角(NW, SW, SE, NE)对应输入图的坐标
    dst_nw = (x0 + inset_top, ymid)
    dst_sw = (x0 + inset_bot, leaf_tip_y)
    dst_se = (x1 - inset_bot, leaf_tip_y)
    dst_ne = (x1 - inset_top, ymid)

    # 直接对全画布做反向映射：为求逆，先算目标梯形外接框，再对局部框变换
    # PIL transform 输出尺寸与输入相同：输出点(x,y)映射到输入 quad_data 对应的点
    # 需要把目标梯形的四个角映射回源矩形四角：用 MESH 更稳妥
    target_box = (int(x0), int(ymid), int(x1), int(leaf_tip_y) + 4)
    # MESH: [ (bbox_in_output, quad_in_source_NW_SW_SE_NE) ]
    mesh = [(target_box, (
        x0 + 2, ymid,
        x0 + 2, ymid + src_h,
        x1 - 2, ymid + src_h,
        x1 - 2, ymid,
    ))]
    warped = leaf_base.transform((S, S), Image.Transform.MESH, mesh, resample=Image.Resampling.BICUBIC)

    # 目标梯形裁剪蒙版 + 牌外框圆角蒙版
    m_leaf = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m_leaf).polygon([dst_nw, dst_sw, dst_se, dst_ne], fill=255)
    card_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(card_mask).rounded_rectangle(box, radius=64, fill=255)
    # 交集
    m_leaf_final = Image.new("L", (S, S), 0)
    ml_px = m_leaf.load()
    mc_px = card_mask.load()
    # 用 ImageChops.multiply 更快
    from PIL import ImageChops
    m_leaf_final = ImageChops.multiply(m_leaf, card_mask)

    # 叶片投影（投到下静牌「卯」残余上）
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).polygon(
        [(x0 + 40, ymid + 20), (x1 - 40, ymid + 20), (x1 - 60, leaf_tip_y + 90), (x0 + 60, leaf_tip_y + 90)],
        fill=(0, 0, 0, 160),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(26))
    sh_clipped = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sh_clipped.paste(shadow, (0, 0), card_mask)
    img.alpha_composite(sh_clipped)

    # 叠叶片
    img.alpha_composite(Image.composite(warped, Image.new("RGBA", (S, S)), m_leaf_final))

    # 叶片底部金属高光边 + 中缝 + 外框转轴
    ld2 = ImageDraw.Draw(img)
    ld2.line([(x0 + inset_bot, leaf_tip_y), (x1 - inset_bot, leaf_tip_y)], fill=(150, 185, 212, 180), width=5)
    draw_hinge_and_seam(img, box, seam_alpha=210, hinges=True)
    d2 = ImageDraw.Draw(img)
    d2.line((x0 + 10, ymid - 2, x1 - 10, ymid - 2), fill=(4, 7, 10, 230), width=6)
    d2.rounded_rectangle(box, radius=64, outline=STATUS + (150,), width=4)

    draw_capsule(img, S / 2, 1875, "食时 · 07:00–09:00", font(FONT_KAI, 80), GOLD, height=144, pad_x=56, stroke_width=1)
    return finalize(img, "方案K-卯去辰来翻牌瞬间.png")



# ---------------------------------------------------------------------------
# 方案 L：十二时辰环 · 辰位点亮 + 中央单牌「辰」
# ---------------------------------------------------------------------------
def build_L():
    img = make_background()
    d = ImageDraw.Draw(img)
    cx, cy = S / 2, 1024
    r_outer, r_inner = 912, 668

    # 十二时辰环细线
    d.ellipse((cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer), outline=STATUS + (170,), width=4)
    d.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), outline=STATUS + (150,), width=4)

    # 外圈刻度短线（辰位附近 ±15° 点亮为金色）
    for i in range(60):
        deg = i * 6
        ang = math.radians(deg - 90)
        r1 = r_outer - (32 if i % 5 == 0 else 16)
        r2 = r_outer - 3
        is_chen = deg <= 15 or deg >= 345
        col = GOLD + (220,) if is_chen else STATUS + (170,)
        d.line((cx + r1 * math.cos(ang), cy + r1 * math.sin(ang), cx + r2 * math.cos(ang), cy + r2 * math.sin(ang)),
               fill=col, width=5 if i % 5 == 0 else 3)

    # 十二时辰字：辰在正上方，顺时针 巳午未申酉戌亥子丑寅卯
    order = ["辰", "巳", "午", "未", "申", "酉", "戌", "亥", "子", "丑", "寅", "卯"]
    r_text = (r_outer + r_inner) / 2
    f_branch = font(FONT_KAI, 108)
    for idx, ch in enumerate(order):
        ang = math.radians(idx * 30 - 90)
        tx = cx + r_text * math.cos(ang)
        ty = cy + r_text * math.sin(ang)
        if ch != "辰":
            draw_centered_text(d, tx, ty, ch, f_branch, (206, 224, 240, 255), stroke_width=1, stroke_fill=(206, 224, 240, 255))

    # 辰位上方晨光放射线
    rays = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for i in range(-4, 5):
        ang = math.radians(i * 7 - 90)
        r_a, r_b = r_outer + 12, r_outer + (105 - abs(i) * 14)
        rd.line((cx + r_a * math.cos(ang), cy + r_a * math.sin(ang), cx + r_b * math.cos(ang), cy + r_b * math.sin(ang)),
                fill=GOLD + (170 - abs(i) * 28,), width=6)
    img.alpha_composite(rays)

    # 辰位金色圆章
    badge_cx, badge_cy = cx, cy - r_text
    br = 116
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((badge_cx - br - 18, badge_cy - br - 18, badge_cx + br + 18, badge_cy + br + 18), fill=GOLD + (90,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(32)))
    d.ellipse((badge_cx - br, badge_cy - br, badge_cx + br, badge_cy + br), fill=GOLD + (255,), outline=(255, 228, 140, 255), width=4)
    draw_centered_text(d, badge_cx, badge_cy + 4, "辰", font(FONT_KAI, 140), BG + (255,), stroke_width=2, stroke_fill=BG + (255,))

    # 中央翻牌「辰」
    box = (cx - 318, cy - 355, cx + 318, cy + 355)
    finish_card(img, box, r=52)
    text_with_glow(img, cx, cy + 6, "辰", font(FONT_KAI, 540), GOLD + (255,), GOLD, glow_radius=34, glow_alpha=50, stroke_width=3)
    draw_hinge_and_seam(img, box)

    draw_centered_text(d, cx, 1558, "食时 · 07:00–09:00", font(FONT_KAI, 74), (214, 230, 245, 255), tracking=4)
    return finalize(img, "方案L-十二时辰环辰位点亮.png")



# ---------------------------------------------------------------------------
# 对比总览图
# ---------------------------------------------------------------------------
def paste_rounded(bg_img, icon_rgba, x, y, size, circle=False):
    ic = icon_rgba.resize((size, size), Image.Resampling.LANCZOS)
    if circle:
        m = Image.new("L", (size, size), 0)
        ImageDraw.Draw(m).ellipse((0, 0, size - 1, size - 1), fill=255)
        ic.putalpha(m)
    bg_img.paste(ic, (int(x), int(y)), ic)


def build_overview(items):
    W, H = 2480, 1580
    bg = Image.new("RGB", (W, H), (242, 245, 250))
    d = ImageDraw.Draw(bg)
    d.text((80, 48), "蒲公英翻页时钟 · 图标第三轮：辰时主题（07:00–09:00 食时）", font=font(FONT_YAHEI_B, 54), fill=(24, 34, 46))
    d.text((80, 124), "沿用 App 原色 #05080c / #16202b / #eaf3ff / #fbbf24 琥珀金，紧扣翻牌、十二时辰、干支农历功能，纯程序绘制零错字", font=font(FONT_YAHEI, 29), fill=(96, 112, 128))

    card_w, card_h, gap = 560, 1320, 40
    x0 = 80
    y0 = 205
    for i, it in enumerate(items):
        ix = x0 + i * (card_w + gap)
        d.rounded_rectangle((ix, y0, ix + card_w, y0 + card_h), radius=34, fill=(255, 255, 255), outline=(224, 230, 238), width=2)
        # 大图
        paste_rounded(bg, it["img"], ix + 90, y0 + 46, 380)
        # 标题与副标题
        d.text((ix + 36, y0 + 456), it["title"], font=font(FONT_YAHEI_B, 34), fill=(24, 34, 46))
        d.text((ix + 36, y0 + 508), it["sub"], font=font(FONT_YAHEI_B, 26), fill=(14, 145, 120))
        # 深色模拟条
        d.rounded_rectangle((ix + 34, y0 + 562, ix + card_w - 34, y0 + 748), radius=22, fill=(13, 20, 28))
        paste_rounded(bg, it["img"], ix + 64, y0 + 592, 126)
        paste_rounded(bg, it["img"], ix + 232, y0 + 592, 126, circle=True)
        paste_rounded(bg, it["img"], ix + 440, y0 + 632, 64)
        d.text((ix + 96, y0 + 708), "圆角", font=font(FONT_YAHEI, 22), fill=(168, 186, 204))
        d.text((ix + 264, y0 + 708), "圆形", font=font(FONT_YAHEI, 22), fill=(168, 186, 204))
        d.text((ix + 424, y0 + 708), "小尺寸", font=font(FONT_YAHEI, 22), fill=(168, 186, 204))
        # 说明
        ty = y0 + 784
        for line in it["desc"]:
            d.text((ix + 36, ty), line, font=font(FONT_YAHEI, 26), fill=(58, 72, 88))
            ty += 44
        # 底部评语
        ty2 = y0 + 1130
        for line in it["note"]:
            d.text((ix + 36, ty2), line, font=font(FONT_YAHEI, 25), fill=(36, 132, 110))
            ty2 += 40

    out_path = os.path.join(OUT_DIR, "图标第三轮对比-辰时主题.jpg")
    bg.save(out_path, quality=95)
    print("saved", out_path)


def main():
    i = build_I()
    j = build_J()
    k = build_K()
    l = build_L()
    print("I/J/K/L saved")

    items = [
        {
            "img": i,
            "title": "I | 辰时双牌翻页",
            "sub": "主打：双牌时辰大字 + 干支农历",
            "desc": ["左牌金字「辰」、右牌冰白「时」，上配", "丙午年庚子月，下配农历与食时金胶囊。", "双牌结构和主时钟翻牌完全一致。"],
            "note": ["「辰」字单独用琥珀金点亮，", "金字小尺寸依然醒目，气质端正。"],
        },
        {
            "img": j,
            "title": "J | 08:00 辰正浓缩",
            "sub": "主打：时间本职 + 辰时金标",
            "desc": ["四张数字翻牌显示 08:00（辰正），", "下方实心琥珀金大胶囊写「辰时」。", "最贴近软件主界面第一眼观感。"],
            "note": ["数字与「辰时」金字标双保险，", "192/64px 小尺寸识别度最高。"],
        },
        {
            "img": k,
            "title": "K | 卯去辰来翻牌瞬间",
            "sub": "主打：翻牌动画核心交互",
            "desc": ["定格卯时翻向辰时的半秒：金色「辰」", "上半已落位、下半还在翻页叶片上", "前倾下落，梯形透视加投影超立体。"],
            "note": ["最有「翻页时钟」灵魂的一张，", "卯去辰来寓意辞旧迎新、向上。"],
        },
        {
            "img": l,
            "title": "L | 十二时辰环辰星",
            "sub": "主打：十二时辰完整循环",
            "desc": ["外环十二时辰顺时针排布，正上方「辰」", "用金色日轮点亮并放射晨光，中央", "单张金「辰」大翻牌压住阵脚。"],
            "note": ["日晷刻度感强、国风浓郁，", "适合突出「十二时辰」卖点。"],
        },
    ]
    build_overview(items)


if __name__ == "__main__":
    main()
