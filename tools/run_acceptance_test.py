# -*- coding: utf-8 -*-
"""
逐台顺序执行的精细验收测试（低频 uiautomator、开关按 checked 校验、覆盖断网恢复/时区/错时/持久化/分辨率/返回退出）。
用法: python -u tools/run_acceptance_test.py <serial> <tag> [--rot] [--admin-note <note>]
"""
import argparse
import os
import re
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ADB = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools", "adb.exe")
PKG = "cn.dandelion.flipclock"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "work", "shots")


def sh(serial, *args, timeout=25, binary=False):
    for attempt in range(2):
        try:
            r = subprocess.run([ADB, "-s", serial] + [str(a) for a in args], stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=timeout)
            return r.stdout if binary else r.stdout.decode("utf-8", "ignore")
        except subprocess.TimeoutExpired:
            print("  [adb timeout] retry %d for %r" % (attempt, args[:3]), flush=True)
    return b"" if binary else ""


def shell(serial, cmd, timeout=20):
    return sh(serial, "shell", cmd, timeout=timeout)


def sleep(s):
    time.sleep(s)


def shot(serial, name, rot=False):
    os.makedirs(SHOTS, exist_ok=True)
    out = os.path.join(SHOTS, name)
    data = sh(serial, "exec-out", "screencap", "-p", timeout=25, binary=True)
    if len(data) < 1000:
        shell(serial, "screencap -p > /sdcard/_fc_s.png")
        data = sh(serial, "exec-out", "cat", "/sdcard/_fc_s.png", timeout=25, binary=True)
        shell(serial, "rm /sdcard/_fc_s.png")
    if len(data) < 24 or data[:4] != b"\x89PNG":
        print("  [WARN] screenshot invalid (%d bytes), skipped: %s" % (len(data), name), flush=True)
        return out
    if rot:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        from pull_shot import read_png_rgb, write_png, rotate_ccw90
        raw_p = out + ".raw.png"
        open(raw_p, "wb").write(data)
        w, h, rgba = read_png_rgb(raw_p)
        os.remove(raw_p)
        if w < h:
            w, h, rgba = rotate_ccw90(w, h, rgba)
        write_png(out, w, h, rgba)
        print("  [shot] %s (%dx%d)" % (name, w, h), flush=True)
        return out
    open(out, "wb").write(data)
    w, h = struct.unpack(">II", data[16:24])
    print("  [shot] %s (%dx%d)" % (name, w, h), flush=True)
    return out


def ui_nodes(serial):
    shell(serial, "uiautomator dump /sdcard/_fc_ui.xml", timeout=30)
    raw = sh(serial, "exec-out", "cat", "/sdcard/_fc_ui.xml", timeout=20, binary=True)
    try:
        txt = raw.decode("utf-8")
        root = ET.fromstring(txt[txt.index("<"):txt.rindex(">") + 1])
    except Exception as e:
        print("  [ui] parse fail:", e, flush=True)
        return []
    out = []
    for el in root.iter("node"):
        b = el.attrib.get("bounds", "")
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", b)
        if m:
            x0, y0, x1, y1 = map(int, m.groups())
            out.append({
                "text": el.attrib.get("text", ""),
                "cls": el.attrib.get("class", ""),
                "checked": el.attrib.get("checked", ""),
                "cx": (x0 + x1) // 2, "cy": (y0 + y1) // 2,
                "x0": x0, "y0": y0, "x1": x1, "y1": y1,
            })
    return out


def tap(serial, x, y):
    shell(serial, "input tap %d %d" % (x, y))


def find_once(nodes, needle, exact=False, cls_sub=None):
    for n in nodes:
        t = n["text"]
        ok = (t == needle) if exact else (needle in t)
        if ok and (cls_sub is None or cls_sub in n["cls"]):
            return n
    return None


def click_text(serial, needle, exact=False, timeout_s=8):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        n = find_once(ui_nodes(serial), needle, exact)
        if n:
            tap(serial, n["cx"], n["cy"])
            sleep(0.8)
            return True
        sleep(0.8)
    print("  [WARN] not found to click: " + needle, flush=True)
    return False


PREF_MAP = {
    "启用 NTP 自动校时": "ntp_enabled",
    "12 小时制显示": "hour12",
    "保持屏幕常亮": "keep_screen_on",
}


def read_pref_bool(serial, key):
    xml = shell(serial, "cat /data/data/%s/shared_prefs/flipclock_prefs.xml" % PKG)
    m = re.search(r'name="%s"\s+value="(true|false)"' % key, xml)
    return (m.group(1) == "true") if m else None


def set_switch(serial, label_sub, target_on, timeout_s=10):
    key = PREF_MAP.get(label_sub)
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        nodes = ui_nodes(serial)
        n = find_once(nodes, label_sub, cls_sub="Switch")
        if not n:
            n = find_once(nodes, label_sub)
        if not n:
            sleep(0.8)
            continue
        cur = read_pref_bool(serial, key) if key else (n["checked"] == "true")
        if cur == target_on:
            print("  [switch] '%s' verified in prefs = %s" % (label_sub, target_on), flush=True)
            return True
        tap(serial, n["cx"], n["cy"])
        sleep(1.3)
    print("  [WARN] switch not toggled to target: " + label_sub, flush=True)
    return False


def get_status_text(serial):
    nodes = ui_nodes(serial)
    n = find_once(nodes, "当前状态")
    return n["text"] if n else "(status text not visible)"


def keyboard_shown(serial):
    out = shell(serial, "dumpsys input_method | grep -E 'mInputShown|mShowInputRequested'")
    return "mInputShown=true" in out


def open_settings(serial, w, h):
    shell(serial, "input keyevent KEYCODE_WAKEUP")
    # 先轻点屏幕亮出右上角齿轮，再点齿轮（避免慢模拟器长按消息延迟竞态，同时验证齿轮链路）
    tap(serial, w // 2, h // 2)
    sleep(1.0)
    d_out = shell(serial, "wm density")
    dm = re.search(r"(\d+)", d_out)
    dens = int(dm.group(1)) if dm else 160
    gx = w - int(31 * dens / 160.0)
    gy = int(31 * dens / 160.0)
    tap(serial, gx, gy)
    sleep(2.2)
    nodes = ui_nodes(serial)
    ok = find_once(nodes, "蒲公英翻页时钟 · 设置") is not None
    if not ok:
        # 长按兜底（1500ms 足够跨过慢模拟器 650ms 计时延迟）
        shell(serial, "input swipe %d %d %d %d 1500" % (w // 2, h // 2, w // 2, h // 2), timeout=12)
        sleep(2.2)
        nodes = ui_nodes(serial)
        ok = find_once(nodes, "蒲公英翻页时钟 · 设置") is not None
    print("  settings open:", ok, "| keyboard shown:", keyboard_shown(serial), flush=True)
    return ok


def close_settings(serial):
    click_text(serial, "完成并返回时钟", exact=True)
    sleep(2.5)


def set_host(serial, host, port="123"):
    nodes = ui_nodes(serial)
    edits = [n for n in nodes if "EditText" in n["cls"]]
    if len(edits) < 2:
        print("  [WARN] EditTexts not found", flush=True)
        return False
    for idx, val in [(0, host), (1, port)]:
        e = edits[idx]
        tap(serial, e["cx"], e["cy"])
        sleep(0.6)
        shell(serial, "input keyevent 123")  # MOVE_END
        shell(serial, "input keyevent " + " ".join(["67"] * 40), timeout=15)  # DEL x40
        shell(serial, "input text " + val, timeout=15)
        sleep(0.5)
    # 收起软键盘（仅当输入法打开时按一次 BACK）
    if keyboard_shown(serial):
        shell(serial, "input keyevent KEYCODE_BACK")
        sleep(1.2)
    nodes2 = ui_nodes(serial)
    edits2 = [n["text"] for n in nodes2 if "EditText" in n["cls"]]
    print("  EditText values now:", edits2, flush=True)
    return len(edits2) >= 2 and edits2[0] == host and edits2[1] == port


def setprop_tz(serial, tz):
    shell(serial, "setprop persist.sys.timezone " + tz)
    shell(serial, "am force-stop " + PKG)
    sleep(1.5)
    shell(serial, "am start -W -n %s/.MainActivity" % PKG, timeout=30)
    sleep(7)
    print("  device persist.sys.timezone =", shell(serial, "getprop persist.sys.timezone").strip(), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("serial")
    ap.add_argument("tag")
    ap.add_argument("--rot", action="store_true")
    ap.add_argument("--skip-res", action="store_true")
    args = ap.parse_args()
    s, tag = args.serial, args.tag
    print("================ ACCEPTANCE %s (%s) ================" % (s, tag), flush=True)
    apk = os.path.join(ROOT, "outputs", "DandelionFlipClock-v1.0.0-android4.4plus.apk")

    # 1. 干净安装 + 首次启动
    print("[1] clean install & first launch", flush=True)
    shell(s, "am force-stop " + PKG)
    sh(s, "uninstall", PKG, timeout=30)
    print("  install:", sh(s, "install", apk, timeout=60).strip(), flush=True)
    shell(s, "settings put secure immersive_mode_confirmations confirmed")
    shell(s, "input keyevent KEYCODE_WAKEUP")
    sh(s, "logcat", "-c", timeout=15)
    shell(s, "am start -W -n %s/.MainActivity" % PKG, timeout=30)
    sleep(10)
    sz = shell(s, "wm size")
    m = re.search(r"(\d+)x(\d+)", sz)
    w, h = (int(m.group(1)), int(m.group(2))) if m else (1280, 800)
    if w < h:
        w, h = h, w
    foc = shell(s, "dumpsys window | grep mCurrentFocus").strip()
    print("  focus:", foc, flush=True)
    lg = sh(s, "logcat", "-d", "-s", "FlipClock", "FlipClockWeb", "AndroidRuntime:E")
    print("  sync logs:", [l.split("FlipClock")[1][:80] for l in lg.splitlines() if "NTP sync" in l or "uncalibrated=" in l], flush=True)
    shot(s, tag + "_a01_main.png", args.rot)

    # 2. 设置打开不弹键盘 + 主题/12h 持久化
    print("[2] settings no auto keyboard + theme & 12h", flush=True)
    open_settings(s, w, h)
    shot(s, tag + "_a02_settings_no_kb.png", args.rot)
    click_text(s, "暖橙复古")
    set_switch(s, "12 小时制显示", True)
    shot(s, tag + "_a03_settings_scrolled_check.png", args.rot)
    close_settings(s)
    sleep(1)
    shot(s, tag + "_a04_orange_12h_clock.png", args.rot)

    # 3. 快捷按钮恢复默认主题与服务器，立即同步成功
    print("[3] preset button aliyun immediate sync", flush=True)
    open_settings(s, w, h)
    click_text(s, "冰蓝冷光（默认）")
    set_switch(s, "12 小时制显示", False)
    click_text(s, "阿里云", exact=True)
    sleep(7)
    st = get_status_text(s)
    print("  aliyun status:", st.replace("\n", " | "), flush=True)
    click_text(s, "中国标准时间 Asia/Shanghai")  # 顺便测试时区 Radio 选择写入（后面再改回跟随系统）
    sleep(1)
    click_text(s, "跟随系统时区")  # 恢复跟随系统
    shot(s, tag + "_a05_aliyun_calibrated.png", args.rot)
    close_settings(s)
    shot(s, tag + "_a06_default_blue_clock.png", args.rot)

    # 4. 非法地址拦截（Toast，不保存、弹窗不关闭）
    print("[4] illegal host sanitize (file://)", flush=True)
    open_settings(s, w, h)
    set_host(s, "file:///etc/passwd")
    click_text(s, "立即同步", exact=True)
    sleep(1.5)
    still_open = find_once(ui_nodes(s), "蒲公英翻页时钟 · 设置") is not None
    print("  dialog stays open after illegal input:", still_open, flush=True)
    click_text(s, "国家授时", exact=True)  # 点快捷按钮恢复
    sleep(6)
    print("  restored after illegal via 国家授时:", get_status_text(s).replace("\n", " | "), flush=True)
    close_settings(s)

    # 5. 错误域名同步失败 -> 未校准角标/原因
    print("[5] wrong domain failure fallback", flush=True)
    open_settings(s, w, h)
    ok_set = set_host(s, "nonexistent-domain-xyz-12345.invalid")
    click_text(s, "立即同步", exact=True)
    sleep(10)
    print("  wrong-host status:", get_status_text(s).replace("\n", " | "), flush=True)
    close_settings(s)
    sleep(2)
    shot(s, tag + "_a07_wronghost_uncal_clock.png", args.rot)

    # 6. 恢复正确服务器 -> 关闭/重开 NTP -> 退后台切回保留配置
    print("[6] restore host, NTP off/on, config persistence across force-stop", flush=True)
    open_settings(s, w, h)
    click_text(s, "阿里云", exact=True)
    sleep(7)
    set_switch(s, "启用 NTP 自动校时", False)
    sleep(1)
    close_settings(s)
    shot(s, tag + "_a08_ntp_off_clock.png", args.rot)
    open_settings(s, w, h)
    set_switch(s, "启用 NTP 自动校时", True)
    sleep(6)
    print("  after NTP re-enable:", get_status_text(s).replace("\n", " | "), flush=True)
    close_settings(s)
    shell(s, "am force-stop " + PKG)
    sleep(2)
    shell(s, "am start -W -n %s/.MainActivity" % PKG, timeout=30)
    sleep(9)
    open_settings(s, w, h)
    nodes = ui_nodes(s)
    edits = [n["text"] for n in nodes if "EditText" in n["cls"]]
    print("  persisted host after force-stop:", edits[:2], flush=True)
    close_settings(s)

    # 7. 飞行模式断网 -> 恢复网络后台退避自动恢复
    print("[7] airplane mode offline -> backoff auto recovery", flush=True)
    shell(s, "settings put global airplane_mode_on 1")
    shell(s, "am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true")
    sleep(3)
    open_settings(s, w, h)
    click_text(s, "立即同步", exact=True)
    sleep(10)
    print("  airplane-mode manual sync result:", get_status_text(s).replace("\n", " | "), flush=True)
    close_settings(s)
    sleep(2)
    shot(s, tag + "_a09_airplane_uncal_clock.png", args.rot)
    shell(s, "settings put global airplane_mode_on 0")
    shell(s, "am broadcast -a android.intent.action.AIRPLANE_MODE --ez state false")
    print("  airplane mode OFF, waiting up to 70s for 30s/60s backoff auto recovery...", flush=True)
    recovered = False
    for i in range(7):
        sleep(10)
        lg2 = sh(s, "logcat", "-d", "-t", "600", "-s", "FlipClock")
        ok_lines = [l for l in lg2.splitlines() if "NTP sync OK" in l]
        if ok_lines:
            print("  auto-recovered via backoff! last:", ok_lines[-1].split("FlipClock:")[-1].strip(), flush=True)
            recovered = True
            break
    print("  RESULT auto_recovery_without_manual =", recovered, flush=True)
    shot(s, tag + "_a10_network_recovered_clock.png", args.rot)

    # 8. 时区测试：系统切纽约（跟随系统时纽约日期比北京前一天、农历仍按北京）
    print("[8] timezone: system New York vs fixed Shanghai, lunar Beijing", flush=True)
    setprop_tz(s, "America/New_York")
    sleep(3)
    shot(s, tag + "_a11_tz_ny_system_lunar_bj.png", args.rot)
    open_settings(s, w, h)
    click_text(s, "中国标准时间 Asia/Shanghai")
    sleep(1)
    close_settings(s)
    sleep(2)
    shot(s, tag + "_a12_tz_fixed_shanghai.png", args.rot)
    open_settings(s, w, h)
    click_text(s, "跟随系统时区")
    close_settings(s)
    setprop_tz(s, "Asia/Shanghai")

    # 9. 系统时间调错 -> 立即同步被 NTP 校正显示（不改系统时间，页面时间被校准）
    print("[9] wrong system clock corrected by NTP", flush=True)
    before = shell(s, "date").strip()
    shell(s, "date 122810302026.00")  # 故意改成当天 10:30（偏离真实约 8 小时）
    sleep(2)
    wrong_show = shell(s, "date").strip()
    open_settings(s, w, h)
    click_text(s, "立即同步", exact=True)
    sleep(8)
    print("  manual sync status with wrong sys clock:", get_status_text(s).replace("\n", " | "), flush=True)
    close_settings(s)
    sleep(2)
    shot(s, tag + "_a13_wrong_sys_clock_corrected.png", args.rot)
    # 恢复设备正确系统时间（借助 NTP 偏差或直接还原）：模拟器 qemu 会自动校回或我们再改回来
    # 用 PC 真实北京时间精确校正模拟器系统时间，避免测试残留错时间
    bj = time.gmtime(time.time() + 8 * 3600)
    shell(s, "date %02d%02d%02d%02d%04d.%02d" % (bj.tm_mon, bj.tm_mday, bj.tm_hour, bj.tm_min, bj.tm_year, bj.tm_sec))
    sleep(2)
    open_settings(s, w, h)
    click_text(s, "立即同步", exact=True)
    sleep(6)
    close_settings(s)
    print("  sys clock before/after-wrong/restored:", before, "->", wrong_show, "->", shell(s, "date").strip(), flush=True)

    # 10. 分辨率矩阵
    if not args.skip_res:
        print("[10] landscape resolutions", flush=True)
        for rw, rh, label in [(1024, 600, "1024x600"), (1920, 1080, "1920x1080"), (1600, 1200, "4by3_1600x1200"), (2560, 1600, "2560x1600")]:
            shell(s, "wm size %dx%d" % (rw, rh))
            sleep(4)
            shot(s, "%s_res_%s.png" % (tag, label), args.rot)
        shell(s, "wm size reset")
        sleep(3)

    # 11. 返回键退出 & 权限检查
    print("[11] BACK exits & permissions", flush=True)
    shell(s, "input keyevent KEYCODE_BACK")
    sleep(3)
    foc_after = shell(s, "dumpsys window | grep mCurrentFocus").strip()
    print("  focus after BACK:", foc_after, flush=True)
    pkgdump = shell(s, "dumpsys package " + PKG)
    m2 = re.search(r"requested permissions:\n((?:\s+android\.permission\.\S+\n)+)", pkgdump)
    print("  requested permissions:", m2.group(1).split() if m2 else pkgdump[:200], flush=True)
    shell(s, "am start -W -n %s/.MainActivity" % PKG, timeout=30)
    sleep(7)
    shot(s, tag + "_a14_relaunch_clean.png", args.rot)
    print("================ END ACCEPTANCE %s ================" % tag, flush=True)


if __name__ == "__main__":
    main()
