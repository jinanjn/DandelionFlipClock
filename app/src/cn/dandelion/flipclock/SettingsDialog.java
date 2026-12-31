package cn.dandelion.flipclock;

import android.app.Activity;
import android.app.Dialog;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

/**
 * 原生全屏深色设置面板。所有设置即时写入 SharedPreferences，重启后保留。
 */
public final class SettingsDialog extends Dialog {
    private final MainActivity host;
    private final TimeSyncManager tm;
    private final Handler uiHandler = new Handler(Looper.getMainLooper());

    private Switch swNtp;
    private EditText etHost;
    private EditText etPort;
    private TextView tvSyncStatus;
    private RadioGroup rgTz;
    private RadioGroup rgTheme;
    private ScrollView rightScroll;
    private View aboutAnchor;

    private final Runnable statusTicker = new Runnable() {
        @Override
        public void run() {
            refreshSyncStatus();
            uiHandler.postDelayed(this, 1000L);
        }
    };

    // 主题色（深色面板）
    private static final int C_BG = Color.rgb(13, 19, 27);
    private static final int C_CARD = Color.rgb(23, 33, 46);
    private static final int C_TEXT = Color.rgb(232, 240, 248);
    private static final int C_SUB = Color.rgb(143, 163, 184);
    private static final int C_ACCENT = Color.rgb(91, 184, 255);

    public SettingsDialog(MainActivity activity, TimeSyncManager tm) {
        super(activity, android.R.style.Theme_Black_NoTitleBar_Fullscreen);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        this.host = activity;
        this.tm = tm;
        setCanceledOnTouchOutside(false);
        setCancelable(true);
        buildUi();
    }

    private int dp(float v) {
        return (int) (v * getContext().getResources().getDisplayMetrics().density + 0.5f);
    }

    private GradientDrawable roundBg(int color, int radiusDp, int strokeColor, int strokeDp) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(radiusDp));
        if (strokeDp > 0) g.setStroke(dp(strokeDp), strokeColor);
        return g;
    }

    private LinearLayout box(int orientation, int bgColor, int padDp) {
        LinearLayout l = new LinearLayout(getContext());
        l.setOrientation(orientation);
        if (bgColor != 0) l.setBackgroundDrawable(roundBg(bgColor, 12, 0, 0));
        int p = dp(padDp);
        l.setPadding(p, p, p, p);
        return l;
    }

    private LinearLayout.LayoutParams lp(int w, int h, float weight) {
        return new LinearLayout.LayoutParams(w, h, weight);
    }

    private TextView text(String s, float sp, int color, boolean bold) {
        TextView t = new TextView(getContext());
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        if (bold) t.setTypeface(null, 1);
        t.setLineSpacing(dp(2), 1.0f);
        return t;
    }

    private Button button(String label, int bgColor, final Runnable onClick) {
        Button b = new Button(getContext());
        b.setText(label);
        b.setTextSize(15);
        b.setTextColor(Color.WHITE);
        b.setAllCaps(false);
        b.setBackgroundDrawable(roundBg(bgColor, 8, 0, 0));
        b.setMinHeight(dp(44));
        b.setPadding(dp(14), dp(8), dp(14), dp(8));
        if (onClick != null) {
            b.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    onClick.run();
                }
            });
        }
        return b;
    }

    private TextView sectionTitle(String title) {
        TextView t = text(title, 16, C_ACCENT, true);
        t.setPadding(0, dp(10), 0, dp(8));
        return t;
    }

    private android.graphics.drawable.StateListDrawable thumbSelector() {
        android.graphics.drawable.StateListDrawable sd = new android.graphics.drawable.StateListDrawable();
        GradientDrawable on = new GradientDrawable();
        on.setShape(GradientDrawable.OVAL);
        on.setColor(Color.rgb(255, 255, 255));
        on.setSize(dp(20), dp(20));
        sd.addState(new int[]{android.R.attr.state_checked}, on);

        GradientDrawable off = new GradientDrawable();
        off.setShape(GradientDrawable.OVAL);
        off.setColor(Color.rgb(220, 230, 240));
        off.setSize(dp(20), dp(20));
        sd.addState(new int[]{}, off);
        return sd;
    }

    private android.graphics.drawable.StateListDrawable trackSelector() {
        android.graphics.drawable.StateListDrawable sd = new android.graphics.drawable.StateListDrawable();
        GradientDrawable on = new GradientDrawable();
        on.setShape(GradientDrawable.RECTANGLE);
        on.setCornerRadius(dp(13));
        on.setColor(Color.rgb(30, 158, 118)); // 开启：清晰翠绿胶囊轨道
        on.setStroke(dp(1), Color.rgb(90, 220, 175));
        on.setSize(dp(46), dp(26));
        sd.addState(new int[]{android.R.attr.state_checked}, on);

        GradientDrawable off = new GradientDrawable();
        off.setShape(GradientDrawable.RECTANGLE);
        off.setCornerRadius(dp(13));
        off.setColor(Color.rgb(48, 62, 78)); // 关闭：深灰胶囊轨道
        off.setStroke(dp(1), Color.rgb(110, 130, 152));
        off.setSize(dp(46), dp(26));
        sd.addState(new int[]{}, off);
        return sd;
    }

    private Switch switchRow(String label, boolean checked, String subHint,
                             CompoundButton.OnCheckedChangeListener l) {
        Switch sw = new Switch(getContext());
        sw.setText(label);
        sw.setTextSize(15);
        sw.setTextColor(C_TEXT);
        sw.setTextOn("");
        sw.setTextOff("");
        sw.setThumbDrawable(thumbSelector());
        sw.setTrackDrawable(trackSelector());
        sw.setSwitchMinWidth(dp(46));
        sw.setSwitchPadding(dp(12));
        sw.setChecked(checked);
        sw.setGravity(Gravity.CENTER_VERTICAL | Gravity.LEFT);
        sw.setPadding(dp(4), dp(8), dp(4), dp(8));
        sw.setMinHeight(dp(44));
        sw.setOnCheckedChangeListener(l);
        return sw;
    }

    private void buildUi() {
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout root = box(LinearLayout.VERTICAL, C_BG, 0);

        // 顶部标题栏
        LinearLayout header = box(LinearLayout.HORIZONTAL, 0, 0);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(18), dp(10), dp(18), dp(8));
        TextView title = text("蒲公英翻页时钟 · 设置", 20, C_TEXT, true);
        header.addView(title, lp(0, WindowManager.LayoutParams.WRAP_CONTENT, 1f));
        Button aboutBtn = button("软件介绍", Color.rgb(36, 74, 96), new Runnable() {
            @Override
            public void run() {
                jumpToAbout();
            }
        });
        aboutBtn.setTextSize(14);
        LinearLayout.LayoutParams abLp = lp(WindowManager.LayoutParams.WRAP_CONTENT, dp(44), 0);
        abLp.rightMargin = dp(10);
        header.addView(aboutBtn, abLp);
        Button done = button("完成并返回时钟", Color.rgb(38, 108, 176), new Runnable() {
            @Override
            public void run() {
                if (!commitServerInputs(false)) return;
                dismiss();
            }
        });
        header.addView(done, lp(WindowManager.LayoutParams.WRAP_CONTENT, dp(44), 0));
        root.addView(header, lp(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.WRAP_CONTENT, 0));

        // 左右双栏（带滚动，适配 800×480 / 1024×600 等小高度横屏）
        LinearLayout cols = new LinearLayout(getContext());
        cols.setOrientation(LinearLayout.HORIZONTAL);
        int cp = dp(12);
        cols.setPadding(cp, 0, cp, dp(8));

        LinearLayout leftCol = box(LinearLayout.VERTICAL, 0, 0);
        ScrollView leftScroll = new ScrollView(getContext());
        leftScroll.addView(leftCol);
        LinearLayout rightCol = box(LinearLayout.VERTICAL, 0, 0);
        rightScroll = new ScrollView(getContext());
        rightScroll.addView(rightCol);

        LinearLayout.LayoutParams lcLp = lp(0, WindowManager.LayoutParams.MATCH_PARENT, 1f);
        lcLp.rightMargin = dp(6);
        LinearLayout.LayoutParams rcLp = lp(0, WindowManager.LayoutParams.MATCH_PARENT, 1f);
        rcLp.leftMargin = dp(6);
        cols.addView(leftScroll, lcLp);
        cols.addView(rightScroll, rcLp);
        root.addView(cols, lp(WindowManager.LayoutParams.MATCH_PARENT, 0, 1f));

        buildLeft(leftCol);
        buildRight(rightCol);

        // 防止对话框一打开就自动聚焦服务器输入框并弹出软键盘遮挡选项
        root.setFocusable(true);
        root.setFocusableInTouchMode(true);
        root.requestFocus();

        setContentView(root);
        Window w = getWindow();
        if (w != null) {
            w.setLayout(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT);
            w.setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN, WindowManager.LayoutParams.FLAG_FULLSCREEN);
            w.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        }
    }

    private void buildLeft(LinearLayout col) {
        LinearLayout card = box(LinearLayout.VERTICAL, C_CARD, 14);
        col.addView(card, lpMatchWrap());

        card.addView(sectionTitle("NTP 网络校时（联网仅用于向所选服务器请求时间）"), lpMatchWrap());

        swNtp = (Switch) switchRow("启用 NTP 自动校时（默认开启）", tm.isNtpEnabled(), null,
                new CompoundButton.OnCheckedChangeListener() {
                    @Override
                    public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) {
                        tm.setNtpEnabled(isChecked);
                        refreshSyncStatus();
                    }
                });
        card.addView(swNtp, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // 服务器 + 端口输入行
        LinearLayout addrRow = box(LinearLayout.HORIZONTAL, 0, 0);
        addrRow.setGravity(Gravity.CENTER_VERTICAL);
        addrRow.setPadding(0, dp(8), 0, dp(4));

        LinearLayout hostWrap = new LinearLayout(getContext());
        hostWrap.setOrientation(LinearLayout.VERTICAL);
        hostWrap.addView(text("NTP 服务器（域名或 IP）", 12, C_SUB, false), lpMatchWrap());
        etHost = input(tm.getNtpHost(), false);
        hostWrap.addView(etHost, lpMatchWrap());

        LinearLayout.LayoutParams hwLp = lp(0, WindowManager.LayoutParams.WRAP_CONTENT, 1f);
        hwLp.rightMargin = dp(8);
        addrRow.addView(hostWrap, hwLp);

        LinearLayout portWrap = new LinearLayout(getContext());
        portWrap.setOrientation(LinearLayout.VERTICAL);
        portWrap.addView(text("端口", 12, C_SUB, false), lpMatchWrap());
        etPort = input(String.valueOf(tm.getNtpPort()), true);
        portWrap.addView(etPort, lpMatchWrap());
        addrRow.addView(portWrap, lp(dp(78), WindowManager.LayoutParams.WRAP_CONTENT, 0));

        card.addView(addrRow, lpMatchWrap());

        // 常用服务器快捷按钮
        card.addView(text("常用服务器（点击填入并同步）：", 12, C_SUB, false), lpMatchWrap());
        final String[][] presets = {
                {"ntp.cnnic.cn", "国家授时"},
                {"ntp.aliyun.com", "阿里云"},
                {"ntp.tencent.com", "腾讯云"},
                {"pool.ntp.org", "Pool"}
        };
        LinearLayout quickRow = box(LinearLayout.HORIZONTAL, 0, 0);
        quickRow.setPadding(0, dp(4), 0, dp(6));
        for (int i = 0; i < presets.length; i++) {
            final String hostName = presets[i][0];
            Button qb = button(presets[i][1], Color.rgb(40, 54, 72), new Runnable() {
                @Override
            public void run() {
                etHost.setText(hostName);
                etPort.setText("123");
                if (!tm.isNtpEnabled()) {
                    swNtp.setChecked(true);
                }
                if (commitServerInputs(true)) {
                    tm.syncNowManual();
                }
                refreshSyncStatus();
            }
            });
            qb.setTextSize(13);
            LinearLayout.LayoutParams qLp = lp(0, dp(38), 1f);
            if (i < presets.length - 1) qLp.rightMargin = dp(6);
            quickRow.addView(qb, qLp);
        }
        card.addView(quickRow, lpMatchWrap());

        Button syncBtn = button("立即同步", Color.rgb(28, 118, 98), new Runnable() {
            @Override
            public void run() {
                if (!commitServerInputs(true)) return;
                if (!tm.isNtpEnabled()) {
                    Toast.makeText(getContext(), "请先开启「启用 NTP 自动校时」开关", Toast.LENGTH_LONG).show();
                    return;
                }
                tm.syncNowManual();
                refreshSyncStatus();
            }
        });
        card.addView(syncBtn, lpMatchWrap());

        LinearLayout statusBox = box(LinearLayout.VERTICAL, Color.rgb(14, 22, 32), 10);
        LinearLayout.LayoutParams sbLp = lpMatchWrap();
        sbLp.topMargin = dp(8);
        card.addView(statusBox, sbLp);
        tvSyncStatus = text("", 13, C_TEXT, false);
        statusBox.addView(tvSyncStatus, lpMatchWrap());

        // 时区选择
        card.addView(sectionTitle("显示时区"), lpMatchWrap());
        rgTz = new RadioGroup(getContext());
        rgTz.setOrientation(RadioGroup.VERTICAL);
        RadioButton rbSys = radio("跟随系统时区（当前设备：" + tm.effectiveTzLabel() + "）");
        RadioButton rbSh = radio("中国标准时间 Asia/Shanghai（UTC+8）");
        rgTz.addView(rbSys, lpMatchWrap());
        rgTz.addView(rbSh, lpMatchWrap());
        rgTz.setOnCheckedChangeListener(new RadioGroup.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(RadioGroup group, int checkedId) {
                if (checkedId == rbSh.getId()) {
                    tm.setTzMode(TimeSyncManager.TZ_SHANGHAI);
                } else if (checkedId == rbSys.getId()) {
                    tm.setTzMode(TimeSyncManager.TZ_SYSTEM);
                }
            }
        });
        if (TimeSyncManager.TZ_SHANGHAI.equals(tm.getTzMode())) rbSh.setChecked(true);
        else rbSys.setChecked(true);
        card.addView(rgTz, lpMatchWrap());
        TextView tzNote = text("说明：时钟与日期按上方所选时区显示；农历、节气与干支始终按北京时间计算。NTP 无密码认证，仅作普通显示用途。", 12, C_SUB, false);
        card.addView(tzNote, lpMatchWrap());
    }

    private void buildRight(LinearLayout col) {
        LinearLayout card = box(LinearLayout.VERTICAL, C_CARD, 14);
        col.addView(card, lpMatchWrap());

        card.addView(sectionTitle("外观与屏幕"), lpMatchWrap());
        card.addView(text("主题配色（选择后立即生效并记住）：", 13, C_SUB, false), lpMatchWrap());

        rgTheme = new RadioGroup(getContext());
        rgTheme.setOrientation(RadioGroup.VERTICAL);
        // 3 行 × 2 列 放进 RadioGroup 不便于直接查 id，改用 Grid 或 2 列垂直容器 + 手控选中态；
        // 这里用 RadioGroup 包每行一个水平 LinearLayout 不支持（RadioGroup 只认直接子 RadioButton），
        // 因此纵向排列 6 项，间距紧凑，清晰直观。
        for (int i = 0; i < ThemePresets.NAMES.length; i++) {
            final RadioButton rb = radio(ThemePresets.NAMES[i]);
            LinearLayout.LayoutParams rlp = lpMatchWrap();
            rlp.topMargin = dp(2);
            rlp.bottomMargin = dp(2);
            rgTheme.addView(rb, rlp);
            final int idx = i;
            rb.setTag(Integer.valueOf(idx));
        }
        rgTheme.setOnCheckedChangeListener(new RadioGroup.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(RadioGroup group, int checkedId) {
                for (int i = 0; i < group.getChildCount(); i++) {
                    View v = group.getChildAt(i);
                    if (v instanceof RadioButton && v.getId() == checkedId) {
                        Object tag = v.getTag();
                        if (tag instanceof Integer) {
                            tm.setThemeIndex(((Integer) tag).intValue());
                            tm.requestImmediatePageRefresh();
                        }
                        break;
                    }
                }
            }
        });
        int selTheme = tm.getThemeIndex();
        for (int i = 0; i < rgTheme.getChildCount(); i++) {
            View v = rgTheme.getChildAt(i);
            Object tag = v.getTag();
            if (tag instanceof Integer && ((Integer) tag).intValue() == selTheme) {
                rgTheme.check(v.getId());
                break;
            }
        }
        card.addView(rgTheme, lpMatchWrap());

        Switch swKeep = (Switch) switchRow("保持屏幕常亮（仅时钟在前台时生效）", tm.isKeepScreenOn(), null,
                new CompoundButton.OnCheckedChangeListener() {
                    @Override
                    public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) {
                        tm.setKeepScreenOn(isChecked);
                        host.applyKeepScreenOn();
                    }
                });
        card.addView(swKeep, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        Switch swH12 = (Switch) switchRow("12 小时制显示（顶部标注上午/下午）", tm.isHour12(), null,
                new CompoundButton.OnCheckedChangeListener() {
                    @Override
                    public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) {
                        tm.setHour12(isChecked);
                    }
                });
        card.addView(swH12, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // 软件介绍：开发初衷 + 学校介绍 + 月捐海报（图片内置本地，离线可看）
        LinearLayout aboutCard = box(LinearLayout.VERTICAL, Color.rgb(14, 22, 32), 12);
        LinearLayout.LayoutParams acLp = lpMatchWrap();
        acLp.topMargin = dp(14);
        card.addView(aboutCard, acLp);
        aboutAnchor = aboutCard;

        aboutCard.addView(sectionTitle("软件介绍 · 开发初衷与蒲公英中学"), lpMatchWrap());
        String origin = "这款软件源于蒲公英中学里一批被淘汰的旧安卓平板。它们跑不动大型软件，却完全能胜任一块安静走时的桌面时钟。"
                + "我们把闲置设备重新点亮，将原嵌于学校自研 AI 问学系统中的时钟模块剥离出来，重写成这款独立、干净的小应用。\n"
                + "做它时只想守好几件事：字要够大，教室后排也能一眼看清；时间要准，用 NTP 自动校时，插电就不用管；"
                + "除了公历，也把农历、干支与十二时辰放在同一屏，让老传统融进每天的抬头一瞥。\n"
                + "旧平板不必急着丢弃——换一块合适的土壤，依然能发芽、开花。这也是这款时钟叫「蒲公英」的原因。";
        TextView originTv = text(origin, 13, Color.rgb(214, 228, 240), false);
        originTv.setLineSpacing(dp(3), 1.12f);
        aboutCard.addView(originTv, lpMatchWrap());

        TextView schoolSub = text("蒲公英中学（民办非营利 · 公益性学校）", 14, C_TEXT, true);
        schoolSub.setPadding(0, dp(12), 0, dp(4));
        aboutCard.addView(schoolSub, lpMatchWrap());
        String schoolText = "蒲公英中学建于2005年8月，是北京市第一所民办非营利性的、公益性的，专门为农民工子女创办的初级中学。"
                + "学校是在政府和社会力量的共同努力中诞生和成长，致力于教育公平与优质教育手拉手的探索，为国家更加美好的明天尽一份力量。";
        TextView schoolTv = text(schoolText, 13, Color.rgb(200, 216, 232), false);
        schoolTv.setLineSpacing(dp(3), 1.1f);
        aboutCard.addView(schoolTv, lpMatchWrap());

        TextView donateSub = text("支持学校：公益月捐（点击图片可放大扫码）", 13, Color.rgb(251, 191, 36), true);
        donateSub.setPadding(0, dp(14), 0, dp(4));
        aboutCard.addView(donateSub, lpMatchWrap());

        LinearLayout posterWrap = box(LinearLayout.VERTICAL, Color.rgb(8, 12, 18), 8);
        ImageView poster = new ImageView(getContext());
        poster.setImageResource(R.drawable.school_poster);
        poster.setAdjustViewBounds(true);
        poster.setScaleType(ImageView.ScaleType.FIT_CENTER);
        poster.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                showPosterDialog();
            }
        });
        posterWrap.addView(poster, lp(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.WRAP_CONTENT, 0));
        TextView posterCap = text("「他眼里的光，不该只停在这一刻」· 离线可看", 11, C_SUB, false);
        posterCap.setGravity(Gravity.CENTER);
        posterCap.setPadding(0, dp(4), 0, 0);
        posterWrap.addView(posterCap, lpMatchWrap());
        aboutCard.addView(posterWrap, lpMatchWrap());

        // 关于 / 隐私 / 版权
        card.addView(sectionTitle("隐私与版权说明"), lpMatchWrap());
        String privacy = "· 本应用不收集、不上传任何个人信息，不含广告或统计 SDK，不读取设备标识。\n"
                + "· 仅在你开启 NTP 校时时，向你设置的 NTP 服务器发起 UDP 123（或自定义端口）时间请求。\n"
                + "· 退出方式：按系统返回键，或点击下方「退出时钟」；可正常卸载，不修改默认桌面。\n"
                + "· 版本：1.0.0（适用 Android 4.4 及以上）\n"
                + "· 农历/节气：农历查表数据与节气数据（部分参考开源 lunar_python，MIT License）。\n"
                + "· 版权：源于蒲公英中学（DandelionSchool）自研 AI 问学系统衍生项目，现独立开源（MIT）。";
        card.addView(text(privacy, 12, C_SUB, false), lpMatchWrap());

        LinearLayout exitRow = box(LinearLayout.HORIZONTAL, 0, 0);
        LinearLayout.LayoutParams erLp = lpMatchWrap();
        erLp.topMargin = dp(12);
        exitRow.setPadding(0, erLp.topMargin, 0, 0);
        Button exitBtn = button("退出时钟应用", Color.rgb(138, 44, 48), new Runnable() {
            @Override
            public void run() {
                commitServerInputs(false);
                dismiss();
                host.exitApp();
            }
        });
        exitRow.addView(exitBtn, lp(WindowManager.LayoutParams.MATCH_PARENT, dp(46), 1f));
        card.addView(exitRow, erLp);
    }

    private void jumpToAbout() {
        if (rightScroll == null || aboutAnchor == null) return;
        rightScroll.post(new Runnable() {
            @Override
            public void run() {
                int[] loc = new int[2];
                int[] rl = new int[2];
                aboutAnchor.getLocationOnScreen(loc);
                rightScroll.getLocationOnScreen(rl);
                int y = rightScroll.getScrollY() + loc[1] - rl[1] - dp(6);
                rightScroll.smoothScrollTo(0, Math.max(0, y));
            }
        });
    }

    private void showPosterDialog() {
        final Dialog dlg = new Dialog(getContext(), android.R.style.Theme_Black_NoTitleBar_Fullscreen);
        LinearLayout rootF = new LinearLayout(getContext());
        rootF.setOrientation(LinearLayout.VERTICAL);
        rootF.setBackgroundColor(Color.rgb(3, 6, 10));
        rootF.setPadding(dp(16), dp(12), dp(16), dp(10));

        ImageView big = new ImageView(getContext());
        big.setImageResource(R.drawable.school_poster);
        big.setScaleType(ImageView.ScaleType.FIT_CENTER);
        rootF.addView(big, lp(WindowManager.LayoutParams.MATCH_PARENT, 0, 1f));

        TextView tip = text("微信「扫一扫」可识别图中月捐码 · 点击屏幕任意位置返回", 13, Color.rgb(200, 216, 232), false);
        tip.setGravity(Gravity.CENTER);
        tip.setPadding(0, dp(8), 0, 0);
        rootF.addView(tip, lp(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.WRAP_CONTENT, 0));

        rootF.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                dlg.dismiss();
            }
        });
        dlg.setContentView(rootF);
        Window w = dlg.getWindow();
        if (w != null) {
            w.setLayout(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT);
            w.setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN, WindowManager.LayoutParams.FLAG_FULLSCREEN);
        }
        dlg.show();
    }

    private EditText input(String val, boolean number) {
        EditText e = new EditText(getContext());
        e.setText(val);
        e.setTextSize(14);
        e.setTextColor(C_TEXT);
        e.setSingleLine(true);
        e.setSelectAllOnFocus(true);
        if (number) e.setInputType(InputType.TYPE_CLASS_NUMBER);
        e.setBackgroundDrawable(roundBg(Color.rgb(11, 17, 25), 6, Color.rgb(52, 70, 92), 1));
        e.setPadding(dp(10), dp(6), dp(10), dp(6));
        return e;
    }

    private RadioButton radio(String s) {
        RadioButton r = new RadioButton(getContext());
        r.setText(s);
        r.setTextSize(14);
        r.setTextColor(C_TEXT);
        r.setMinHeight(dp(38));
        return r;
    }

    private LinearLayout.LayoutParams lpMatchWrap() {
        return lp(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.WRAP_CONTENT, 0);
    }

    private boolean commitServerInputs(boolean showToastErr) {
        String host = etHost.getText().toString();
        String portStr = etPort.getText().toString().trim();
        try {
            String clean = NtpClient.sanitizeHost(host);
            int port;
            try {
                port = Integer.parseInt(portStr);
            } catch (NumberFormatException nfe) {
                throw new IllegalArgumentException("端口号请填写 1–65535 的整数");
            }
            if (port < 1 || port > 65535) throw new IllegalArgumentException("端口号应在 1–65535 之间");
            boolean changed = !clean.equalsIgnoreCase(tm.getNtpHost()) || port != tm.getNtpPort();
            tm.setNtpHost(clean);
            tm.setNtpPort(port);
            if (changed) {
                tm.onServerConfigChanged();
            }
            return true;
        } catch (IllegalArgumentException e) {
            Toast.makeText(getContext(), e.getMessage(), Toast.LENGTH_LONG).show();
            return false;
        }
    }

    private void refreshSyncStatus() {
        if (tvSyncStatus == null) return;
        StringBuilder sb = new StringBuilder();
        boolean cal = tm.isCalibrated();
        sb.append("当前状态：").append(cal ? "● 已校准（NTP 对时生效）" : (tm.isNtpEnabled() ? "● 未校准（使用本机系统时间）" : "○ 已关闭校时（本机时间）"));
        sb.append('\n').append("最近结果：").append(tm.getLastMessage());
        sb.append('\n').append("上次成功同步：").append(tm.formatTimeHM(tm.getLastSuccessAt(), true));
        if (tm.getLastSuccessAt() > 0) {
            sb.append("\n当前时间偏差补偿：").append(NtpClient.formatOffset(tm.currentOffsetMs())).append(" ms");
        }
        tvSyncStatus.setText(sb.toString());
        tvSyncStatus.setTextColor(cal ? Color.rgb(134, 239, 172) : C_TEXT);
    }

    @Override
    protected void onStart() {
        super.onStart();
        refreshSyncStatus();
        uiHandler.removeCallbacks(statusTicker);
        uiHandler.post(statusTicker);
        host.applyKeepScreenOn();
    }

    @Override
    protected void onStop() {
        uiHandler.removeCallbacks(statusTicker);
        super.onStop();
        host.applyKeepScreenOn();
        host.scheduleRefreshFromSettings();
    }
}
