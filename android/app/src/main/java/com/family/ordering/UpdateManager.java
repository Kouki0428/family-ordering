package com.family.ordering;

import android.content.Context;
import android.content.res.AssetManager;
import android.os.Handler;
import android.os.Looper;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class UpdateManager {
    public interface Callback {
        void onDone(boolean changed, String message);
    }

    private static final OkHttpClient CLIENT = new OkHttpClient.Builder()
            .connectTimeout(8, java.util.concurrent.TimeUnit.SECONDS)
            .readTimeout(20, java.util.concurrent.TimeUnit.SECONDS)
            .build();

    private UpdateManager() {}

    public static File webRoot(Context context) {
        return new File(context.getFilesDir(), "web");
    }

    public static File currentDir(Context context) {
        return new File(webRoot(context), "current");
    }

    /** 首次启动把 APK 内置的 dist 复制到可写目录，保证离线可打开 */
    public static void installInitial(Context context) {
        File current = currentDir(context);
        if (!new File(current, "index.html").exists()) {
            deleteRecursive(current);
            current.mkdirs();
            try {
                copyAssets(context.getAssets(), "public", current);
            } catch (IOException ignored) {
            }
        }
        try {
            AppConfig.writeRuntimeConfig(context, current);
        } catch (IOException ignored) {
        }
    }

    public static void check(Context context, Callback callback) {
        new Thread(() -> {
            boolean changed = false;
            String message = "已是最新版本";
            try {
                String json = get(AppConfig.getUpdateBase(context) + "/version.json");
                JSONObject remote = new JSONObject(json);
                String hash = remote.optString("hash", "");
                if (hash.isEmpty()) throw new IOException("version.json 缺少 hash");
                if (hash.equals(localHash(context))) {
                    notifyDone(callback, false, message);
                    return;
                }
                String zipUrl = AppConfig.getUpdateBase(context) + "/app-update.zip";
                File root = webRoot(context);
                root.mkdirs();
                File zipFile = new File(root, "update.zip");
                download(zipUrl, zipFile);
                if (!hash.equals(sha256(zipFile))) throw new IOException("更新包校验失败");

                File next = new File(root, "new");
                deleteRecursive(next);
                next.mkdirs();
                unzip(zipFile, next);
                if (!new File(next, "index.html").exists()) throw new IOException("更新包缺少 index.html");
                AppConfig.writeRuntimeConfig(context, next);
                try (FileOutputStream out = new FileOutputStream(new File(next, "version.json"))) {
                    out.write(json.getBytes(StandardCharsets.UTF_8));
                }

                File backup = new File(root, "old");
                deleteRecursive(backup);
                File current = currentDir(context);
                if (current.exists() && !current.renameTo(backup)) throw new IOException("旧版本备份失败");
                if (!next.renameTo(current)) {
                    if (backup.exists()) backup.renameTo(current);
                    throw new IOException("新版本切换失败");
                }
                deleteRecursive(backup);
                changed = true;
                message = "前端已更新到 " + remote.optString("version", "");
            } catch (Exception e) {
                message = "更新跳过：" + e.getMessage();
            }
            notifyDone(callback, changed, message);
        }).start();
    }

    private static void notifyDone(Callback callback, boolean changed, String message) {
        if (callback == null) return;
        new Handler(Looper.getMainLooper()).post(() -> callback.onDone(changed, message));
    }

    private static String localHash(Context context) {
        File file = new File(currentDir(context), "version.json");
        if (!file.exists()) return "";
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(new FileInputStream(file), StandardCharsets.UTF_8))) {
            return new JSONObject(reader.readLine()).optString("hash", "");
        } catch (Exception ignored) {
            return "";
        }
    }

    private static String get(String url) throws IOException {
        Request request = new Request.Builder().url(url).build();
        try (Response response = CLIENT.newCall(request).execute()) {
            if (!response.isSuccessful()) throw new IOException("HTTP " + response.code());
            ResponseBody body = response.body();
            if (body == null) throw new IOException("空响应");
            return body.string();
        }
    }

    private static void download(String url, File target) throws IOException {
        Request request = new Request.Builder().url(url).build();
        try (Response response = CLIENT.newCall(request).execute()) {
            if (!response.isSuccessful()) throw new IOException("HTTP " + response.code());
            ResponseBody body = response.body();
            if (body == null) throw new IOException("空响应");
            try (FileOutputStream out = new FileOutputStream(target)) {
                out.write(body.bytes());
            }
        }
    }

    private static String sha256(File file) throws IOException, java.security.NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];
        try (FileInputStream in = new FileInputStream(file)) {
            int n;
            while ((n = in.read(buffer)) > 0) digest.update(buffer, 0, n);
        }
        StringBuilder sb = new StringBuilder();
        for (byte b : digest.digest()) sb.append(String.format("%02x", b));
        return sb.toString();
    }

    private static void unzip(File zip, File dest) throws IOException {
        String root = dest.getCanonicalPath() + File.separator;
        try (ZipInputStream in = new ZipInputStream(new FileInputStream(zip))) {
            ZipEntry entry;
            byte[] buffer = new byte[8192];
            while ((entry = in.getNextEntry()) != null) {
                File outFile = new File(dest, entry.getName());
                if (!outFile.getCanonicalPath().startsWith(root)) throw new IOException("非法路径");
                if (entry.isDirectory()) {
                    outFile.mkdirs();
                } else {
                    File parent = outFile.getParentFile();
                    if (parent != null) parent.mkdirs();
                    try (FileOutputStream out = new FileOutputStream(outFile)) {
                        int n;
                        while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
                    }
                }
                in.closeEntry();
            }
        }
    }

    private static void copyAssets(AssetManager assets, String path, File dest) throws IOException {
        String[] children = assets.list(path);
        if (children == null || children.length == 0) {
            try (InputStream in = assets.open(path); FileOutputStream out = new FileOutputStream(dest)) {
                byte[] buffer = new byte[8192];
                int n;
                while ((n = in.read(buffer)) > 0) out.write(buffer, 0, n);
            }
            return;
        }
        dest.mkdirs();
        for (String child : children) copyAssets(assets, path + "/" + child, new File(dest, child));
    }

    public static void deleteRecursive(File file) {
        if (file == null || !file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) for (File child : children) deleteRecursive(child);
        if (!file.delete()) file.deleteOnExit();
    }
}
