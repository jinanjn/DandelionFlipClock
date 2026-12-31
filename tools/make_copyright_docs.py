# -*- coding: utf-8 -*-
"""
生成软著申请材料中的两份核心 PDF（纯 Python，无需 Office/PIL）：
1) 源程序鉴别材料 PDF（每页 50 行，A4，页眉软件名+版本+页码；超 60 页取前 30 后 30，不足交全部）
2) 用户操作说明书 PDF（A4，封面 + 分章图文说明 + 页眉页码）
"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from make_pdf import PDFDoc, PAGE_W, PAGE_H

OUT_DIR = os.path.join(ROOT, "发布材料", "软著申请材料")
os.makedirs(OUT_DIR, exist_ok=True)

SOFT_NAME = "蒲公英翻页时钟软件"
SOFT_VER = "V1.0"
HOLDER_PLACEHOLDER = "蒲公英中学（请以法人登记证书上的全称填写）"

SRC_FILES = [
    ("app/src/cn/dandelion/flipclock/MainActivity.java", "//"),
    ("app/src/cn/dandelion/flipclock/SettingsDialog.java", "//"),
    ("app/src/cn/dandelion/flipclock/TimeSyncManager.java", "//"),
    ("app/src/cn/dandelion/flipclock/NtpClient.java", "//"),
    ("app/src/cn/dandelion/flipclock/ThemePresets.java", "//"),
    ("app/AndroidManifest.xml", "<!--"),
    ("app/res/values/strings.xml", "<!--"),
    ("app/assets/clock/index.html", "//"),
]


def wrap_line(line, max_cols=96):
    """按显示列宽折行（ASCII 记 1 列，非 ASCII 记 2 列），保留缩进，保证不超出页面右边界。"""
    disp_w = sum(1 if ord(c) < 128 else 2 for c in line)
    if disp_w <= max_cols:
        return [line]
    indent = len(line) - len(line.lstrip(" "))
    pad = " " * min(indent, 20)
    out = []
    cur = ""
    cur_w = 0
    for ch in line:
        cw = 1 if ord(ch) < 128 else 2
        if cur_w + cw > max_cols and cur:
            out.append(cur)
            cur = pad + ch if len(cur) < 1000 else ch
            cur_w = len(cur) + (0 if ch.isascii() else 1)
        else:
            cur += ch
            cur_w += cw
    if cur.strip():
        out.append(cur)
    return out or [""]


def collect_code_lines():
    all_lines = []
    for rel, _ in SRC_FILES:
        p = os.path.join(ROOT, rel)
        raw = open(p, "rb").read().decode("utf-8", "ignore").splitlines()
        nonblank = [l.rstrip() for l in raw if l.strip()]
        all_lines.append("// ---------------- %s ----------------" % rel)
        for l in nonblank:
            all_lines.extend(wrap_line(l))
        all_lines.append("")
    # 末尾多余空行去掉
    while all_lines and not all_lines[-1]:
        all_lines.pop()
    return all_lines, len(all_lines)


def make_source_pdf():
    lines, total_raw = collect_code_lines()
    per_page = 50
    total_pages_all = max(1, math.ceil(len(lines) / float(per_page)))
    if total_pages_all > 60:
        first = lines[:30 * per_page]
        last = lines[-30 * per_page:]
        selected_pages = [first[i:i + per_page] for i in range(0, len(first), per_page)] + \
                         [last[i:i + per_page] for i in range(0, len(last), per_page)]
        mode_desc = "源程序共约 %d 个显示行（去空行后），超过 3000 行，按规范提交前 30 页与后 30 页，共 60 页。" % total_raw
    else:
        selected_pages = [lines[i:i + per_page] for i in range(0, len(lines), per_page)]
        mode_desc = "源程序共约 %d 个显示行（去空行并折行后），不足 3000 行，按规范提交全部源程序，共 %d 页，每页 50 行。" % (total_raw, total_pages_all)

    doc = PDFDoc()
    n_pages = len(selected_pages)
    for idx, page_lines in enumerate(selected_pages, start=1):
        doc.new_page()
        # 页眉
        doc.text(48, 42, "%s %s 源程序鉴别材料" % (SOFT_NAME, SOFT_VER), size=10, color=(0.15, 0.15, 0.15))
        pg_label = "第 %d 页 / 共 %d 页" % (idx, n_pages)
        doc.text(450, 42, pg_label, size=10, color=(0.15, 0.15, 0.15))
        doc.line(48, 50, PAGE_W - 48, 50, width=0.6, color=(0.5, 0.5, 0.5))
        # 正文：严格每页 50 行（最后一页不足 50 行按实际行数）
        y0 = 76
        dy = 14.0
        for li, l in enumerate(page_lines):
            doc.text(48, y0 + li * dy, l, size=8.5, color=(0, 0, 0))
        # 页脚
        doc.line(48, PAGE_H - 52, PAGE_W - 48, PAGE_H - 52, width=0.5, color=(0.6, 0.6, 0.6))
        doc.text(48, PAGE_H - 34, "著作权人：%s" % HOLDER_PLACEHOLDER, size=8.5, color=(0.35, 0.35, 0.35))
        doc.text(465, PAGE_H - 34, "第 %d 页" % idx, size=9, color=(0.35, 0.35, 0.35))

    pdf_path = os.path.join(OUT_DIR, "蒲公英翻页时钟V1.0-源程序鉴别材料.pdf")
    doc.save(pdf_path)
    txt_path = os.path.join(OUT_DIR, "源程序清单-备查.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(mode_desc)
    return pdf_path, mode_desc, len(lines)


class ManualWriter:
    def __init__(self):
        self.doc = PDFDoc()
        self.page_no = 0

    def new_page(self, title=None, cover=False):
        self.doc.new_page()
        self.page_no += 1
        if not cover:
            self.doc.text(48, 40, "蒲公英翻页时钟软件 V1.0 用户操作说明书", size=9.5, color=(0.3, 0.3, 0.3))
            self.doc.line(48, 50, PAGE_W - 48, 50, width=0.6, color=(0.6, 0.6, 0.6))
            self.doc.line(48, PAGE_H - 50, PAGE_W - 48, PAGE_H - 50, width=0.5, color=(0.6, 0.6, 0.6))
            self.doc.text(265, PAGE_H - 32, "- %d -" % self.page_no, size=9, color=(0.35, 0.35, 0.35))
        self.y = 76
        if title:
            self.h1(title)

    def ensure_space(self, needed):
        if self.y + needed > PAGE_H - 66:
            self.new_page()

    def h1(self, s):
        self.ensure_space(40)
        self.doc.text(48, self.y, s, size=15, color=(0.05, 0.22, 0.42))
        self.y += 12
        self.doc.line(48, self.y, PAGE_W - 48, self.y, width=0.8, color=(0.2, 0.45, 0.7))
        self.y += 20

    def h2(self, s):
        self.ensure_space(32)
        self.doc.text(48, self.y, s, size=11.5, color=(0.08, 0.3, 0.5))
        self.y += 22

    def para(self, s, indent=0, size=10):
        # 简单按宽度估算换行
        max_w = PAGE_W - 96 - indent
        lines = []
        cur = ""
        cur_w = 0
        for ch in s:
            w = size if ord(ch) >= 128 else size * 0.56
            if cur and cur_w + w > max_w:
                lines.append(cur)
                cur = ch
                cur_w = w
            else:
                cur += ch
                cur_w += w
        if cur:
            lines.append(cur)
        self.ensure_space(len(lines) * 16 + 8)
        for ln in lines:
            self.doc.text(48 + indent, self.y, ln, size=size)
            self.y += 16.5
        self.y += 4

    def bullet(self, s):
        self.para("• " + s, indent=10, size=10)

    def figure(self, img_path, caption, max_h=275):
        max_w = PAGE_W - 110
        from pull_shot import read_png_rgb
        w, h, _ = read_png_rgb(img_path)
        scale = min(max_w / float(w), max_h / float(h))
        dh = h * scale
        self.ensure_space(dh + 38)
        drawn_h = self.doc.image(img_path, 48 + (max_w - w * scale) / 2, self.y, max_w, max_h)
        self.y += drawn_h + 14
        cw_est = sum(9.0 if ord(c) >= 128 else 5.0 for c in caption)
        self.doc.text(48 + max(0, (max_w - cw_est) / 2), self.y, caption, size=9, color=(0.35, 0.35, 0.35))
        self.y += 20

    def save(self, path):
        self.doc.save(path)


def make_manual_pdf():
    mw = ManualWriter()
    doc = mw.doc

    # 封面
    mw.new_page(cover=True)
    doc.rect_fill(0, 0, PAGE_W, PAGE_H, (0.96, 0.98, 1.0))
    doc.rect_fill(0, 0, PAGE_W, 210, (0.06, 0.14, 0.26))
    doc.text(66, 112, "蒲公英翻页时钟软件", size=30, color=(1, 1, 1))
    doc.text(66, 156, "V1.0 用户操作说明书", size=20, color=(0.65, 0.85, 1.0))
    doc.text(66, 190, "Dandelion Flip Clock · User Manual", size=11, color=(0.7, 0.8, 0.9))

    cover_items = [
        ("软件全称", "蒲公英翻页时钟软件"),
        ("软件简称", "蒲公英翻页时钟"),
        ("版本号", "V1.0（Android 安装包版本 1.0.0，versionCode 1）"),
        ("应用包名", "cn.dandelion.flipclock"),
        ("适用系统", "Android 4.4（API 19）及以上系统"),
        ("编制单位", "蒲公英中学（DandelionSchool）"),
        ("完成日期", "2026 年 12 月"),
    ]
    yy = 275
    for k, v in cover_items:
        doc.text(76, yy, k, size=12, color=(0.25, 0.3, 0.38))
        doc.text(165, yy, v, size=12, color=(0, 0, 0))
        doc.line(76, yy + 8, PAGE_W - 76, yy + 8, width=0.4, color=(0.8, 0.85, 0.9))
        yy += 42
    doc.text(76, yy + 36, "说明：本手册随蒲公英翻页时钟 V1.0 配套编写，界面截图均取自实测画面。",
             size=9.5, color=(0.4, 0.4, 0.4))

    S = os.path.join(ROOT, "outputs", "screenshots")

    # 第1章
    mw.new_page("1  软件概述")
    mw.h2("1.1  软件用途")
    mw.para("蒲公英翻页时钟是一款运行于安卓手机与平板电脑上的横屏电子时钟软件，适用于教室、自习室、办公桌面、会议室与家庭场景。软件以复古翻牌动画展示时、分，并提供公历、星期、农历、干支与二十四节气信息。")
    mw.h2("1.2  运行环境")
    mw.bullet("操作系统：Android 4.4（API 19）及以上，兼容 Android 5.x / 6 / 7 / 8 / 9 / 10 / 11 / 12 / 13 / 14 / 15 / 16。")
    mw.bullet("屏幕要求：横屏使用（软件锁定 sensorLandscape，支持正向与反向横放）。")
    mw.bullet("网络环境：可选。使用 NTP 网络校时功能时需网络允许 UDP 出站端口 123（或自定义端口）；不联网时可作为普通时钟使用。")
    mw.bullet("其它要求：不依赖 Google Play 服务（GMS），无需 Root，无需设备管理员权限。")
    mw.h2("1.3  主要功能一览")
    for t in [
        "翻页时钟显示：双位时与分独立翻页卡片，支持老内核 WebView 自动降级为流畅 2D 翻牌。",
        "历法信息：农历日期、年/月/日干支、地支时辰与二十四节气（农历 1900–2100 年查表，节气时刻表 2020–2050 年）。",
        "SNTP/NTP 网络校时：内置标准 48 字节 SNTP 客户端，支持多 IP 采样、最小网络延迟优选与偏差补偿显示。",
        "离线回退与自动恢复：断网或校时失败时自动回退本机系统时间并给出「未校准」提示，按 30 秒→1 分钟→5 分钟退避重试，网络恢复后自动校准。",
        "外观与显示定制：6 套配色主题、跟随系统或固定北京时间时区、12/24 小时制切换（12h 显示上午/下午）、屏幕常亮开关。",
        "隐私安全：仅申请网络权限，不含广告、统计或推送组件，不收集任何个人信息。",
    ]:
        mw.bullet(t)
    mw.figure(os.path.join(S, "01-默认主题横屏-安卓7.0.png"), "图 1-1  默认「冰蓝冷光」主题主界面（1280×800 横屏）", max_h=240)

    # 第2章
    mw.new_page("2  安装、启动与卸载")
    mw.h2("2.1  安装包信息")
    mw.para("安装包文件名：DandelionFlipClock-v1.0.0-android4.4plus.apk，大小约 169 KB（173146 字节），已使用正式发布密钥进行 v1+v2+v3 签名。安装包 SHA-256 校验值为：")
    import hashlib as _hl
    _apk = os.path.join(ROOT, "outputs", "DandelionFlipClock-v1.0.0-android4.4plus.apk")
    _sha = _hl.sha256(open(_apk, "rb").read()).hexdigest() if os.path.exists(_apk) else "见随包 SHA256SUMS.txt"
    mw.para(_sha, indent=12, size=8.5)
    mw.h2("2.2  安装步骤")
    for i, t in enumerate([
        "将 APK 安装包通过 U 盘、数据线或网络发送到目标安卓设备。",
        "在设备文件管理器中点击该 APK 文件。若系统提示「禁止安装未知来源应用」，按提示允许本次安装（不同安卓版本措辞略有差异）。",
        "点击「安装」，完成后点击「打开」即可进入翻页时钟主界面；也可在桌面或应用列表点击「蒲公英翻页时钟」图标启动。",
    ], 1):
        mw.bullet("步骤 %d：%s" % (i, t))
    mw.h2("2.3  退出与卸载")
    mw.bullet("退出到后台/桌面：在主界面直接按设备「返回（Back）」键；部分全屏定制系统若屏蔽返回手势，可在设置页底部点击红色「退出时钟应用」按钮。")
    mw.bullet("本软件不是系统桌面（Launcher）、不具备设备管理员（DeviceAdmin）权限、不进行屏幕固定或锁机，可通过系统「设置 → 应用管理 → 蒲公英翻页时钟 → 卸载」直接卸载。")
    mw.bullet("卸载后系统会自动清除本软件保存在本机的全部配置数据（NTP 地址、主题、时区等偏好设置）。")

    # 第3章
    mw.new_page("3  主界面与状态标识说明")
    mw.h2("3.1  主界面区域说明")
    mw.bullet("中央翻牌区：大号数字显示当前小时与分钟，冒号分隔；开启 12 小时制时数字按 1–12 显示。")
    mw.bullet("顶部信息区：显示星期信息；开启 12 小时制后会在星期旁显示「上午」或「下午」字样。")
    mw.bullet("公历与农历信息区：显示公历日期、农历月日、干支纪年/月/日、地支时辰与当前节气信息。农历、干支、节气与节日始终以北京时间（UTC+8）为基准计算。")
    mw.bullet("底部状态栏：显示当前校时来源与同步状态（例如「NTP 校时 已同步」及上次同步时刻，或「NTP 校时已关闭」）。")
    mw.bullet("右上角「未校准」角标：当开启 NTP 但当前尚未成功同步到可靠网络时间时，显示橙色「未校准」角标提醒用户当前画面使用本机系统时间。角标不弹窗、不遮挡主时钟。")
    mw.figure(os.path.join(S, "05-校时失败回退与未校准角标.png"), "图 3-1  NTP 请求失败时的主界面：右上角出现「未校准」角标，底部显示原因", max_h=250)

    # 第4章
    mw.new_page("4  设置入口与设置面板")
    mw.h2("4.1  打开设置的两种方式")
    mw.bullet("方式一（点齿轮）：轻点屏幕任意位置，右上角会浮现齿轮图标（约 4 秒无操作后自动隐藏；软件刚启动时齿轮显示约 7 秒），点击该齿轮即可打开设置。")
    mw.bullet("方式二（长按屏幕）：在屏幕任意位置长按约 0.6 秒，直接打开设置面板。")
    mw.h2("4.2  设置面板布局与操作约定")
    mw.para("设置面板为原生高对比深色窗口，分为左右两栏：左栏为「NTP 网络校时」设置，右栏为「外观与屏幕」设置及下方「软件介绍」「隐私与版权说明」和「退出时钟应用」；面板顶栏右侧另设青色「软件介绍」快捷按钮，点击后右栏自动滚动至软件介绍板块。屏幕较小时可上下滑动查看下方选项。")
    mw.bullet("打开设置时不会自动聚焦输入框，也不会自动弹出软键盘，避免遮挡设置项。")
    mw.bullet("点击面板右上角蓝色「完成并返回时钟」按钮关闭并返回时钟；若当前输入了非法服务器地址，系统会提示错误且不关闭面板，修正或点选快捷服务器后方可返回。")
    mw.bullet("按系统返回键（Back）：若设置面板正在显示，优先关闭设置面板返回时钟；若已在时钟主界面，则退出应用。")
    mw.bullet("所有设置项修改后立即保存到本机私有存储，重启应用或重启设备后仍然保留。")
    mw.figure(os.path.join(ROOT, "work", "shots_usb", "usb_sm108_02_settings_open.png"),
              "图 4-1  Android 4.4 真平板上的原生设置面板（含已校准状态与开关控件）", max_h=245)
    mw.h2("4.3  软件介绍（开发初衷、蒲公英中学与公益月捐）")
    mw.para("点击设置面板顶栏「软件介绍」按钮（或向下滚动右栏），即可打开「软件介绍 · 开发初衷与蒲公英中学」板块。板块首先介绍软件的开发初衷：将学校淘汰的旧安卓平板重新利用，把原时钟模块从底座系统中剥离重写成独立纯净的时钟应用，以大字翻牌、NTP 校时与农历干支十二时辰满足教室与桌面场景。")
    mw.para("软件介绍内完整展示学校简介：蒲公英中学建于2005年8月，是北京市第一所民办非营利性的、公益性的，专门为农民工子女创办的初级中学。学校是在政府和社会力量的共同努力中诞生和成长，致力于教育公平与优质教育手拉手的探索，为国家更加美好的明天尽一份力量。")
    mw.para("学校简介下方内置了公益月捐宣传海报（随安装包打包在本地 drawable 资源中，不联网也能查看）。点击海报可打开全屏大图查看模式，底部显示操作提示，方便用户用另一部手机的微信「扫一扫」识别图中月捐太阳码了解详情；点击屏幕任意位置或返回键即可关闭大图。")
    mw.figure(os.path.join(ROOT, "outputs", "screenshots", "08-软件介绍-公益月捐海报.png"),
              "图 4-2  Android 4.4 真平板「软件介绍」板块中的内置公益月捐海报实拍", max_h=245)

    # 第5章
    mw.new_page("5  NTP 网络校时设置")
    mw.h2("5.1  开关与服务器配置")
    mw.bullet("启用 NTP 自动校时：默认开启（翠绿圆钮在右侧）。关闭后应用完全使用设备系统时间显示，不发起任何网络请求，底部提示校时已关闭，也不显示未校准角标。")
    mw.bullet("NTP 服务器与端口：默认服务器为 ntp.cnnic.cn（国家授时中心 NTP 服务），端口 123。支持输入合法域名或 IPv4/IPv6 地址。")
    mw.bullet("常用服务器快捷按钮：内置「国家授时」「阿里云」「腾讯云」「Pool」四个按钮。点击按钮会自动填入对应服务器地址、保存配置并立即发起一次网络同步。")
    mw.bullet("地址合法性校验：服务器地址长度限制在 100 字符内，仅允许网络地址合法字符。输入如 file:// 等非法内容点击「立即同步」或「完成并返回时钟」时会弹出提示并被拦截，不会保存错误配置。")
    mw.h2("5.2  同步状态面板字段说明")
    mw.bullet("当前状态：绿色圆点「已校准（NTP 对时生效）」或橙色未校准状态提示。")
    mw.bullet("最近结果：显示最近一次校时成功（含偏差毫秒数与网络往返延迟毫秒数）或失败原因（如域名解析失败、请求超时等）。")
    mw.bullet("上次成功同步：最近一次成功获取 NTP 时间的日期与时刻。")
    mw.bullet("当前时间偏差补偿：网络时间相对本机系统时间的偏移量（单位毫秒，负值表示本机系统时间偏快，校时后画面已按偏移量修正）。")
    mw.h2("5.3  自动同步策略与断网恢复")
    mw.para("软件在启动时异步同步一次，之后每 6 小时自动同步一次；手动点击「立即同步」、修改服务器/端口或重新开启 NTP 开关时也会立即同步。单次同步会对域名解析出的 IP 逐一尝试并采集多个样本（默认 3 个样本），取网络往返延迟最小的一次结果计算补偿值。同步失败不会弹窗打扰，按 30 秒→1 分钟→5 分钟（封顶 5 分钟）的间隔后台自动重试，网络恢复后可自动校准。")
    mw.bullet("注意：NTP 使用 UDP 123 端口（或自定义端口），普通 HTTP 代理无法承载 UDP NTP 报文；若局域网或防火墙禁用了 UDP 123，请放行或更换可用 NTP 地址与端口。")

    # 第6章
    mw.new_page("6  外观、时区与屏幕显示设置")
    mw.h2("6.1  主题配色（6 套预设）")
    mw.para("在设置面板右侧「主题配色」区域点击单选圆钮即可立即更换并自动记住主题：冰蓝冷光（默认）、纯白冷光、暖橙复古、荧光绿终端、红字夜光、青碧湖光。选择后返回主界面即呈现所选配色与翻牌质感。")
    mw.figure(os.path.join(S, "04-暖橙复古主题+12小时制.png"), "图 6-1  「暖橙复古」主题配合 12 小时制显示效果", max_h=235)
    mw.h2("6.2  显示时区")
    mw.bullet("跟随系统时区：时钟时间、公历日期和星期按设备当前系统时区显示。")
    mw.bullet("中国标准时间 Asia/Shanghai（UTC+8）：无论设备系统时区设在哪里，时钟均固定按中国标准时间显示。")
    mw.bullet("重要规则：无论选择哪种时区，农历日期、节气与干支始终以北京时间（UTC+8）计算，跨时区时也不会出现农历日期差一天的偏差。")
    mw.h2("6.3  12 小时制与屏幕常亮")
    mw.bullet("12 小时制显示（顶部标注上午/下午）：开启后主时钟数字按 1–12 显示，并在顶部标注上午或下午；默认关闭（24 小时制）。")
    mw.bullet("保持屏幕常亮（仅时钟在前台时生效）：默认开启。当本软件处于前台显示时保持屏幕点亮；切到后台或退出后自动释放常亮标志，不在后台耗电保活。")
    mw.para("注意：如果同一台设备上安装了其他带有「设备管理员 force-lock（强制锁屏）」权限的管控软件，且对方执行了定时锁屏或 lockNow()，其系统级锁屏优先级高于普通应用的屏幕常亮设置。本软件不会尝试绕过系统安全锁屏。")

    # 第7章
    mw.new_page("7  屏幕比例适配与兼容性")
    mw.h2("7.1  横屏分辨率适配")
    mw.para("软件针对横屏电子钟场景设计，翻牌卡片与文字大小随屏幕宽高比例自适应缩放，在常见横屏分辨率下均完整显示、无裁切或重叠。")
    mw.bullet("宽屏比例：854×534、1024×600、1280×800、1920×1080 等。")
    mw.bullet("宽屏/平板比例：1600×1200（4:3）、2560×1600（16:10）等。")
    mw.h2("7.2  老旧安卓设备兼容")
    mw.para("针对 Android 4.4–5.1 内置的老版本 WebView（Chromium 30–39 内核），软件页面全部采用 ES5 脚本语法与兼容 CSS 布局，并在检测到 Chrome 45 以下内核时自动将 3D 翻牌动画降级为 2D 翻牌动画，保证老平板长时间稳定运行不白屏。")
    mw.figure(os.path.join(S, "06-4比3横屏适配-1600x1200.png"), "图 7-1  4:3 屏幕（1600×1200）横屏显示效果", max_h=265)

    # 第8章
    mw.new_page("8  权限、隐私保护与开源许可")
    mw.h2("8.1  权限声明")
    mw.para("本软件在 AndroidManifest.xml 中仅声明一项权限：android.permission.INTERNET（访问网络），且仅用于向用户选定或默认的 NTP 服务器发送时间同步请求。")
    mw.para("本软件不申请、不使用以下权限：通讯录、短信、电话状态、相机、麦克风、精确定位/粗略定位、外部存储读写、悬浮窗、无障碍辅助服务、设备管理员、默认桌面等。")
    mw.h2("8.2  个人信息处理原则")
    mw.bullet("不收集、不存储、不上传、不分享任何个人身份信息。")
    mw.bullet("不含广告 SDK、统计分析 SDK、推送 SDK、崩溃上报 SDK 等第三方追踪组件，不读取 IMEI、Android ID、MAC 地址等设备标识符。")
    mw.bullet("时钟界面运行在内置隔离沙箱中，页面发起的外部 http/https 网络请求会被原生层统一拦截，页面本身不产生任何外部数据连接。")
    mw.bullet("所有偏好配置仅写入设备本机的应用私有 SharedPreferences 文件，卸载软件即被系统清除。")
    mw.h2("8.3  开源组件与版权说明")
    mw.para("农历与节气离线数据由开源项目 lunar-python（作者 6tail，采用 MIT License 开源许可）生成。本软件仅使用离线查表数据与自研读取逻辑，未内置 Python 解释器。完整的 MIT 许可全文已随软件打包在 assets/clock/THIRD_PARTY_NOTICES.txt 文件中，并可在设置面板的「隐私与版权说明」中查看。")
    mw.para("软件版权说明：蒲公英翻页时钟源于蒲公英中学（DandelionSchool）自研系统时钟模块的独立重写版本。蒲公英中学建于 2005 年 8 月，是一所民办非营利性、公益性学校。")

    # 第9章
    mw.new_page("9  常见问题解答（FAQ）")
    faqs = [
        ("Q1：屏幕右上角出现橙色「未校准」角标是什么意思？",
         "A1：表示开启了 NTP 校时但最近一次同步尚未成功，此时时钟显示的是设备本机系统时间。常见原因是未连接 Wi-Fi/移动网络、域名解析失败、UDP 123 端口被网络限制或服务器暂时无响应。可进入设置点击「立即同步」查看具体失败原因，或更换「阿里云」等快捷服务器。"),
        ("Q2：轻点屏幕找不到齿轮按钮怎么办？",
         "A2：在主界面轻点一下，齿轮会在右上角浮现并保持数秒；也可直接在屏幕任意位置长按约 0.6 秒打开设置。"),
        ("Q3：换了 NTP 服务器后没有立刻生效？",
         "A3：修改服务器或端口后点击「完成并返回时钟」或「立即同步」都会保存新地址并立即发起同步。点「完成并返回时钟」后稍候几秒即可在底部状态栏看到更新后的同步结果。"),
        ("Q4：设备放在国外，时钟显示当地时间，农历却是今天的，正常吗？",
         "A4：这是软件刻意设计的规则。时钟、星期与公历日期跟随所选时区显示，而农历、节气、干支按传统惯例固定按北京时间计算，避免跨时区引起的农历归属日偏差。"),
        ("Q5：开启了屏幕常亮，为什么晚上还是熄屏了？",
         "A5：请先检查系统自身的「休眠/屏幕超时」设置，并确认是否有其他管控类应用拥有设备管理员权限并执行了定时强制锁屏。本软件常亮功能在自身位于前台且无其它系统级锁屏干预时有效。"),
        ("Q6：NTP 校时会修改手机/平板系统时间吗？",
         "A6：不会。普通无 Root 安卓应用无权直接修改系统时钟。本软件采用「偏差补偿」方式，在主时钟显示值上叠加计算出的时间偏移量，因此只改变时钟软件自身的显示，不影响系统设置里的时间。"),
        ("Q7：完全断网时可以用吗？",
         "A7：可以。关闭「启用 NTP 自动校时」或处于断网环境时，软件照常显示时钟与农历历法（时间准确度取决于设备本机时钟是否准确），所有界面与设置功能均可正常使用。"),
        ("Q8：如何彻底关闭声音或广告？",
         "A8：本软件本身无音效设计，也不含任何广告内容，无需额外设置。"),
    ]
    for q, a in faqs:
        mw.h2(q)
        mw.para(a)

    pdf_path = os.path.join(OUT_DIR, "蒲公英翻页时钟V1.0-用户操作说明书.pdf")
    mw.save(pdf_path)
    print("manual pages =", mw.page_no, "->", pdf_path)
    return pdf_path


if __name__ == "__main__":
    make_source_pdf()
    make_manual_pdf()
