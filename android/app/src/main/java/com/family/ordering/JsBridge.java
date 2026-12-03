package com.family.ordering;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.PowerManager;
import android.provider.Settings;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.widget.EditText;
import android.widget.Toast;

import androidx.appcompat.app.AlertDialog;

public final class JsBridge {
    private static final String OFFLINE_PREF = "family_ordering_offline";
    private final Activity activity;
    private final WebView webView;

    public JsBridge(Activity activity, WebView webView) {
        this.activity = activity;
        this.webView = webView;
    }

    /** 离线 GET 缓存：单条写入改为异步 apply，避免阻塞 WebView 主线程 */
    @JavascriptInterface
    public void saveOffline(String key, String value) {
        activity.getSharedPreferences(OFFLINE_PREF, Context.MODE_PRIVATE)
                .edit().putString(key, value).apply();
    }

    /** 前端短时间内的多次缓存写入合并到这里，一次 apply 落盘 */
    @JavascriptInterface
    public void saveOfflineBatch(String json) {
        android.content.SharedPreferences.Editor editor =
                activity.getSharedPreferences(OFFLINE_PREF, Context.MODE_PRIVATE).edit();
        try {
            org.json.JSONArray items = new org.json.JSONArray(json);
            for (int i = 0; i < items.length(); i++) {
                org.json.JSONObject item = items.getJSONObject(i);
                String key = item.getString("key");
                if (item.optBoolean("remove", false)) editor.remove(key);
                else editor.putString(key, item.getString("value"));
            }
        } catch (Exception ignored) {
        } finally {
            editor.apply();
        }
    }

    /** 前端同步完成后主动刷新桌面卡片 */
    @JavascriptInterface
    public void refreshWidget() {
        OrderWidget.refresh(activity);
    }

    @JavascriptInterface
    public void removeOffline(String key) {
        activity.getSharedPreferences(OFFLINE_PREF, Context.MODE_PRIVATE)
                .edit().remove(key).apply();
    }

    /** 退出登录时按前缀清空某个用户的缓存 */
    @JavascriptInterface
    public void removeOfflineKeys(String prefix) {
        android.content.SharedPreferences prefs =
                activity.getSharedPreferences(OFFLINE_PREF, Context.MODE_PRIVATE);
        android.content.SharedPreferences.Editor editor = prefs.edit();
        for (String key : prefs.getAll().keySet()) {
            if (key.startsWith(prefix)) editor.remove(key);
        }
        editor.apply();
    }

    @JavascriptInterface
    public String loadOffline(String key) {
        return activity.getSharedPreferences(OFFLINE_PREF, Context.MODE_PRIVATE)
                .getString(key, null);
    }

    @JavascriptInterface
    public void setUser(int id, String username) {
        AppConfig.setUserId(activity, id);
    }

    @JavascriptInterface
    public void setNotifyPrefs(String json) {
        AppConfig.setNotifyPref(activity, json);
    }

    @JavascriptInterface
    public String getServerHost() {
        return AppConfig.getHost(activity);
    }

    @JavascriptInterface
    public void openSettings() {
        activity.runOnUiThread(() -> {
            EditText input = new EditText(activity);
            input.setText(AppConfig.getHost(activity));
            new AlertDialog.Builder(activity)
                    .setTitle("服务器地址")
                    .setMessage("填 NAS 的 IP，端口固定 8889/8888")
                    .setView(input)
                    .setPositiveButton("保存", (d, w) -> {
                        AppConfig.setHost(activity, input.getText().toString());
                        try {
                            AppConfig.writeRuntimeConfig(activity, UpdateManager.currentDir(activity));
                        } catch (Exception ignored) {
                        }
                        Toast.makeText(activity, "已保存，正在重新加载", Toast.LENGTH_SHORT).show();
                        webView.reload();
                    })
                    .setNegativeButton("取消", null)
                    .show();
        });
    }

    @JavascriptInterface
    public void requestIgnoreBatteryOptimizations() {
        activity.runOnUiThread(() -> {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                PowerManager pm = (PowerManager) activity.getSystemService(Activity.POWER_SERVICE);
                String pkg = activity.getPackageName();
                if (pm != null && !pm.isIgnoringBatteryOptimizations(pkg)) {
                    boolean opened = false;
                    try {
                        Intent intent = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS);
                        intent.setData(Uri.parse("package:" + pkg));
                        activity.startActivity(intent);
                        opened = true;
                    } catch (Exception ignored) {
                    }
                    if (!opened) {
                        try {
                            Intent detail = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
                            detail.setData(Uri.parse("package:" + pkg));
                            activity.startActivity(detail);
                        } catch (Exception e) {
                            Toast.makeText(activity, "请在系统设置里关闭本应用的电池优化", Toast.LENGTH_LONG).show();
                        }
                    }
                } else {
                    Toast.makeText(activity, "已加入电池优化白名单", Toast.LENGTH_SHORT).show();
                }
            }
        });
    }
}
