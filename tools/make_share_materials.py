# -*- coding: utf-8 -*-
"""生成蒲公英翻页时钟分享二维码、A4 打印海报与微信群分享方卡。"""
import os
import shutil
import qrcode
import zxingcpp
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_DIR = os.path.join(ROOT, "发布材料", "分享海报")
os.makedirs(OUT_DIR, exist_ok=True)

PAGES_URL = "https://jinanjn.github.io/DandelionFlipClock/"
PAGES_SHORT = "jinanjn.github.io/DandelionFlipClock"
APK_DIRECT_URL = "https://static.workbuddy.cn/community/draft/d6d761d0-dc93-4073-9f90-0227d21cc1c0/artifact/a946d859-06e7-4519-9913-9f74895d9da8_DandelionFlipClock-v1.0.0-android4.4plus.apk"
GITHUB_URL = "https://github.com/jinanjn/DandelionFlipClock"

FONT_KAI = "C:/Windows/Fonts/STKAITI.TTF"
FONT_YAHEI = "C:/Windows/Fonts/msyh.ttc"
FONT_YAHEIBD = "C:/Windows/Fonts/msyhbd.ttc"


def f(path, size):
    return ImageFont.truetype(path, size)


def make_qr(data, box=14, border=2):
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=box, border=border)
    qr.add_data(data)
    qr.make(fit=True)
    return qr.make_image(fill_color="#0c1420", back_color="white").convert("RGB")


def center_text(draw, cx, y, text, font, fill):
    bb = draw.textbbox((0, 0), text, font=font)
    draw.text((cx - (bb[2] - bb[0]) / 2 - bb[0], y), text, font=font, fill=fill)


def rounded_card(draw, box, r, fill, outline=None, width=2):
    draw.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def build_a4_poster():
    # A4 @ 300dpi: 2480 x 3508
    W, H = 2480, 3508
    BG = (7, 12, 20)
    CARD = (20, 30, 43)
    LINE = (52, 76, 98)
    TEXT = (234, 243, 255)
    SUB = (168, 192, 214)
    GOLD = (251, 191, 36)
    GREEN = (52, 211, 153)

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # 顶部装饰细线
    d.rectangle((0, 0, W, 18), fill=GOLD)
    d.rectangle((0, H - 18, W, H), fill=GREEN)

    icon = Image.open(os.path.join(ROOT, "docs", "icon.png")).convert("RGBA").resize((300, 300), Image.Resampling.LANCZOS)
    # 圆角图标
    mask = Image.new("L", (300, 300), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 299, 299), radius=68, fill=255)
    img.paste(icon, ((W - 300) // 2, 110), mask)

    center_text(d, W // 2, 450, "蒲公英翻页时钟", f(FONT_YAHEIBD, 148), TEXT)
    center_text(d, W // 2, 635, "免费开源 · 无广告 · 让淘汰的旧平板重新发光", f(FONT_YAHEI, 56), GOLD)
    center_text(d, W // 2, 730, "支持 Android 4.4 及以上（老旧安卓平板、手机都能装）", f(FONT_YAHEI, 44), SUB)

    # 特性胶囊行
    tags = ["农历干支 · 十二时辰", "NTP 自动校时", "6 套复古主题", "仅联网权限"]
    tag_font = f(FONT_YAHEIBD, 42)
    pad_x, gap = 44, 30
    widths = []
    for t in tags:
        bb = d.textbbox((0, 0), t, font=tag_font)
        widths.append(bb[2] - bb[0] + pad_x * 2)
    total_w = sum(widths) + gap * (len(tags) - 1)
    x = (W - total_w) // 2
    for t, tw in zip(tags, widths):
        d.rounded_rectangle((x, 830, x + tw, 918), radius=44, fill=(22, 36, 52), outline=LINE, width=2)
        center_text(d, x + tw // 2, 848, t, tag_font, TEXT)
        x += tw + gap

    # 双二维码大卡片
    rounded_card(d, (160, 1010, W - 160, 2090), 48, CARD, outline=LINE, width=3)

    q_apk = make_qr(APK_DIRECT_URL).resize((720, 720), Image.Resampling.NEAREST)
    q_site = make_qr(PAGES_URL).resize((720, 720), Image.Resampling.NEAREST)

    lx, rx = 270, W - 270 - 720
    img.paste(q_apk, (lx, 1080))
    img.paste(q_site, (rx, 1080))

    center_text(d, lx + 360, 1845, "安卓扫码直接下载 APK", f(FONT_YAHEIBD, 54), TEXT)
    center_text(d, lx + 360, 1925, "下载后点开安装即可 · 免登录", f(FONT_YAHEI, 36), SUB)
    center_text(d, rx + 360, 1845, "扫码看详细介绍与说明", f(FONT_YAHEIBD, 54), GOLD)
    center_text(d, rx + 360, 1925, "含下载按钮 / 截图 / 使用教程", f(FONT_YAHEI, 36), SUB)

    # 短网址提示条（放在卡片下方更清晰）
    rounded_card(d, (160, 2140, W - 160, 2360), 36, (26, 38, 50), outline=GOLD, width=3)
    center_text(d, W // 2, 2172, "不用扫码也行，浏览器输入短网址（字母全小写）：", f(FONT_YAHEI, 44), SUB)
    center_text(d, W // 2, 2245, PAGES_SHORT, f(FONT_YAHEIBD, 76), GOLD)

    # 功能亮点列表
    rounded_card(d, (160, 2420, W - 160, 2960), 40, CARD, outline=LINE, width=2)
    center_text(d, W // 2, 2460, "为什么适合办公室、教室和活动室？", f(FONT_YAHEIBD, 56), TEXT)
    bullets = [
        "1. 字大醒目：经典上下翻牌动画，教室后排也能一眼看清。",
        "2. 传统同屏：公历、农历、干支、十二时辰一屏全有，自带日历感。",
        "3. 插电省心：NTP 网络自动校时，断网自动回退本机时间并提示。",
        "4. 干净放心：无广告、无弹窗、不读通讯录，仅申请联网一项权限。",
    ]
    by = 2555
    for b in bullets:
        d.text((250, by), b, font=f(FONT_YAHEI, 44), fill=SUB)
        by += 96

    # 底部学校介绍（浅绿暖色块）
    rounded_card(d, (160, 3020, W - 160, 3370), 40, (18, 44, 40), outline=GREEN, width=2)
    center_text(d, W // 2, 3050, "源于蒲公英中学 · 公益校园旧物新生", f(FONT_YAHEIBD, 48), GREEN)
    school_lines = [
        "蒲公英中学建于2005年8月，是北京市第一所民办非营利性的、公益性的，",
        "专门为农民工子女创办的初级中学。本软件由校内淘汰旧平板改造而来，",
        "内置开发初衷与学校介绍、公益月捐海报（设置面板点「软件介绍」可看）。",
    ]
    sy = 3122
    for ln in school_lines:
        center_text(d, W // 2, sy, ln, f(FONT_YAHEI, 34), (214, 235, 226))
        sy += 66

    out_a4 = os.path.join(OUT_DIR, "蒲公英翻页时钟-分享海报-A4高清打印版.png")
    img.save(out_a4, optimize=True)
    # 轻量版放 docs/poster-a4.png 便于网页直接引用
    small = img.resize((1240, 1754), Image.Resampling.LANCZOS)
    small.save(os.path.join(ROOT, "docs", "poster-a4.png"), optimize=True)
    return out_a4


def build_wechat_card():
    W, H = 1080, 1080
    BG = (7, 12, 20)
    TEXT = (234, 243, 255)
    SUB = (168, 192, 214)
    GOLD = (251, 191, 36)

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 12), fill=GOLD)

    icon = Image.open(os.path.join(ROOT, "docs", "icon.png")).convert("RGBA").resize((120, 120), Image.Resampling.LANCZOS)
    mask = Image.new("L", (120, 120), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 119, 119), radius=28, fill=255)
    img.paste(icon, (W // 2 - 60, 56), mask)

    center_text(d, W // 2, 192, "蒲公英翻页时钟", f(FONT_YAHEIBD, 66), TEXT)
    center_text(d, W // 2, 275, "免费开源 · 无广告 · 安卓 4.4 以上都能装", f(FONT_YAHEI, 30), GOLD)

    # 单大码（指向短落地页，扫了有介绍、有下载按钮，最稳妥）
    qr = make_qr(PAGES_URL, box=12).resize((440, 440), Image.Resampling.NEAREST)
    rounded_card(d, (W // 2 - 250, 338, W // 2 + 250, 838), 32, (255, 255, 255))
    img.paste(qr, (W // 2 - 220, 368))

    center_text(d, W // 2, 866, "长按识别二维码 · 一键下载 APK", f(FONT_YAHEIBD, 36), TEXT)
    center_text(d, W // 2, 925, PAGES_SHORT, f(FONT_YAHEI, 26), SUB)
    center_text(d, W // 2, 975, "农历干支十二时辰 · NTP 校时 · 旧平板改造", f(FONT_YAHEI, 24), SUB)

    out_sq = os.path.join(OUT_DIR, "蒲公英翻页时钟-微信群分享方卡-1080.png")
    img.save(out_sq, optimize=True)
    return out_sq


if __name__ == "__main__":
    # 二维码单独存 docs 供 index.html 用
    make_qr(APK_DIRECT_URL).resize((400, 400), Image.Resampling.NEAREST).save(os.path.join(ROOT, "docs", "qr-apk.png"))
    make_qr(PAGES_URL).resize((400, 400), Image.Resampling.NEAREST).save(os.path.join(ROOT, "docs", "qr-site.png"))

    p_a4 = build_a4_poster()
    p_sq = build_wechat_card()
    print("generated:", p_a4, p_sq)

    # 解码验证全部二维码
    for name in ["qr-apk.png", "qr-site.png"]:
        im = Image.open(os.path.join(ROOT, "docs", name))
        codes = [r.text for r in zxingcpp.read_barcodes(im)]
        print(name, "->", codes)
        assert len(codes) == 1

    # 验证整张海报与方卡上的码都能被直接扫出（不解原图裁切，直接整图识别）
    a4_codes = [r.text for r in zxingcpp.read_barcodes(Image.open(p_a4))]
    sq_codes = [r.text for r in zxingcpp.read_barcodes(Image.open(p_sq))]
    print("A4 poster whole-image decoded count:", len(a4_codes), "urls match:", set(a4_codes) == {APK_DIRECT_URL, PAGES_URL})
    print("Square card whole-image decoded:", sq_codes)
    assert set(a4_codes) == {APK_DIRECT_URL, PAGES_URL}
    assert sq_codes == [PAGES_URL]
