# -*- coding: utf-8 -*-
"""在最终 APK 上补跑第 4~9 组（修复测试脚本软键盘坐标过期与本地删文件问题后）。"""
import os
import sys
import time
import json
import re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_usb_tablet_test as T
from run_acceptance_test import tap, click_text, shell, find_once

SERIAL = sys.argv[1] if len(sys.argv) > 1 else "0123456789ABCDEF"
T.SERIAL = SERIAL
PKG = T.PKG

# 汇总第一轮已通过的结果
prev_results = {}
log1 = os.path.join(T.SHOTS, "console_final.log")
if os.path.exists(log1):
    for ln in open(log1, encoding="utf-8", errors="ignore").read().splitlines():
        m = re.search(r">>> (PASS|FAIL): (\S+) (.*)$", ln)
        if m and m.group(2) not in prev_results:
            prev_results[m.group(2)] = {"pass": m.group(1) == "PASS", "detail": m.group(3)[:200]}

RESULTS = dict(prev_results)
LOG_LINES = []


def log(msg):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    LOG_LINES.append(line)


def record(key, ok, detail=""):
    RESULTS[key] = {"pass": bool(ok), "detail": str(detail)[:300]}
    log("  >>> %s: %s %s" % ("PASS" if ok else "FAIL", key, detail))


# 干净重装，确保默认服务器 ntp.cnnic.cn 与默认 NTP 开启
T.shell(SERIAL, "am force-stop " + PKG)
T.sh(SERIAL, "uninstall", PKG, timeout=30)
apk = os.path.join(T.ROOT, "outputs", "DandelionFlipClock-v1.0.0-android4.4plus.apk")
ins = T.sh(SERIAL, "install", apk, timeout=90).strip()
log("clean reinstall for part2: " + ins.replace("\n", " "))
T.shell(SERIAL, "settings put secure immersive_mode_confirmations confirmed")
T.shell(SERIAL, "settings put global airplane_mode_on 0")
T.shell(SERIAL, "am force-stop com.reuse.base; am start -n %s/.MainActivity" % PKG)
T.sleep(10)

# 4. 非法地址拦截 + 完成按钮锁定 + 快捷按钮恢复
log("[4] illegal host sanitize + finish blocked + preset recovery")
T.open_settings_verify()
ok_in = T.set_host_44("file:///etc/passwd")
T.click_text(SERIAL, "立即同步", exact=True)
T.sleep(2)
still_open1 = T.find_once(T.ui_nodes(SERIAL), "蒲公英翻页时钟 · 设置") is not None
T.click_text(SERIAL, "完成并返回时钟", exact=True)
T.sleep(1.5)
still_open2 = T.find_once(T.ui_nodes(SERIAL), "蒲公英翻页时钟 · 设置") is not None
T.shot(T.TAG + "_06_illegal_host_blocked.png")
T.click_text(SERIAL, "阿里云", exact=True)
T.sleep(7)
edits_fix = [n["text"] for n in T.ui_nodes(SERIAL) if "EditText" in n["cls"]]
T.close_settings(SERIAL)
T.sleep(1.5)
closed_after_valid = T.find_once(T.ui_nodes(SERIAL), "蒲公英翻页时钟 · 设置") is None
record("illegal_host_rejected_and_dialog_locked",
       ok_in and still_open1 and still_open2 and closed_after_valid and "aliyun" in (edits_fix[0] if edits_fix else ""),
       "ok_in=%s open_after_sync=%s open_after_finish=%s host_restored=%s closed_after_valid=%s" % (
           ok_in, still_open1, still_open2, edits_fix[:1], closed_after_valid))

# 5. 不可解析域名失败回退 -> 恢复 -> 强杀重启持久化
log("[5] unresolvable domain failure fallback + force-stop persistence")
T.open_settings_verify()
ok_bad_in = T.set_host_44("nonexistent-domain-xyz-12345.invalid")
T.click_text(SERIAL, "立即同步", exact=True)
T.sleep(12)
st_bad = T.get_status_text(SERIAL)
log("  wrong-host status: " + st_bad.replace("\n", " | "))
T.close_settings(SERIAL)
T.sleep(2)
T.shot(T.TAG + "_07_wronghost_clock.png")
T.open_settings_verify()
T.click_text(SERIAL, "阿里云", exact=True)
T.sleep(8)
st_rec = T.get_status_text(SERIAL)
log("  recovered status: " + st_rec.replace("\n", " | "))
T.close_settings(SERIAL)
T.shell(SERIAL, "am force-stop " + PKG)
T.sleep(2)
T.shell(SERIAL, "am force-stop com.reuse.base; am start -W -n %s/.MainActivity" % PKG)
T.sleep(10)
T.open_settings_verify()
edits_fs = [n["text"] for n in T.ui_nodes(SERIAL) if "EditText" in n["cls"]]
T.close_settings(SERIAL)
record("unresolvable_host_fallback_ok", ok_bad_in and "未校准" in st_bad, st_bad[:80])
record("recovery_and_force_stop_persistence",
       "aliyun" in (edits_fs[0] if edits_fs else "") and len(T.ntp_ok_count()) > 0,
       "host_after_fs=%s ntp_ok_total=%d" % (edits_fs[:1], len(T.ntp_ok_count())))

# 6. 飞行模式真实断网 -> 手动同步失败 -> 恢复 Wi-Fi -> 自动退避恢复
log("[6] airplane mode offline -> real Wi-Fi reconnect -> auto backoff recovery")
T.sh(SERIAL, "logcat", "-c")
T.shell(SERIAL, "settings put global airplane_mode_on 1")
T.shell(SERIAL, "am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true")
T.sleep(5)
wifi_off = T.shell(SERIAL, "dumpsys wifi | grep mNetworkInfo").strip()
log("  wifi state in airplane mode: " + wifi_off)
T.open_settings_verify()
T.click_text(SERIAL, "立即同步", exact=True)
T.sleep(10)
st_offline = T.get_status_text(SERIAL)
log("  offline sync status: " + st_offline.replace("\n", " | "))
T.close_settings(SERIAL)
T.sleep(1)
T.shot(T.TAG + "_08_airplane_offline_clock.png")
T.shell(SERIAL, "settings put global airplane_mode_on 0")
T.shell(SERIAL, "am broadcast -a android.intent.action.AIRPLANE_MODE --ez state false")
T.sleep(6)
wifi_reconnected = False
wst = ""
for i in range(25):
    wst = T.shell(SERIAL, "dumpsys wifi | grep mNetworkInfo")
    if "state: CONNECTED/CONNECTED" in wst:
        wifi_reconnected = True
        break
    T.sleep(3)
log("  Wi-Fi reconnected=%s (%s)" % (wifi_reconnected, wst.strip()[:100]))

auto_recovered = False
for i in range(14):
    T.sleep(8)
    oks = T.ntp_ok_count()
    if oks:
        auto_recovered = True
        log("  auto recovery OK log: " + oks[-1].split("FlipClock:")[-1].strip())
        break
    log("  waiting backoff... (%d/14)" % (i + 1))
T.shot(T.TAG + "_09_after_network_recovery_clock.png")
record("airplane_offline_and_auto_recovery",
       "state: CONNECTED/CONNECTED" not in wifi_off and wifi_reconnected and auto_recovered,
       "wifi_off=%s offline_msg=%s wifi_back=%s auto_sync=%s" % (
           wifi_off[:40], st_offline[:50], wifi_reconnected, auto_recovered))

# 7. 多宽高比适配（wm size 覆盖后 reset）
log("[7] resolution adaptation on physical display")
res_ok = True
for rw, rh, label in [(1024, 600, "1024x600"), (1920, 1080, "1920x1080"), (1600, 1200, "4by3_1600x1200"), (854, 534, "854x534")]:
    T.shell(SERIAL, "wm size %dx%d" % (rw, rh))
    T.sleep(4)
    p = T.shot("%s_res_%s.png" % (T.TAG, label))
    if not p:
        res_ok = False
T.shell(SERIAL, "wm size reset")
T.sleep(3)
log("  wm size after reset: " + T.shell(SERIAL, "wm size").strip())
record("resolution_adaptation_screenshots_ok", res_ok)

# 8. 时区单选切换
log("[8] timezone radio toggle Shanghai vs system")
T.open_settings_verify()
T.shell(SERIAL, "input swipe 320 560 320 180 500", timeout=10)
T.sleep(1.5)
T.shot(T.TAG + "_10a_settings_timezone_section.png")
r1 = T.click_text(SERIAL, "中国标准时间 Asia/Shanghai")
T.sleep(1.5)
r2 = T.click_text(SERIAL, "跟随系统时区")
T.sleep(1)
record("timezone_radios_clickable", r1 and r2)
T.shell(SERIAL, "input swipe 320 180 320 560 400", timeout=10)
T.sleep(1)
T.close_settings(SERIAL)

# 9. BACK 退出 -> 重新拉起 -> 崩溃/ANR 检查
log("[9] BACK exit, relaunch, crash/ANR check")
T.shell(SERIAL, "input keyevent KEYCODE_BACK")
T.sleep(3)
foc_after = T.shell(SERIAL, "dumpsys window | grep mCurrentFocus").strip()
log("  focus after BACK: " + foc_after)
record("back_exits_app", PKG not in foc_after, foc_after)
T.shell(SERIAL, "am force-stop com.reuse.base; am start -W -n %s/.MainActivity" % PKG)
T.sleep(8)
T.shot(T.TAG + "_10_final_clock_running.png")
lg_final = T.sh(SERIAL, "logcat", "-d")
crashes = [l for l in lg_final.splitlines() if ("FATAL EXCEPTION" in l and PKG in lg_final) or ("ANR in " + PKG) in l]
record("no_crash_or_anr", len(crashes) == 0, str(crashes[:3]))

with open(os.path.join(T.SHOTS, "results_final_merged.json"), "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, ensure_ascii=False, indent=2)
passed = sum(1 for k, v in RESULTS.items() if v["pass"])
log("==== PART2 DONE: merged %d/%d checks PASS ====" % (passed, len(RESULTS)))
