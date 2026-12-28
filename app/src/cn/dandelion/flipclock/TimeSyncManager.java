package cn.dandelion.flipclock;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 管理 NTP 校时配置、后台同步、定时/退避调度与对时状态。
 * 网络请求只在 App 前台运行期间触发；不联网上传任何信息，只发 SNTP 请求。
 */
public final class TimeSyncManager {
    public interface Listener {
        void onSyncStateChanged();
        void onRequestPageRefresh();
    }

    public static final String TZ_SYSTEM = "system";
    public static final String TZ_SHANGHAI = "Asia/Shanghai";
    private static final long PERIOD_MS = 6L * 60L * 60L * 1000L; // 6 小时定时同步
    private static final long[] BACKOFF_MS = {30_000L, 60_000L, 300_000L}; // 30s -> 1m -> 5m

    private final SharedPreferences prefs;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private Listener listener;

    // 运行时状态（volatile 供 WebView 拦截线程安全读取）
    private volatile long offsetMs = 0L;
    private volatile boolean calibrated = false;
    private volatile long lastSuccessAt = 0L;   // 本次进程内最近一次成功时刻
    private volatile long lastSavedSuccessAt;   // 历史持久化的上次成功时刻（展示用）
    private volatile String lastMessage = "正在等待首次对时…";
    private volatile boolean syncing = false;
    private volatile int failStreak = 0;
    private volatile boolean running = false;
    private volatile long nextScheduledAt = 0L;

    private final Runnable syncRunnable = new Runnable() {
        @Override
        public void run() {
            if (!running) return;
            if (!isNtpEnabled()) return;
            startSync(false);
        }
    };

    public TimeSyncManager(Context ctx) {
        prefs = ctx.getApplicationContext().getSharedPreferences("flipclock_prefs", Context.MODE_PRIVATE);
        lastSavedSuccessAt = prefs.getLong("last_success_at", 0L);
        lastMessage = prefs.getBoolean("ntp_enabled", true)
                ? "尚未完成本次校时，正在尝试同步…"
                : "NTP 校时已关闭，使用本机系统时间";
    }

    public void setListener(Listener l) {
        this.listener = l;
    }

    public void start() {
        running = true;
        scheduleInitial();
    }

    public void stop() {
        running = false;
        mainHandler.removeCallbacks(syncRunnable);
        // 保留 nextScheduledAt 供 onResume 恢复剩余定时；若当时正在同步则标记需要恢复后补排
        if (nextScheduledAt == 0L) nextScheduledAt = System.currentTimeMillis() + 2000L;
    }

    private void scheduleInitial() {
        mainHandler.removeCallbacks(syncRunnable);
        if (!isNtpEnabled()) return;
        long now = System.currentTimeMillis();
        if (nextScheduledAt > now) {
            mainHandler.postDelayed(syncRunnable, nextScheduledAt - now);
            return;
        }
        // 距上次尝试不足 20 秒则顺延，避免快速切后台再回来频繁打 NTP
        long since = now - lastAttemptClock;
        if (lastAttemptClock > 0 && since >= 0 && since < 20_000L) {
            scheduleNext(20_000L - since);
            return;
        }
        mainHandler.post(syncRunnable);
    }

    private volatile long lastAttemptClock = 0L;

    public void destroy() {
        stop();
        try {
            executor.shutdownNow();
        } catch (Throwable ignore) {
        }
    }

    private void notifyChange() {
        Listener l = listener;
        if (l != null) l.onSyncStateChanged();
    }

    private void notifyPage() {
        Listener l = listener;
        if (l != null) l.onRequestPageRefresh();
    }

    public void requestImmediatePageRefresh() {
        notifyPage();
    }

    // ===================== 配置读写 =====================

    public boolean isNtpEnabled() {
        return prefs.getBoolean("ntp_enabled", true);
    }

    public void setNtpEnabled(boolean enabled) {
        prefs.edit().putBoolean("ntp_enabled", enabled).apply();
        if (!enabled) {
            mainHandler.removeCallbacks(syncRunnable);
            calibrated = false;
            offsetMs = 0L;
            syncing = false;
            failStreak = 0;
            lastMessage = "NTP 校时已关闭，使用本机系统时间";
            notifyChange();
            notifyPage();
        } else {
            lastMessage = "已开启 NTP 校时，准备同步…";
            failStreak = 0;
            if (running) {
                mainHandler.removeCallbacks(syncRunnable);
                mainHandler.post(syncRunnable);
            }
            notifyChange();
            notifyPage();
        }
    }

    public String getNtpHost() {
        return prefs.getString("ntp_host", "ntp.cnnic.cn");
    }

    public void setNtpHost(String host) {
        prefs.edit().putString("ntp_host", host == null ? "" : host.trim()).apply();
    }

    public int getNtpPort() {
        int p = prefs.getInt("ntp_port", 123);
        return (p >= 1 && p <= 65535) ? p : 123;
    }

    public void setNtpPort(int port) {
        prefs.edit().putInt("ntp_port", port).apply();
    }

    public String getTzMode() {
        return prefs.getString("tz_mode", TZ_SYSTEM);
    }

    public void setTzMode(String mode) {
        prefs.edit().putString("tz_mode", TZ_SHANGHAI.equals(mode) ? TZ_SHANGHAI : TZ_SYSTEM).apply();
        notifyPage();
    }

    public int getThemeIndex() {
        return prefs.getInt("theme_index", 0);
    }

    public void setThemeIndex(int idx) {
        prefs.edit().putInt("theme_index", idx).apply();
        notifyPage();
    }

    public boolean isKeepScreenOn() {
        return prefs.getBoolean("keep_screen_on", true);
    }

    public void setKeepScreenOn(boolean on) {
        prefs.edit().putBoolean("keep_screen_on", on).apply();
        notifyChange();
    }

    public boolean isHour12() {
        return prefs.getBoolean("hour12", false);
    }

    public void setHour12(boolean h12) {
        prefs.edit().putBoolean("hour12", h12).apply();
        notifyPage();
    }

    // ===================== 同步核心 =====================

    private volatile String lastShortError = "";

    /** 服务器地址或端口被修改后调用：立即按新地址尝试一次，不受旧定时器影响。 */
    public void onServerConfigChanged() {
        failStreak = 0;
        if (!isNtpEnabled()) return;
        nextScheduledAt = 0L;
        mainHandler.removeCallbacks(syncRunnable);
        if (running) {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    startSync(false);
                }
            });
        }
        notifyPage();
    }

    public void syncNowManual() {
        if (!isNtpEnabled()) {
            lastMessage = "NTP 校时已关闭，请先打开校时开关";
            notifyChange();
            return;
        }
        mainHandler.removeCallbacks(syncRunnable);
        startSync(true);
    }

    private void startSync(boolean manual) {
        if (syncing) {
            lastMessage = "正在同步中，请稍候…";
            notifyChange();
            return;
        }
        final String host;
        final int port;
        try {
            host = NtpClient.sanitizeHost(getNtpHost());
            port = getNtpPort();
            if (port < 1 || port > 65535) throw new IllegalArgumentException("端口号无效");
        } catch (Exception e) {
            handleFailure(e.getMessage(), manual);
            return;
        }
        syncing = true;
        lastAttemptClock = System.currentTimeMillis();
        if (manual || calibrated == false) {
            lastMessage = "正在向 " + host + " 请求校时…";
            notifyChange();
        }
        executor.execute(new Runnable() {
            @Override
            public void run() {
                NtpClient.SyncResult r = NtpClient.sync(host, port, 4000, 3);
                mainHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        // 回调到达时若开关已被关闭，忽略本次结果
                        syncing = false;
                        if (!isNtpEnabled()) {
                            calibrated = false;
                            offsetMs = 0L;
                            lastMessage = "NTP 校时已关闭，使用本机系统时间";
                            notifyChange();
                            notifyPage();
                            return;
                        }
                        if (r.ok) {
                            offsetMs = r.offsetMs;
                            calibrated = true;
                            failStreak = 0;
                            lastSuccessAt = System.currentTimeMillis() + offsetMs; // 用校准后的真实 UTC 时刻记录
                            lastSavedSuccessAt = lastSuccessAt;
                            prefs.edit().putLong("last_success_at", lastSuccessAt)
                                    .putLong("last_offset_ms", offsetMs).apply();
                            lastShortError = "";
                            lastMessage = "校时成功（偏差 " + NtpClient.formatOffset(r.offsetMs)
                                    + " ms，延迟 " + r.delayMs + " ms）";
                            android.util.Log.i("FlipClock", "NTP sync OK host=" + host + " offsetMs=" + offsetMs + " delayMs=" + r.delayMs);
                            scheduleNext(PERIOD_MS);
                        } else {
                            handleFailure(r.error, manual);
                            return;
                        }
                        notifyChange();
                        notifyPage();
                    }
                });
            }
        });
    }

    private void handleFailure(String err, boolean manual) {
        calibrated = false;
        offsetMs = 0L;
        syncing = false;
        int idx = failStreak < BACKOFF_MS.length ? failStreak : (BACKOFF_MS.length - 1);
        long retryDelay = BACKOFF_MS[idx];
        failStreak = failStreak + 1;
        String shortErr = (err == null || err.length() == 0) ? "未知错误" : err;
        lastShortError = shortErr;
        lastMessage = "校时失败：" + shortErr + "（已回退本机时间）";
        android.util.Log.w("FlipClock", "NTP sync FAIL host=" + getNtpHost() + " reason=" + shortErr + " failStreak=" + failStreak);
        if (running && isNtpEnabled()) {
            scheduleNext(retryDelay);
        }
        notifyChange();
        notifyPage();
    }

    private void scheduleNext(long delayMs) {
        mainHandler.removeCallbacks(syncRunnable);
        nextScheduledAt = System.currentTimeMillis() + delayMs;
        if (!running || !isNtpEnabled()) return;
        mainHandler.postDelayed(syncRunnable, delayMs);
    }

    // ===================== 供页面 /__time 查询 =====================

    public long currentUtcNowMs() {
        return System.currentTimeMillis() + (calibrated ? offsetMs : 0L);
    }

    public boolean isCalibrated() {
        return calibrated && isNtpEnabled();
    }

    public long currentOffsetMs() {
        return calibrated ? offsetMs : 0L;
    }

    public long getLastSuccessAt() {
        return lastSavedSuccessAt;
    }

    public String getLastMessage() {
        return lastMessage;
    }

    public boolean isSyncing() {
        return syncing;
    }

    public int effectiveTzOffsetMinutes() {
        if (TZ_SHANGHAI.equals(getTzMode())) return 480;
        try {
            int offMs = TimeZone.getDefault().getOffset(System.currentTimeMillis());
            return offMs / 60000;
        } catch (Throwable t) {
            return 480;
        }
    }

    public String effectiveTzLabel() {
        if (TZ_SHANGHAI.equals(getTzMode())) return "Asia/Shanghai（北京时间）";
        try {
            return TimeZone.getDefault().getID();
        } catch (Throwable t) {
            return "system";
        }
    }

    public String formatTimeHM(long epochMs, boolean useTz) {
        if (epochMs <= 0) return "从未";
        SimpleDateFormat fmt = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US);
        if (useTz && TZ_SHANGHAI.equals(getTzMode())) {
            fmt.setTimeZone(TimeZone.getTimeZone(TZ_SHANGHAI));
        }
        return fmt.format(new Date(epochMs));
    }

    private static String jsonEsc(String s) {
        if (s == null) return "";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '\\': sb.append("\\\\"); break;
                case '"': sb.append("\\\""); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                default:
                    if (c < 32) sb.append(String.format(Locale.US, "\\u%04x", (int) c));
                    else sb.append(c);
            }
        }
        return sb.toString();
    }

    /**
     * 返回给网页 /__time 的 JSON。now 为真实 UTC epoch 毫秒；
     * 时区换算由前端用 tzOffsetMin 对 UTC 字段取值完成，保证跨时区与农历（北京时间）都准确。
     */
    public String buildTimeJson() {
        String source = isCalibrated() ? ("NTP " + getNtpHost()) : "本机系统时间";
        long lastDisp = lastSavedSuccessAt;
        String lastDispText = lastDisp > 0 ? formatTimeHM(lastDisp, true) : "";
        long nowUtc = currentUtcNowMs();
        return "{\"now\":" + nowUtc
                + ",\"calibrated\":" + (isCalibrated() ? "true" : "false")
                + ",\"ntpEnabled\":" + (isNtpEnabled() ? "true" : "false")
                + ",\"shortError\":\"" + jsonEsc(lastShortError) + "\""
                + ",\"offsetMs\":" + currentOffsetMs()
                + ",\"source\":\"" + jsonEsc(source) + "\""
                + ",\"tz\":\"" + jsonEsc(effectiveTzLabel()) + "\""
                + ",\"tzOffsetMin\":" + effectiveTzOffsetMinutes()
                + ",\"hour12\":" + (isHour12() ? "true" : "false")
                + ",\"lastSuccessAt\":" + lastDisp
                + ",\"lastSuccessText\":\"" + jsonEsc(lastDispText) + "\""
                + ",\"syncing\":" + (syncing ? "true" : "false")
                + ",\"message\":\"" + jsonEsc(lastMessage) + "\""
                + ",\"ts\":" + nowUtc
                + "}";
    }
}
