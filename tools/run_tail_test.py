# -*- coding: utf-8 -*-
"""只跑验收第 7–11 步（接在已安装应用且 NTP 已开启的干净状态之后）。"""
import argparse, time, re
from run_acceptance_test import (
    PKG, shell, sh, sleep, shot, ui_nodes, tap, click_text, set_switch,
    get_status_text, keyboard_shown, open_settings, close_settings,
    set_host, setprop_tz
)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("serial")
    ap.add_argument("tag")
    args = ap.parse_args()
    s, tag = args.serial, args.tag
    sz = shell(s, "wm size")
    m = re.search(r"(\d+)x(\d+)", sz)
    w, h = (int(m.group(1)), int(m.group(2))) if m else (1280, 800)
    if w < h: w, h = h, w
    print("==== TAIL TEST (7-11) %s size %dx%d ====" % (s, w, h), flush=True)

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
    shot(s, tag + "_a09_airplane_uncal_clock.png", False)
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
    shot(s, tag + "_a10_network_recovered_clock.png", False)

    # 8. 时区测试：系统切纽约（跟随系统时纽约日期比北京前一天、农历仍按北京）
    print("[8] timezone: system New York vs fixed Shanghai, lunar Beijing", flush=True)
    setprop_tz(s, "America/New_York")
    sleep(3)
    shot(s, tag + "_a11_tz_ny_system_lunar_bj.png", False)
    open_settings(s, w, h)
    click_text(s, "中国标准时间 Asia/Shanghai")
    sleep(1)
    close_settings(s)
    sleep(2)
    shot(s, tag + "_a12_tz_fixed_shanghai.png", False)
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
    shot(s, tag + "_a13_wrong_sys_clock_corrected.png", False)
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
            shot(s, "%s_res_%s.png" % (tag, label), False)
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
    shot(s, tag + "_a14_relaunch_clean.png", False)
    print("================ END ACCEPTANCE %s ================" % tag, flush=True)



if __name__ == "__main__":
    main()
