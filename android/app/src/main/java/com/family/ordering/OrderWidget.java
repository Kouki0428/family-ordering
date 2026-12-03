package com.family.ordering;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

public final class OrderWidget extends AppWidgetProvider {
    public static final String EXTRA_TARGET = "shortcut_target";
    private static final String PREFS = "family_ordering_offline";

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] appWidgetIds) {
        RemoteViews views = buildViews(context);
        manager.updateAppWidget(appWidgetIds, views);
    }

    /** 前端同步完成后主动刷新一次桌面卡片 */
    public static void refresh(Context context) {
        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        int[] ids = manager.getAppWidgetIds(new ComponentName(context, OrderWidget.class));
        if (ids.length > 0) manager.updateAppWidget(ids, buildViews(context));
    }

    private static RemoteViews buildViews(Context context) {
        RemoteViews views = new RemoteViews(context.getPackageName(), R.layout.widget_card);
        int uid = AppConfig.getUserId(context);
        if (uid <= 0) {
            views.setTextViewText(R.id.widget_stats, context.getString(R.string.widget_not_logged_in));
        } else {
            SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            String raw = prefs.getString("offline:u" + uid + ":get:/api/orders/active", null);
            views.setTextViewText(R.id.widget_stats, statsFrom(raw));
        }
        views.setOnClickPendingIntent(R.id.widget_btn_order, openIntent(context, "order", 1));
        views.setOnClickPendingIntent(R.id.widget_btn_kitchen, openIntent(context, "kitchen", 2));
        return views;
    }

    private static String statsFrom(String raw) {
        int claim = 0, making = 0, done = 0;
        try {
            if (raw != null) {
                JSONArray orders = new JSONArray(raw);
                for (int i = 0; i < orders.length(); i++) {
                    JSONArray items = orders.getJSONObject(i).optJSONArray("items");
                    if (items == null) continue;
                    for (int j = 0; j < items.length(); j++) {
                        JSONObject item = items.getJSONObject(j);
                        String zone = item.optString("zone", "");
                        if ("待认领".equals(zone) || "待掌勺".equals(zone)) claim++;
                        else if ("制作中".equals(zone)) making++;
                        else if ("已完成".equals(zone)) done++;
                    }
                }
            }
        } catch (Exception ignored) {
        }
        return "待认领 " + claim + " · 制作中 " + making + " · 已完成 " + done;
    }

    private static PendingIntent openIntent(Context context, String target, int requestCode) {
        Intent intent = new Intent(context, MainActivity.class);
        intent.putExtra(EXTRA_TARGET, target);
        intent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        return PendingIntent.getActivity(context, requestCode, intent, flags);
    }
}
