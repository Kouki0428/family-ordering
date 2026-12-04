package com.family.ordering;

import android.Manifest;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Log;
import android.view.KeyEvent;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import androidx.core.content.FileProvider;

import java.io.File;
import java.io.IOException;

public final class MainActivity extends AppCompatActivity {
    private static final int REQ_FILE_CHOOSER = 2002;
    private static final int REQ_CAMERA_PERMISSION = 2003;
    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private Uri cameraImageUri;
    private static volatile boolean foreground = false;
    public static boolean isForeground() { return foreground; }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setupImmersiveStatusBar();
        setContentView(R.layout.activity_main);

        UpdateManager.installInitial(this);
        webView = findViewById(R.id.webview);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        // 禁用双指/双击缩放与系统字体放大，避免页面被放大后需要横竖滑动才能看到内容
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setTextZoom(100);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setAllowUniversalAccessFromFileURLs(true);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            settings.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        }
        WebView.setWebContentsDebuggingEnabled(true);

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                applyStatusBarInset();  // 页面加载完成后再注入一次，确保变量生效
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                String scheme = uri.getScheme();
                if (scheme != null && (scheme.equals("http") || scheme.equals("https"))) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, uri));
                    } catch (Exception ignored) {
                    }
                    return true;
                }
                return false;
            }
        });
        // 编辑菜品里的 <input type="file"> 需要 WebChromeClient 才能调出相册/相机
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = callback;
                boolean hasCamera = getPackageManager().hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY);
                if (hasCamera && ContextCompat.checkSelfPermission(MainActivity.this, Manifest.permission.CAMERA)
                        != PackageManager.PERMISSION_GRANTED) {
                    ActivityCompat.requestPermissions(MainActivity.this,
                            new String[]{Manifest.permission.CAMERA}, REQ_CAMERA_PERMISSION);
                    return true;
                }
                showImageChooser(params);
                return true;
            }
        });
        webView.addJavascriptInterface(new JsBridge(this, webView), "AndroidApp");
        applyTargetIntent(getIntent());
        applyStatusBarInset();

        requestNotificationPermission();
        startPushService();
        checkBatteryOptimization();
        // 静默更新：后台下载/校验/切换，不弹提示也不打断当前页面；
        // 新资源在下次启动（或下次手动刷新）时自动生效。
        UpdateManager.check(this, (changed, message) -> Log.i("FamilyOrderUpdate", message));
    }

    /** 相册 + 相机二选一；拒绝相机权限时仍可从相册选图 */
    private void showImageChooser(WebChromeClient.FileChooserParams params) {
        String mime = "image/*";
        if (params != null && params.getAcceptTypes() != null) {
            for (String t : params.getAcceptTypes()) {
                if (t != null && !t.trim().isEmpty()) { mime = t.trim(); break; }
            }
        }
        Intent gallery = new Intent(Intent.ACTION_GET_CONTENT);
        gallery.setType(mime);
        gallery.addCategory(Intent.CATEGORY_OPENABLE);
        Intent chooser = Intent.createChooser(gallery, "选择图片");

        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA)
                == PackageManager.PERMISSION_GRANTED) {
            Intent camera = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
            if (camera.resolveActivity(getPackageManager()) != null) {
                File base = getExternalFilesDir(Environment.DIRECTORY_PICTURES);
                if (base != null) {
                    File dir = new File(base, "camera");
                    if (!dir.exists()) dir.mkdirs();
                    try {
                        File photo = File.createTempFile("dish-", ".jpg", dir);
                        cameraImageUri = FileProvider.getUriForFile(
                                this, getPackageName() + ".fileprovider", photo);
                        camera.putExtra(MediaStore.EXTRA_OUTPUT, cameraImageUri);
                        camera.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                        chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{camera});
                    } catch (IOException | IllegalArgumentException e) {
                        cameraImageUri = null;
                    }
                }
            }
        }
        try {
            startActivityForResult(chooser, REQ_FILE_CHOOSER);
        } catch (Exception e) {
            cancelFileChooser();
        }
    }

    private void cancelFileChooser() {
        if (filePathCallback != null) {
            filePathCallback.onReceiveValue(null);
            filePathCallback = null;
        }
        cameraImageUri = null;
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_CAMERA_PERMISSION) {
            // 用户拒绝相机也继续弹相册，不让上传卡死
            showImageChooser(null);
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQ_FILE_CHOOSER || filePathCallback == null) return;
        Uri[] results = null;
        if (resultCode == RESULT_OK) {
            if (data != null && data.getData() != null) {
                results = new Uri[]{data.getData()};
            } else if (cameraImageUri != null) {
                // 相机走 EXTRA_OUTPUT，data 通常为空
                results = new Uri[]{cameraImageUri};
            } else if (data != null && data.getClipData() != null) {
                android.content.ClipData clip = data.getClipData();
                results = new Uri[clip.getItemCount()];
                for (int i = 0; i < clip.getItemCount(); i++) {
                    results[i] = clip.getItemAt(i).getUri();
                }
            }
        }
        filePathCallback.onReceiveValue(results);
        filePathCallback = null;
        cameraImageUri = null;
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        // 应用已在前台时，快捷方式/桌面卡片点击会走这里，直接切到目标页
        applyTargetIntent(intent);
    }

    /** 长按快捷按钮 / 桌面卡片跳转：把目标路由写到 WebView 的 hash */
    private void applyTargetIntent(Intent intent) {
        if (webView == null) return;
        String target = intent == null ? null : intent.getStringExtra(OrderWidget.EXTRA_TARGET);
        String hash = "#/order";
        if ("kitchen".equals(target)) hash = "#/kitchen";
        else if ("profile".equals(target)) hash = "#/profile";
        else if ("admin".equals(target)) hash = "#/admin";

        String current = webView.getUrl();
        if (current == null || !current.startsWith("file:")) {
            loadLocalPage(hash);
        } else {
            webView.evaluateJavascript("location.hash='" + hash + "'", null);
        }
    }

    /** 沉浸式状态栏：透明背景 + 深色图标 + 内容延伸到状态栏下方 */
    private void setupImmersiveStatusBar() {
        android.view.Window window = getWindow();
        // 关键：让内容真正延伸到状态栏下方（老 setSystemUiVisibility 不做这个）
        androidx.core.view.WindowCompat.setDecorFitsSystemWindows(window, false);
        window.setStatusBarColor(android.graphics.Color.TRANSPARENT);
        window.setNavigationBarColor(android.graphics.Color.TRANSPARENT);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            // 避免 Android 10+ 给透明导航栏自动加灰色遮罩
            window.setNavigationBarContrastEnforced(false);
        }
        androidx.core.view.WindowInsetsControllerCompat controller =
                new androidx.core.view.WindowInsetsControllerCompat(window, window.getDecorView());
        controller.setAppearanceLightStatusBars(true);  // 深色状态栏图标
        controller.setAppearanceLightNavigationBars(true);  // 深色导航栏图标
    }

    /** 把状态栏、底部导航栏与横屏挖孔安全区注入前端 CSS 变量，旋转屏幕时自动更新 */
    private void applyStatusBarInset() {
        int height = 0;
        int resId = getResources().getIdentifier("status_bar_height", "dimen", "android");
        if (resId > 0) height = getResources().getDimensionPixelSize(resId);
        // WebView 的 CSS px 对应 dp，需把物理像素换算成 dp
        final float density = getResources().getDisplayMetrics().density;
        final int h = Math.round(height / density);
        // 用监听器代替一次性读取：onCreate 时 WindowInsets 可能尚未就绪，横竖屏切换也需要重新注入
        androidx.core.view.ViewCompat.setOnApplyWindowInsetsListener(webView, (v, insets) -> {
            var cutout = insets.getInsets(androidx.core.view.WindowInsetsCompat.Type.displayCutout());
            var bars = insets.getInsets(androidx.core.view.WindowInsetsCompat.Type.navigationBars());
            var gestures = insets.getInsets(androidx.core.view.WindowInsetsCompat.Type.systemGestures());
            int sl = Math.round(cutout.left / density);
            int sr = Math.round(cutout.right / density);
            int st = Math.max(h, Math.round(cutout.top / density));
            // 虚拟按键取 navigationBars，手势导航取 systemGestures；两者取最大值避免重复叠加
            int sb = Math.round(Math.max(bars.bottom, gestures.bottom) / density);
            webView.evaluateJavascript(
                    "document.documentElement.style.setProperty('--safe-top','" + st + "px');"
                    + "document.documentElement.style.setProperty('--safe-bottom','" + sb + "px');"
                    + "document.documentElement.style.setProperty('--safe-left','" + sl + "px');"
                    + "document.documentElement.style.setProperty('--safe-right','" + sr + "px');", null);
            return insets;
        });
        androidx.core.view.ViewCompat.requestApplyInsets(webView);
    }

    private void loadLocalPage(String hash) {
        File index = new File(UpdateManager.currentDir(this), "index.html");
        webView.loadUrl("file://" + index.getAbsolutePath() + hash);
    }

    private void requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
                    != PackageManager.PERMISSION_GRANTED) {
                ActivityCompat.requestPermissions(this,
                        new String[]{Manifest.permission.POST_NOTIFICATIONS}, 2001);
            }
        }
    }

    private void startPushService() {
        Intent intent = new Intent(this, PushService.class);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(intent);
        else startService(intent);
    }

    private void openBatterySettings() {
        // 先尝试系统「忽略电池优化」请求页；部分机型会拦截该 intent，
        // 用 resolveActivity 校验后再跳，兜底跳本应用详情页。
        boolean opened = false;
        Intent request = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS);
        request.setData(Uri.parse("package:" + getPackageName()));
        if (request.resolveActivity(getPackageManager()) != null) {
            try {
                startActivity(request);
                opened = true;
            } catch (Exception ignored) {
            }
        }
        if (!opened) {
            try {
                Intent detail = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
                detail.setData(Uri.parse("package:" + getPackageName()));
                if (detail.resolveActivity(getPackageManager()) != null) {
                    startActivity(detail);
                    opened = true;
                }
            } catch (Exception ignored) {
            }
        }
        if (!opened) {
            Toast.makeText(this, "请在系统设置中找到「点餐」并关闭电池优化", Toast.LENGTH_LONG).show();
        }
    }

    private void checkBatteryOptimization() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.M) return;
        android.os.PowerManager pm = (android.os.PowerManager) getSystemService(POWER_SERVICE);
        if (pm == null || pm.isIgnoringBatteryOptimizations(getPackageName())) return;
        // 「以后再说」后不再重复弹（除非用户重新开启优化又关闭）
        if (getSharedPreferences("family_ordering_config", MODE_PRIVATE)
                .getBoolean("battery_hint_dismissed", false)) return;
        new AlertDialog.Builder(this)
                .setTitle("让消息后台可达")
                .setMessage("为了保证锁屏后也能秒级收到报餐和评价，请允许本应用忽略电池优化。")
                .setPositiveButton("去设置", (d, w) -> openBatterySettings())
                .setNegativeButton("以后再说", (d, w) ->
                        getSharedPreferences("family_ordering_config", MODE_PRIVATE)
                                .edit().putBoolean("battery_hint_dismissed", true).apply())
                .show();
    }

    @Override
    protected void onResume() {
        super.onResume();
        foreground = true;
        // 回到前台时通知前端拉取后台期间缓存的未读
        webView.post(() -> webView.evaluateJavascript(
                "typeof pullNativeUnread==='function' && pullNativeUnread()", null));
    }

    @Override
    protected void onPause() {
        super.onPause();
        foreground = false;
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && webView.canGoBack()) {
            webView.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }
}
