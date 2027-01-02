# 蒲公英翻页时钟 DandelionFlipClock

<p align="left"><img src="docs/icon.png" width="96" height="96" alt="icon"></p>

**一款轻量、纯净、支持 NTP 网络校时的安卓横屏翻页时钟** —— 翻页动画、农历/干支/节气、北京时间农历独立锚定、6 套主题配色、12/24 小时制、NTP 离线回退与断网自动恢复。免费、无广告、无内购、不收集任何个人信息，仅申请 `INTERNET` 联网权限。

- **系统要求**：Android 4.4（API 19）及以上（`minSdk 19` / `targetSdk 35`，横屏全屏沉浸显示）
- **直接下载安装包**：[前往 Releases 下载最新正式版 APK](https://github.com/jinanjn/DandelionFlipClock/releases/latest)
- **包名**：`cn.dandelion.flipclock` ｜ **当前版本**：`1.0.0`（versionCode 1）
- **固定短网址（免登录下载介绍页，最推荐转发）**：<https://jinanjn.github.io/DandelionFlipClock/>
- **在线介绍与免登录下载页**：[蒲公英翻页时钟展示页](https://static.workbuddy.cn/community/draft/d6d761d0-dc93-4073-9f90-0227d21cc1c0/artifact/b0b0709b-f753-41e0-89c6-0970e5da820b_dandelion-flipclock-showcase.html)
- **详细文档**：[发布说明与使用说明](发布说明与使用说明.md) · [隐私政策](隐私政策.md) · [App 介绍与文案](发布材料/01-App介绍与商店文案.md)

## 界面预览（真机实拍）

<p float="left">
  <img src="docs/screenshots/01-default.png" width="48%" alt="默认冰蓝主题" />
  <img src="docs/screenshots/02-settings.png" width="48%" alt="原生设置面板" />
  <img src="docs/screenshots/03-orange-12h.png" width="48%" alt="暖橙主题与12小时制" />
  <img src="docs/screenshots/04-uncalibrated.png" width="48%" alt="未校准角标与离线回退" />
  <img src="docs/screenshots/05-about-origin.png" width="48%" alt="软件介绍：开发初衷与学校介绍" />
  <img src="docs/screenshots/06-about-school.png" width="48%" alt="软件介绍：内置公益月捐海报" />
</p>

## 功能亮点

- **机械翻页动画**：经典分片翻牌过渡，支持老内核 2D 降级渲染（Chromium 33 等老旧平板同样流畅）。
- **准确时间**：内置纯 Java SNTP v4 客户端，3 次采样取最小延迟，多 IP 容错、失败退避自动重试（30s → 1m → 5m），系统时间不准也能校准显示。
- **农历与节气**：干支、生肖、农历日期、节气、十二时辰齐全；时钟随所选时区走时，农历与节气始终按北京时间计算。
- **高自由度外观**：6 套预设主题（冰蓝冷光、纯白冷光、暖橙复古、荧光绿终端、红字夜光、青碧湖光），支持 12/24 小时制、保持屏幕常亮、时区选择。
- **软件介绍与公益初心**：设置顶栏新增「软件介绍」快捷入口，讲述淘汰旧平板重生的开发初衷，内置蒲公英中学介绍与公益月捐海报（本地打包、离线可看、点击全屏放大方便微信扫码）；应用图标为琥珀金「辰」字双翻牌。
- **安全纯净**：无桌面启动器锁定、无设备管理员权限、无锁屏、无第三方统计 SDK，随时可从系统设置正常卸载。

---

## 工程开发说明（源码构建）

- 包名：`cn.dandelion.flipclock` ｜ 名称：蒲公英翻页时钟
- 版本：`1.0.0`（versionCode 1）｜ `minSdk 19`（Android 4.4） / `targetSdk 35`
- 完全独立于底座工程：不依赖 `com.reuse.*`、无 DexClassLoader 外部模块加载、无 TimeAnchor 平台校时、无 `KioskHost` 特征码/备注、无设备管理员/LockTask/Launcher 替换/看门狗。
- 详细使用说明、发布校验值与隐私说明见：
  - `发布说明与使用说明.md`
  - `隐私政策.md`

## 一、目录结构

```text
app/
  AndroidManifest.xml            # 仅 INTERNET 权限、sensorLandscape、configChanges
  res/                           # strings、styles、五档自适应启动图标
  assets/clock/
    index.html                   # ES5 翻页时钟页面（老内核 2D 降级、农历干支节气、北京时间农历）
    clock.json                   # 默认外观配色与字号说明
    THIRD_PARTY_NOTICES.txt      # lunar-python MIT 许可声明（随 APK 分发）
  src/cn/dandelion/flipclock/
    MainActivity.java            # 全屏沉浸、WebView 拦截 /clock.json 与 /__time、齿轮/长按设置、前后台生命周期
    SettingsDialog.java          # 原生全屏双栏深色设置面板（含「软件介绍」板块：开发初衷/学校/月捐大图）
    TimeSyncManager.java         # NTP 开关/服务器/端口/时区/主题/常亮/12h 持久化与定时/退避调度
    NtpClient.java               # 纯 Java SNTP v4 48 字节实现，3 次采样取最小延迟，多 IP 与 DNS 重试
    ThemePresets.java            # 6 套预设配色输出为 /clock.json
platform/android-35/android.jar  # 本工程自带编译用 android.jar（不参与运行时）
keystore/                        # 独立 release 签名密钥与密码（.gitignore 已忽略，务必备份）
source/                          # 交接时提供的原始模块源码副本，仅作只读参考，未改动
tools/
  build_apk.py                   # 纯 Python 独立构建+签名脚本（推荐入口，无需 Gradle/PowerShell）
  postprocess_apk.py             # 修正 APK zip 条目分隔符并写入 classes.dex
  verify_calendar.js             # 农历/立春干支/跨时区显示与北京时间农历单元测试（Node 运行）
  run_acceptance_test.py         # uiautomator 真实点击交互验收测试脚本
  run_smoke_test.py              # 冒烟测试脚本
  pull_shot.py                   # 设备截图拉取（兼容 MTK 竖屏面板横屏旋转转正）
  run_usb_tablet_test.py         # 非 root 安卓 4.4 USB 真平板黑盒验收（adb pull 兼容/底座 Home 压制/飞行模式恢复）
  make_pdf.py                    # 零依赖纯 Python PDF 生成器（Courier+STSong 中文、图片内嵌）
  make_icon.py                   # 按原图标比例高清重绘商店图标（1024/512 等）
  make_copyright_docs.py         # 生成软著源程序鉴别材料 PDF 与用户操作说明书 PDF
  build_release_site.py          # 生成官网落地页与商店精选截图包
outputs/                         # 签名 release APK 与 SHA256SUMS.txt
发布材料/                        # 商店文案、用户协议、隐私网页、权限自评、证书指纹、软著材料与官网落地页
```
```

## 二、如何构建 release APK

本机环境要求：JDK 17、Android SDK build-tools 36.1.0（`aapt2` / `d8.jar` / `zipalign` / `apksigner.jar`）、Python 3。

> 为什么不能直接在工程目录跑 aapt2？工程路径包含中文（`D:\AIwork\翻页时钟apk\...`），Windows 版 `aapt2` 对非 ASCII 路径支持有缺陷。构建脚本会自动在系统临时目录创建纯英文构建目录（`%TEMP%/flipclock_apk_build`）完成编译与打包，再把成品拷回 `outputs/`。

**推荐方式（纯 Python，跨 shell）：**

```bash
python tools/build_apk.py
# 指定新版本号升级打包：
python tools/build_apk.py --version-code 2 --version-name 1.0.1
```

**备选方式（PowerShell 脚本）：**

也可在 Windows PowerShell 中执行 `./build.ps1 -VersionCode 1 -VersionName 1.0.0`（逻辑与 Python 版一致，v1+v2 签名并输出 `SHA256SUMS.txt`）。

打包完成后：
- 产物位于 `outputs/DandelionFlipClock-v<版本>-android4.4plus.apk`
- 哈希位于 `outputs/SHA256SUMS.txt`

### 签名密钥说明（重要）
- 密钥库文件：`keystore/flipclock-release.keystore`（alias `flipclock`，RSA 2048，有效期 30 年）。
- 密码配置：`keystore/keystore.properties`（仅本机使用）。
- **务必将整个 `keystore/` 目录离线备份**。丢失 keystore 意味着后续版本无法以相同签名覆盖升级；不要把 keystore 或密码上传到任何公开仓库（`.gitignore` 已默认忽略）。
- 同签名升级：`adb install -r <新APK>` 可保留用户设置覆盖安装；不同签名需先卸载（会清空本应用 SharedPreferences）。

## 三、关键实现要点

1. **本地沙箱页面**：`loadDataWithBaseURL("https://flipclock.local/clock/", ...)` 加载 assets 里的 `index.html`，`shouldInterceptRequest` 拦截 `/clock.json` 与 `/__time`，非 `flipclock.local` 的一切 URL 一律返回空响应——页面本身永远不可能发起外部网络连接。同时关闭了 `allowFileAccess` / `allowContentAccess`。
2. **时间校准与显示分离**：Java 端 `/__time` 返回校准后的真实 UTC epoch 毫秒（`now`）与显示用 `tzOffsetMin`；前端 `now() = baseServer + (Date.now() - baseLocal)` 连续走时，时钟/公历用 `tzOffsetMin` 偏移后按 UTC 字段读取，农历/干支/节气固定按 `UTC+8` 偏移计算，互不干扰。
3. **前端自动同步**：原生同步状态变化时主动 `evaluateJavascript` 调用页面 `__refreshTime()` 刷新，页面自身也每 60 秒本地拉取一次 `__time`（带 10 秒看门狗防止老 WebView 休眠恢复后 XHR 挂死标志位），页面定时器不发起任何外网请求。

## 四、测试工具链备忘

- 历法与时区单元测试：`node tools/verify_calendar.js`。
- 交互验收（真点击，需要设备已连接且允许 `adb root` 时校验更精确）：`python -u tools/run_acceptance_test.py <设备序列号> <截图前缀>`。
- 注意：本机若只有 4 核 CPU，请勿同时跑两台软渲染（swiftshader）模拟器的 `uiautomator` 测试，容易造成系统 SystemUI 卡顿 ANR，应逐台顺序执行。
- **SM108（`0123456789ABCDEF`）USB 真平板注意事项**：
  1. 该机 `com.reuse.base` 是唯一 HOME 桌面且有 `REORDER_TASKS` 权限，其进程循环会把所有非自身任务（含系统计算器）拉回底座页。测试时须在同一条 shell 中 `am force-stop com.reuse.base; am start -n cn.dandelion.flipclock/.MainActivity` 启动，测试期间不要发 `KEYCODE_HOME`（否则唤醒底座抢屏循环）。测试完恢复底座桌面用 `am start -a android.intent.action.MAIN -c android.intent.category.HOME`。
  2. 该机安卓 4.4 的 `adbd` 不支持 `exec-out`（5.0+ 协议），uiautomator XML 与截图需先落 `/sdcard` 再 `adb pull`。
  3. Windows 旧版 `adb pull` 的本地目标路径**不能含中文**（否则报 `cannot create file/directory`），一律传相对英文路径如 `work/...`。
  4. 该机物理帧缓冲为竖屏 `800x1280`，画面需**顺时针旋转 90°**（即连续 3 次 `rotate_ccw90`）才是正立 `1280x800` 图。
  5. 清空输入框用单条 `adb shell input keyevent 67 67 ...`（传多个键码，单进程 2 秒完成），不要串联多个 `input keyevent 67` 子命令。

## 五、发布上架材料包

所有发布介绍文案、商店素材与资质申请草稿统一放在 `发布材料/` 目录，入口文档为 `发布材料/00-发布材料总清单与上架指引.md`：
- `01-App介绍与商店文案.md`：商店一句话简介、长短详细介绍、首发更新日志、关键词与审核备注。
- `02-用户协议.md`、`privacy-独立版.html`、`terms-独立版.html`：用户协议与可直接托管的网页版协议。
- `04-权限与数据安全自评表.md`：国内商店隐私问卷与 Google Play Data Safety 逐项填写答案。
- `05-签名证书指纹与包信息.md`：证书 MD5（`db3c40e03b402644b1d29ec28add3aab`）、SHA-1、SHA-256 指纹。
- `图标素材/`：高清重绘 1024/512 等规格图标；`商店截图/`：精选 5 张实拍截图。
- `软著申请材料/`：软著登记填报草稿、源程序鉴别材料 PDF（51 页，每页 50 行）、用户操作说明书 PDF（11 页带图）。
- `官网落地页/`：自包含静态产品官网（`index.html` 内置 APK 下载链接、`privacy.html`、`terms.html`），上传到任意静态托管即可同时获得官网、隐私政策、用户协议与 APK 直链 4 个公网地址。
