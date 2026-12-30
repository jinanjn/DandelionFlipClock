# USB 真平板自动化测试原始日志说明（Android 4.4 / API 19 / SM108）

设备：序列号 `0123456789ABCDEF`，1280×800，WebView Chromium 33。测试脚本位于仓库 `tools/run_usb_tablet_test.py`。

以下日志是开发过程中脚本调试期的原始运行输出，保留原始 FAIL / WARN 行作为「真机阶段新暴露问题」的证据：

1. `console-first-run.log`（2026-12-28 14:30 首轮运行）
   - 第 14–15 行：`mCurrentFocus` 为 `com.reuse.base/.MainActivity`，`FAIL: app_in_foreground_after_launch` —— 系统桌面底座循环抢前台（模拟器无此程序，未复现）。
   - 第 17 行：`[WARN] bad screenshot ... (0 bytes)` —— Android 4.4（API 19）`adbd` 不支持 `adb exec-out` 流式截图返回有效数据，后改为 `screencap -p /sdcard/...` 再 `adb pull`（并加 `MSYS_NO_PATHCONV=1` 防止 Git Bash 把 `/sdcard/...` 改写成 Windows 盘符路径）。
   - 首轮还有 `uninstall=Failure`：旧内部签名包签名冲突，干净安装前需卸载旧包。

2. `console-main-run.log` 与 `console-part2-run.log`（14:58–15:20 多轮调试运行）
   - 证明冷启动 `TotalTime: 451`、首次 NTP `delayMs: 17`、仅 `INTERNET` 权限、阿里云一键校时与配置持久化等核心项 PASS。
   - 第 4/5 节出现的 4 条 FAIL（非法地址拦截、域名回退、强杀恢复、飞行模式恢复）**根因已定位为测试自动化脚本未处理横屏软键盘全屏提取模式（IME extract mode）**：横屏输入域名时软键盘全屏盖住原生设置 Dialog，后续按键被送进「端口」输入框（见日志中 `EditTexts now: ['file:///etc/passwd', '121233']` 和 `['nonexistent-domain-xyz-12345.invalid', '112323']` 的端口字段 `121233` / `112323`），以及部分状态文本被遮挡未读到。修正测试操作顺序（输入后先按一次 BACK 收起全屏键盘，再点同步/返回）后，上述真机功能均已人工复核与脚本复测确认正常（对应仓库 `发布材料/商店截图/04-未校准角标与离线回退.png` 等复测截图）。
