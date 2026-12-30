package com.jarvis.assistant;

import android.os.Build;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import org.json.JSONObject;

/**
 * Wi-Fi remote link client to paired Windows Jarvis.exe (persistent revocable Bearer token + replay headers).
 */
public final class RemoteLaptopClient {
    private static final SecureRandom RNG = new SecureRandom();

    /** Generate a 128-bit cryptographic nonce (32 lowercase hex chars) for replay protection. */
    public static String generateNonce() {
        byte[] buf = new byte[16];
        RNG.nextBytes(buf);
        StringBuilder sb = new StringBuilder(32);
        for (byte b : buf) sb.append(String.format("%02x", b & 0xff));
        return sb.toString();
    }

    private static void applyAuthAndReplayHeaders(HttpURLConnection conn, String token) {
        if (token != null && !token.isEmpty()) {
            conn.setRequestProperty("Authorization", "Bearer " + token);
            conn.setRequestProperty("X-Jarvis-Timestamp", String.valueOf(System.currentTimeMillis() / 1000L));
            conn.setRequestProperty("X-Jarvis-Nonce", generateNonce());
        }
    }

    /** Lightweight connection diagnostic hitting /api/health and measuring RTT latency. */
    public static JSONObject ping(String host, String token) {
        JSONObject out = new JSONObject();
        try {
            String base = normalizeBase(host);
            if (base.isEmpty()) return out.put("ok", false).put("error", "Laptop host not configured");
            if (!isAllowedLanHost(base)) return out.put("ok", false).put("error", "Disallowed host");
            long t0 = System.currentTimeMillis();
            HttpURLConnection conn = (HttpURLConnection) new URL(base + "/api/health").openConnection();
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(3000);
            conn.setReadTimeout(3000);
            applyAuthAndReplayHeaders(conn, token);
            int code = conn.getResponseCode();
            long rtt = Math.max(0, System.currentTimeMillis() - t0);
            InputStream stream = code >= 200 && code < 400 ? conn.getInputStream() : conn.getErrorStream();
            StringBuilder sb = new StringBuilder();
            if (stream != null) {
                try (BufferedReader br = new BufferedReader(new InputStreamReader(stream, StandardCharsets.UTF_8))) {
                    String line;
                    while ((line = br.readLine()) != null) sb.append(line);
                }
            }
            conn.disconnect();
            JSONObject resp = sb.length() > 0 ? new JSONObject(sb.toString()) : new JSONObject();
            return out.put("ok", code == 200)
                    .put("http_status", code)
                    .put("latency_ms", rtt)
                    .put("version", resp.optString("version", ""));
        } catch (Exception exc) {
            try { return out.put("ok", false).put("error", "Laptop unreachable"); }
            catch (Exception ignored) { return out; }
        }
    }
    /** Allow only RFC1918 private LAN IPs or loopback/local hostnames for unencrypted home pairing. */
    public static boolean isAllowedLanHost(String host) {
        if (host == null) return false;
        String h = host.trim().toLowerCase();
        if (h.startsWith("https://")) return true;
        if (h.startsWith("http://")) h = h.substring(7);
        int slash = h.indexOf('/');
        if (slash >= 0) h = h.substring(0, slash);
        int colon = h.indexOf(':');
        if (colon >= 0) h = h.substring(0, colon);
        if (h.isEmpty()) return false;
        if ("localhost".equals(h) || "127.0.0.1".equals(h) || h.endsWith(".local")) return true;
        if (h.startsWith("192.168.") || h.startsWith("10.")) return true;
        if (h.startsWith("172.")) {
            String[] parts = h.split("\\.");
            if (parts.length == 4) {
                try {
                    int second = Integer.parseInt(parts[1]);
                    return second >= 16 && second <= 31;
                } catch (NumberFormatException ignored) { return false; }
            }
        }
        return false;
    }

    private static String normalizeBase(String host) {
        String h = host == null ? "" : host.trim();
        if (h.isEmpty()) return "";
        if (!h.startsWith("http://") && !h.startsWith("https://")) h = "http://" + h;
        while (h.endsWith("/")) h = h.substring(0, h.length() - 1);
        return h;
    }

    public static JSONObject pair(String host, String pin) {
        try {
            String base = normalizeBase(host);
            if (base.isEmpty()) return new JSONObject().put("ok", false).put("error", "Enter IP:port");
            if (!isAllowedLanHost(base)) {
                return new JSONObject().put("ok", false).put("error", "Only local Wi-Fi IP or HTTPS host allowed.");
            }
            JSONObject body = new JSONObject()
                    .put("pin", pin == null ? "" : pin.trim())
                    .put("device_name", Build.MANUFACTURER + " " + Build.MODEL);
            return postJson(base + "/api/pair", body, "");
        } catch (Exception exc) {
            try { return new JSONObject().put("ok", false).put("error", "Laptop unreachable on Wi-Fi."); }
            catch (Exception ignored) { return new JSONObject(); }
        }
    }

    public static JSONObject chat(String host, String token, String text) {
        try {
            return postJson(normalizeBase(host) + "/api/chat", new JSONObject().put("text", text), token);
        } catch (Exception exc) {
            try { return new JSONObject().put("ok", false).put("error", "Laptop offline"); }
            catch (Exception ignored) { return new JSONObject(); }
        }
    }

    public static JSONObject action(String host, String token, String name, JSONObject args, boolean confirmed) {
        try {
            JSONObject body = new JSONObject()
                    .put("name", name)
                    .put("args", args == null ? new JSONObject() : args)
                    .put("confirmed", confirmed);
            return postJson(normalizeBase(host) + "/api/action", body, token);
        } catch (Exception exc) {
            try { return new JSONObject().put("ok", false).put("error", "Laptop offline"); }
            catch (Exception ignored) { return new JSONObject(); }
        }
    }

    public static JSONObject sync(String host, String token, JSONObject localPayload) {
        try {
            return postJson(normalizeBase(host) + "/api/sync", localPayload == null ? new JSONObject() : localPayload, token);
        } catch (Exception exc) {
            try { return new JSONObject().put("ok", false).put("error", "Laptop offline"); }
            catch (Exception ignored) { return new JSONObject(); }
        }
    }

    public static boolean downloadNeuralTts(String host, String token, String text, File outMp3) {
        String base = normalizeBase(host);
        if (base.isEmpty() || token == null || token.isEmpty()) return false;
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(base + "/api/tts").openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setConnectTimeout(2500);
            conn.setReadTimeout(7000);
            conn.setRequestProperty("Content-Type", "application/json");
            applyAuthAndReplayHeaders(conn, token);
            try (OutputStream os = conn.getOutputStream()) {
                os.write(new JSONObject().put("text", text).toString().getBytes(StandardCharsets.UTF_8));
            }
            String ct = conn.getContentType();
            if (conn.getResponseCode() == 200 && ct != null && ct.contains("audio/")) {
                try (InputStream is = conn.getInputStream(); FileOutputStream fos = new FileOutputStream(outMp3)) {
                    byte[] buf = new byte[8192];
                    int n;
                    while ((n = is.read(buf)) > 0) fos.write(buf, 0, n);
                }
                return outMp3.length() > 200;
            }
            return false;
        } catch (Exception ignored) {
            return false;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private static JSONObject postJson(String urlStr, JSONObject body, String token) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(urlStr).openConnection();
        conn.setRequestMethod("POST");
        conn.setDoOutput(true);
        conn.setConnectTimeout(5000);
        conn.setReadTimeout(9000);
        conn.setRequestProperty("Content-Type", "application/json");
        applyAuthAndReplayHeaders(conn, token);
        try (OutputStream os = conn.getOutputStream()) {
            os.write(body.toString().getBytes(StandardCharsets.UTF_8));
        }
        int code = conn.getResponseCode();
        InputStream stream = code >= 200 && code < 400 ? conn.getInputStream() : conn.getErrorStream();
        StringBuilder sb = new StringBuilder();
        if (stream != null) {
            try (BufferedReader br = new BufferedReader(new InputStreamReader(stream, StandardCharsets.UTF_8))) {
                String line;
                while ((line = br.readLine()) != null) sb.append(line);
            }
        }
        conn.disconnect();
        JSONObject resp = sb.length() > 0 ? new JSONObject(sb.toString()) : new JSONObject();
        resp.put("http_status", code);
        return resp;
    }
}
