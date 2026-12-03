package com.family.ordering;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

/** 后台期间收到的未读通知队列，供前端打开应用时拉取。 */
public final class UnreadStore {
    private static final String PREF = "family_ordering_unread";
    private static final String KEY_ITEMS = "items";
    private static final int MAX = 50;

    private UnreadStore() {}

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREF, Context.MODE_PRIVATE);
    }

    /** 新增一条未读 */
    public static synchronized void add(Context context, String title, String body, String type) {
        try {
            SharedPreferences p = prefs(context);
            JSONArray arr = new JSONArray(p.getString(KEY_ITEMS, "[]"));
            JSONObject item = new JSONObject();
            item.put("id", System.currentTimeMillis() + "-" + (int) (Math.random() * 1e6));
            item.put("title", title);
            item.put("message", body);
            item.put("type", type);
            item.put("ts", System.currentTimeMillis());
            arr.put(item);
            while (arr.length() > MAX) arr.remove(0);
            p.edit().putString(KEY_ITEMS, arr.toString()).apply();
        } catch (Exception ignored) {
        }
    }

    /** 读取全部未读（JSON 数组字符串） */
    public static synchronized String getAll(Context context) {
        try {
            return prefs(context).getString(KEY_ITEMS, "[]");
        } catch (Exception ignored) {
            return "[]";
        }
    }

    /** 清空未读 */
    public static synchronized void clear(Context context) {
        try {
            prefs(context).edit().putString(KEY_ITEMS, "[]").apply();
        } catch (Exception ignored) {
        }
    }
}
