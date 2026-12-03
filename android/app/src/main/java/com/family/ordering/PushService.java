package com.family.ordering;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.util.Log;

import androidx.core.app.NotificationCompat;

import org.json.JSONObject;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.WebSocket;
import okhttp3.WebSocketListener;

public final class PushService extends Service {
    private static final String TAG = "FamilyOrderPush";
    private static final String CHANNEL = "family_ordering_push";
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
            if (manager != null && manager.getNotificationChannel(CHANNEL) == null) {
                NotificationChannel channel = new NotificationChannel(
                        CHANNEL, getString(R.string.push_channel_name), NotificationManager.IMPORTANCE_HIGH);
                channel.setDescription(getString(R.string.push_channel_desc));
                manager.createNotificationChannel(channel);
            }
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
        return new NotificationCompat.Builder(this, CHANNEL)
                .setSmallIcon(android.R.drawable.ic_dialog_info)
                .setContentTitle("家庭点餐")
                .setContentText("后台连接中，消息实时推送")
                .setContentIntent(openAppIntent())
                .setOngoing(true)
                .setPriority(NotificationCompat.PRIORITY_LOW)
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
            switch (type) {
                case "order_created": {
                    JSONObject order = data.optJSONObject("order");
                    title = "新报餐";
                    body = "订单 #" + (order == null ? "?" : order.optInt("id")) + " 已提交";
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
                    JSONObject order = data.optJSONObject("order");
                    if (order == null) return;
                    title = "菜品状态更新";
                    body = "订单 #" + order.optInt("id") + " 有菜品流转";
                    break;
                }
                default:
                    return;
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
                .build();
        manager.notify(messageId++, notification);
    }
}
