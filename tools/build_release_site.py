# -*- coding: utf-8 -*-
"""
生成可直接上传到任意静态托管（OSS/COS/宝塔/GitHub Pages/网盘静态页）的发布材料：
1) 官网落地页：index.html、privacy.html、terms.html、icon-192.png、screenshots/（纯英文文件名）、内置正式 APK
2) 商店截图精选目录：发布材料/商店截图/
3) 独立网页版隐私政策/用户协议 HTML
"""
import html
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, "发布材料")
SITE = os.path.join(PUB, "官网落地页")
SS_STORE = os.path.join(PUB, "商店截图")
os.makedirs(os.path.join(SITE, "screenshots"), exist_ok=True)
os.makedirs(SS_STORE, exist_ok=True)


def inline_fmt(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return s


def md_to_html(md_text):
    lines = md_text.splitlines()
    out = []
    in_ul = in_ol = in_table = False

    def close_lists():
        nonlocal in_ul, in_ol, in_table
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False
        if in_table:
            out.append("</table>")
            in_table = False

    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln.strip() or ln.strip() == "---":
            close_lists()
            i += 1
            continue
        if ln.startswith("|"):
            if not in_table:
                close_lists()
                out.append("<table>")
                in_table = True
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if all(re.match(r"^:?-+:?$", c) for c in cells):
                i += 1
                continue
            tag = "th" if out[-1] == "<table>" else "td"
            out.append("<tr>" + "".join("<%s>%s</%s>" % (tag, inline_fmt(c), tag) for c in cells) + "</tr>")
            i += 1
            continue
        close_lists()
        if ln.startswith("### "):
            out.append("<h3>%s</h3>" % inline_fmt(ln[4:]))
        elif ln.startswith("## "):
            out.append("<h2>%s</h2>" % inline_fmt(ln[3:]))
        elif ln.startswith("# "):
            out.append("<h1>%s</h1>" % inline_fmt(ln[2:]))
        elif ln.startswith("> "):
            out.append("<blockquote>%s</blockquote>" % inline_fmt(ln[2:]))
        elif re.match(r"^\d+\.\s", ln):
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append("<li>%s</li>" % inline_fmt(re.sub(r"^\d+\.\s+", "", ln)))
        elif ln.lstrip().startswith("- ") or ln.lstrip().startswith("- ["):
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            item = re.sub(r"^\s*-\s*", "", ln)
            out.append("<li>%s</li>" % inline_fmt(item))
        else:
            out.append("<p>%s</p>" % inline_fmt(ln))
        i += 1
    close_lists()
    return "\n".join(out)


CSS_DOC = """
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f7fa;color:#1f2d3d;line-height:1.75;margin:0;padding:0}
.bar{background:#0e1622;color:#fff;padding:16px 24px;font-size:15px}
.bar a{color:#8fd3ff;text-decoration:none}
.wrap{max-width:860px;margin:28px auto;padding:32px 40px;background:#fff;border-radius:12px;box-shadow:0 2px 14px rgba(20,40,70,.06)}
h1{font-size:26px;color:#0e2a47;border-bottom:2px solid #e6eef8;padding-bottom:12px}
h2{font-size:20px;color:#0e2a47;margin-top:30px}
h3{font-size:16px;color:#1a3a5c}
blockquote{background:#f0f6fc;border-left:4px solid #3a86d8;margin:16px 0;padding:10px 16px;color:#335}
table{width:100%;border-collapse:collapse;margin:14px 0;font-size:14px}
th,td{border:1px solid #dde6f0;padding:8px 10px;text-align:left;vertical-align:top}
th{background:#f0f5fb}
code{background:#eef2f7;padding:2px 5px;border-radius:4px;font-family:Consolas,Menlo,monospace;font-size:90%;word-break:break-all}
@media(max-width:640px){.wrap{margin:12px;padding:20px 16px}table{font-size:12px}}
"""


def write_doc_pages():
    priv_md = open(os.path.join(ROOT, "隐私政策.md"), "r", encoding="utf-8").read()
    terms_md = open(os.path.join(PUB, "02-用户协议.md"), "r", encoding="utf-8").read()

    def doc_page(title, body_html):
        return (
            "<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>%s - 蒲公英翻页时钟</title><style>%s</style></head><body>"
            "<div class=\"bar\"><a href=\"index.html\">← 返回蒲公英翻页时钟首页</a></div>"
            "<div class=\"wrap\">%s</div></body></html>"
        ) % (title, CSS_DOC, body_html)

    for name, content in [("privacy.html", doc_page("隐私政策", md_to_html(priv_md))),
                          ("terms.html", doc_page("用户服务协议", md_to_html(terms_md)))]:
        for base in [SITE, PUB]:
            target = os.path.join(base, name) if base == SITE else os.path.join(base, name.replace(".html", "-独立版.html"))
            open(target, "w", encoding="utf-8").write(content)
            print("wrote", target)


def copy_shots():
    sdir = os.path.join(ROOT, "outputs", "screenshots")
    # 商店精选 5 张（横屏清晰代表性）
    picks = [
        ("01-默认主题横屏-安卓7.0.png", "01-默认主题横屏.png", "01-default.png"),
        ("02-原生设置界面-新开关.png", "02-原生设置面板.png", "02-settings.png"),
        ("04-暖橙复古主题+12小时制.png", "03-暖橙复古主题与12小时制.png", "03-orange-12h.png"),
        ("05-校时失败回退与未校准角标.png", "04-未校准角标与离线回退.png", "04-uncalibrated.png"),
        ("06-4比3横屏适配-1600x1200.png", "05-4比3横屏自适应.png", "05-4x3-layout.png"),
    ]
    for src, cn_name, en_name in picks:
        sp = os.path.join(sdir, src)
        if os.path.exists(sp):
            shutil.copy2(sp, os.path.join(SS_STORE, cn_name))
            shutil.copy2(sp, os.path.join(SITE, "screenshots", en_name))
            print("copied shot", cn_name)
        else:
            print("MISSING shot", sp)


INDEX_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>蒲公英翻页时钟 - 纯净无广告的 NTP 校时横屏电子钟</title>
<meta name="description" content="蒲公英翻页时钟：支持 NTP 精准校时、农历节气干支、6 套配色的横屏翻页时钟，兼容 Android 4.4 以上新老平板与手机，零广告零权限滥用。">
<link rel="icon" href="icon-192.png">
<style>
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;color:#1f2d3d;background:#f5f8fc;line-height:1.7}
.hero{background:linear-gradient(150deg,#0a1220 0%,#10263f 60%,#163c5c 100%);color:#fff;padding:72px 24px 64px;text-align:center}
.hero img{width:108px;height:108px;border-radius:24px;box-shadow:0 12px 32px rgba(0,0,0,.35)}
.hero h1{font-size:38px;margin:22px 0 10px;letter-spacing:2px}
.hero .slogan{font-size:18px;color:#9ad7ff;margin:0 0 10px}
.hero .sub{max-width:680px;margin:0 auto 32px;color:#c4d7ec;font-size:15px}
.btn{display:inline-block;padding:14px 34px;border-radius:10px;font-size:17px;font-weight:600;text-decoration:none;margin:6px 8px}
.btn-primary{background:#22c08a;color:#fff;box-shadow:0 8px 24px rgba(34,192,138,.35)}
.btn-primary:hover{background:#1baa79}
.btn-ghost{background:rgba(255,255,255,.1);color:#e8f4ff;border:1px solid rgba(255,255,255,.25)}
.badges{margin-top:26px;font-size:13px;color:#a9c3de}
.badges span{display:inline-block;margin:4px 10px;padding:4px 12px;border-radius:20px;background:rgba(255,255,255,.08)}
section{max-width:1080px;margin:0 auto;padding:56px 24px}
h2.sec-title{text-align:center;font-size:28px;margin:0 0 36px;color:#0e2a47}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:22px}
.card{background:#fff;border-radius:14px;padding:26px;box-shadow:0 4px 20px rgba(20,40,70,.06)}
.card h3{margin:0 0 10px;color:#0e2a47;font-size:19px}
.card p{margin:0;color:#4a5c70;font-size:14.5px}
.shot-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:20px}
.shot-grid img{width:100%;border-radius:10px;box-shadow:0 6px 20px rgba(10,30,60,.12);background:#000}
.shot-cap{text-align:center;font-size:13px;color:#5b6f85;margin-top:8px}
.spec-box{background:#fff;border-radius:12px;padding:24px 28px;font-size:14px;color:#3a4d61;overflow-x:auto}
.spec-box code{background:#eef3f8;padding:2px 6px;border-radius:4px;color:#0e3a66;font-family:Consolas,monospace;word-break:break-all}
.faq-item{background:#fff;border-radius:10px;padding:16px 20px;margin-bottom:12px}
.faq-item strong{color:#0e2a47}
.faq-item p{margin:6px 0 0;color:#4f6175;font-size:14.5px}
footer{background:#0e1622;color:#9db3cb;text-align:center;padding:30px 20px;font-size:13px}
footer a{color:#7ec9ff;text-decoration:none;margin:0 10px}
.school-sec{background:linear-gradient(145deg,#eefbf5 0%,#f6fbef 100%);border-top:1px solid #cdeee0}
.school-card-inner{max-width:1080px;margin:0 auto}
.school-tag{display:inline-block;font-size:13px;color:#15805c;background:#dff7ec;border:1px solid #a7e8ce;border-radius:20px;padding:3px 14px;margin-bottom:12px;font-weight:600}
.school-text{font-size:17px;line-height:1.9;color:#1e3348;margin:0 0 18px;text-align:justify}
.origin-title{font-size:16px;font-weight:700;color:#0e5c43;margin:18px 0 8px}
.origin-text{font-size:15px;line-height:1.85;color:#3d5266;background:rgba(255,255,255,.85);border-left:4px solid #22c08a;border-radius:0 10px 10px 0;padding:14px 18px;margin-bottom:24px}
.poster-box{text-align:center;margin:0 auto}
.poster-box img{width:100%;max-width:700px;border-radius:14px;box-shadow:0 8px 28px rgba(14,80,60,.14);cursor:zoom-in;background:#0b1018}
.poster-cap{text-align:center;font-size:13.5px;color:#4b6475;margin-top:10px}
.app-about-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:18px;margin-top:26px}
.app-about-grid img{width:100%;border-radius:10px;box-shadow:0 4px 14px rgba(10,40,60,.10);cursor:zoom-in;background:#0b1018}
#lb{display:none;position:fixed;inset:0;background:rgba(0,0,0,.88);z-index:9999;align-items:center;justify-content:center;padding:24px;cursor:zoom-out}
#lb img{max-width:96%;max-height:92%;border-radius:8px}
</style>
</head>
<body>
<div class="hero">
  <img src="icon-192.png" alt="蒲公英翻页时钟图标">
  <h1>蒲公英翻页时钟</h1>
  <p class="slogan">把时间，翻成看得见的风景。</p>
  <p class="sub">经典翻牌动画 · NTP 精准网络校时 · 农历节气干支 · 6 套配色主题<br>兼容 Android 4.4 至最新系统，让家里闲置的老平板也能派上用场。</p>
  <div>
    <a class="btn btn-primary" href="DandelionFlipClock-v1.0.0-android4.4plus.apk" download>立即下载 APK（v1.0.0）</a>
    <a class="btn btn-ghost" href="#guide">安装与使用说明</a>
  </div>
  <div class="badges">
    <span>免费无内购</span><span>0 广告 0 推送</span><span>仅申请联网权限</span><span>Android 4.4+</span><span>体积约 {size_kb} KB</span>
  </div>
</div>

<section>
  <h2 class="sec-title">为什么选择蒲公英翻页时钟</h2>
  <div class="grid">
    <div class="card"><h3>经典翻牌质感</h3><p>双位时、分独立翻页卡片，机械翻牌动画自然流畅；老内核平板自动切换兼容渲染引擎，运行稳定不白屏。</p></div>
    <div class="card"><h3>精准 NTP 校时</h3><p>内置标准 SNTP 校时引擎，默认国家授时服务器，一键切换阿里云、腾讯云、Pool 或自定义 NTP 地址。多次采样优选最小网络延迟。</p></div>
    <div class="card"><h3>断网自动恢复</h3><p>无网络时回退系统时间并给出不打扰的「未校准」小角标；按 30s / 1m / 5m 阶梯退避后台重试，网络恢复后自动校准回来。</p></div>
    <div class="card"><h3>农历节气干支</h3><p>同时展示公历、农历、年/月/日干支与十二时辰、二十四节气。即使切换时区，农历节气也始终遵循北京时间计算。</p></div>
    <div class="card"><h3>6 套主题随心换</h3><p>冰蓝冷光、纯白冷光、暖橙复古、荧光绿终端、红字夜光、青碧湖光。支持 12/24 小时制、上午下午标注和前台屏幕常亮。</p></div>
    <div class="card"><h3>隐私极简纯净</h3><p>只申请 1 个网络权限，不读取任何设备标识，不含广告和统计 SDK，无需注册登录。安装包仅约 {size_kb} KB 的小巧体积。</p></div>
  </div>
</section>

<section>
  <h2 class="sec-title">界面实拍</h2>
  <div class="shot-grid">
    <div><img src="screenshots/01-default.png" alt="默认主题主界面"><div class="shot-cap">冰蓝冷光默认主题 · 农历干支一目了然</div></div>
    <div><img src="screenshots/02-settings.png" alt="原生设置面板"><div class="shot-cap">高对比原生设置 · 校时状态清晰透明</div></div>
    <div><img src="screenshots/03-orange-12h.png" alt="暖橙复古主题"><div class="shot-cap">暖橙复古主题 · 12 小时制标注上午/下午</div></div>
    <div><img src="screenshots/04-uncalibrated.png" alt="离线未校准状态"><div class="shot-cap">断网不弹窗 · 未校准角标与退避重试</div></div>
    <div><img src="screenshots/05-4x3-layout.png" alt="4:3 横屏适配"><div class="shot-cap">4:3 及宽屏比例自适应 · 无裁切无错位</div></div>
  </div>
</section>

<section id="guide">
  <h2 class="sec-title">安装与快速上手</h2>
  <div class="spec-box">
    <p><strong>1. 安装</strong>：下载 APK 后在安卓设备上打开。若提示「未知来源应用」，按系统提示允许本次安装即可。本软件不是桌面启动器、无设备管理员权限，随时可通过系统设置正常卸载。</p>
    <p><strong>2. 打开设置</strong>：轻点一下屏幕，右上角会浮现齿轮图标（4 秒后自动隐藏），点击即可进入设置；或者在屏幕任意位置长按约 0.6 秒直接进入。</p>
    <p><strong>3. 网络要求</strong>：默认使用国家授时 NTP 服务（<code>ntp.cnnic.cn:123</code>）。请确保设备 Wi-Fi 允许 UDP 出站 123 端口。若校园网或防火墙限制该端口，可在设置中切换其他可用 NTP 服务器。</p>
    <p><strong>4. 退出</strong>：在时钟主界面按系统返回键，或在设置面板底部点击「退出时钟应用」。</p>
  </div>
</section>

<section>
  <h2 class="sec-title">版本与完整性校验</h2>
  <div class="spec-box">
    <p><strong>版本号</strong>：v1.0.0（versionCode 1）　<strong>包名</strong>：<code>cn.dandelion.flipclock</code></p>
    <p><strong>支持系统</strong>：Android 4.4（API 19）及以上（minSdk 19 / targetSdk 35，横屏 sensorLandscape）</p>
    <p><strong>APK 大小</strong>：{apk_size} 字节　<strong>签名方案</strong>：v1 + v2 + v3</p>
    <p><strong>APK SHA-256</strong>：<br><code>{apk_sha256}</code></p>
    <p style="color:#63768c;font-size:13px">下载后可使用 PowerShell 命令 <code>Get-FileHash -Algorithm SHA256 下载的文件路径</code> 核对哈希值是否一致，确保安装包在传输中未被修改。</p>
  </div>
</section>

<section>
  <h2 class="sec-title">常见问题</h2>
  <div class="faq-item"><strong>Q：屏幕右上角显示「未校准」怎么办？</strong><p>A：说明网络 NTP 暂未同步成功，当前显示的是设备本机系统时间。可进入设置点「立即同步」查看原因，或点「阿里云」「腾讯云」快捷按钮换一个服务器试试。开启 NTP 开关但连不上网时也会出现该提示。</p></div>
  <div class="faq-item"><strong>Q：NTP 校时会改掉平板系统时间吗？</strong><p>A：不会。普通安卓应用没有修改系统时间的权限。本时钟只在自己的显示画面上叠加网络偏差补偿值，不影响系统时间和其他应用。</p></div>
  <div class="faq-item"><strong>Q：为什么设置了屏幕常亮，夜里还是被锁屏了？</strong><p>A：如果设备安装了其他带「设备管理员（强制锁屏）」权限的管控软件，对方执行定时强制锁屏时优先级高于普通应用的屏幕常亮标志。请在系统「设备管理器」或该管控软件里调整其锁屏策略。</p></div>
  <div class="faq-item"><strong>Q：支持哪些屏幕比例？</strong><p>A：锁定横屏（支持正反两个方向横放），已在 1024×600、1280×800、1600×1200（4:3）、1920×1080、2560×1600 等分辨率实测适配。</p></div>
</section>

<section class="school-sec" id="school">
  <div class="school-card-inner">
    <div class="school-tag">公益校园 · 教育公平 · 旧物新生</div>
    <h2 class="sec-title" style="margin-bottom:18px">蒲公英中学</h2>
    <p class="school-text">蒲公英中学建于2005年8月，是北京市第一所民办非营利性的、公益性的，专门为农民工子女创办的初级中学。学校是在政府和社会力量的共同努力中诞生和成长，致力于教育公平与优质教育手拉手的探索，为国家更加美好的明天尽一份力量。</p>
    <div class="origin-title">开发初衷：让淘汰的旧平板，换一块土壤继续发芽</div>
    <div class="origin-text">这款软件源于蒲公英中学里一批被淘汰的旧安卓平板。它们跑不动大型软件，却完全能胜任一块安静走时的桌面时钟。我们把闲置设备重新点亮，将原嵌于学校自研 AI 问学系统中的时钟模块剥离出来，重写成这款独立、干净的小应用。<br>做它时只想守好几件事：字要够大，教室后排也能一眼看清；时间要准，用 NTP 自动校时，插电就不用管；除了公历，也把农历、干支与十二时辰放在同一屏，让老传统融进每天的抬头一瞥。<br>旧平板不必急着丢弃——换一块合适的土壤，依然能发芽、开花。这也是这款时钟叫「蒲公英」的原因。</div>
    <div class="poster-box">
      <img src="school-poster.jpg" alt="蒲公英中学公益月捐海报：他眼里的光，不该只停在这一刻" onclick="openLb(this.src)">
      <p class="poster-cap">「他眼里的光，不该只停在这一刻」｜点击图片放大，微信「扫一扫」图中太阳码即可了解「月捐」详情。新版 App 设置内「软件介绍」也已内置这张海报，离线可看。</p>
    </div>
    <div class="app-about-grid">
      <div><img src="screenshots/07-about-origin.png" alt="App 内软件介绍：开发初衷与学校介绍" onclick="openLb(this.src)"><div class="shot-cap">App 内「软件介绍」实拍：开发初衷与学校介绍（点图放大）</div></div>
      <div><img src="screenshots/06-about-school.png" alt="App 内软件介绍：公益月捐海报" onclick="openLb(this.src)"><div class="shot-cap">App 内「软件介绍」实拍：内置公益月捐海报（点图放大）</div></div>
    </div>
  </div>
</section>

<div id="lb" onclick="this.style.display='none'"><img id="lbImg" src="" alt="大图预览"></div>
<script>
function openLb(src){document.getElementById('lbImg').src=src;document.getElementById('lb').style.display='flex';}
</script>

<footer>
  <div>© 2026 蒲公英中学（DandelionSchool） · 蒲公英翻页时钟</div>
  <div style="margin-top:8px">
    <a href="privacy.html">隐私政策</a> |
    <a href="terms.html">用户服务协议</a>
  </div>
  <div style="margin-top:8px;font-size:12px;color:#6f879f">开源数据许可：lunar-python（MIT License） · 蒲公英中学建于 2005 年 8 月，民办非营利公益性学校</div>
</footer>
</body>
</html>
"""


def main():
    import hashlib
    _apk_p = os.path.join(ROOT, "outputs", "DandelionFlipClock-v1.0.0-android4.4plus.apk")
    _sha = hashlib.sha256(open(_apk_p, "rb").read()).hexdigest()
    _size = os.path.getsize(_apk_p)
    _size_kb = round(_size / 1024.0)
    _html = (INDEX_HTML.replace("{apk_sha256}", _sha)
             .replace("{size_kb}", str(_size_kb))
             .replace("{apk_size}", format(_size, ",")))
    open(os.path.join(SITE, "index.html"), "w", encoding="utf-8").write(_html)
    shutil.copy2(os.path.join(PUB, "图标素材", "icon-192x192.png"), os.path.join(SITE, "icon-192.png"))
    apk_src = os.path.join(ROOT, "outputs", "DandelionFlipClock-v1.0.0-android4.4plus.apk")
    shutil.copy2(apk_src, os.path.join(SITE, os.path.basename(apk_src)))
    print("site index & apk copied")
    write_doc_pages()
    copy_shots()
    # 官网落地页里如有图片使用 02-settings（确认 outputs/screenshots 里存在）
    for fn in ["index.html", "privacy.html", "terms.html"]:
        s = open(os.path.join(SITE, fn), encoding="utf-8").read()
        for m in re.findall(r'(?:src|href)="([^"]+)"', s):
            if m.startswith(("http", "#")) or m.endswith(".apk") and not os.path.exists(os.path.join(SITE, m)):
                print("WARN link target missing or external:", fn, m)
            elif not m.startswith("http") and not m.startswith("#") and not os.path.exists(os.path.join(SITE, m)):
                print("MISSING local ref:", fn, m)
    print("site link check finished")


if __name__ == "__main__":
    main()
