# -*- coding: utf-8 -*-
"""
针对 USB 实连的 SM108 真平板（Android 4.4 / API 19 / Chromium 33 / 非 root user 固件）
的纯用户视角黑盒验收脚本。
用法: python -u tools/run_usb_tablet_test.py 0123456789ABCDEF
"""
import json
import os
import re
import struct
import subprocess
import sys
import time

import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import run_acceptance_test as RAT
from run_acceptance_test import (
    sh, shell, sleep, tap, find_once, keyboard_shown,
)
from pull_shot import read_png_rgb, write_png, rotate_ccw90

ADB = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools", "adb.exe")
PKG = "cn.dandelion.flipclock"
SERIAL = sys.argv[1] if len(sys.argv) > 1 else "0123456789ABCDEF"
TAG = "usb_sm108"
SHOTS = os.path.join(ROOT, "work", "shots_usb")
LOCAL_TMP = os.path.join(ROOT, "work", "usb_diag")
RESULTS = {}
LOG_LINES = []


def bring_app_front():
    """底座是 Home 且进程内有 REORDER_TASKS 抢前台循环；同一条 shell 内先 force-stop 再启动可压住它。"""
    shell(SERIAL, "am force-stop com.reuse.base; am start -n %s/.MainActivity" % PKG, timeout=25)
    sleep(2)


_UI_SEQ = [0]


def ui_nodes(serial):
    """Android 4.4 adbd 不支持 exec-out，uiautomator 导出后用 adb pull 拉取。
    使用递增唯一文件名直接写新文件，避免本地删除触发沙箱阈值，也避免读旧文件。"""
    os.makedirs(LOCAL_TMP, exist_ok=True)
    for attempt in range(2):
        shell(serial, "uiautomator dump /sdcard/_fc_ui44.xml", timeout=30)
        # 必须用相对纯英文路径：旧版 adb.exe 在中文本地绝对路径下无法创建文件
        _UI_SEQ[0] += 1
        local = "work/usb_diag/ui44_%d_%d.xml" % (os.getpid(), _UI_SEQ[0])
        subprocess.run([ADB, "-s", serial, "pull", "/sdcard/_fc_ui44.xml", local],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        try:
            txt = open(local, "rb").read().decode("utf-8", "ignore")
            root = ET.fromstring(txt[txt.index("<"):txt.rindex(">") + 1])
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
                    })
            if out:
                return out
        except Exception as e:
            log("  [ui] parse fail attempt %d: %s" % (attempt, e))
        sleep(1.2)
    return []


def click_text(serial, needle, exact=False, timeout_s=8):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        n = find_once(ui_nodes(serial), needle, exact)
        if n:
            tap(serial, n["cx"], n["cy"])
            sleep(1.0)
            return True
        sleep(0.8)
    log("  [WARN] not found to click: " + needle)
    return False


def get_status_text(serial):
    n = find_once(ui_nodes(serial), "当前状态")
    return n["text"] if n else "(status text not visible)"


def close_settings(serial):
    click_text(serial, "完成并返回时钟", exact=True)
    sleep(2.2)


# 让 monkey-patch 覆盖 run_acceptance_test 内引用（保持兼容，虽然本脚本不直接调其 click_text）
RAT.ui_nodes = ui_nodes


def ensure_awake_and_front():
    wake = shell(SERIAL, "dumpsys power | grep mWakefulness").strip()
    if "mWakefulness=Awake" not in wake:
        log("  [guard] screen was not awake (%s), sending KEYCODE_WAKEUP" % wake)
        shell(SERIAL, "input keyevent KEYCODE_WAKEUP")
        sleep(1)
    foc = shell(SERIAL, "dumpsys window | grep mCurrentFocus").strip()
    if PKG not in foc:
        log("  [guard] foreground is not app (%s), bringing to front" % foc)
        bring_app_front()
        sleep(2)
        return True
    return False


def shot(name):
    """Android 4.4：screencap 输出到文件后 adb pull；本机物理竖帧缓冲需顺时针转 90 度正立。"""
    os.makedirs(SHOTS, exist_ok=True)
    out = os.path.join(SHOTS, name)
    os.makedirs(LOCAL_TMP, exist_ok=True)
    local_raw = "work/usb_diag/%s.raw.png" % name
    shell(SERIAL, "screencap -p /sdcard/_fc_usb_s.png", timeout=20)
    subprocess.run([ADB, "-s", SERIAL, "pull", "/sdcard/_fc_usb_s.png", local_raw],
                   stdin=subprocess.DEVNULL, capture_output=True, timeout=25)
    shell(SERIAL, "rm /sdcard/_fc_usb_s.png")
    data = open(local_raw, "rb").read() if os.path.exists(local_raw) else b""
    if len(data) < 100 or data[:4] != b"\x89PNG":
        log("  [WARN] bad screenshot %s (%d bytes)" % (name, len(data)))
        return None
    w, h, rgba = read_png_rgb(local_raw)
    if w < h:
        for _ in range(3):
            w, h, rgba = rotate_ccw90(w, h, rgba)
    write_png(out, w, h, rgba)
    log("  [shot] %s (%dx%d)" % (name, w, h))
    return out


def log(msg):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    LOG_LINES.append(line)


def record(key, ok, detail=""):
    RESULTS[key] = {"pass": bool(ok), "detail": detail}
    log("  >>> %s: %s %s" % ("PASS" if ok else "FAIL", key, detail))


def open_settings_verify():
    ensure_awake_and_front()
    sz = shell(SERIAL, "wm size")
    m = re.search(r"(\d+)x(\d+)", sz)
    w, h = (int(m.group(1)), int(m.group(2))) if m else (1280, 800)
    if w < h:
        w, h = h, w
    tap(SERIAL, w // 2, h // 2)
    sleep(1.2)
    dens_m = re.search(r"(\d+)", shell(SERIAL, "wm density"))
    dens = int(dens_m.group(1)) if dens_m else 240
    tap(SERIAL, w - int(31 * dens / 160.0), int(31 * dens / 160.0))
    sleep(2.5)
    nodes = ui_nodes(SERIAL)
    ok = find_once(nodes, "蒲公英翻页时钟 · 设置") is not None
    kb = keyboard_shown(SERIAL)
    return ok, kb, w, h


def open_settings_via_longpress(w, h):
    ensure_awake_and_front()
    shell(SERIAL, "input swipe %d %d %d %d 1200" % (w // 2 + 40, h // 2 + 20, w // 2 + 40, h // 2 + 20), timeout=12)
    sleep(2.5)
    nodes = ui_nodes(SERIAL)
    return find_once(nodes, "蒲公英翻页时钟 · 设置") is not None


def set_switch_blackbox(label_sub, target_on):
    """无 root：以 Switch 的 checked 属性或重复点击后截图外，另靠对话框重开状态一致性判断。
    自绘 Switch 在部分版本不更新 checked 属性时，通过‘点一次后记录内存偏好’的方式用 toggle 次数控制。
    """
    for _ in range(6):
        nodes = ui_nodes(SERIAL)
        n = find_once(nodes, label_sub, cls_sub="Switch") or find_once(nodes, label_sub)
        if not n:
            sleep(1)
            continue
        cur = (n["checked"] == "true") if n["checked"] in ("true", "false") else None
        if cur is not None and cur == target_on:
            return True, "checked=%s" % cur
        tap(SERIAL, n["cx"], n["cy"])
        sleep(1.5)
        nodes2 = ui_nodes(SERIAL)
        n2 = find_once(nodes2, label_sub, cls_sub="Switch") or find_once(nodes2, label_sub)
        cur2 = (n2["checked"] == "true") if n2 and n2["checked"] in ("true", "false") else None
        # 若 checked 属性始终不更新（自绘 view 未设 contentDescription 状态），返回不确定，交由业务结果验证
        if cur2 is None:
            return True, "tapped-once(unknown-checked-attr)"
    return False, "checked never matched"


def set_host_44(host, port="123"):
    """兼容 Android 4.4：单命令多键码删除；每个输入框实时重取坐标（软键盘弹出会推移布局）。"""
    for idx, val in [(0, host), (1, port)]:
        # 输入前先确保没有键盘遮挡坐标，再实时获取当前坐标
        if keyboard_shown(SERIAL):
            shell(SERIAL, "input keyevent KEYCODE_BACK")
            sleep(1.5)
        edits = [n for n in ui_nodes(SERIAL) if "EditText" in n["cls"]]
        if len(edits) < 2:
            return False
        e = edits[idx]
        tap(SERIAL, e["cx"], e["cy"])
        sleep(1.2)
        shell(SERIAL, "input keyevent 123")
        shell(SERIAL, "input keyevent " + " ".join(["67"] * 48), timeout=20)
        sleep(0.4)
        shell(SERIAL, "input text " + val, timeout=15)
        sleep(0.8)
        if keyboard_shown(SERIAL):
            shell(SERIAL, "input keyevent KEYCODE_BACK")
            sleep(1.5)
    if keyboard_shown(SERIAL):
        shell(SERIAL, "input keyevent KEYCODE_BACK")
        sleep(1.5)
    edits2 = [n["text"] for n in ui_nodes(SERIAL) if "EditText" in n["cls"]]
    log("  EditTexts now: %s" % edits2)
    return len(edits2) >= 2 and edits2[0] == host and edits2[1] == port


def ntp_ok_count():
    lg = sh(SERIAL, "logcat", "-d", "-s", "FlipClock")
    return [l for l in lg.splitlines() if "NTP sync OK" in l]


def main():
    t0 = time.time()
    log("==== USB REAL TABLET TEST START (%s) ====" % SERIAL)
    shell(SERIAL, "input keyevent KEYCODE_WAKEUP")
    shell(SERIAL, "settings put global stay_on_while_plugged_in 3")

    # 0. 干净卸载重装 + 权限核验
    log("[0] clean install & permission check")
    shell(SERIAL, "am force-stop " + PKG)
    un = sh(SERIAL, "uninstall", PKG, timeout=30).strip()
    apk = os.path.join(ROOT, "outputs", "DandelionFlipClock-v1.0.0-android4.4plus.apk")
    ins = sh(SERIAL, "install", apk, timeout=90).strip()
    log("  uninstall=%s install=%s" % (un, ins))
    record("clean_install_success", "Success" in ins, ins)
    pkgdump = shell(SERIAL, "dumpsys package " + PKG)
    perms = re.findall(r"android\.permission\.[A-Z_]+", pkgdump)
    perms = sorted(set(perms))
    log("  permissions=%s" % perms)
    record("only_internet_permission", perms == ["android.permission.INTERNET"], str(perms))

    # 1. 首次启动 + 真实 NTP 自动同步
    log("[1] cold start & first NTP sync (Chromium 33 engine=old)")
    shell(SERIAL, "settings put secure immersive_mode_confirmations confirmed")
    sh(SERIAL, "logcat", "-c")
    out = shell(SERIAL, "am force-stop com.reuse.base; am start -W -n %s/.MainActivity" % PKG, timeout=30)
    log("  am start: " + " ".join(out.split()))
    sleep(12)
    foc = shell(SERIAL, "dumpsys window | grep mCurrentFocus").strip()
    log("  mCurrentFocus: " + foc)
    record("app_in_foreground_after_launch", PKG in foc, foc)
    ok_lines = ntp_ok_count()
    lg_all = sh(SERIAL, "logcat", "-d")
    fatals = [l for l in lg_all.splitlines() if "FATAL EXCEPTION" in l and PKG in lg_all]
    record("first_ntp_sync_ok", len(ok_lines) > 0, ok_lines[-1].split("FlipClock:")[-1].strip() if ok_lines else "none")
    for l in ok_lines[:3]:
        log("  NTP log: " + l.split("FlipClock:")[-1].strip())
    tz_line = [l for l in sh(SERIAL, "logcat", "-d", "-s", "FlipClock").splitlines() if "tz=" in l or "mode" in l]
    for l in tz_line[-3:]:
        log("  FlipClock: " + l.split("FlipClock:")[-1].strip())
    shot(TAG + "_01_first_launch_clock.png")

    # 2. 点齿轮进设置不弹键盘 + 主题/12h 视觉核验 + 长按手势核验
    log("[2] gear open, no keyboard, theme + 12h visual effect, longpress gesture")
    ok, kb, w, h = open_settings_verify()
    record("gear_opens_settings_no_keyboard", ok and not kb, "open=%s keyboard=%s size=%dx%d" % (ok, kb, w, h))
    shot(TAG + "_02_settings_open.png")
    click_text(SERIAL, "暖橙复古")
    sleep(1)
    # 读取当前 12h 开关状态再切到目标 true：先关闭弹窗看状态不可靠，直接记录 UI checked 或开关坐标点击结果
    nodes_before = ui_nodes(SERIAL)
    sw12 = find_once(nodes_before, "12 小时制显示", cls_sub="Switch") or find_once(nodes_before, "12 小时制显示")
    checked_before = sw12["checked"] if sw12 else "?"
    log("  12h switch checked attr before = %s" % checked_before)
    if checked_before == "false":
        tap(SERIAL, sw12["cx"], sw12["cy"])
        sleep(1.5)
    elif sw12 and checked_before not in ("true", "false"):
        tap(SERIAL, sw12["cx"], sw12["cy"])
        sleep(1.5)
    close_settings(SERIAL)
    sleep(3)
    shot(TAG + "_03_orange_12h_clock.png")
    # 12h 验证：当前北京时间下午 14 点多，若 12h 生效应出现 下午 且小时为 2
    # 用 logcat 或页面 JS 状态检查（engine=old 可 log console）：检查 /clock.json 通过 __time 接口？直接读 logcat console
    # 再重开设置检查开关 checked 属性是否保持 true（验证持久化到偏好）
    ok2, kb2, _, _ = open_settings_verify()
    nodes_re = ui_nodes(SERIAL)
    sw12_after = find_once(nodes_re, "12 小时制显示", cls_sub="Switch") or find_once(nodes_re, "12 小时制显示")
    sw_keep = find_once(nodes_re, "保持屏幕常亮", cls_sub="Switch") or find_once(nodes_re, "保持屏幕常亮")
    log("  after reopen: 12h checked=%s, keep_screen_on checked=%s" % (
        sw12_after["checked"] if sw12_after else None,
        sw_keep["checked"] if sw_keep else None))
    # 恢复默认主题 + 关 12h
    click_text(SERIAL, "冰蓝冷光（默认）")
    sleep(0.8)
    nodes_now = ui_nodes(SERIAL)
    sw12_now = find_once(nodes_now, "12 小时制显示", cls_sub="Switch") or find_once(nodes_now, "12 小时制显示")
    if sw12_now and sw12_now["checked"] == "true":
        tap(SERIAL, sw12_now["cx"], sw12_now["cy"])
        sleep(1.2)
    close_settings(SERIAL)
    sleep(2)
    shot(TAG + "_04_restored_blue_24h_clock.png")

    # 单独验证长按手势打开设置
    lp_ok = open_settings_via_longpress(w, h)
    record("longpress_opens_settings", lp_ok)
    if lp_ok:
        close_settings(SERIAL)
        sleep(2)

    # 3. 快捷服务器立即同步 + 服务器持久化（重开读输入框）+ NTP 开关关闭/重开
    log("[3] preset aliyun sync + persistence + NTP switch toggle")
    open_settings_verify()
    click_text(SERIAL, "阿里云", exact=True)
    sleep(8)
    st_ali = get_status_text(SERIAL)
    log("  aliyun status: " + st_ali.replace("\n", " | "))
    edits_ali = [n["text"] for n in ui_nodes(SERIAL) if "EditText" in n["cls"]]
    record("aliyun_preset_syncs", "已校准" in st_ali or "成功" in st_ali or "延迟" in st_ali, st_ali[:120])

    # 关 NTP -> 关闭弹窗 -> 重开看开关持久化 -> 开回 NTP
    nodes_n = ui_nodes(SERIAL)
    sw_ntp = find_once(nodes_n, "启用 NTP 自动校时", cls_sub="Switch") or find_once(nodes_n, "启用 NTP 自动校时")
    if sw_ntp and sw_ntp["checked"] == "true":
        tap(SERIAL, sw_ntp["cx"], sw_ntp["cy"])
        sleep(1.5)
    close_settings(SERIAL)
    sleep(2)
    shot(TAG + "_05_ntp_disabled_clock.png")
    open_settings_verify()
    nodes_off = ui_nodes(SERIAL)
    sw_ntp_off = find_once(nodes_off, "启用 NTP 自动校时", cls_sub="Switch") or find_once(nodes_off, "启用 NTP 自动校时")
    ntp_off_persisted = sw_ntp_off["checked"] == "false" if sw_ntp_off else False
    # 恢复开 NTP
    if sw_ntp_off and sw_ntp_off["checked"] == "false":
        tap(SERIAL, sw_ntp_off["cx"], sw_ntp_off["cy"])
        sleep(6)
    close_settings(SERIAL)
    open_settings_verify()
    edits_p = [n["text"] for n in ui_nodes(SERIAL) if "EditText" in n["cls"]]
    record("server_host_persisted_after_reopen", len(edits_p) >= 2 and "aliyun" in edits_p[0], str(edits_p[:2]))
    record("ntp_off_switch_persisted", ntp_off_persisted, "checked=false after reopen=%s" % ntp_off_persisted)
    close_settings(SERIAL)

    # 4. 非法地址拦截（不保存、点完成不关闭弹窗）+ 快捷按钮一键恢复
    log("[4] illegal host sanitize + finish blocked + preset recovery")
    open_settings_verify()
    ok_in = set_host_44("file:///etc/passwd")
    click_text(SERIAL, "立即同步", exact=True)
    sleep(2)
    still_open1 = find_once(ui_nodes(SERIAL), "蒲公英翻页时钟 · 设置") is not None
    click_text(SERIAL, "完成并返回时钟", exact=True)
    sleep(1.5)
    still_open2 = find_once(ui_nodes(SERIAL), "蒲公英翻页时钟 · 设置") is not None
    shot(TAG + "_06_illegal_host_blocked.png")
    click_text(SERIAL, "阿里云", exact=True)
    sleep(7)
    st_after_fix = get_status_text(SERIAL)
    edits_fix = [n["text"] for n in ui_nodes(SERIAL) if "EditText" in n["cls"]]
    close_settings(SERIAL)
    sleep(1.5)
    closed_after_valid = find_once(ui_nodes(SERIAL), "蒲公英翻页时钟 · 设置") is None
    record("illegal_host_rejected_and_dialog_locked",
           ok_in and still_open1 and still_open2 and closed_after_valid and "aliyun" in (edits_fix[0] if edits_fix else ""),
           "ok_in=%s open_after_sync=%s open_after_finish=%s host_restored=%s closed_after_valid=%s" % (
               ok_in, still_open1, still_open2, edits_fix[:1], closed_after_valid))

    # 5. 不可解析域名失败 -> 角标/状态 -> 恢复 -> 强杀重启持久化
    log("[5] unresolvable domain failure fallback + force-stop persistence")
    open_settings_verify()
    set_host_44("nonexistent-domain-xyz-12345.invalid")
    click_text(SERIAL, "立即同步", exact=True)
    sleep(12)
    st_bad = get_status_text(SERIAL)
    log("  wrong-host status: " + st_bad.replace("\n", " | "))
    close_settings(SERIAL)
    sleep(2)
    shot(TAG + "_07_wronghost_clock.png")
    open_settings_verify()
    click_text(SERIAL, "阿里云", exact=True)
    sleep(8)
    st_rec = get_status_text(SERIAL)
    log("  recovered status: " + st_rec.replace("\n", " | "))
    close_settings(SERIAL)
    shell(SERIAL, "am force-stop " + PKG)
    sleep(2)
    shell(SERIAL, "am force-stop com.reuse.base; am start -W -n %s/.MainActivity" % PKG, timeout=30)
    sleep(10)
    open_settings_verify()
    edits_fs = [n["text"] for n in ui_nodes(SERIAL) if "EditText" in n["cls"]]
    close_settings(SERIAL)
    record("recovery_and_force_stop_persistence",
           "aliyun" in (edits_fs[0] if edits_fs else "") and len(ntp_ok_count()) > 0,
           "host_after_fs=%s ntp_ok_total=%d" % (edits_fs[:1], len(ntp_ok_count())))

    # 6. 飞行模式真实断网（关 Wi-Fi）-> 手动同步失败 -> 恢复 Wi-Fi -> 后台退避自动恢复
    log("[6] airplane mode offline -> real Wi-Fi reconnect -> auto backoff recovery")
    sh(SERIAL, "logcat", "-c")
    shell(SERIAL, "settings put global airplane_mode_on 1")
    shell(SERIAL, "am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true")
    sleep(5)
    wifi_off = shell(SERIAL, "dumpsys wifi | grep mNetworkInfo").strip()
    log("  wifi state in airplane mode: " + wifi_off)
    open_settings_verify()
    click_text(SERIAL, "立即同步", exact=True)
    sleep(10)
    st_offline = get_status_text(SERIAL)
    log("  offline sync status: " + st_offline.replace("\n", " | "))
    close_settings(SERIAL)
    sleep(1)
    shot(TAG + "_08_airplane_offline_clock.png")
    # 关飞行模式并恢复 Wi-Fi（某些固件飞行模式关闭后 Wi-Fi 需手动 enable）
    shell(SERIAL, "settings put global airplane_mode_on 0")
    shell(SERIAL, "am broadcast -a android.intent.action.AIRPLANE_MODE --ez state false")
    sleep(5)
    if "CONNECTED" not in shell(SERIAL, "dumpsys wifi | grep mNetworkInfo"):
        log("  Wi-Fi not auto-reconnected, running svc wifi enable")
        shell(SERIAL, "svc wifi enable")
    wifi_reconnected = False
    for i in range(20):
        sleep(3)
        wst = shell(SERIAL, "dumpsys wifi | grep mNetworkInfo")
        if "state: CONNECTED/CONNECTED" in wst:
            wifi_reconnected = True
            break
    log("  Wi-Fi reconnected=%s after loop (%s)" % (wifi_reconnected, wst.strip()[:100]))
    # 网络已恢复后不动 App，等待 30s->60s 退避自动重试
    auto_recovered = False
    for i in range(12):
        sleep(8)
        oks = ntp_ok_count()
        if oks:
            auto_recovered = True
            log("  auto recovery OK log: " + oks[-1].split("FlipClock:")[-1].strip())
            break
        log("  waiting backoff... (%d/12)" % (i + 1))
    shot(TAG + "_09_after_network_recovery_clock.png")
    record("airplane_offline_and_auto_recovery",
           "state: CONNECTED/CONNECTED" not in wifi_off and len(ntp_ok_count()) >= 1 and wifi_reconnected and auto_recovered,
           "wifi_off=%s offline_msg=%s wifi_back=%s auto_sync=%s" % (wifi_off[:40], st_offline[:50], wifi_reconnected, auto_recovered))

    # 7. 真机原生分辨率下多宽高比适配（wm size 覆盖，最后 reset 还原 1280x800）
    log("[7] resolution adaptation on physical display")
    for rw, rh, label in [(1024, 600, "1024x600"), (1920, 1080, "1920x1080"), (1600, 1200, "4by3_1600x1200"), (854, 534, "854x534")]:
        shell(SERIAL, "wm size %dx%d" % (rw, rh))
        sleep(4)
        shot("%s_res_%s.png" % (TAG, label))
    shell(SERIAL, "wm size reset")
    sleep(3)
    log("  wm size after reset: " + shell(SERIAL, "wm size").strip())

    # 8. 时区单选切换（时区卡片在 1280x800 下位于首屏下方，先滚动露出再点）
    log("[8] timezone radio toggle Shanghai vs system")
    open_settings_verify()
    shell(SERIAL, "input swipe 320 560 320 180 500", timeout=10)
    sleep(1.5)
    shot(TAG + "_10a_settings_timezone_section.png")
    r1 = click_text(SERIAL, "中国标准时间 Asia/Shanghai")
    sleep(1.5)
    r2 = click_text(SERIAL, "跟随系统时区")
    sleep(1)
    record("timezone_radios_clickable", r1 and r2)
    # 滚回顶部再点右上角完成
    shell(SERIAL, "input swipe 320 180 320 560 400", timeout=10)
    sleep(1)
    close_settings(SERIAL)

    # 9. BACK 退出 -> 重新拉起 -> 全程无崩溃/ANR 检查
    log("[9] BACK exit, relaunch, crash/ANR check")
    shell(SERIAL, "input keyevent KEYCODE_BACK")
    sleep(3)
    foc_after = shell(SERIAL, "dumpsys window | grep mCurrentFocus").strip()
    log("  focus after BACK: " + foc_after)
    record("back_exits_app", PKG not in foc_after, foc_after)
    shell(SERIAL, "am start -W -n %s/.MainActivity" % PKG, timeout=30)
    sleep(8)
    shot(TAG + "_10_final_clock_running.png")
    lg_final = sh(SERIAL, "logcat", "-d")
    crashes = [l for l in lg_final.splitlines() if ("FATAL EXCEPTION" in l or ("ANR in " + PKG) in l)]
    record("no_crash_or_anr", len(crashes) == 0, str(crashes[:3]))

    wake_final = shell(SERIAL, "dumpsys power | grep mWakefulness").strip()
    log("  final power state: " + wake_final)
    RESULTS["_duration_sec"] = round(time.time() - t0, 1)
    out_json = os.path.join(SHOTS, "results.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(RESULTS, f, ensure_ascii=False, indent=2)
    with open(os.path.join(SHOTS, "run.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(LOG_LINES))
    log("==== DONE in %.1fs -> %s ====" % (RESULTS["_duration_sec"], out_json))


if __name__ == "__main__":
    main()
