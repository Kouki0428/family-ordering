package com.family.ordering;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.graphics.Color;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.util.Log;

import androidx.core.app.NotificationCompat;

import org.json.JSONArray;
import org.json.JSONObject;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.WebSocket;
import okhttp3.WebSocketListener;

public final class PushService extends Service {
    private static final String TAG = "FamilyOrderPush";
    private static final String CHANNEL = "family_ordering_push";
    private static final String CHANNEL_FOREGROUND = "family_ordering_foreground";
    private static final int FOREGROUND_ID = 1001;
    private static int messageId = 2000;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private WebSocket socket;
    private volatile boolean stopped = false;

    @Override
    public void onCreate() {
        super.onCreate();
        createChannel();
        startForeground(FOREGROUND_ID, foregroundNotification());
        connect();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (socket == null) connect();
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        stopped = true;
        if (socket != null) socket.close(1000, "bye");
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    private void createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationManager manager = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
            if (manager == null) return;

            // 常驻前台服务单独一个低优先级渠道，避免把消息渠道拖成静默
            if (manager.getNotificationChannel(CHANNEL_FOREGROUND) == null) {
                NotificationChannel fg = new NotificationChannel(
                        CHANNEL_FOREGROUND, "后台连接", NotificationManager.IMPORTANCE_MIN);
                fg.setDescription("点餐后台保活连接");
                fg.setSound(null, null);
                fg.enableVibration(false);
                fg.setShowBadge(false);
                manager.createNotificationChannel(fg);
            }

            // 消息推送用独立的高优先级渠道：横幅 + 声音 + 震动
            NotificationChannel channel = manager.getNotificationChannel(CHANNEL);
            if (channel == null) {
                channel = new NotificationChannel(
                        CHANNEL, getString(R.string.push_channel_name), NotificationManager.IMPORTANCE_HIGH);
                channel.setDescription(getString(R.string.push_channel_desc));
            }
            channel.setImportance(NotificationManager.IMPORTANCE_HIGH);
            channel.enableLights(true);
            channel.setLightColor(Color.parseColor("#3C7A75"));
            channel.enableVibration(true);
            channel.setVibrationPattern(new long[]{0, 250, 150, 250});
            channel.setShowBadge(true);
            manager.createNotificationChannel(channel);
        }
    }

    private PendingIntent openAppIntent() {
        Intent intent = new Intent(this, MainActivity.class);
        int flags = Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
                ? PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT
                : PendingIntent.FLAG_UPDATE_CURRENT;
        return PendingIntent.getActivity(this, 0, intent, flags);
    }

    private Notification foregroundNotification() {
        return new NotificationCompat.Builder(this,
                Build.VERSION.SDK_INT >= Build.VERSION_CODES.O ? CHANNEL_FOREGROUND : CHANNEL)
                .setSmallIcon(android.R.drawable.ic_dialog_info)
                .setContentTitle("点餐")
                .setContentText("后台连接中，消息实时推送")
                .setContentIntent(openAppIntent())
                .setOngoing(true)
                .setPriority(NotificationCompat.PRIORITY_MIN)
                .build();
    }

    private void connect() {
        OkHttpClient client = new OkHttpClient.Builder()
                .pingInterval(25, java.util.concurrent.TimeUnit.SECONDS)
                .build();
        Request request = new Request.Builder().url(AppConfig.getWsUrl(this)).build();
        socket = client.newWebSocket(request, new WebSocketListener() {
            @Override
            public void onMessage(WebSocket ws, String text) {
                handleMessage(text);
            }

            @Override
            public void onFailure(WebSocket ws, Throwable t, Response response) {
                Log.w(TAG, "websocket failed, reconnecting", t);
                if (!stopped) handler.postDelayed(() -> {
                    socket = null;
                    connect();
                }, 3000);
            }

            @Override
            public void onClosed(WebSocket ws, int code, String reason) {
                if (!stopped) handler.postDelayed(() -> {
                    socket = null;
                    connect();
                }, 3000);
            }
        });
    }

    private void handleMessage(String text) {
        try {
            JSONObject msg = new JSONObject(text);
            String type = msg.optString("type");
            JSONObject data = msg.optJSONObject("data");
            if (data == null) return;
            String title = null, body = null;
            // 事件名统一到六类：order_created / assigned_to_you / order_claimed / order_done / item_rated / order_cancelled
            String eventType = "item_zone_changed".equals(type) || "order_status_changed".equals(type)
                    ? "order_done" : type;
            // 「给谁吃」：下单人自己不推；用餐人单独推「有人给你点餐」；其他人推「新报餐」
            boolean forMe = false;
            int myId = AppConfig.getUserId(this);
            JSONObject orderObj = data.optJSONObject("order");
            // 「有人接单」只推给下单人本人，不推给接单人和其他人
            boolean claimHandled = false;
            JSONObject claim = data.optJSONObject("claim");
            if ("item_zone_changed".equals(type) && claim != null && myId > 0
                    && orderObj != null && orderObj.optInt("user_id", -1) == myId
                    && claim.optInt("by", -1) != myId) {
                title = "有人接下你的报餐啦";
                body = claim.optString("by_name", "家人") + " 接下了「"
                        + claim.optString("item_name", "菜品") + "」，订单 #"
                        + claim.optInt("order_id", orderObj.optInt("id"));
                eventType = "order_claimed";
                claimHandled = true;
            }
            if ("order_created".equals(type) && myId > 0 && orderObj != null) {
                if (orderObj.optInt("user_id", -1) == myId) return;  // 自己下的单不推给自己
                JSONArray assignees = data.optJSONArray("assignees");
                if (assignees != null) {
                    for (int i = 0; i < assignees.length(); i++) {
                        if (assignees.optJSONObject(i) != null
                                && assignees.optJSONObject(i).optInt("id") == myId) {
                            forMe = true;
                            break;
                        }
                    }
                }
            }
            switch (type) {
                case "order_created": {
                    JSONObject order = data.optJSONObject("order");
                    if (forMe) {
                        title = "有人给你点餐";
                        body = orderObj.optString("username", "家人") + " 点了你爱吃的，订单 #"
                                + (order == null ? "?" : order.optInt("id"));
                        eventType = "assigned_to_you";
                    } else {
                        title = "新报餐";
                        body = "订单 #" + (order == null ? "?" : order.optInt("id")) + " 已提交";
                    }
                    break;
                }
                case "item_rated": {
                    int cookId = data.optInt("cook_id", -1);
                    if (cookId != AppConfig.getUserId(this)) return;
                    JSONObject rating = data.optJSONObject("rating");
                    title = "收到菜品评价";
                    body = data.optString("item_name", "菜品") + " "
                            + (rating == null ? 0 : rating.optInt("stars")) + " 星："
                            + (rating == null ? "" : rating.optString("comment", ""));
                    break;
                }
                case "order_cancelled": {
                    JSONObject order = data.optJSONObject("order");
                    title = "订单取消";
                    body = "订单 #" + (order == null ? "?" : order.optInt("id")) + " 已取消";
                    break;
                }
                case "item_zone_changed": {
                    if (claimHandled) break;
                    JSONObject order = data.optJSONObject("order");
                    if (order == null) return;
                    title = "菜品状态更新";
                    body = "订单 #" + order.optInt("id") + " 有菜品流转";
                    break;
                }
                default:
                    return;
            }
            // 按用户在「我的→通知→系统通知」里的偏好过滤（用统一后的事件名）
            if (!AppConfig.notifyAllowed(this, eventType)) return;
            // 页面不在前台时记入未读，供下次打开时铃铛显示
            if (!MainActivity.isForeground()) {
                String t = "order_created".equals(eventType) ? "warning"
                        : "item_rated".equals(eventType) ? "success" : "info";
                UnreadStore.add(this, title, body, t);
            }
            notifyMessage(title, body);
        } catch (Exception ignored) {
        }
    }

    private void notifyMessage(String title, String body) {
        NotificationManager manager = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (manager == null) return;
        Notification notification = new NotificationCompat.Builder(this, CHANNEL)
                .setSmallIcon(android.R.drawable.ic_dialog_info)
                .setContentTitle(title)
                .setContentText(body)
                .setContentIntent(openAppIntent())
                .setAutoCancel(true)
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setCategory(Notification.CATEGORY_MESSAGE)
                .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
                .setDefaults(NotificationCompat.DEFAULT_ALL)
                .setVibrate(new long[]{0, 250, 150, 250})
                .build();
        manager.notify(messageId++, notification);
    }
}
