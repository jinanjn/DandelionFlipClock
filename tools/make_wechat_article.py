# -*- coding: utf-8 -*-
"""Generate WeChat Official Account ready-to-paste article, covers, QR card and clean Markdown."""
import base64
import hashlib
import io
import os
import shutil

import qrcode
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_DIR = os.path.join(ROOT, "发布材料", "公众号推文")
IMG_DIR = os.path.join(OUT_DIR, "配图")
os.makedirs(IMG_DIR, exist_ok=True)

SHOWCASE_URL = "https://static.workbuddy.cn/community/draft/d6d761d0-dc93-4073-9f90-0227d21cc1c0/artifact/b0b0709b-f753-41e0-89c6-0970e5da820b_dandelion-flipclock-showcase.html"
GITHUB_URL = "https://github.com/jinanjn/DandelionFlipClock"
RELEASE_URL = "https://github.com/jinanjn/DandelionFlipClock/releases/tag/v1.0.0"
UID = "d6d761d0-dc93-4073-9f90-0227d21cc1c0"

APK_PATH = os.path.join(ROOT, "outputs", "DandelionFlipClock-v1.0.0-android4.4plus.apk")
APK_SHA256 = hashlib.sha256(open(APK_PATH, "rb").read()).hexdigest()
APK_BYTES = os.path.getsize(APK_PATH)
assert len(APK_SHA256) == 64

FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


def rounded(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


# ---------------------------------------------------------------------------
# 1. WeChat cover 900x383 (2.35:1) and square thumb 500x500
# ---------------------------------------------------------------------------
def draw_clock_card(draw, x, y, w, h, digits, accent=(125, 232, 190), text=(235, 244, 255)):
    rounded(draw, (x, y, x + w, y + h), 22, fill=(14, 20, 27), outline=(60, 78, 92), width=2)
    pad = 14
    gap = 6
    # compute widths: colon narrower
    base_cw = int((w - 2 * pad - gap * (len(digits) - 1)) / (len(digits) - digits.count(":") * 0.55))
    widths = [max(14, int(base_cw * 0.45)) if c == ":" else base_cw for c in digits]
    total_w = sum(widths) + gap * (len(digits) - 1)
    ch = int(h * 0.58)
    cy = y + int(h * 0.11)
    cx = x + (w - total_w) / 2
    for ch_text, cw in zip(digits, widths):
        if ch_text != ":":
            rounded(draw, (cx, cy, cx + cw, cy + ch), 7, fill=(28, 38, 49))
            draw.line([(cx, cy + ch // 2), (cx + cw, cy + ch // 2)], fill=(14, 20, 27), width=3)
            f = font(int(ch * 0.64), bold=True)
            bbox = draw.textbbox((0, 0), ch_text, font=f)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text((cx + (cw - tw) / 2 - bbox[0], cy + (ch - th) / 2 - bbox[1] - 3), ch_text, font=f, fill=text)
        else:
            f = font(int(ch * 0.5), bold=True)
            draw.text((cx + cw / 2 - 5, cy + ch * 0.22), ":", font=f, fill=accent)
        cx += cw + gap
    sub = "农历十一月二十 · 丙午年"
    fs = font(int(h * 0.115))
    bb = draw.textbbox((0, 0), sub, font=fs)
    draw.text((x + (w - (bb[2] - bb[0])) / 2 - bb[0], y + int(h * 0.80)), sub, font=fs, fill=accent)


def make_covers():
    # 900 x 383 horizontal cover
    W, H = 900, 383
    im = Image.new("RGB", (W, H), (12, 19, 24))
    px = im.load()
    for yy in range(H):
        for xx in range(W):
            t = xx / W
            r = int(12 + 6 * t)
            g = int(19 + 16 * t)
            b = int(24 + 18 * t)
            px[xx, yy] = (r, g, b)
    d = ImageDraw.Draw(im)
    rounded(d, (42, 34, 286, 68), 17, fill=(22, 74, 58), outline=(56, 158, 120), width=1)
    d.text((58, 41), "WorkBuddy 实战 · 免费开源", font=font(19, True), fill=(125, 232, 190))

    d.text((40, 88), "旧平板变身", font=font(58, True), fill=(245, 249, 252))
    d.text((40, 160), "复古翻页时钟", font=font(58, True), fill=(125, 232, 190))
    d.text((42, 244), "安卓 4.4 可用 · 农历干支 · NTP 精准校时", font=font(23), fill=(205, 218, 228))
    d.text((42, 288), "安装包约 169KB  |  无广告 · 源码开放", font=font(20), fill=(150, 170, 185))

    draw_clock_card(d, 540, 92, 326, 198, "20:26")

    cover_jpg = os.path.join(OUT_DIR, "公众号封面-900x383.jpg")
    im.save(cover_jpg, quality=94)
    shutil.copyfile(cover_jpg, os.path.join(IMG_DIR, "00-公众号封面图-900x383.jpg"))

    # 500 x 500 square thumb
    sq = Image.new("RGB", (500, 500), (12, 19, 24))
    ds = ImageDraw.Draw(sq)
    rounded(ds, (110, 40, 390, 80), 20, fill=(22, 74, 58), outline=(56, 158, 120), width=1)
    ds.text((133, 48), "免费开源 · 安卓 4.4+", font=font(21, True), fill=(125, 232, 190))
    draw_clock_card(ds, 50, 110, 400, 235, "20:26")
    t1 = "旧平板变身翻页时钟"
    f1 = font(38, True)
    bb = ds.textbbox((0, 0), t1, font=f1)
    ds.text(((500 - (bb[2] - bb[0])) / 2, 380), t1, font=f1, fill=(245, 249, 252))
    sq_path = os.path.join(OUT_DIR, "公众号小图封面-500x500.jpg")
    sq.save(sq_path, quality=94)
    shutil.copyfile(sq_path, os.path.join(IMG_DIR, "00b-分享方形小图-500x500.jpg"))
    return cover_jpg, sq_path


def make_qr_card():
    def qr_img(data):
        qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=2)
        qr.add_data(data)
        qr.make(fit=True)
        return qr.make_image(fill_color="#142028", back_color="white").convert("RGB")

    W, H = 1080, 540
    im = Image.new("RGB", (W, H), (246, 249, 251))
    d = ImageDraw.Draw(im)
    rounded(d, (30, 30, 525, 510), 24, fill=(255, 255, 255), outline=(222, 232, 238), width=2)
    rounded(d, (555, 30, 1050, 510), 24, fill=(255, 255, 255), outline=(222, 232, 238), width=2)

    q1 = qr_img(SHOWCASE_URL).resize((270, 270), Image.NEAREST)
    q2 = qr_img(GITHUB_URL).resize((270, 270), Image.NEAREST)
    im.paste(q1, (142, 60))
    im.paste(q2, (668, 60))

    for cx, title, sub in [
        (277, "扫码下载 APK 安装包", "免登录 · 含安装说明与校验值"),
        (802, "GitHub 开源仓库", "完整源码 · 一键打包脚本"),
    ]:
        f1 = font(30, True)
        f2 = font(22)
        b1 = d.textbbox((0, 0), title, font=f1)
        b2 = d.textbbox((0, 0), sub, font=f2)
        d.text((cx - (b1[2] - b1[0]) / 2, 352), title, font=f1, fill=(20, 40, 34))
        d.text((cx - (b2[2] - b2[0]) / 2, 405), sub, font=f2, fill=(90, 110, 120))

    p = os.path.join(IMG_DIR, "图6-扫码下载与开源二维码.png")
    im.save(p)
    return p


def copy_real_screenshots():
    srcs = [
        (os.path.join(ROOT, "work", "shots_usb", "usb_sm108_01_first_launch_clock.png"), "图1-真平板默认冰蓝主题实拍.png"),
        (os.path.join(ROOT, "work", "shots_usb", "usb_sm108_02_settings_open.png"), "图2-真平板胶囊开关设置页.png"),
        (os.path.join(ROOT, "work", "shots_usb", "usb_sm108_03_orange_12h_clock.png"), "图3-暖橙复古主题12小时制.png"),
        (os.path.join(ROOT, "发布材料", "商店截图", "04-未校准角标与离线回退.png"), "图4-断网或域名异常未校准角标.png"),
        (os.path.join(ROOT, "work", "shots_usb", "usb_sm108_06_illegal_host_blocked.png"), "图5-非法服务器地址拦截测试.png"),
    ]
    out = []
    for s, name in srcs:
        assert os.path.exists(s), s
        dst = os.path.join(IMG_DIR, name)
        shutil.copyfile(s, dst)
        out.append((name, dst))
    return out


def data_uri(path):
    ext = os.path.splitext(path)[1].lower()
    mime = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/png"
    return "data:%s;base64,%s" % (mime, base64.b64encode(open(path, "rb").read()).decode("ascii"))


# ---------------------------------------------------------------------------
# 2. WeChat inline-style HTML body
# ---------------------------------------------------------------------------
FONT_STACK = '-apple-system-font,BlinkMacSystemFont,"Helvetica Neue","PingFang SC","Hiragino Sans GB","Microsoft YaHei",Arial,sans-serif'


def p(text, extra=""):
    return f'<p style="margin:0 0 18px 0;font-size:16px;line-height:1.8;letter-spacing:0.5px;color:#3f3f3f;text-align:justify;{extra}">{text}</p>'


def h2(num, text):
    return (
        '<section style="margin:36px 0 18px 0;padding:0;">'
        f'<p style="margin:0;font-size:19px;font-weight:bold;line-height:1.5;color:#14281f;letter-spacing:1px;">'
        f'<span style="display:inline-block;background-color:#16805a;color:#ffffff;font-size:14px;padding:2px 9px;border-radius:6px;margin-right:10px;vertical-align:2px;">{num}</span>{text}</p>'
        '<section style="width:44px;height:3px;background-color:#16805a;margin-top:8px;border-radius:2px;"></section>'
        '</section>'
    )


def h3(text):
    return f'<p style="margin:24px 0 10px 0;font-size:17px;font-weight:bold;line-height:1.5;color:#16805a;">{text}</p>'


def quote(text):
    return (
        '<section style="margin:14px 0 20px 0;padding:16px 18px;background-color:#f4f8f6;border-left:4px solid #16805a;border-radius:0 8px 8px 0;">'
        f'<p style="margin:0;font-size:15px;line-height:1.75;color:#3a4f46;">{text}</p></section>'
    )


def darkbox(text):
    return (
        '<section style="margin:14px 0 20px 0;padding:16px 18px;background-color:#141c24;border-radius:10px;">'
        f'<p style="margin:0;font-size:14px;line-height:1.8;color:#9fe8c8;word-break:break-word;">{text}</p></section>'
    )


def caption(text):
    return f'<p style="margin:8px 0 22px 0;font-size:13px;line-height:1.6;color:#888888;text-align:center;">{text}</p>'


def img_block(path, alt):
    return (
        f'<section style="margin:16px 0 0 0;text-align:center;">'
        f'<img src="{data_uri(path)}" alt="{alt}" style="max-width:100%;height:auto;border-radius:8px;display:block;margin:0 auto;box-shadow:0 2px 10px rgba(0,0,0,0.08);"/>'
        '</section>'
    )


def build_article_md(screens):
    s1, s2, s3, s4, s5 = [x[0] for x in screens]
    return f"""# 把淘汰的旧平板做成复古翻页时钟：我用 WorkBuddy 写了一个不到 200KB 的安卓 APK

> **作者**：纪楠（MasterJi）｜北京大兴区蒲公英中学 · 技术支持 & 工会工作
> **摘要**（可直接填入公众号摘要栏）：学校淘汰的安卓 4.4 旧平板别扔！我用 WorkBuddy 从零做了款无广告翻页时钟：农历干支、NTP 校时、断网回退全都有，安装包不到 200KB，源码和安装包免费自取。

![封面图](00-公众号封面图-900x383.jpg)

我是学校里的技术支持，平时除了修电脑、调投影、维护校园网络和广播，也爱琢磨怎么用 AI 给学校省点事、添点温度。

学校里淘汰下来一批老款安卓平板，配置不高，系统普遍停留在 **Android 4.4（API 19）**。扔掉可惜，继续跑办公软件又卡顿。我想到：能不能把它们清理干净，放在办公室、工会活动室或者班级文化角，变成一块**插上电就能用、不用人盯着、还能看农历干支的复古翻页时钟**？

现成时钟 App 要么不支持这么老的系统，要么一开屏就是广告，要么字体小、界面花哨。于是我决定用 WorkBuddy 从零自己做一个——取名 **「蒲公英翻页时钟」**。

## 01｜动手前的准备：一台旧平板 + 一条 USB 线

- **测试真机**：学校旧平板（SM108，Android 4.4 / API 19，内置 WebView 是 Chromium 33 旧内核），USB 线直连 Windows 电脑；
- **开发方式**：WorkBuddy 对话式开发（代码开发模式），用 Python 脚本直接编译打包 Java 源码、完成 DEX 转换和 v1+v2+v3 签名，全程没有打开 Android Studio；
- **初版需求提示词**（可以直接复制参考）：

{quote("请用原生 Java 写一个安卓翻页时钟 APK，最低兼容 Android 4.4（API 19）。时钟本体用 WebView 加载本地 HTML/CSS/JS 实现翻牌动画，注意 WebView 内核很老，JS 不能用 ES6 语法。设置面板用原生 Dialog 做。要能显示公历、星期、农历、干支和时辰，支持 NTP 网络校时、12/24 小时制切换、主题切换和屏幕常亮。只申请联网权限，不允许有广告。")}

![{s1}](配图/{s1})
*图 1｜真平板（Android 4.4）首屏实拍：公历、星期、干支纪年、十二时辰、农历同屏显示*

## 02｜开发过程：不在模拟器里自嗨，直接上真平板验

### 第 1 关：老 WebView 内核跑不动新动画
第一版在电脑预览里很好看，装到真平板上翻页动画却发涩甚至卡住。让 WorkBuddy 读取内核版本后发现是 Chromium 33，对新版 CSS 3D 变换支持不全。于是调整翻牌 `rotateX` 动画写法并保留降级方案，JS 语法全部降到 ES5，动画立刻顺了。

### 第 2 关：USB 自动化测试逼出的真问题
我让 WorkBuddy 直接写 ADB 自动化脚本连真平板跑验收，逼出了几个模拟器里看不到的问题：

1. **桌面底座抢前台**：这台平板有个系统桌面底座程序会不停把自己切回前台，连计算器都会被挤下去。测试脚本找到规律后先临时停掉底座再拉起时钟（不卸载、不改系统文件，重启平板即恢复），测试顺利完成。
2. **断电时间乱、断网怎么显示**：老平板很多没有 RTC 电池，断电后时间容易跑偏。WorkBuddy 用原生 Java 写了 SNTP 网络校时（UDP 123 端口），内置国家授时、阿里云、腾讯云等常用服务器一键填充，同时加了严格的服务器地址校验。测试故意填入非法地址时会被直接拦截；填错域名或断网时，自动回退本机时间并在右上角亮出「未校准」角标，网络恢复后自动退避重连。
3. **开关像滑块，截图反馈马上改**：初版设置页开关拉得太长，看着像音量滑块。我把截图丢回给 WorkBuddy，它改成了 46×26dp 的小胶囊开关（翠绿轨道配白圆钮），重新打包自动装回平板确认效果。

![{s2}](配图/{s2})
*图 2｜原生设置面板实拍：短胶囊开关、NTP 服务器一键填充与同步状态一目了然*

![{s3}](配图/{s3})
*图 3｜暖橙复古主题 + 12 小时制实拍，共内置 6 套配色主题*

![{s4}](配图/{s4})
*图 4｜域名解析失败 / 断网时自动回退本机时间，右上角亮起「未校准」角标*

![{s5}](配图/{s5})
*图 5｜故意输入非法地址与错误端口时的拦截测试实拍*

### 第 3 关：小包体、硬指标与全场景验收
最终成品安装包仅 **{APK_BYTES:,} 字节（约 169KB）**（初版约 61KB，后更新新图标并内置学校公益海报图），仅申请 `INTERNET` 一项权限。在 Android 4.4 真平板上实测冷启动 **451ms**，首次 NTP 校时往返延迟 **17ms**；干净安装、开关与服务器配置重启保留、断网回退与恢复、4:3 / 16:9 / 16:10 多种分辨率适配、返回退出与无崩溃 ANR 等场景均逐项验证通过。

## 03｜交付产物：不只是 APK，连上架和软著材料一起备齐了

做顺手之后，我继续让 WorkBuddy 把以往最耗时间的文档活一次补齐：

| 交付类别 | 实际产出物（均可核验） |
| --- | --- |
| 安卓安装包 | 签名 APK（v1.0.0，兼容 Android 4.4+），仅 1 项权限 |
| 开源工程 | 完整 Java + HTML/JS 源码与一键构建签名脚本（GitHub） |
| 发布文案与合规 | 15/30/120/1000 字四档简介、更新日志、用户协议、隐私政策、权限自评表 |
| 软著申请材料 | 51 页源程序鉴别材料 PDF（全部 2515 行源码）、11 页带插图说明书 PDF、申请表草稿 |
| 官网与下载页 | 官网落地页、隐私政策页、免登录 APK 下载展示页 |

关于大家关心的效率对比：我没有掐表统计过“传统方式要几天”这种估算值，只说可核验的事实——**以上 5 大类产物（可安装 App、源码工程、真机测试记录、官网下载页、软著与商店文档）是在同一个 WorkBuddy 对话里连续完成的**，中间不需要在编译器、作图软件、PDF 编辑器之间来回倒腾。

## 04｜免费自取方式

这款软件**完全免费、没有广告、源码公开**，学校、办公室或者家里有闲置旧平板的朋友都可以直接装：

- **APK 一键下载与使用说明**：微信内长按二维码识别，或点击本文左下角/文末「阅读原文」直达下载展示页（免登录、免验证码）；
- **GitHub 开源仓库**：`{GITHUB_URL}`（含完整源码、打包脚本和 v1.0.0 Release，搜索「DandelionFlipClock」也能找到）；
- **安装包 SHA-256 校验值**（担心下载被篡改可核对）：
`{APK_SHA256}`

（此处插入二维码图：配图/图6-扫码下载与开源二维码.png）

## 05｜一点心得

以前一提写安卓 App，光是配 Android Studio 环境、改一堆 XML 去适配老机器，就能把非专业开发者劝退。这次我主要干的事就三件：**说清楚需求、拿真机试、把不对劲的地方截图丢回去让 WorkBuddy 改**。

对于学校里这种「需求很小、市面软件又看不上」的小工具场景，AI 编程工具确实能把脑子里的想法，变成手里真能装、真能用的 APK。

（话题标签：#WorkBuddy #AI办公 #旧物改造 #安卓开发 #学校信息化）
"""


def build_html(screens):
    s1, s2, s3, s4, s5 = [x[1] for x in screens]
    qr_path = os.path.join(IMG_DIR, "图6-扫码下载与开源二维码.png")

    metrics = (
        '<table style="width:100%;border-collapse:separate;border-spacing:8px;margin:12px 0 20px 0;">'
        '<tr>'
        '<td style="width:50%;background-color:#f4f8f6;border-radius:10px;padding:14px 8px;text-align:center;">'
        f'<p style="margin:0;font-size:24px;font-weight:bold;color:#16805a;">{APK_BYTES//1024} KB</p>'
        '<p style="margin:4px 0 0 0;font-size:13px;color:#666;">安装包体积（约）</p></td>'
        '<td style="width:50%;background-color:#f4f8f6;border-radius:10px;padding:14px 8px;text-align:center;">'
        '<p style="margin:0;font-size:24px;font-weight:bold;color:#16805a;">451 ms</p>'
        '<p style="margin:4px 0 0 0;font-size:13px;color:#666;">真平板冷启动实测</p></td>'
        '</tr><tr>'
        '<td style="width:50%;background-color:#f4f8f6;border-radius:10px;padding:14px 8px;text-align:center;">'
        '<p style="margin:0;font-size:24px;font-weight:bold;color:#16805a;">17 ms</p>'
        '<p style="margin:4px 0 0 0;font-size:13px;color:#666;">首次 NTP 校时延迟</p></td>'
        '<td style="width:50%;background-color:#f4f8f6;border-radius:10px;padding:14px 8px;text-align:center;">'
        '<p style="margin:0;font-size:24px;font-weight:bold;color:#16805a;">仅 1 项</p>'
        '<p style="margin:4px 0 0 0;font-size:13px;color:#666;">权限（仅联网）</p></td>'
        '</tr></table>'
    )

    body = "".join([
        p('我是学校里的技术支持，平时除了修电脑、调投影、维护校园网络和广播，也爱琢磨怎么用 AI 给学校省点事、添点温度。'),
        p('学校里淘汰下来一批老款安卓平板，配置不高，系统普遍停留在 <strong>Android 4.4（API 19）</strong>。扔掉可惜，继续跑办公软件又卡顿。我想到：能不能把它们清理干净，放在办公室、工会活动室或者班级文化角，变成一块<strong style="color:#16805a;">插上电就能用、不用人盯着、还能看农历干支的复古翻页时钟</strong>？'),
        p('现成时钟 App 要么不支持这么老的系统，要么一开屏就是广告，要么字体小、界面花哨。于是我决定用 WorkBuddy 从零自己做一个——取名<strong>「蒲公英翻页时钟」</strong>。'),

        h2('01', '动手前的准备：一台旧平板 + 一条 USB 线'),
        p('• <strong>测试真机</strong>：学校旧平板（SM108，Android 4.4 / API 19，内置 WebView 是 Chromium 33 旧内核），USB 线直连 Windows 电脑；'),
        p('• <strong>开发方式</strong>：WorkBuddy 对话式开发（代码开发模式），用 Python 脚本直接编译打包 Java 源码、完成 DEX 转换和 v1+v2+v3 签名，全程没有打开 Android Studio；'),
        p('• <strong>初版需求提示词</strong>（可以直接复制参考）：', 'margin-bottom:6px;'),
        quote('请用原生 Java 写一个安卓翻页时钟 APK，最低兼容 Android 4.4（API 19）。时钟本体用 WebView 加载本地 HTML/CSS/JS 实现翻牌动画，注意 WebView 内核很老，JS 不能用 ES6 语法。设置面板用原生 Dialog 做。要能显示公历、星期、农历、干支和时辰，支持 NTP 网络校时、12/24 小时制切换、主题切换和屏幕常亮。只申请联网权限，不允许有广告。'),
        img_block(s1, '真平板默认主题实拍'),
        caption('图 1｜真平板（Android 4.4）首屏实拍：公历、星期、干支纪年、十二时辰、农历同屏显示'),

        h2('02', '开发过程：不在模拟器里自嗨，直接上真平板验'),
        h3('第 1 关：老 WebView 内核跑不动新动画'),
        p('第一版在电脑预览里很好看，装到真平板上翻页动画却发涩甚至卡住。让 WorkBuddy 读取内核版本后发现是 Chromium 33，对新版 CSS 3D 变换支持不全。于是调整翻牌 rotateX 动画写法并保留降级方案，JS 语法全部降到 ES5，动画立刻顺了。'),
        h3('第 2 关：USB 自动化测试逼出的真问题'),
        p('我让 WorkBuddy 直接写 ADB 自动化脚本连真平板跑验收，逼出了几个模拟器里看不到的问题：'),
        p('<strong style="color:#16805a;">1. 桌面底座抢前台</strong><br/>这台平板有个系统桌面底座程序会不停把自己切回前台，连计算器都会被挤下去。测试脚本找到规律后先临时停掉底座再拉起时钟（不卸载、不改系统文件，重启平板即恢复），测试顺利完成。'),
        p('<strong style="color:#16805a;">2. 断电时间乱、断网怎么显示</strong><br/>老平板很多没有 RTC 电池，断电后时间容易跑偏。WorkBuddy 用原生 Java 写了 SNTP 网络校时（UDP 123 端口），内置国家授时、阿里云、腾讯云等常用服务器一键填充，同时加了严格的服务器地址校验。测试故意填入非法地址时会被直接拦截；填错域名或断网时，自动回退本机时间并在右上角亮出「未校准」角标，网络恢复后自动退避重连。'),
        p('<strong style="color:#16805a;">3. 开关像滑块，截图反馈马上改</strong><br/>初版设置页开关拉得太长，看着像音量滑块。我把截图丢回给 WorkBuddy，它改成了 46×26dp 的小胶囊开关（翠绿轨道配白圆钮），重新打包自动装回平板确认效果。'),
        img_block(s2, '设置面板胶囊开关实拍'),
        caption('图 2｜原生设置面板实拍：短胶囊开关、NTP 服务器一键填充与同步状态一目了然'),
        img_block(s3, '暖橙复古主题实拍'),
        caption('图 3｜暖橙复古主题 + 12 小时制实拍，共内置 6 套配色主题'),
        img_block(s4, '未校准角标与离线回退'),
        caption('图 4｜域名解析失败 / 断网时自动回退本机时间，右上角亮起「未校准」角标'),
        img_block(s5, '非法服务器地址拦截测试'),
        caption('图 5｜故意输入非法地址时的拦截测试实拍'),
        h3('第 3 关：小包体、硬指标与全场景验收'),
        p('最终成品安装包仅 <strong>{APK_BYTES:,} 字节（约 169KB）</strong>（初版约 61KB，后更新新图标并内置学校公益海报图），仅申请 INTERNET 一项权限。在 Android 4.4 真平板上实测冷启动 <strong>451ms</strong>，首次 NTP 校时往返延迟 <strong>17ms</strong>；干净安装、开关与服务器配置重启保留、断网回退与恢复、4:3 / 16:9 / 16:10 多种分辨率适配、返回退出与无崩溃 ANR 等场景均逐项验证通过。'),
        metrics,

        h2('03', '交付产物：不只是 APK，连上架和软著材料一起备齐了'),
        p('做顺手之后，我继续让 WorkBuddy 把以往最耗时间的文档活一次补齐：'),
        p('• <strong>安卓安装包</strong>：签名 APK（v1.0.0，兼容 Android 4.4+），仅 1 项权限；'),
        p('• <strong>开源工程</strong>：完整 Java + HTML/JS 源码与一键构建签名脚本（GitHub）；'),
        p('• <strong>发布文案与合规</strong>：15/30/120/1000 字四档简介、更新日志、用户协议、隐私政策、权限自评表；'),
        p('• <strong>软著申请材料</strong>：51 页源程序鉴别材料 PDF（全部 2515 行源码）、11 页带插图说明书 PDF、申请表草稿；'),
        p('• <strong>官网与下载页</strong>：官网落地页、隐私政策页、免登录 APK 下载展示页。'),
        darkbox('关于大家关心的效率对比：我没有掐表统计过“传统方式要几天”这种估算值，只说可核验的事实——以上 5 大类产物（可安装 App、源码工程、真机测试记录、官网下载页、软著与商店文档）是在同一个 WorkBuddy 对话里连续完成的，中间不需要在编译器、作图软件、PDF 编辑器之间来回倒腾。'),

        h2('04', '免费自取方式'),
        p('这款软件<strong>完全免费、没有广告、源码公开</strong>，学校、办公室或者家里有闲置旧平板的朋友都可以直接装：'),
        p('• <strong>APK 一键下载与使用说明</strong>：微信内长按下方二维码识别，或点击文末「阅读原文」直达下载展示页（免登录、免验证码）；'),
        p(f'• <strong>GitHub 开源仓库</strong>：{GITHUB_URL}<br/><span style="font-size:14px;color:#777;">（含完整源码、打包脚本和 v1.0.0 Release，也可在 GitHub 搜索 DandelionFlipClock）</span>'),
        p('• <strong>最新安装包变化</strong>：焕新琥珀金「辰」字翻牌图标；设置顶栏新增「软件介绍」，含开发初衷、学校介绍与内置公益月捐海报（离线可看、点击放大扫码）。<br/>', 'margin-bottom:6px;'),
        darkbox(APK_SHA256),
        img_block(qr_path, '扫码下载与开源二维码'),
        caption('微信内长按识别二维码：左图下载 APK，右图查看 GitHub 源码'),

        h2('05', '一点心得'),
        p('以前一提写安卓 App，光是配 Android Studio 环境、改一堆 XML 去适配老机器，就能把非专业开发者劝退。这次我主要干的事就三件：<strong>说清楚需求、拿真机试、把不对劲的地方截图丢回去让 WorkBuddy 改</strong>。'),
        p('对于学校里这种「需求很小、市面软件又看不上」的小工具场景，AI 编程工具确实能把脑子里的想法，变成手里真能装、真能用的 APK。'),
        p('<span style="color:#16805a;">#WorkBuddy</span>　<span style="color:#16805a;">#AI办公</span>　<span style="color:#16805a;">#旧物改造</span>　<span style="color:#16805a;">#安卓开发</span>　<span style="color:#16805a;">#学校信息化</span>', 'margin-top:24px;font-size:14px;'),
    ])

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>公众号推文预览与一键复制 - 蒲公英翻页时钟</title>
<style>
  body {{ margin:0; background:#eef2f5; font-family:{FONT_STACK}; color:#333; }}
  .toolbar {{ position:sticky; top:0; z-index:99; background:#ffffff; border-bottom:1px solid #dde5ea; padding:14px 20px; box-shadow:0 2px 8px rgba(0,0,0,0.06); }}
  .toolbar-inner {{ max-width:720px; margin:0 auto; }}
  .btn {{ background:#16805a; color:#fff; border:none; border-radius:8px; padding:10px 20px; font-size:15px; font-weight:bold; cursor:pointer; margin-right:10px; }}
  .btn-sub {{ background:#eef6f2; color:#16805a; }}
  #status {{ font-size:13px; color:#16805a; margin-top:8px; line-height:1.5; }}
  .paper {{ max-width:677px; margin:24px auto 60px auto; background:#ffffff; padding:28px 20px; border-radius:10px; box-shadow:0 4px 20px rgba(0,0,0,0.06); }}
  .meta {{ background:#f8fafb; border:1px dashed #b9d6ca; border-radius:8px; padding:12px 14px; font-size:13px; color:#4a655a; margin-bottom:24px; line-height:1.7; }}
</style>
</head>
<body>
<div class="toolbar">
  <div class="toolbar-inner">
    <button class="btn" onclick="copyArticle()">一键复制正文（含排版与图片）</button>
    <button class="btn btn-sub" onclick="selectOnly()">只选中正文（手动 Ctrl+C 用）</button>
    <div id="status">提示：点上方绿色按钮后，去公众号后台正文编辑器里按 Ctrl+V 粘贴即可。若个别图片未自动上传，从「配图」文件夹拖入对应编号图片。</div>
  </div>
</div>
<div class="paper">
  <div class="meta">
    <strong>后台填写信息（这部分不在正文复制范围内）：</strong><br>
    标题：把淘汰的旧平板做成复古翻页时钟：我用 WorkBuddy 写了一个不到 200KB 的安卓 APK<br>
    作者：纪楠<br>
    摘要：学校淘汰的安卓 4.4 旧平板别扔！我用 WorkBuddy 从零做了款无广告翻页时钟：农历干支、NTP 校时、断网回退全都有，安装包不到 200KB，源码和安装包免费自取。<br>
    封面：配图/00-公众号封面图-900x383.jpg（小图可选 00b-分享方形小图-500x500.jpg）<br>
    原文链接：{SHOWCASE_URL}
  </div>
  <section id="wx-article" style="font-family:{FONT_STACK};">
{body}
  </section>
</div>
<script>
function selectOnly() {{
  var node = document.getElementById('wx-article');
  var range = document.createRange();
  range.selectNodeContents(node);
  var sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
}}
function fallbackCopy() {{
  selectOnly();
  var ok = document.execCommand('copy');
  window.getSelection().removeAllRanges();
  return ok;
}}
function copyArticle() {{
  var node = document.getElementById('wx-article');
  var html = '<section>' + node.innerHTML + '</section>';
  var text = node.innerText;
  if (navigator.clipboard && window.ClipboardItem) {{
    navigator.clipboard.write([new ClipboardItem({{
      'text/html': new Blob([html], {{type: 'text/html'}}),
      'text/plain': new Blob([text], {{type: 'text/plain'}})
    }}])).then(function() {{
      document.getElementById('status').innerText = '✅ 已复制富文本正文（含内嵌图片）！现在去公众号后台正文处 Ctrl+V 粘贴。';
    }}).catch(function(e) {{
      var ok = fallbackCopy();
      document.getElementById('status').innerText = ok ? '✅ 已用兼容模式复制正文，去公众号后台 Ctrl+V 粘贴。' : '浏览器限制了自动复制，请点右侧按钮后按 Ctrl+C。';
    }});
  }} else {{
    var ok = fallbackCopy();
    document.getElementById('status').innerText = ok ? '✅ 已复制正文，去公众号后台 Ctrl+V 粘贴。' : '请点右侧按钮后按 Ctrl+C。';
  }}
}}
</script>
</body>
</html>"""
    path = os.path.join(OUT_DIR, "蒲公英翻页时钟-公众号推文（打开点复制）.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path


def main():
    make_covers()
    make_qr_card()
    screens = copy_real_screenshots()
    md = build_article_md(screens)
    # make image paths relative to 公众号推文 root
    md_path = os.path.join(OUT_DIR, "案例投稿文章-公众号终稿.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    html_path = build_html(screens)
    print("HTML:", html_path)
    print("MD:", md_path)
    for fn in sorted(os.listdir(IMG_DIR)):
        print(" IMG:", fn, os.path.getsize(os.path.join(IMG_DIR, fn)))


if __name__ == "__main__":
    main()
