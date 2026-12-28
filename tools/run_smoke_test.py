# -*- coding: utf-8 -*-
"""
在指定设备上运行翻页时钟交互冒烟测试（uiautomator 真实点击 + 截图 + 日志校验）。
用法: python tools/run_smoke_test.py <serial> <tag> [--rot] [--skip-res]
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


def sh(serial, *args, timeout=20, check=False, binary=False):
    cmd = [ADB, "-s", serial] + [str(a) for a in args]
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError("adb failed: %r -> %s" % (args, r.stderr.decode("utf-8", "ignore")))
    return r.stdout if binary else r.stdout.decode("utf-8", "ignore")


def shell(serial, cmd_str, timeout=20):
    return sh(serial, "shell", cmd_str, timeout=timeout)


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
        print("  [shot] %s (%dx%d, rotated)" % (out, w, h))
        return out
    open(out, "wb").write(data)
    w, h = struct.unpack(">II", data[16:24])
    print("  [shot] %s (%dx%d, %dB)" % (out, w, h, len(data)))
    return out


def ui_nodes(serial):
    shell(serial, "uiautomator dump /sdcard/_fc_ui.xml", timeout=25)
    raw = sh(serial, "exec-out", "cat", "/sdcard/_fc_ui.xml", timeout=20, binary=True)
    try:
        txt = raw.decode("utf-8")
        root = ET.fromstring(txt[txt.index("<"):txt.rindex(">") + 1])
    except Exception as e:
        print("  [ui] parse error:", e)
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


def click_text(serial, needle, exact=False, timeout_s=6):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        nodes = ui_nodes(serial)
        for n in nodes:
            t = n["text"]
            if (t == needle) if exact else (needle in t):
                print("  [click] '%s' at (%d,%d)" % (t[:40], n["cx"], n["cy"]))
                tap(serial, n["cx"], n["cy"])
                return True
        sleep(0.6)
    print("  [WARN] text not found to click: " + needle)
    return False


def find_text(serial, needle, timeout_s=6):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        for n in ui_nodes(serial):
            if needle in n["text"]:
                return n["text"]
        sleep(0.6)
    return None


def long_press_clock(serial, w, h):
    x, y = w // 2, h // 2
    shell(serial, "input swipe %d %d %d %d 900" % (x, y, x, y), timeout=10)
    sleep(1.5)


def focus_str(serial):
    out = shell(serial, "dumpsys window | grep mCurrentFocus")
    return out.strip()


def logs(serial, tag="FlipClock"):
    return sh(serial, "logcat", "-d", "-s", tag, tag + "Web", "AndroidRuntime:E", timeout=20)


def clear_logs(serial):
    sh(serial, "logcat", "-c", timeout=15)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("serial")
    ap.add_argument("tag")
    ap.add_argument("--rot", action="store_true")
    ap.add_argument("--skip-res", action="store_true")
    args = ap.parse_args()
    s = args.serial
    tag = args.tag
    print("========== SMOKE TEST %s (%s) ==========" % (s, tag))

    apk = os.path.join(ROOT, "outputs", "DandelionFlipClock-v1.0.0-android4.4plus.apk")
    print("1) install & launch")
    print(sh(s, "install", "-r", apk, timeout=60).strip())
    shell(s, "am force-stop " + PKG)
    shell(s, "input keyevent KEYCODE_WAKEUP")
    clear_logs(s)
    shell(s, "am start -n %s/.MainActivity" % PKG)
    sleep(11)

    print("  focus:", focus_str(s))
    print("  wakefulness:", [l.strip() for l in shell(s, "dumpsys power").splitlines() if "mWakefulness=" in l])
    sz = shell(s, "wm size").strip()
    m = re.search(r"(\d+)x(\d+)", sz)
    w, h = (int(m.group(1)), int(m.group(2))) if m else (1280, 800)
    if w < h:
        w, h = h, w
    print("  effective landscape size:", w, h)
    lg = logs(s)
    for line in lg.splitlines():
        if "FlipClock" in line:
            print("   LOG:", line[-140:])
    shot(s, "%s_01_main.png" % tag, args.rot)

    print("2) open settings via long-press")
    long_press_clock(s, w, h)
    print("  focus:", focus_str(s))
    t = find_text(s, "蒲公英翻页时钟 · 设置", timeout_s=4)
    print("  settings title found:", bool(t))
    shot(s, "%s_02_settings.png" % tag, args.rot)

    print("3) theme switch to 暖橙复古 + 12h")
    click_text(s, "暖橙复古")
    sleep(0.8)
    click_text(s, "12 小时制显示")
    sleep(0.8)
    # 滚一下确认状态文案可见（不强求）
    shot(s, "%s_02b_settings_after_click.png" % tag, args.rot)
    click_text(s, "完成并返回时钟")
    sleep(3)
    shot(s, "%s_03_theme_orange_12h.png" % tag, args.rot)

    print("4) wrong host -> failure reason & uncalibrated badge")
    long_press_clock(s, w, h)
    # 主题和12h先恢复默认，避免后面混淆
    click_text(s, "冰蓝冷光（默认）")
    sleep(0.4)
    click_text(s, "12 小时制显示")
    sleep(0.4)
    # 找到 EditText，清空后输入无效域名
    nodes = ui_nodes(s)
    edits = [n for n in nodes if "EditText" in n["cls"]]
    print("  EditText count:", len(edits))
    if edits:
        eh = edits[0]
        tap(s, eh["cx"], eh["cy"])
        sleep(0.4)
        # Ctrl+A (KEYCODE_A with meta CTRL_LEFT=0x1000) -> keycode 29 with metastate
        shell(s, "input keyevent --longpress 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67 67")
        shell(s, "input text nonexistent-domain-xyz-12345.invalid", timeout=20)
        sleep(0.3)
        shell(s, "input keyevent KEYCODE_BACK")  # 收起软键盘
        sleep(0.6)
    click_text(s, "立即同步", exact=True)
    sleep(9)
    st = find_text(s, "当前状态", timeout_s=3)
    msg = find_text(s, "最近结果", timeout_s=1)
    print("  status in dialog:", st)
    print("  result in dialog:", msg)
    shot(s, "%s_04_wronghost_dialog.png" % tag, args.rot)
    click_text(s, "完成并返回时钟")
    sleep(2.5)
    shot(s, "%s_05_wronghost_clock.png" % tag, args.rot)

    print("5) restore via preset 阿里云")
    long_press_clock(s, w, h)
    click_text(s, "阿里云", exact=True)
    sleep(9)
    st2 = find_text(s, "当前状态", timeout_s=4)
    print("  status after preset aliyun:", st2)
    click_text(s, "完成并返回时钟")
    sleep(2)
    shot(s, "%s_06_restored_aliyun.png" % tag, args.rot)

    print("6) toggle NTP off -> on")
    long_press_clock(s, w, h)
    click_text(s, "启用 NTP 自动校时")
    sleep(1.5)
    st3 = find_text(s, "当前状态", timeout_s=3)
    print("  status after NTP OFF:", st3)
    click_text(s, "完成并返回时钟")
    sleep(2)
    shot(s, "%s_07_ntp_off.png" % tag, args.rot)
    long_press_clock(s, w, h)
    click_text(s, "启用 NTP 自动校时")
    sleep(6)
    st4 = find_text(s, "当前状态", timeout_s=6)
    print("  status after NTP ON again:", st4)
    click_text(s, "完成并返回时钟")
    sleep(2)

    print("7) requested permissions check")
    pkgdump = shell(s, "dumpsys package " + PKG)
    m2 = re.search(r"requested permissions:\n((?:\s+android\.permission\.\S+\n)+)", pkgdump)
    print("  requested permissions:", m2.group(1).split() if m2 else "check manually")
    has_admin = "DeviceAdmin" in pkgdump or "device_admin" in pkgdump
    print("  device admin present in dump:", has_admin)

    if not args.skip_res:
        print("8) resolution matrix check")
        for rw, rh, label in [(1024, 600, "1024x600"), (1920, 1080, "1920x1080"), (1600, 1200, "4by3_1600x1200"), (2560, 1600, "2560x1600")]:
            shell(s, "wm size %dx%d" % (rw, rh))
            sleep(4)
            shot(s, "%s_res_%s.png" % (tag, label), args.rot)
        shell(s, "wm size reset")
        sleep(3)

    print("9) BACK exits app")
    shell(s, "input keyevent KEYCODE_BACK")
    sleep(3)
    f = focus_str(s)
    print("  focus after BACK:", f)
    print("  RESULT: back_exits =", (PKG + "/.MainActivity" not in f))

    clear_logs(s)
    shell(s, "am start -n %s/.MainActivity" % PKG)
    sleep(8)
    lg = logs(s)
    for line in lg.splitlines():
        if "NTP sync" in line or "uncalibrated" in line or "engine=" in line:
            print("  relaunch LOG:", line[-140:])
    shot(s, "%s_08_relaunch.png" % tag, args.rot)
    print("========== DONE %s ==========" % tag)


if __name__ == "__main__":
    main()
