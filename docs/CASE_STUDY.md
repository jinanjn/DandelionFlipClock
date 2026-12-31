# 用 WorkBuddy 把淘汰的旧平板做成「复古翻页时钟」：从需求到上架 GitHub 的安卓 APK

> **作者**：纪楠（MasterJi）｜北京大兴区蒲公英中学 · 技术支持 & 工会工作
> **工具**：WorkBuddy（对话式全栈开发 / Python 免 Android Studio 打包签名 / USB ADB 真机自动化验收 / 文档 PDF 生成 / Git 开源发布）
> **关联提交**：TDP《WorkBuddy 行业应用指南》实战案例投稿（`tdp/feedback#97` 补充公开原文链接）

---

## 一、业务背景与目标

我是学校里的技术支持，平时除了修电脑、调投影、维护校园网络和广播，也爱琢磨怎么用 AI 给学校省点事、添点温度。

学校里淘汰下来一批老款安卓平板，配置不高，系统普遍停留在 **Android 4.4（API 19）**。扔掉可惜，继续跑办公软件又卡顿。我想到：能不能把它们清理干净，放在办公室、工会活动室或者班级文化角，变成一块**插上电就能用、不用人盯着、还能看农历干支的复古翻页时钟**？

现成时钟 App 要么不支持这么老的系统，要么一开屏就是广告，要么字体小、界面花哨。于是我决定用 WorkBuddy 把之前底座里的时钟模块剥离出来，重写成一款独立、干净、可公开发布的安卓 App——**「蒲公英翻页时钟」**。

## 二、方案设计与前置准备

- **测试真机**：学校旧平板（SM108，Android 4.4 / API 19，内置 WebView 为 Chromium 33 旧内核，user 固件无 root），USB 数据线直连 Windows 10 电脑。
- **模拟器对照**：另跑 Android 7.0（API 24，WebView 为新版 Chromium）与更高版本模拟器做对照测试。
- **开发方式**：WorkBuddy 对话式开发（代码开发模式），用 Python 脚本直接调用本机 `aapt2` / `javac` / `d8` / `zipalign` / `apksigner` 完成编译、DEX 转换和 v1+v2+v3 签名，**全程未打开 Android Studio**。
- **初始需求规格**：事先写好一份项目内《交接说明》文档，明确从底座模块剥离 `Feature` / `TimeAnchor` / `KioskHost` / 设备特征码 / 锁机能力，改为独立 `MainActivity`、原生 Dialog 设置面板和 SNTP 网络校时，最低 `minSdkVersion 19`、`targetSdkVersion 35`、锁定横屏、仅申请联网权限、无广告（规格要点见附录 Prompt 1）。

## 三、核心实施链路与排障过程

### 1. 老 WebView 内核兼容：Chromium 33 动画降级
翻牌页面沿用 ES5 写法（`var`、`XMLHttpRequest`，无 `fetch`、无 CSS 变量、无箭头函数）。在模拟器（新版 WebView）里动画流畅，但到 Android 4.4 真平板（Chromium 33，`engine=old`）上出现发涩。处理方式是保留 `rotateX` 兼容写法与旧内核 2D 降级逻辑（`OLD_ENGINE`），确保低端内核不卡死、不白屏。

### 2. USB 真平板自动化验收：不在模拟器里自嗨
插上 USB 真平板后，我让 WorkBuddy 编写并多轮执行 `tools/run_usb_tablet_test.py`，直接通过 ADB 对真机做安装、权限、冷启动、UI 点击、开关持久化、NTP 校时、非法地址拦截、断网回退、分辨率适配和崩溃检查。真机阶段暴露了多项模拟器测试（Android 7.0 / 高版本）从未暴露的问题，明细与原始日志见本文第五节。

### 3. NTP 校时与断网回退
原生 Java 实现 SNTP（UDP 123 端口），内置国家授时（`ntp.cnnic.cn`）、阿里云（`ntp.aliyun.com`）、腾讯云、Pool 一键填充，计算往返延迟补偿；默认服务器多 IP 解析时自动尝试全部 IP 取最小延迟样本。对自定义服务器做严格域名/IP 格式校验；断网或域名解析失败自动回退本机时间并显示「未校准」角标，网络恢复后按退避策略自动重连。

![图 1 真平板默认冰蓝主题首屏实拍](images/case-01-default.png)

*图 1｜Android 4.4 真平板首屏实拍：公历、星期、干支纪年、十二时辰、农历同屏显示*

![图 2 原生设置面板与短胶囊开关实拍](images/case-02-settings.png)

*图 2｜原生设置面板实拍：46×26dp 短胶囊开关、NTP 一键填充与同步状态*

![图 3 暖橙复古主题 12 小时制实拍](images/case-03-orange-12h.png)

*图 3｜暖橙复古主题 + 12 小时制实拍（共内置 6 套配色主题）*

![图 4 断网或域名异常时未校准角标实拍](images/case-04-uncalibrated.png)

*图 4｜断网 / 域名解析失败时自动回退本机时间，右上角亮起「未校准」角标*

![图 5 非法服务器地址测试实拍](images/case-05-illegal-blocked.png)

*图 5｜故意输入非法地址时的测试实拍（该轮后续按键因横屏全屏键盘遮挡落入端口框，详见第五节第 4 条）*

## 四、交付产物与验收指标（均可公开核验）

- **安装包 APK**：`DandelionFlipClock-v1.0.0-android4.4plus.apk`，大小 **62,469 字节（约 61KB（初版体积；2027-01-01 安装包更新辰时新图标并内置学校公益海报后为 173,146 字节、约 169 KB））**，SHA-256：`68c681fcbccaad9be8efdbd284434fc4325aa965f3060b5354f345caef1b3a62`；仅声明 `android.permission.INTERNET` 一项权限；v1+v2+v3 签名。
- **真机实测技术指标**：冷启动 `TotalTime: 451ms`；首次 NTP 校时往返延迟 `17ms`；支持 1280×800、1024×600、1920×1080、4:3（1600×1200）等多比例横屏；无崩溃、无 ANR。
- **GitHub 开源仓库与 Release**：本仓库含完整 Java 源码、HTML5 时钟页面、Python 一键打包脚本与验收脚本，`v1.0.0` Release 提供 APK 直接下载。
- **软著申请材料**：51 页源程序鉴别材料 PDF、11 页带插图《用户操作说明书》PDF、软著登记申请表填写草稿（见 `发布材料/软著申请材料/`）。
- **商店与合规文档**：15/30/120/1000 字四档简介、更新日志、用户协议、隐私政策、权限与数据安全自评表（见 `发布材料/`）。
- **免登录 APK 下载展示页**：<https://static.workbuddy.cn/community/draft/d6d761d0-dc93-4073-9f90-0227d21cc1c0/artifact/b0b0709b-f753-41e0-89c6-0970e5da820b_dandelion-flipclock-showcase.html>

![扫码下载与开源二维码](images/case-06-qrcode.png)

## 五、真机测试提前暴露的问题清单（效能与质量实证）

以下问题在模拟器阶段（API 24 / API 36 测试通过）均未暴露，插上 USB 真平板后被 ADB 自动化脚本与真机走查提前拦截，原始输出已存放在本仓库 [`docs/usb-test-logs/`](usb-test-logs/README.md)：

| # | 问题 | 归类 | 原始日志 / 证据位置 | 解决方式 |
|---|---|---|---|---|
| 1 | 系统桌面底座 `com.reuse.base` 循环抢前台，时钟启动后焦点被切回底座（`mCurrentFocus=...com.reuse.base/.MainActivity`） | 真机设备环境阻塞 | `usb-test-logs/console-first-run.log` 14:31:19 `FAIL: app_in_foreground_after_launch` | 测试脚本同 shell 先临时 `am force-stop` 底座再拉起时钟（不改系统文件，重启恢复） |
| 2 | Android 4.4（API 19）`adbd` 不支持 `adb exec-out` 流式截图，返回截图 **0 字节** | 真机测试链路阻塞 | `usb-test-logs/console-first-run.log` 14:31:22 `[WARN] bad screenshot ... (0 bytes)` | 改为 `screencap -p /sdcard/...` 落盘后 `adb pull` |
| 3 | Git Bash（MSYS）自动把 `/sdcard/...` 设备路径改写成 `C:/.../PortableGit/sdcard/...`，导致 `adb pull` 报 `adb: error: remote object ...` | 真机测试链路阻塞 | 会话工具返回 `adb: error: remote object 'C:/Users/.../PortableGit/sdcard/...'` | 测试命令统一加 `export MSYS_NO_PATHCONV=1` |
| 4 | 横屏软键盘全屏提取模式（IME extract mode）盖住设置 Dialog，输入后按键错位把端口框改成 `121233` / `112323`（真实用户横屏改域名也会遇到遮挡） | App 交互 / 自动化输入兼容 | `usb-test-logs/console-part2-run.log` 第 3、7 行 `EditTexts now: [..., '121233']`；图 5 实拍 | 输入后先按一次 BACK 退出全屏键盘再点按钮；复测非法地址拦截与断网回退均正常 |
| 5 | 首装旧内部签名包时 `uninstall=Failure` 导致签名冲突 | 真机安装环境 | `usb-test-logs/console-first-run.log` 14:31:03 `uninstall=Failure` | 安装前先 `pm uninstall` 旧签名包，正式干净安装流程已验证 PASS |
| 6 | 旧 WebView Chromium 33（`engine=old`）翻牌动画卡顿，而模拟器新版 WebView 正常 | App 内核兼容 | 真机日志 `cold start ... (Chromium 33 engine=old)`、设置页运行截图 | 保持 ES5 语法与兼容 `rotateX` 写法，启用旧内核 2D 降级方案 |

此外有 **1 项真机目视走查改进**：初版开关过长像滑块，经截图反馈后在约 10 秒内完成改码并重打包（见下方实测耗时表），改为 46×26dp 胶囊开关。

## 六、本次实测耗时（按会话命令时间与文件落盘时间核对，非估算）

| 阶段 | 起止时间（2026-12-28，北京时间） | 实测耗时 | 依据 |
|---|---|---|---|
| 工程脚手架与密钥生成 | 00:07:29（方案确认）→ 00:08:33（release 密钥库生成） | **约 1 分钟** | `keystore/flipclock-release.keystore` 文件 mtime |
| 首次独立编译打包脚本就绪并出包 | 01:23:50 决定写纯 Python 构建脚本 → 01:24:11 首次调用 `build_apk.py` → 01:24:27 第二次调用成功 | **单次完整编译+签名约 16 秒** | 会话工具调用时间戳间隔 |
| 从零到首个可安装包进入模拟器冒烟测试 | 00:07:29 方案确认 → 01:25:44 首次执行 `run_smoke_test.py` | **约 78 分钟（1 小时 18 分）** | 含原生 SNTP 客户端、NTP 多 IP 选优、设置面板、6 主题、农历集成、打包脚本编写与调试 |
| USB 真平板插好 → 完成多轮排障与开关缩短重打包 | 14:28:52（用户确认「插好了」）→ 14:54:15（新签名 APK 落盘） | **25 分 23 秒** | 用户消息时间戳 + `outputs/*.apk` mtime（14:54:05 改码 → 14:54:15 落盘，**改开关到出新包仅 10 秒**） |
| 商店文案 + 协议合规文档生成 | 14:41:01（用户下指令）→ 14:50:14（`01-App介绍与商店文案.md`、`02-用户协议.md` 等落盘） | **9 分 13 秒** | 用户消息时间戳 + 文件 mtime |
| 51 页源程序 PDF + 11 页说明书 PDF 生成 | 14:41:01 下指令 → 14:47:46 首次生成两份软著 PDF；最终版重跑 14:59:46 发命令 → 14:59:48 源码 PDF 落盘 → 15:00:39 说明书 PDF 落盘 | **首轮含写脚本共 6 分 45 秒**；脚本重跑两份 PDF **约 53 秒**（其中 51 页源码 PDF 落盘仅 **2 秒**） | 会话工具调用时间戳 + 两份 PDF 文件 mtime |

> 关于「传统方式耗时」：我没有把估算值写进本文冒充实测；个人以往手工写安卓与整理软著材料的对比口径，可在 Issue #97 回复中由我本人按实际经验补充说明。以上表格全部为本次真实运行时间戳可核对的数据。

## 七、附录：多轮原始 Prompt 实录（直接摘自会话记录，未润色）

开发过程并非只有一段提示词。初始需求写在项目内交接文档里，会话首条用户指令为「读工作文档。有问题跟我进行交互」（2026-12-27 23:59:53）及确认后的「4 项都已确认：包名 cn.dandelion.flipclock、名称『蒲公英翻页时钟』……」交互；后续几轮关键修改的用户原话如下（括号内为会话时间戳，均为可直接复用的自然语言 Prompt）：

**Prompt 1｜初始需求规格核心要点**（摘自初始需求交接文档，会话于 2026-12-28 00:07 确认开工）
> 把现有「底座里的翻页时钟功能包」改造成独立、通用、可公开发布的 Android 翻页时钟 APK。要求：
> 1. 入口重写为独立 MainActivity，去掉 com.reuse.base 底座接口、TimeAnchor 平台校时与 KioskHost 设备特征码，不保留 Launcher 替换、锁机、看门狗拉回前台等平台能力；资源改用 getAssets().open 读取；
> 2. 最低支持 Android 4.4（minSdkVersion 19）、targetSdkVersion 35，锁定横屏（sensorLandscape），在 1280×800、1024×600、1920×1080、4:3 等横屏比例不裁切；
> 3. WebView 保持 ES5 写法（var、XMLHttpRequest，不用 fetch / CSS 变量 / 箭头函数 / Grid），保留旧内核 2D 降级逻辑；
> 4. 用原生 Java 实现 SNTP（UDP 123）网络校时，支持自定义服务器与常用快捷服务器，断网回退本机时间并提示未校准；
> 5. 原生 Dialog 设置面板，SharedPreferences 持久化，仅申请 INTERNET 权限，无广告，普通 App 可正常返回和退出。

**Prompt 2｜要求上 USB 真平板测试**（2026-12-28 11:41:15）
> 你现在用插在usb上的平板进行实机测试吧

**Prompt 3｜补齐发布说明与上架材料**（2026-12-28 14:41:01）
> 你还得写一个APP的介绍，用于发布说明。另外，发布app还需要什么材料，你都准备一份

**Prompt 4｜设置页开关 UI 返工**（2026-12-28 14:53:06）
> 设置页中的滑动按钮设计的太长了，看上去像调节滑块，改一下，变短些，像个开关按钮

**Prompt 5｜发布到 WorkBuddy 供他人免费使用**（2026-12-28 21:30:09）
> 我怎么把这个app发布到workbuddy上让其他人免费使用呢？

**Prompt 6｜生成对外案例文章**（2026-12-28 23:33:48）
> 先按路 B 走，把案例文章发成公众号推文

## 八、心得与开源协议

对于学校里这种「想法很小、市面软件又看不上」的小工具需求，WorkBuddy 把「配环境、写代码、真机调试、文档排版、开源发布」串在了一条对话里。我作为非职业安卓开发者的角色，主要是把真实业务场景说清楚、把旧平板插上 USB、把不对劲的地方截图反馈回去。

本工程采用 **MIT License** 开源（见仓库根目录 [`LICENSE`](../LICENSE)），欢迎学校同行免费下载、二次修改或用于其他旧设备改造。
