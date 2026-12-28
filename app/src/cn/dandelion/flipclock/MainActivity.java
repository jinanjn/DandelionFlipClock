package cn.dandelion.flipclock;

import android.annotation.SuppressLint;
import android.annotation.TargetApi;
import android.app.Activity;
import android.content.pm.ActivityInfo;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.ConsoleMessage;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.charset.Charset;

/**
 * 蒲公英翻页时钟 - 独立主界面（普通 App，无 Launcher 替换、无锁机、无设备管理员）。
 */
public final class MainActivity extends Activity {
    private static final String TAG = "FlipClock";
    private static final String BASE_HOST = "https://flipclock.local";
    private static final String BASE_URL = BASE_HOST + "/clock/";

    private WebView web;
    private FrameLayout root;
    private GearView gear;
    private TimeSyncManager tm;
    private SettingsDialog settingsDialog;
    private final Handler ui = new Handler(Looper.getMainLooper());

    private volatile boolean resumed = false;
    private boolean settingsOpen = false;

    // 长按手势识别（纯 Java 计时，兼容所有老 WebView）
    private float downX, downY;
    private boolean longPressTriggered = false;
    private final Runnable longPressRunnable = new Runnable() {
        @Override
        public void run() {
            if (resumed && !settingsOpen) {
                longPressTriggered = true;
                openSettings();
            }
        }
    };
    private final Runnable hideGearRunnable = new Runnable() {
        @Override
        public void run() {
            if (gear != null) gear.setVisibility(View.GONE);
        }
    };
    private final Runnable reImmersiveRunnable = new Runnable() {
        @Override
        public void run() {
            if (resumed) applyImmersive();
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // 锁横屏（Manifest 已声明 sensorLandscape，双保险）
        try { setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE); } catch (Throwable ignore) {}
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN, WindowManager.LayoutParams.FLAG_FULLSCREEN);
        applyImmersive();

        tm = new TimeSyncManager(this);
        tm.setListener(new TimeSyncManager.Listener() {
            @Override
            public void onSyncStateChanged() {
                runJs("if(window.__refreshTime)window.__refreshTime();");
            }

            @Override
            public void onRequestPageRefresh() {
                scheduleRefreshFromSettings();
            }
        });

        root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        web = createWebView();
        root.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        gear = new GearView();
        gear.setVisibility(View.GONE);
        FrameLayout.LayoutParams glp = new FrameLayout.LayoutParams(dp(46), dp(46), Gravity.TOP | Gravity.RIGHT);
        glp.topMargin = dp(8);
        glp.rightMargin = dp(8);
        root.addView(gear, glp);
        gear.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openSettings();
            }
        });

        setContentView(root);
        root.setOnSystemUiVisibilityChangeListener(new View.OnSystemUiVisibilityChangeListener() {
            @Override
            public void onSystemUiVisibilityChange(int visibility) {
                if (resumed && (visibility & View.SYSTEM_UI_FLAG_FULLSCREEN) == 0) {
                    ui.removeCallbacks(reImmersiveRunnable);
                    ui.postDelayed(reImmersiveRunnable, 1500L);
                }
            }
        });

        // 首次启动短暂展示右上角齿轮入口，给用户明确提示
        showGearForMs(7000L);
        web.postDelayed(new Runnable() {
            @Override
            public void run() {
                runJs("if(window.__refreshTime)window.__refreshTime();");
            }
        }, 800L);
        Log.i(TAG, "MainActivity onCreate version=1.0.0 sdk=" + Build.VERSION.SDK_INT);
    }

    @SuppressLint({"SetJavaScriptEnabled", "ClickableViewAccessibility"})
    private WebView createWebView() {
        WebView w = new WebView(this);
        w.setBackgroundColor(Color.BLACK);
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        try { s.setAllowFileAccessFromFileURLs(false); } catch (Throwable ignore) {}
        try { s.setAllowUniversalAccessFromFileURLs(false); } catch (Throwable ignore) {}
        s.setLoadsImagesAutomatically(true);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        // 强制 100% 文字缩放，避免平板系统字体放大导致 vw 布局溢出
        s.setTextSize(WebSettings.TextSize.NORMAL);

        w.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage cm) {
                String msg = cm.message();
                if (msg != null && (msg.contains("[clock]") || cm.messageLevel() == ConsoleMessage.MessageLevel.ERROR)) {
                    Log.i("FlipClockWeb", msg + " @" + cm.lineNumber());
                }
                return true;
            }
        });

        w.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return true;
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return true;
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, String url) {
                return handleIntercept(url);
            }

            @Override
            @TargetApi(Build.VERSION_CODES.LOLLIPOP)
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                String url = request != null && request.getUrl() != null ? request.getUrl().toString() : null;
                return handleIntercept(url);
            }
        });

        w.setOnLongClickListener(new View.OnLongClickListener() {
            @Override
            public boolean onLongClick(View v) {
                return true; // 交由 Activity dispatchTouchEvent 中的长按计时统一处理
            }
        });

        String html = readAssetText("clock/index.html");
        if (html == null) {
            html = "<html><body style='background:#000;color:#fff;font-size:24px'>时钟资源缺失 index.html</body></html>";
        }
        w.loadDataWithBaseURL(BASE_URL, html, "text/html", "UTF-8", null);
        return w;
    }

    private WebResourceResponse handleIntercept(String url) {
        try {
            if (url == null) return emptyResponse();
            // 只允许虚拟本地域名；任何外部 http/https 请求一律不发出，确保页面零外网流量
            if (!url.startsWith(BASE_HOST)) {
                return emptyResponse();
            }
            String path = url.substring(BASE_HOST.length());
            int q = path.indexOf('?');
            if (q >= 0) path = path.substring(0, q);
            if (path.endsWith("/__time")) {
                return bytesResponse("application/json", tm.buildTimeJson().getBytes("UTF-8"));
            }
            if (path.endsWith("/clock.json")) {
                String j = ThemePresets.themeJson(tm.getThemeIndex());
                return bytesResponse("application/json", j.getBytes("UTF-8"));
            }
            if (path.startsWith("/clock/")) {
                byte[] data = readAsset(path.substring(1));
                if (data != null) return bytesResponse(guessMime(path), data);
            }
            return emptyResponse();
        } catch (Throwable t) {
            Log.w(TAG, "intercept error: " + t);
            return null;
        }
    }

    private static WebResourceResponse bytesResponse(String mime, byte[] data) {
        return new WebResourceResponse(mime, "UTF-8", new ByteArrayInputStream(data));
    }

    private static WebResourceResponse emptyResponse() {
        return new WebResourceResponse("text/plain", "UTF-8", new ByteArrayInputStream(new byte[0]));
    }

    private static String guessMime(String p) {
        if (p.endsWith(".json")) return "application/json";
        if (p.endsWith(".html")) return "text/html";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".js")) return "application/javascript";
        if (p.endsWith(".png")) return "image/png";
        return "application/octet-stream";
    }

    private byte[] readAsset(String name) {
        InputStream in = null;
        try {
            in = getAssets().open(name);
            java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            return out.toByteArray();
        } catch (Throwable t) {
            return null;
        } finally {
            if (in != null) {
                try { in.close(); } catch (Throwable ignore) {}
            }
        }
    }

    private String readAssetText(String name) {
        byte[] b = readAsset(name);
        if (b == null) return null;
        try {
            return new String(b, "UTF-8");
        } catch (Throwable t) {
            return new String(b, Charset.forName("UTF-8"));
        }
    }

    private void runJs(final String js) {
        ui.post(new Runnable() {
            @Override
            public void run() {
                if (web == null) return;
                try {
                    if (Build.VERSION.SDK_INT >= 19) {
                        web.evaluateJavascript("(function(){try{" + js + "}catch(e){}})()", null);
                    } else {
                        web.loadUrl("javascript:(function(){try{" + js + "}catch(e){}})()");
                    }
                } catch (Throwable t) {
                    try { web.loadUrl("javascript:" + js); } catch (Throwable ignore) {}
                }
            }
        });
    }

    public void scheduleRefreshFromSettings() {
        runJs("if(window.__reloadTheme)window.__reloadTheme(); if(window.__refreshTime)window.__refreshTime();");
    }

    public void openSettings() {
        if (settingsOpen || isFinishing()) return;
        settingsOpen = true;
        ui.removeCallbacks(hideGearRunnable);
        ui.removeCallbacks(longPressRunnable);
        if (gear != null) gear.setVisibility(View.GONE);
        settingsDialog = new SettingsDialog(this, tm);
        settingsDialog.setOnDismissListener(new android.content.DialogInterface.OnDismissListener() {
            @Override
            public void onDismiss(android.content.DialogInterface dialog) {
                settingsOpen = false;
                settingsDialog = null;
                applyImmersive();
                applyKeepScreenOn();
                scheduleRefreshFromSettings();
            }
        });
        settingsDialog.show();
    }

    public void exitApp() {
        try {
            finish();
        } catch (Throwable t) {
            Log.w(TAG, "exit error", t);
        }
    }

    public void applyKeepScreenOn() {
        try {
            if (resumed && tm != null && tm.isKeepScreenOn()) {
                getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            } else {
                getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            }
        } catch (Throwable ignore) {}
    }

    public void applyImmersive() {
        try {
            View decor = getWindow().getDecorView();
            decor.setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                            | View.SYSTEM_UI_FLAG_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                            | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
        } catch (Throwable ignore) {}
    }

    private void showGearForMs(long ms) {
        ui.removeCallbacks(hideGearRunnable);
        if (gear != null) gear.setVisibility(View.VISIBLE);
        ui.postDelayed(hideGearRunnable, ms);
    }

    @Override
    public boolean dispatchTouchEvent(MotionEvent ev) {
        if (!settingsOpen && resumed) {
            int a = ev.getActionMasked();
            if (a == MotionEvent.ACTION_DOWN) {
                downX = ev.getX();
                downY = ev.getY();
                longPressTriggered = false;
                ui.removeCallbacks(longPressRunnable);
                ui.postDelayed(longPressRunnable, 650L);
            } else if (a == MotionEvent.ACTION_MOVE) {
                float dx = Math.abs(ev.getX() - downX);
                float dy = Math.abs(ev.getY() - downY);
                if (dx > dp(14) || dy > dp(14)) {
                    ui.removeCallbacks(longPressRunnable);
                }
            } else if (a == MotionEvent.ACTION_UP) {
                ui.removeCallbacks(longPressRunnable);
                if (!longPressTriggered) showGearForMs(4000L);
            } else if (a == MotionEvent.ACTION_CANCEL) {
                ui.removeCallbacks(longPressRunnable);
            }
        }
        return super.dispatchTouchEvent(ev);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus && resumed) applyImmersive();
    }

    @Override
    protected void onResume() {
        super.onResume();
        resumed = true;
        applyImmersive();
        applyKeepScreenOn();
        if (web != null) web.onResume();
        if (tm != null) tm.start();
        scheduleRefreshFromSettings();
    }

    @Override
    protected void onPause() {
        resumed = false;
        if (tm != null) tm.stop();
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (web != null) web.onPause();
        ui.removeCallbacks(longPressRunnable);
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        settingsOpen = false;
        ui.removeCallbacksAndMessages(null);
        if (tm != null) {
            tm.destroy();
            tm = null;
        }
        if (web != null) {
            try {
                root.removeView(web);
                web.destroy();
            } catch (Throwable ignore) {}
            web = null;
        }
        super.onDestroy();
    }

    private int dp(float v) {
        return (int) (v * getResources().getDisplayMetrics().density + 0.5f);
    }

    /** 纯 Canvas 绘制右上角齿轮按钮，避免老安卓缺少符号字体。 */
    private final class GearView extends View {
        private final Paint pBg = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint pFg = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF rect = new RectF();

        GearView() {
            super(MainActivity.this);
            setBackgroundColor(Color.TRANSPARENT);
            pBg.setColor(Color.argb(170, 20, 30, 42));
            pFg.setColor(Color.rgb(210, 226, 244));
        }

        @Override
        protected void onDraw(Canvas canvas) {
            float w = getWidth(), h = getHeight();
            float cx = w / 2f, cy = h / 2f;
            canvas.drawCircle(cx, cy, Math.min(w, h) * 0.48f, pBg);

            float rOut = Math.min(w, h) * 0.31f;
            // 8 个齿
            for (int i = 0; i < 8; i++) {
                canvas.save();
                canvas.rotate(i * 45f, cx, cy);
                rect.set(cx - rOut * 0.17f, cy - rOut * 1.22f, cx + rOut * 0.17f, cy - rOut * 0.65f);
                canvas.drawRoundRect(rect, rOut * 0.08f, rOut * 0.08f, pFg);
                canvas.restore();
            }
            pFg.setStyle(Paint.Style.STROKE);
            pFg.setStrokeWidth(rOut * 0.36f);
            canvas.drawCircle(cx, cy, rOut * 0.62f, pFg);
            pFg.setStyle(Paint.Style.FILL);
        }
    }
}
