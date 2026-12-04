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

/**
 * 桌面卡片基类。默认对应 3×2 标准卡片，其余尺寸由子类指定布局。
 */
public class OrderWidget extends AppWidgetProvider {
    public static final String EXTRA_TARGET = "shortcut_target";
    private static final String PREFS = "family_ordering_offline";

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] appWidgetIds) {
        manager.updateAppWidget(appWidgetIds, buildViews(context, layoutRes()));
    }

    protected int layoutRes() {
        return R.layout.widget_card;
    }

    /** 前端同步完成后主动刷新所有已添加的桌面卡片 */
    public static void refresh(Context context) {
        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        updateProvider(context, manager, OrderWidget.class, R.layout.widget_card);
        updateProvider(context, manager, OrderWidgetMini.class, R.layout.widget_card_mini);
        updateProvider(context, manager, OrderWidgetCompact.class, R.layout.widget_card_compact);
        updateProvider(context, manager, OrderWidgetSquare.class, R.layout.widget_card_square);
        updateProvider(context, manager, OrderWidgetWide.class, R.layout.widget_card_wide);
    }

    private static void updateProvider(Context context, AppWidgetManager manager,
                                       Class<? extends AppWidgetProvider> provider, int layout) {
        int[] ids = manager.getAppWidgetIds(new ComponentName(context, provider));
        if (ids.length > 0) manager.updateAppWidget(ids, buildViews(context, layout));
    }

    private static RemoteViews buildViews(Context context, int layout) {
        RemoteViews views = new RemoteViews(context.getPackageName(), layout);
        int[] counts = countsFrom(readActiveOrders(context));
        int claim = counts[0];
        int making = counts[1];
        int done = counts[2];
        boolean loggedIn = AppConfig.getUserId(context) > 0;

        if (layout == R.layout.widget_card_mini) {
            // 1×1 只放一个数字，点整张卡片进报餐页
            views.setTextViewText(R.id.widget_stats,
                    loggedIn ? String.valueOf(claim) : context.getString(R.string.widget_not_logged_in_short));
            views.setOnClickPendingIntent(R.id.widget_root, openIntent(context, "order", 1));
            return views;
        }

        if (layout == R.layout.widget_card_compact) {
            // 2×1 空间很窄，用短标签塞进一行
            views.setTextViewText(R.id.widget_stats, loggedIn
                    ? "认 " + claim + " · 制 " + making + " · 完 " + done
                    : context.getString(R.string.widget_not_logged_in_short));
        } else if (layout == R.layout.widget_card_square) {
            // 2×2 竖排三行
            views.setTextViewText(R.id.widget_stats, loggedIn
                    ? context.getString(R.string.widget_claim) + " " + claim + "\n"
                    + context.getString(R.string.widget_making) + " " + making + "\n"
                    + context.getString(R.string.widget_done) + " " + done
                    : context.getString(R.string.widget_not_logged_in));
        } else if (layout == R.layout.widget_card_wide) {
            // 4×2 用三个独立数字块
            views.setTextViewText(R.id.widget_stats, loggedIn
                    ? "共 " + (claim + making + done) + " 道"
                    : context.getString(R.string.widget_not_logged_in_short));
            views.setTextViewText(R.id.widget_claim,
                    loggedIn ? context.getString(R.string.widget_claim) + " " + claim : "—");
            views.setTextViewText(R.id.widget_making,
                    loggedIn ? context.getString(R.string.widget_making) + " " + making : "—");
            views.setTextViewText(R.id.widget_done,
                    loggedIn ? context.getString(R.string.widget_done) + " " + done : "—");
        } else {
            // 3×2 标准卡片
            views.setTextViewText(R.id.widget_stats, loggedIn
                    ? statsText(claim, making, done)
                    : context.getString(R.string.widget_not_logged_in));
        }

        views.setOnClickPendingIntent(R.id.widget_btn_order, openIntent(context, "order", 1));
        views.setOnClickPendingIntent(R.id.widget_btn_kitchen, openIntent(context, "kitchen", 2));
        return views;
    }

    private static String readActiveOrders(Context context) {
        int uid = AppConfig.getUserId(context);
        if (uid <= 0) return null;
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        return prefs.getString("offline:u" + uid + ":get:/api/orders/active", null);
    }

    private static int[] countsFrom(String raw) {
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
        return new int[]{claim, making, done};
    }

    private static String statsText(int claim, int making, int done) {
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
