package com.family.ordering;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileWriter;
import java.io.IOException;

public final class AppConfig {
    private static final String PREF = "family_ordering_config";
    private static final String KEY_HOST = "server_host";
    private static final String KEY_USER_ID = "user_id";
    private static final String KEY_NOTIFY_PREF = "notify_pref";
    private static final String DEFAULT_HOST = "192.168.3.58";

    private AppConfig() {}

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREF, Context.MODE_PRIVATE);
    }

    public static String getHost(Context context) {
        String host = prefs(context).getString(KEY_HOST, DEFAULT_HOST);
        return host == null || host.trim().isEmpty() ? DEFAULT_HOST : host.trim();
    }

    public static void setHost(Context context, String host) {
        String safe = host == null ? "" : host.replaceAll("[^A-Za-z0-9._\\-:]", "");
        if (safe.isEmpty()) safe = DEFAULT_HOST;
        prefs(context).edit().putString(KEY_HOST, safe).apply();
    }

    public static String getApiBase(Context context) {
        return "http://" + getHost(context) + ":8889";
    }

    public static String getWsUrl(Context context) {
        return "ws://" + getHost(context) + ":8889/ws";
    }

    public static String getUpdateBase(Context context) {
        return "http://" + getHost(context) + ":8888";
    }

    public static int getUserId(Context context) {
        return prefs(context).getInt(KEY_USER_ID, -1);
    }

    public static void setUserId(Context context, int id) {
        prefs(context).edit().putInt(KEY_USER_ID, id).apply();
    }

    /** 系统通知偏好 JSON：{"notify_system":true,"notify_system_types":[]} */
    public static void setNotifyPref(Context context, String json) {
        prefs(context).edit().putString(KEY_NOTIFY_PREF, json == null ? "" : json).apply();
    }

    public static String getNotifyPref(Context context) {
        return prefs(context).getString(KEY_NOTIFY_PREF, "");
    }

    /** 某类系统通知是否允许：默认全开；偏好关总开关或未勾选则拦截 */
    public static boolean notifyAllowed(Context context, String eventType) {
        String raw = getNotifyPref(context);
        if (raw == null || raw.trim().isEmpty()) return true;
        try {
            JSONObject p = new JSONObject(raw);
            if (!p.optBoolean("notify_system", true)) return false;
            JSONArray types = p.optJSONArray("notify_system_types");
            if (types == null || types.length() == 0) return true;
            for (int i = 0; i < types.length(); i++) {
                if (eventType.equals(types.optString(i))) return true;
            }
            return false;
        } catch (Exception ignored) {
            return true;
        }
    }

    /** 运行时写入 app-config.js，让 WebView 里的前端拿到 API / WS 地址 */
    public static void writeRuntimeConfig(Context context, File webDir) throws IOException {
        File file = new File(webDir, "app-config.js");
        String js = "window.__APP_NATIVE__=true;\n"
                + "window.__APP_API_BASE__='" + getApiBase(context) + "';\n"
                + "window.__APP_WS_URL__='" + getWsUrl(context) + "';\n";
        FileWriter writer = new FileWriter(file, false);
        try {
            writer.write(js);
        } finally {
            writer.close();
        }
    }
}
