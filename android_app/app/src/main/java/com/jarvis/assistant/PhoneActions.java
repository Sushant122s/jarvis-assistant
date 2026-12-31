package com.jarvis.assistant;

import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.media.AudioManager;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Environment;
import android.os.StatFs;
import android.provider.AlarmClock;
import android.provider.Settings;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

public final class PhoneActions {
    public static final Set<String> ALLOWED_ACTIONS = new HashSet<>(Arrays.asList(
            "torch", "open_app", "open_app_and_do", "search_in_app", "youtube_play", "spotify_play",
            "volume_change", "volume_mute", "media_control", "speakerphone", "set_brightness", "system_stats", "device_info",
            "set_alarm", "set_timer", "dial_number", "make_call", "open_sms", "open_whatsapp", "open_telegram",
            "compose_email", "open_gallery", "open_instagram_profile",
            "maps_search", "share_text", "find_contact", "clipboard_get",
            "read_notifications", "read_screen", "nav_global", "tap_text", "take_screenshot",
            "scroll_screen", "type_text", "list_apps", "overlay_settings",
            "translate", "crypto_price", "accessibility_settings", "notif_settings",
            "calendar_add", "calendar_list", "read_sms", "search_files", "scan_qr",
            "add_note", "list_notes", "add_todo", "list_todos",
            "web_search", "open_url", "get_weather", "get_news", "open_settings",
            "switch_persona", "set_mood", "stop_speaking", "memory_wipe"
    ));

    private static final Map<String, String> APP_PACKAGES = new HashMap<>();
    static {
        APP_PACKAGES.put("whatsapp", "com.whatsapp");
        APP_PACKAGES.put("youtube", "com.google.android.youtube");
        APP_PACKAGES.put("chrome", "com.android.chrome");
        APP_PACKAGES.put("instagram", "com.instagram.android");
        APP_PACKAGES.put("spotify", "com.spotify.music");
        APP_PACKAGES.put("maps", "com.google.android.apps.maps");
        APP_PACKAGES.put("gmail", "com.google.android.gm");
        APP_PACKAGES.put("telegram", "org.telegram.messenger");
        APP_PACKAGES.put("calculator", "com.google.android.calculator");
    }

    private final Context ctx;
    private boolean torchOn = false;

    public PhoneActions(Context ctx) {
        this.ctx = ctx.getApplicationContext();
    }

    public static boolean isAllowed(String name) {
        return name != null && ALLOWED_ACTIONS.contains(name);
    }

    /** Pure helper: compute clamped Android brightness [10..255] from level (%) or delta (%). */
    public static int computeBrightnessValue(int currentRaw, Integer levelPct, Integer deltaPct) {
        int clampedCurrent = Math.max(10, Math.min(255, currentRaw));
        if (levelPct != null) {
            int pct = Math.max(0, Math.min(100, levelPct));
            return Math.max(10, Math.min(255, Math.round((pct * 255f) / 100f)));
        }
        int d = deltaPct == null ? 0 : deltaPct;
        int next = clampedCurrent + Math.round((d * 255f) / 100f);
        return Math.max(10, Math.min(255, next));
    }

    /** Pure helper: format duplicate contact matches clearly for disambiguation. */
    public static String formatContactChoices(String query, java.util.List<String> labels) {
        if (labels == null || labels.isEmpty()) {
            return "'" + query + "' contact nahi mila.";
        }
        if (labels.size() == 1) {
            return labels.get(0);
        }
        StringBuilder sb = new StringBuilder();
        sb.append("'").append(query).append("' naam ke ").append(labels.size()).append(" contacts mile — kaunsa? ");
        for (int i = 0; i < labels.size(); i++) {
            if (i > 0) sb.append(", ");
            sb.append(i + 1).append(". ").append(labels.get(i));
        }
        return sb.toString();
    }

    /** Pure helper: sanitize Instagram handle to allowed characters only. */
    public static String sanitizeHandle(String raw) {
        if (raw == null) return "";
        String cleaned = raw.trim().replaceFirst("^@+", "").replaceAll("[^a-zA-Z0-9._]", "");
        return cleaned.length() > 30 ? cleaned.substring(0, 30) : cleaned;
    }

    /** Pure helper: build official URI for Spotify search fallback. */
    public static String buildSpotifySearchUrl(String query) {
        String q = (query == null || query.trim().isEmpty()) ? "trending" : query.trim();
        try {
            return "https://open.spotify.com/search/" + URLEncoder.encode(q, "UTF-8").replace("+", "%20");
        } catch (Exception ignored) {
            return "https://open.spotify.com/search/trending";
        }
    }

    private java.util.List<String[]> queryContactsByName(String q) {
        java.util.List<String[]> out = new java.util.ArrayList<>();
        if (q == null || q.trim().isEmpty()) return out;
        if (ctx.checkSelfPermission(android.Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
            return out;
        }
        java.util.Set<String> seen = new java.util.HashSet<>();
        try (android.database.Cursor c = ctx.getContentResolver().query(
                android.provider.ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                new String[]{
                        android.provider.ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                        android.provider.ContactsContract.CommonDataKinds.Phone.NUMBER
                },
                android.provider.ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " LIKE ?",
                new String[]{"%" + q.trim() + "%"},
                null)) {
            while (c != null && c.moveToNext() && out.size() < 5) {
                String dn = c.getString(0);
                String num = c.getString(1);
                String cleanNum = num == null ? "" : num.replaceAll("[^0-9+]", "");
                if (!cleanNum.isEmpty() && seen.add(cleanNum)) {
                    out.add(new String[]{dn == null ? q : dn, num});
                }
            }
        }
        return out;
    }

    private JSONObject result(boolean ok, String summary, JSONObject data, boolean reqConfirm, String prompt) {
        JSONObject o = new JSONObject();
        try {
            o.put("ok", ok);
            o.put("summary", summary);
            o.put("data", data == null ? new JSONObject() : data);
            o.put("requires_confirm", reqConfirm);
            o.put("confirm_prompt", prompt == null ? "" : prompt);
        } catch (JSONException ignored) {}
        return o;
    }

    public JSONObject getStats() {
        JSONObject data = new JSONObject();
        try {
            Intent bat = ctx.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            int pct = -1;
            boolean plugged = false;
            if (bat != null) {
                int level = bat.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                int scale = bat.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                if (level >= 0 && scale > 0) pct = Math.round((level * 100f) / scale);
                plugged = bat.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0;
            }
            StatFs stat = new StatFs(Environment.getDataDirectory().getPath());
            long total = stat.getTotalBytes();
            long avail = stat.getAvailableBytes();
            double diskPct = total > 0 ? Math.round(((total - avail) * 1000.0) / total) / 10.0 : 0.0;

            Runtime rt = Runtime.getRuntime();
            double ramPct = Math.round(((rt.totalMemory() - rt.freeMemory()) * 1000.0) / Math.max(1, rt.maxMemory())) / 10.0;

            data.put("cpu_percent", JSONObject.NULL); // Android 8+ restricts /proc/stat CPU read
            data.put("ram_percent", ramPct);
            data.put("disk_percent", diskPct);
            if (pct >= 0) data.put("battery_percent", pct);
            data.put("battery_plugged", plugged);
        } catch (Exception ignored) {}
        return data;
    }

    public JSONObject execute(String name, JSONObject args, boolean confirmed, MemoryDbHelper mem, String city) {
        if (!isAllowed(name)) {
            return result(false, "Action '" + name + "' allowed nahi hai.", null, false, "");
        }
        JSONObject a = args == null ? new JSONObject() : args;
        try {
            switch (name) {
                case "torch": {
                    boolean wantOn = a.optBoolean("on", !torchOn);
                    CameraManager cm = (CameraManager) ctx.getSystemService(Context.CAMERA_SERVICE);
                    String camId = null;
                    if (cm != null) {
                        for (String id : cm.getCameraIdList()) {
                            Boolean hasFlash = cm.getCameraCharacteristics(id)
                                    .get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                            if (Boolean.TRUE.equals(hasFlash)) { camId = id; break; }
                        }
                    }
                    if (camId == null) return result(false, "Is phone par flash nahi mili.", null, false, "");
                    cm.setTorchMode(camId, wantOn);
                    torchOn = wantOn;
                    return result(true, wantOn ? "Torch ON kar di!" : "Torch OFF kar di!", null, false, "");
                }

                case "volume_mute": {
                    AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
                    if (am != null) am.adjustStreamVolume(AudioManager.STREAM_MUSIC,
                            AudioManager.ADJUST_TOGGLE_MUTE, AudioManager.FLAG_SHOW_UI);
                    return result(true, "Volume mute toggle ho gaya.", null, false, "");
                }

                case "speakerphone": {
                    AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
                    if (am == null) return result(false, "Audio service unavailable.", null, false, "");
                    boolean on = a.optBoolean("on", !am.isSpeakerphoneOn());
                    if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.S) {
                        java.util.List<android.media.AudioDeviceInfo> devs = am.getAvailableCommunicationDevices();
                        android.media.AudioDeviceInfo target = null;
                        for (android.media.AudioDeviceInfo d : devs) {
                            if (on && d.getType() == android.media.AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) {
                                target = d; break;
                            }
                            if (!on && d.getType() == android.media.AudioDeviceInfo.TYPE_BUILTIN_EARPIECE) {
                                target = d; break;
                            }
                        }
                        if (target != null) am.setCommunicationDevice(target);
                        else am.clearCommunicationDevice();
                    } else {
                        //noinspection deprecation
                        am.setSpeakerphoneOn(on);
                    }
                    return result(true, on ? "Speakerphone ON kar diya." : "Speakerphone OFF kar diya.",
                            new JSONObject().put("speaker_on", on), false, "");
                }

                case "volume_change": {
                    AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
                    int delta = a.optInt("delta", 1);
                    if (am != null) {
                        int dir = delta >= 0 ? AudioManager.ADJUST_RAISE : AudioManager.ADJUST_LOWER;
                        for (int i = 0; i < Math.min(Math.abs(delta), 6); i++) {
                            am.adjustStreamVolume(AudioManager.STREAM_MUSIC, dir, AudioManager.FLAG_SHOW_UI);
                        }
                    }
                    return result(true, delta >= 0 ? "Volume badha diya." : "Volume kam kar diya.", null, false, "");
                }

                case "set_brightness": {
                    if (!Settings.System.canWrite(ctx)) {
                        Intent perm = new Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS,
                                Uri.parse("package:" + ctx.getPackageName()))
                                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(perm);
                        return result(false, "Brightness control ke liye 'Modify system settings' allow karo — settings khol di.", null, false, "");
                    }
                    int cur = Settings.System.getInt(ctx.getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, 128);
                    Integer lvl = a.has("level") ? a.optInt("level") : null;
                    Integer dlt = a.has("delta") ? a.optInt("delta") : null;
                    int next = computeBrightnessValue(cur, lvl, dlt);
                    Settings.System.putInt(ctx.getContentResolver(), Settings.System.SCREEN_BRIGHTNESS_MODE,
                            Settings.System.SCREEN_BRIGHTNESS_MODE_MANUAL);
                    Settings.System.putInt(ctx.getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, next);
                    int pct = Math.round((next * 100f) / 255f);
                    return result(true, "Brightness " + pct + "% set kar di.", new JSONObject().put("brightness_percent", pct), false, "");
                }

                case "system_stats": {
                    JSONObject st = getStats();
                    String s = "Battery " + st.optInt("battery_percent", 0) + "%, Storage " + st.optDouble("disk_percent", 0) + "% used.";
                    return result(true, s, st, false, "");
                }

                case "device_info": {
                    JSONObject st = getStats();
                    String mfg = android.os.Build.MANUFACTURER == null ? "Android" : android.os.Build.MANUFACTURER;
                    String model = android.os.Build.MODEL == null ? "Device" : android.os.Build.MODEL;
                    String rel = android.os.Build.VERSION.RELEASE == null ? "?" : android.os.Build.VERSION.RELEASE;
                    int sdk = android.os.Build.VERSION.SDK_INT;
                    st.put("manufacturer", mfg).put("model", model).put("android_version", rel).put("sdk_int", sdk);
                    String s = mfg + " " + model + ", Android " + rel + " (API " + sdk + "), Battery "
                            + st.optInt("battery_percent", 0) + "%, Storage " + st.optDouble("disk_percent", 0) + "% used.";
                    return result(true, s, st, false, "");
                }

                case "media_control": {
                    AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
                    String cmd = a.optString("command", "play_pause").toLowerCase().trim();
                    int keyCode = "next".equals(cmd) ? android.view.KeyEvent.KEYCODE_MEDIA_NEXT
                            : ("previous".equals(cmd) || "prev".equals(cmd) ? android.view.KeyEvent.KEYCODE_MEDIA_PREVIOUS
                            : ("pause".equals(cmd) ? android.view.KeyEvent.KEYCODE_MEDIA_PAUSE
                            : ("play".equals(cmd) ? android.view.KeyEvent.KEYCODE_MEDIA_PLAY
                            : android.view.KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE)));
                    if (am != null) {
                        am.dispatchMediaKeyEvent(new android.view.KeyEvent(android.view.KeyEvent.ACTION_DOWN, keyCode));
                        am.dispatchMediaKeyEvent(new android.view.KeyEvent(android.view.KeyEvent.ACTION_UP, keyCode));
                    }
                    return result(true, "Media command: " + cmd + ".", null, false, "");
                }

                case "share_text": {
                    String txt = a.optString("text", "").trim();
                    if (txt.isEmpty()) return result(false, "Share karne ke liye text missing hai.", null, false, "");
                    Intent share = new Intent(Intent.ACTION_SEND)
                            .setType("text/plain")
                            .putExtra(Intent.EXTRA_TEXT, txt);
                    Intent chooser = Intent.createChooser(share, "Share via")
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(chooser);
                    return result(true, "Share menu khol diya!", null, false, "");
                }

                case "open_app": {
                    String app = a.optString("app", "").toLowerCase().trim();
                    if ("camera".equals(app)) {
                        Intent i = new Intent("android.media.action.STILL_IMAGE_CAMERA");
                        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(i);
                        return result(true, "Camera khol diya!", null, false, "");
                    }
                    if ("settings".equals(app)) {
                        Intent i = new Intent(Settings.ACTION_SETTINGS);
                        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(i);
                        return result(true, "Settings khol di.", null, false, "");
                    }
                    if ("clock".equals(app)) {
                        Intent i = new Intent(AlarmClock.ACTION_SHOW_ALARMS);
                        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(i);
                        return result(true, "Clock khol diya.", null, false, "");
                    }
                    String pkg = APP_PACKAGES.get(app);
                    if (pkg != null) {
                        Intent launch = ctx.getPackageManager().getLaunchIntentForPackage(pkg);
                        if (launch != null) {
                            launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                            ctx.startActivity(launch);
                            return result(true, app + " khol diya!", null, false, "");
                        }
                    }
                    // Dynamic lookup across ALL installed launcher apps on the phone!
                    Intent match = findInstalledAppIntent(app);
                    if (match != null) {
                        match.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(match);
                        return result(true, app + " khol diya!", null, false, "");
                    }
                    return result(false, "'" + app + "' phone par installed nahi mila.", null, false, "");
                }

                case "open_whatsapp": {
                    String txt = a.optString("text", a.optString("message", "")).trim();
                    String num = a.optString("number", "").replaceAll("[^0-9]", "");
                    String contact = a.optString("contact", "").trim();
                    if (num.isEmpty() && !contact.isEmpty()) {
                        if (ctx.checkSelfPermission(android.Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
                            return result(false, "Contacts permission allow karo taaki '" + contact + "' ka number mil sake.", null, false, "");
                        }
                        java.util.List<String[]> hits = queryContactsByName(contact);
                        if (hits.isEmpty()) {
                            return result(false, "'" + contact + "' contact nahi mila.", null, false, "");
                        }
                        if (hits.size() > 1) {
                            java.util.List<String> labels = new java.util.ArrayList<>();
                            for (String[] h : hits) labels.add(h[0] + " (" + h[1] + ")");
                            return result(false, formatContactChoices(contact, labels), null, false, "");
                        }
                        num = hits.get(0)[1].replaceAll("[^0-9]", "");
                        contact = hits.get(0)[0];
                    }
                    if (!num.isEmpty()) {
                        if (!confirmed && !txt.isEmpty()) {
                            JSONObject pending = new JSONObject()
                                    .put("name", "open_whatsapp")
                                    .put("args", new JSONObject().put("number", num).put("text", txt).put("contact", contact));
                            String who = contact.isEmpty() ? num : contact;
                            return result(false, "Confirm required.", new JSONObject().put("pending_action", pending),
                                    true, who + " ko WhatsApp par '" + txt + "' likh kar kholoon?");
                        }
                        String url = "https://api.whatsapp.com/send?phone=" + num
                                + (txt.isEmpty() ? "" : "&text=" + URLEncoder.encode(txt, "UTF-8"));
                        Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(i);
                        return result(true, "WhatsApp chat pre-fill kar diya — Send tap karo!", null, false, "");
                    }
                    Intent send = new Intent(Intent.ACTION_SEND)
                            .setType("text/plain")
                            .setPackage("com.whatsapp")
                            .putExtra(Intent.EXTRA_TEXT, txt)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    if (send.resolveActivity(ctx.getPackageManager()) != null) {
                        ctx.startActivity(send);
                        return result(true, "WhatsApp mein message ready hai — contact chunke Send tap karo!", null, false, "");
                    }
                    return result(false, "WhatsApp installed nahi mila.", null, false, "");
                }

                case "open_sms": {
                    String num = a.optString("number", "").replaceAll("[^0-9+]", "");
                    String body = a.optString("body", "");
                    Intent i = new Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:" + num))
                            .putExtra("sms_body", body)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, "SMS app khol diya — Send tap karo!", null, false, "");
                }

                case "maps_search": {
                    String q = a.optString("query", "").trim();
                    Uri uri = Uri.parse(q.isEmpty() ? "geo:0,0" : "geo:0,0?q=" + Uri.encode(q));
                    Intent i = new Intent(Intent.ACTION_VIEW, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, q.isEmpty() ? "Maps khol diya!" : "Maps par '" + q + "' dikha diya!", null, false, "");
                }

                case "open_settings": {
                    String sec = a.optString("section", "").toLowerCase();
                    String action = "wifi".equals(sec) ? Settings.ACTION_WIFI_SETTINGS
                            : ("bluetooth".equals(sec) ? Settings.ACTION_BLUETOOTH_SETTINGS
                            : ("display".equals(sec) ? Settings.ACTION_DISPLAY_SETTINGS
                            : ("sound".equals(sec) ? Settings.ACTION_SOUND_SETTINGS : Settings.ACTION_SETTINGS)));
                    Intent i = new Intent(action).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, (sec.isEmpty() ? "Settings" : sec.toUpperCase() + " settings") + " khol di.", null, false, "");
                }

                case "set_alarm": {
                    int hr = Math.max(0, Math.min(23, a.optInt("hour", 7)));
                    int min = Math.max(0, Math.min(59, a.optInt("minute", 0)));
                    Intent i = new Intent(AlarmClock.ACTION_SET_ALARM)
                            .putExtra(AlarmClock.EXTRA_HOUR, hr)
                            .putExtra(AlarmClock.EXTRA_MINUTES, min)
                            .putExtra(AlarmClock.EXTRA_MESSAGE, "J.A.R.V.I.S. Alarm")
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, String.format("Alarm %02d:%02d ke liye open kar diya.", hr, min), null, false, "");
                }

                case "set_timer": {
                    int secs = Math.max(1, Math.min(86400, a.optInt("seconds", 60)));
                    Intent i = new Intent(AlarmClock.ACTION_SET_TIMER)
                            .putExtra(AlarmClock.EXTRA_LENGTH, secs)
                            .putExtra(AlarmClock.EXTRA_MESSAGE, a.optString("label", "Jarvis Timer"))
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, secs + " sec ka timer set kar diya!", null, false, "");
                }

                case "dial_number": {
                    String num = a.optString("number", "").replaceAll("[^0-9+]", "");
                    Intent i = new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + num));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, "Dialer khol diya.", null, false, "");
                }

                case "make_call": {
                    String num = a.optString("number", "").replaceAll("[^0-9+]", "");
                    String contact = a.optString("contact", "").trim();
                    if (num.isEmpty() && !contact.isEmpty()) {
                        if (ctx.checkSelfPermission(android.Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
                            return result(false, "Contacts permission allow karo taaki '" + contact + "' ko call lag sake.", null, false, "");
                        }
                        java.util.List<String[]> hits = queryContactsByName(contact);
                        if (hits.isEmpty()) {
                            return result(false, "'" + contact + "' contact nahi mila.", null, false, "");
                        }
                        if (hits.size() > 1) {
                            java.util.List<String> labels = new java.util.ArrayList<>();
                            for (String[] h : hits) labels.add(h[0] + " (" + h[1] + ")");
                            return result(false, formatContactChoices(contact, labels), null, false, "");
                        }
                        contact = hits.get(0)[0];
                        num = hits.get(0)[1].replaceAll("[^0-9+]", "");
                    }
                    if (num.isEmpty()) return result(false, "Number missing hai.", null, false, "");
                    if (!confirmed) {
                        JSONObject pending = new JSONObject();
                        pending.put("name", "make_call");
                        pending.put("args", new JSONObject().put("number", num).put("contact", contact));
                        String who = contact.isEmpty() ? num : (contact + " (" + num + ")");
                        return result(false, "Confirm required.", new JSONObject().put("pending_action", pending),
                                true, who + " ko call lagaoon?");
                    }
                    boolean hasPerm = ctx.checkSelfPermission(android.Manifest.permission.CALL_PHONE)
                            == PackageManager.PERMISSION_GRANTED;
                    Intent i = new Intent(hasPerm ? Intent.ACTION_CALL : Intent.ACTION_DIAL, Uri.parse("tel:" + num));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, hasPerm ? num + " ko call lag raha hai." : "Dialer khol diya.", null, false, "");
                }

                case "open_url": {
                    String url = a.optString("url", "").trim();
                    Uri uri = Uri.parse(url);
                    String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase();
                    if (!"http".equals(scheme) && !"https".equals(scheme)) {
                        return result(false, "Sirf http/https links allowed hain.", null, false, "");
                    }
                    Intent i = new Intent(Intent.ACTION_VIEW, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, "Browser mein khol diya.", null, false, "");
                }

                case "web_search": {
                    String eng = a.optString("engine", "google");
                    String q = URLEncoder.encode(a.optString("query", "music"), "UTF-8");
                    String url = "youtube".equalsIgnoreCase(eng)
                            ? "https://www.youtube.com/results?search_query=" + q
                            : "https://www.google.com/search?q=" + q;
                    Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, eng + " search khol diya!", null, false, "");
                }

                case "get_weather": {
                    return fetchWeather(city == null || city.isEmpty() ? "Delhi" : city);
                }

                case "get_news": {
                    return fetchNews();
                }

                case "add_note": {
                    mem.addNote(a.optString("text", ""));
                    return result(true, "Note save ho gaya.", null, false, "");
                }
                case "list_notes": {
                    JSONArray notes = mem.listNotes();
                    return result(true, notes.length() + " notes saved hain.", new JSONObject().put("notes", notes), false, "");
                }
                case "add_todo": {
                    mem.addTodo(a.optString("text", ""));
                    return result(true, "To-do add ho gaya.", null, false, "");
                }
                case "list_todos": {
                    JSONArray todos = mem.listTodos();
                    return result(true, todos.length() + " to-dos saved hain.", new JSONObject().put("todos", todos), false, "");
                }

                case "memory_wipe": {
                    if (!confirmed) {
                        JSONObject pending = new JSONObject().put("name", "memory_wipe").put("args", new JSONObject());
                        return result(false, "Confirm required.", new JSONObject().put("pending_action", pending),
                                true, "Saari phone memory, notes aur history delete kar doon?");
                    }
                    mem.wipeAll();
                    JarvisNotificationListener.clearAll();
                    return result(true, "Memory wiped clean!", null, false, "");
                }

                case "find_contact": {
                    String q = a.optString("name", "").trim();
                    if (ctx.checkSelfPermission(android.Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
                        return result(false, "Contacts permission required — Settings mein allow karo.", null, false, "");
                    }
                    java.util.List<String[]> hits = queryContactsByName(q);
                    if (hits.isEmpty()) {
                        return result(false, "'" + q + "' contact nahi mila.", null, false, "");
                    }
                    if (hits.size() == 1) {
                        String dn = hits.get(0)[0];
                        String num = hits.get(0)[1];
                        return result(true, dn + ": " + num, new JSONObject().put("name", dn).put("number", num), false, "");
                    }
                    java.util.List<String> labels = new java.util.ArrayList<>();
                    JSONArray matches = new JSONArray();
                    for (String[] h : hits) {
                        labels.add(h[0] + " (" + h[1] + ")");
                        matches.put(new JSONObject().put("name", h[0]).put("number", h[1]));
                    }
                    return result(true, formatContactChoices(q, labels), new JSONObject().put("matches", matches), false, "");
                }

                case "clipboard_get": {
                    android.content.ClipboardManager cm = (android.content.ClipboardManager) ctx.getSystemService(Context.CLIPBOARD_SERVICE);
                    if (cm != null && cm.hasPrimaryClip() && cm.getPrimaryClip() != null && cm.getPrimaryClip().getItemCount() > 0) {
                        CharSequence txt = cm.getPrimaryClip().getItemAt(0).coerceToText(ctx);
                        String s = txt == null ? "" : txt.toString().trim();
                        return result(true, s.isEmpty() ? "Clipboard khaali hai." : "Clipboard: " + s, new JSONObject().put("text", s), false, "");
                    }
                    return result(true, "Clipboard khaali hai.", null, false, "");
                }

                case "read_notifications": {
                    if (!JarvisNotificationListener.isConnected()) {
                        return result(false, "Notification access OFF hai — Settings mein 'J.A.R.V.I.S. Notifications' enable karo.", null, false, "");
                    }
                    java.util.List<String> list = JarvisNotificationListener.getRecent(5);
                    if (list.isEmpty()) return result(true, "Koi recent notification nahi hai.", null, false, "");
                    StringBuilder sb = new StringBuilder();
                    for (int i = 0; i < list.size(); i++) {
                        if (i > 0) sb.append(" | ");
                        sb.append(list.get(i));
                    }
                    return result(true, sb.toString(), null, false, "");
                }

                case "read_screen": {
                    JarvisAccessibilityService svc = JarvisAccessibilityService.getInstance();
                    if (svc == null) {
                        return result(false, "Accessibility OFF hai — Settings mein 'J.A.R.V.I.S. Control' enable karo.", null, false, "");
                    }
                    String txt = svc.readScreenStructured(1800);
                    return result(true, txt.isEmpty() ? "Screen text khaali hai." : txt, null, false, "");
                }

                case "youtube_play": {
                    String query = a.optString("query", "").trim();
                    if (query.isEmpty()) query = "trending hindi songs";
                    String enc = URLEncoder.encode(query, "UTF-8");
                    Intent yt = new Intent(Intent.ACTION_SEARCH);
                    yt.setPackage("com.google.android.youtube");
                    yt.putExtra("query", query);
                    yt.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    boolean openedApp = false;
                    try {
                        ctx.startActivity(yt);
                        openedApp = true;
                    } catch (Exception ignored) {
                        Intent web = new Intent(Intent.ACTION_VIEW,
                                Uri.parse("https://www.youtube.com/results?search_query=" + enc))
                                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(web);
                    }
                    if (openedApp && JarvisAccessibilityService.getInstance() != null) {
                        new Thread(() -> {
                            try {
                                Thread.sleep(2400);
                                JarvisAccessibilityService svc = JarvisAccessibilityService.getInstance();
                                if (svc != null && !svc.clickFirstYouTubeVideo()) {
                                    Thread.sleep(1500);
                                    svc = JarvisAccessibilityService.getInstance();
                                    if (svc != null) svc.clickFirstYouTubeVideo();
                                }
                            } catch (InterruptedException ignored) {}
                        }).start();
                        return result(true, "YouTube par '" + query + "' play kar rahi hoon!", null, false, "");
                    }
                    return result(true, "YouTube par '" + query + "' search khol diya — auto-play ke liye Accessibility ON karo.", null, false, "");
                }

                case "nav_global": {
                    JarvisAccessibilityService svc = JarvisAccessibilityService.getInstance();
                    if (svc == null) {
                        return result(false, "Accessibility OFF hai — enable 'J.A.R.V.I.S. Control' first.", null, false, "");
                    }
                    String nav = a.optString("nav", "back").toLowerCase();
                    int code = "home".equals(nav) ? android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_HOME
                            : ("recents".equals(nav) ? android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_RECENTS
                            : ("notifications".equals(nav) ? android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_NOTIFICATIONS
                            : android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_BACK));
                    boolean ok = svc.doGlobal(code);
                    return result(ok, ok ? nav + " done!" : "Action failed.", null, false, "");
                }

                case "tap_text": {
                    JarvisAccessibilityService svc = JarvisAccessibilityService.getInstance();
                    if (svc == null) {
                        return result(false, "Accessibility OFF hai — enable 'J.A.R.V.I.S. Control' first.", null, false, "");
                    }
                    String label = a.optString("label", "").trim();
                    boolean ok = svc.clickByText(label);
                    return result(ok, ok ? "'" + label + "' tap kar diya!" : "'" + label + "' screen par nahi mila.", null, false, "");
                }

                case "scroll_screen": {
                    JarvisAccessibilityService svc = JarvisAccessibilityService.getInstance();
                    if (svc == null) return result(false, "Accessibility OFF hai — enable 'J.A.R.V.I.S. Control' first.", null, false, "");
                    boolean down = !"up".equalsIgnoreCase(a.optString("direction", "down"));
                    boolean ok = svc.scrollScreen(down);
                    return result(ok, ok ? (down ? "Neeche scroll kar diya." : "Upar scroll kar diya.") : "Scroll area nahi mila.", null, false, "");
                }

                case "type_text": {
                    JarvisAccessibilityService svc = JarvisAccessibilityService.getInstance();
                    if (svc == null) return result(false, "Accessibility OFF hai — enable 'J.A.R.V.I.S. Control' first.", null, false, "");
                    String txt = a.optString("text", "");
                    boolean submit = a.optBoolean("submit", false);
                    boolean ok = svc.typeIntoFocused(txt, submit);
                    return result(ok, ok ? "Type kar diya: " + txt : "Koi text box focused nahi mila.", null, false, "");
                }

                case "search_in_app": {
                    JarvisAccessibilityService svc = JarvisAccessibilityService.getInstance();
                    if (svc == null) return result(false, "Accessibility OFF hai — Settings mein 'J.A.R.V.I.S. Control' enable karo.", null, false, "");
                    String q = a.optString("query", "").trim();
                    if (q.isEmpty()) return result(false, "Kya search karna hai?", null, false, "");
                    boolean ok = svc.searchInCurrentApp(q);
                    return result(ok, ok ? "App mein '" + q + "' search kar diya!" : "Search box nahi mila is screen par.", null, false, "");
                }

                case "open_app_and_do": {
                    String appName = a.optString("app", "").trim();
                    String step = a.optString("step", "search").trim().toLowerCase();
                    String value = a.optString("value", "").trim();
                    Intent launch = findInstalledAppIntent(appName);
                    if (launch == null) {
                        return result(false, "'" + appName + "' phone mein nahi mila.", null, false, "");
                    }
                    launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(launch);
                    if (JarvisAccessibilityService.getInstance() == null) {
                        return result(true, appName + " khol diya — andar action ke liye Accessibility ON karo.", null, false, "");
                    }
                    new Thread(() -> {
                        try {
                            Thread.sleep(2100);
                            JarvisAccessibilityService svc = JarvisAccessibilityService.getInstance();
                            if (svc == null) return;
                            if ("search".equals(step)) {
                                svc.searchInCurrentApp(value);
                            } else if ("type".equals(step)) {
                                svc.typeIntoFocused(value, false);
                            } else if ("tap".equals(step)) {
                                svc.clickByText(value);
                            } else if ("scroll".equals(step)) {
                                svc.scrollScreen(!"up".equalsIgnoreCase(value));
                            } else if ("play".equals(step)) {
                                svc.searchInCurrentApp(value);
                                Thread.sleep(2200);
                                svc.clickFirstYouTubeVideo();
                            }
                        } catch (InterruptedException ignored) {}
                    }).start();
                    return result(true, appName + " khol kar '" + (value.isEmpty() ? step : value) + "' kar diya!", null, false, "");
                }

                case "list_apps": {
                    PackageManager pm = ctx.getPackageManager();
                    Intent probe = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
                    int count = pm.queryIntentActivities(probe, 0).size();
                    return result(true, "Phone par " + count + " launcher apps accessible hain! Koi bhi naam bolke khol sakte ho.", new JSONObject().put("count", count), false, "");
                }

                case "overlay_settings": {
                    Intent i = new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + ctx.getPackageName()))
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, "Overlay bubble permission settings khol di.", null, false, "");
                }

                case "take_screenshot": {
                    JarvisAccessibilityService svc = JarvisAccessibilityService.getInstance();
                    if (svc == null) {
                        return result(false, "Accessibility OFF hai — enable 'J.A.R.V.I.S. Control' first.", null, false, "");
                    }
                    boolean ok = svc.takeScreenshotCompat();
                    return result(ok, ok ? "Screenshot le liya!" : "Screenshot failed.", null, false, "");
                }

                case "accessibility_settings": {
                    ctx.startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                    return result(true, "Accessibility settings khol di.", null, false, "");
                }

                case "notif_settings": {
                    ctx.startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                    return result(true, "Notification access settings khol di.", null, false, "");
                }

                case "translate": {
                    String txt = a.optString("text", "").trim();
                    String to = a.optString("to", "hi").trim().toLowerCase();
                    if (to.length() > 2) {
                        if (to.startsWith("hi")) to = "hi";
                        else if (to.startsWith("en")) to = "en";
                        else if (to.startsWith("es") || to.startsWith("sp")) to = "es";
                        else if (to.startsWith("fr")) to = "fr";
                        else if (to.startsWith("de") || to.startsWith("ge")) to = "de";
                        else if (to.startsWith("ja")) to = "ja";
                        else if (to.startsWith("ar")) to = "ar";
                        else if (to.startsWith("bn") || to.startsWith("be")) to = "bn";
                        else if (to.startsWith("ta")) to = "ta";
                        else if (to.startsWith("te")) to = "te";
                        else if (to.startsWith("mr")) to = "mr";
                        else to = "hi";
                    }
                    String src = "en".equals(to) ? "hi" : "en";
                    String url = "https://api.mymemory.translated.net/get?q=" + URLEncoder.encode(txt, "UTF-8")
                            + "&langpair=" + URLEncoder.encode(src + "|" + to, "UTF-8");
                    JSONObject resp = httpGetJson(url);
                    String tr = resp.getJSONObject("responseData").optString("translatedText", "");
                    return result(!tr.isEmpty(), tr.isEmpty() ? "Translation fail hua." : "Translation: " + tr, null, false, "");
                }

                case "calendar_add": {
                    String title = a.optString("title", "Jarvis Event").trim();
                    long begin = System.currentTimeMillis() + 3600_000L;
                    Intent i = new Intent(Intent.ACTION_INSERT)
                            .setData(android.provider.CalendarContract.Events.CONTENT_URI)
                            .putExtra(android.provider.CalendarContract.Events.TITLE, title)
                            .putExtra(android.provider.CalendarContract.EXTRA_EVENT_BEGIN_TIME, begin)
                            .putExtra(android.provider.CalendarContract.EXTRA_EVENT_END_TIME, begin + 3600_000L)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(i);
                    return result(true, "Calendar event '" + title + "' add karne ke liye khol diya.", null, false, "");
                }

                case "calendar_list": {
                    if (ctx.checkSelfPermission(android.Manifest.permission.READ_CALENDAR) != PackageManager.PERMISSION_GRANTED) {
                        return result(false, "Calendar permission OFF hai — App info > Permissions > Calendar allow karo.", null, false, "");
                    }
                    StringBuilder sb = new StringBuilder();
                    long now = System.currentTimeMillis();
                    try (android.database.Cursor c = ctx.getContentResolver().query(
                            android.provider.CalendarContract.Events.CONTENT_URI,
                            new String[]{android.provider.CalendarContract.Events.TITLE, android.provider.CalendarContract.Events.DTSTART},
                            android.provider.CalendarContract.Events.DTSTART + " >= ?",
                            new String[]{String.valueOf(now)},
                            android.provider.CalendarContract.Events.DTSTART + " ASC")) {
                        int count = 0;
                        while (c != null && c.moveToNext() && count < 5) {
                            String t = c.getString(0);
                            if (t != null && !t.trim().isEmpty()) {
                                if (sb.length() > 0) sb.append(" | ");
                                sb.append(t.trim());
                                count++;
                            }
                        }
                    }
                    return result(true, sb.length() == 0 ? "Aage koi upcoming calendar event nahi hai." : "Upcoming: " + sb, null, false, "");
                }

                case "read_sms": {
                    if (ctx.checkSelfPermission(android.Manifest.permission.READ_SMS) != PackageManager.PERMISSION_GRANTED) {
                        return result(false, "SMS read permission OFF hai — App info > Permissions > SMS allow karo.", null, false, "");
                    }
                    StringBuilder sb = new StringBuilder();
                    try (android.database.Cursor c = ctx.getContentResolver().query(
                            android.provider.Telephony.Sms.Inbox.CONTENT_URI,
                            new String[]{android.provider.Telephony.Sms.ADDRESS, android.provider.Telephony.Sms.BODY},
                            null, null,
                            android.provider.Telephony.Sms.DATE + " DESC")) {
                        int count = 0;
                        while (c != null && c.moveToNext() && count < 5) {
                            String addr = c.getString(0);
                            String body = c.getString(1);
                            if (body == null) body = "";
                            if (body.length() > 90) body = body.substring(0, 90) + "...";
                            if (sb.length() > 0) sb.append(" | ");
                            sb.append(addr == null ? "SMS" : addr).append(": ").append(body.replace('\n', ' '));
                            count++;
                        }
                    }
                    return result(true, sb.length() == 0 ? "Inbox khaali hai." : "Latest SMS: " + sb, null, false, "");
                }

                case "search_files": {
                    String q = a.optString("query", "").trim();
                    if (q.isEmpty()) return result(false, "File/photo ka naam batao.", null, false, "");
                    StringBuilder sb = new StringBuilder();
                    try (android.database.Cursor c = ctx.getContentResolver().query(
                            android.provider.MediaStore.Files.getContentUri("external"),
                            new String[]{android.provider.MediaStore.MediaColumns.DISPLAY_NAME},
                            android.provider.MediaStore.MediaColumns.DISPLAY_NAME + " LIKE ?",
                            new String[]{"%" + q + "%"},
                            android.provider.MediaStore.MediaColumns.DATE_MODIFIED + " DESC")) {
                        int count = 0;
                        while (c != null && c.moveToNext() && count < 6) {
                            String dn = c.getString(0);
                            if (dn != null) {
                                if (sb.length() > 0) sb.append(", ");
                                sb.append(dn);
                                count++;
                            }
                        }
                    }
                    return result(true, sb.length() == 0 ? "'" + q + "' se match karta file/photo nahi mila (storage permission check karo)." : "Found: " + sb, null, false, "");
                }

                case "scan_qr": {
                    Intent lens = ctx.getPackageManager().getLaunchIntentForPackage("com.google.ar.lens");
                    if (lens != null) {
                        lens.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(lens);
                        return result(true, "Google Lens QR/OCR scanner khol diya!", null, false, "");
                    }
                    Intent cam = new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(cam);
                    return result(true, "Camera khol diya — built-in QR scan mode use karo.", null, false, "");
                }

                case "crypto_price": {
                    String coin = a.optString("coin", "bitcoin").toLowerCase();
                    JSONObject resp = httpGetJson("https://api.coingecko.com/api/v3/simple/price?ids=" + coin + "&vs_currencies=inr");
                    double price = resp.getJSONObject(coin).optDouble("inr", 0);
                    return result(price > 0, coin.toUpperCase() + ": ₹" + Math.round(price), null, false, "");
                }

                case "spotify_play": {
                    String q = a.optString("query", "").trim();
                    Intent sp = new Intent(android.provider.MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH);
                    sp.setPackage("com.spotify.music");
                    sp.putExtra(android.app.SearchManager.QUERY, q.isEmpty() ? "trending hindi songs" : q);
                    sp.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    if (sp.resolveActivity(ctx.getPackageManager()) != null) {
                        ctx.startActivity(sp);
                        return result(true, "Spotify par '" + (q.isEmpty() ? "music" : q) + "' search/play kar diya!", null, false, "");
                    }
                    Intent web = new Intent(Intent.ACTION_VIEW, Uri.parse(buildSpotifySearchUrl(q)))
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(web);
                    return result(true, "Spotify app nahi mila — web search khol diya!", null, false, "");
                }

                case "compose_email": {
                    String to = a.optString("to", "").trim();
                    String subject = a.optString("subject", "").trim();
                    String body = a.optString("body", "").trim();
                    Intent em = new Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:" + Uri.encode(to)))
                            .putExtra(Intent.EXTRA_SUBJECT, subject)
                            .putExtra(Intent.EXTRA_TEXT, body)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    if (em.resolveActivity(ctx.getPackageManager()) != null) {
                        ctx.startActivity(em);
                        return result(true, "Email draft khol diya — review karke Send tap karo!", null, false, "");
                    }
                    return result(false, "Koi email app installed nahi mila.", null, false, "");
                }

                case "open_telegram": {
                    String txt = a.optString("text", "").trim();
                    if (!txt.isEmpty()) {
                        Intent send = new Intent(Intent.ACTION_SEND)
                                .setType("text/plain")
                                .setPackage("org.telegram.messenger")
                                .putExtra(Intent.EXTRA_TEXT, txt)
                                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        if (send.resolveActivity(ctx.getPackageManager()) != null) {
                            ctx.startActivity(send);
                            return result(true, "Telegram share draft ready hai — chat chunke Send tap karo!", null, false, "");
                        }
                    }
                    Intent launch = ctx.getPackageManager().getLaunchIntentForPackage("org.telegram.messenger");
                    if (launch != null) {
                        launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(launch);
                        return result(true, "Telegram khol diya!", null, false, "");
                    }
                    return result(false, "Telegram installed nahi mila.", null, false, "");
                }

                case "open_gallery": {
                    Intent gal = new Intent(Intent.ACTION_VIEW, android.provider.MediaStore.Images.Media.EXTERNAL_CONTENT_URI)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    if (gal.resolveActivity(ctx.getPackageManager()) != null) {
                        ctx.startActivity(gal);
                        return result(true, "Gallery khol di!", null, false, "");
                    }
                    Intent alt = Intent.makeMainSelectorActivity(Intent.ACTION_MAIN, Intent.CATEGORY_APP_GALLERY)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(alt);
                    return result(true, "Gallery khol di!", null, false, "");
                }

                case "open_instagram_profile": {
                    String handle = sanitizeHandle(a.optString("handle", ""));
                    if (handle.isEmpty()) {
                        Intent launch = ctx.getPackageManager().getLaunchIntentForPackage("com.instagram.android");
                        if (launch != null) {
                            launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                            ctx.startActivity(launch);
                            return result(true, "Instagram khol diya!", null, false, "");
                        }
                        return result(false, "Instagram installed nahi mila.", null, false, "");
                    }
                    Uri uri = Uri.parse("https://www.instagram.com/" + handle + "/");
                    Intent ig = new Intent(Intent.ACTION_VIEW, uri)
                            .setPackage("com.instagram.android")
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    if (ig.resolveActivity(ctx.getPackageManager()) != null) {
                        ctx.startActivity(ig);
                        return result(true, "Instagram par @" + handle + " khol diya!", null, false, "");
                    }
                    ctx.startActivity(new Intent(Intent.ACTION_VIEW, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                    return result(true, "Browser mein Instagram @" + handle + " khol diya!", null, false, "");
                }

                default:
                    return result(true, "Done.", null, false, "");
            }
        } catch (Exception exc) {
            return result(false, "Action fail ho gaya: " + exc.getMessage(), null, false, "");
        }
    }

    private static final Map<String, String> APP_ALIASES = new HashMap<>();
    static {
        APP_ALIASES.put("insta", "instagram");
        APP_ALIASES.put("wp", "whatsapp");
        APP_ALIASES.put("whats app", "whatsapp");
        APP_ALIASES.put("yt", "youtube");
        APP_ALIASES.put("fb", "facebook");
        APP_ALIASES.put("tg", "telegram");
        APP_ALIASES.put("gpay", "google pay");
        APP_ALIASES.put("phone pe", "phonepe");
        APP_ALIASES.put("ff", "free fire");
        APP_ALIASES.put("freefire", "free fire");
        APP_ALIASES.put("bgmi", "battlegrounds");
        APP_ALIASES.put("calc", "calculator");
        APP_ALIASES.put("cam", "camera");
        APP_ALIASES.put("mail", "gmail");
        APP_ALIASES.put("playstore", "play store");
        APP_ALIASES.put("files", "file");
        APP_ALIASES.put("gallery", "photos");
    }

    /** Pure scoring helper for installed-app alias + spaceless fuzzy lookup (unit-testable). */
    public static int scoreAppMatch(String labelRaw, String pkgRaw, String queryRaw) {
        if (queryRaw == null || queryRaw.trim().isEmpty()) return 0;
        String qRaw = queryRaw.toLowerCase().trim();
        String q = APP_ALIASES.getOrDefault(qRaw, qRaw);
        String qNoSpace = q.replaceAll("[^a-z0-9]", "");
        String label = labelRaw == null ? "" : labelRaw.toLowerCase().trim();
        String labelNoSpace = label.replaceAll("[^a-z0-9]", "");
        String pkgLow = pkgRaw == null ? "" : pkgRaw.toLowerCase();
        if (label.equals(q) || (!qNoSpace.isEmpty() && labelNoSpace.equals(qNoSpace))) return 100;
        if (label.startsWith(q) || (!qNoSpace.isEmpty() && labelNoSpace.startsWith(qNoSpace))) return 85;
        if (label.contains(q) || (!qNoSpace.isEmpty() && labelNoSpace.contains(qNoSpace))) return 70;
        if (!qNoSpace.isEmpty() && pkgLow.contains(qNoSpace)) return 55;
        if (q.length() >= 3 && pkgLow.contains(q)) return 45;
        return 0;
    }

    private Intent findInstalledAppIntent(String query) {
        if (query == null || query.isEmpty()) return null;
        PackageManager pm = ctx.getPackageManager();
        Intent probe = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        String bestPkg = null;
        int bestScore = 0;
        for (android.content.pm.ResolveInfo ri : pm.queryIntentActivities(probe, 0)) {
            CharSequence labelCs = ri.loadLabel(pm);
            String label = labelCs == null ? "" : labelCs.toString();
            String pkg = ri.activityInfo != null ? ri.activityInfo.packageName : "";
            int score = scoreAppMatch(label, pkg, query);
            if (score > bestScore) {
                bestScore = score;
                bestPkg = pkg;
            }
        }
        return bestPkg != null ? pm.getLaunchIntentForPackage(bestPkg) : null;
    }

    private JSONObject fetchWeather(String city) {
        try {
            String q = URLEncoder.encode(city, "UTF-8");
            JSONObject geo = httpGetJson("https://geocoding-api.open-meteo.com/v1/search?name=" + q + "&count=1&format=json");
            JSONArray results = geo.optJSONArray("results");
            if (results == null || results.length() == 0) {
                return result(false, "City nahi mili.", null, false, "");
            }
            JSONObject loc = results.getJSONObject(0);
            String wUrl = "https://api.open-meteo.com/v1/forecast?latitude=" + loc.getDouble("latitude")
                    + "&longitude=" + loc.getDouble("longitude")
                    + "&current=temperature_2m,relative_humidity_2m,wind_speed_10m";
            JSONObject cur = httpGetJson(wUrl).getJSONObject("current");
            String msg = loc.optString("name", city) + ": " + cur.optDouble("temperature_2m")
                    + "°C, Humidity " + cur.optInt("relative_humidity_2m") + "%";
            return result(true, msg, cur, false, "");
        } catch (Exception exc) {
            return result(false, "Weather offline — internet check karo.", null, false, "");
        }
    }

    private JSONObject fetchNews() {
        try {
            String xml = httpGetText("https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en");
            int idx = xml.indexOf("<item>");
            StringBuilder top = new StringBuilder();
            int count = 0;
            while (idx >= 0 && count < 3) {
                int t1 = xml.indexOf("<title>", idx);
                int t2 = xml.indexOf("</title>", t1);
                if (t1 < 0 || t2 < 0) break;
                String title = xml.substring(t1 + 7, t2).replace("<![CDATA[", "").replace("]]>", "").trim();
                if (top.length() > 0) top.append("; ");
                top.append(title);
                count++;
                idx = xml.indexOf("<item>", t2);
            }
            return result(true, count > 0 ? "Top news: " + top : "No headlines found.", null, false, "");
        } catch (Exception exc) {
            return result(false, "News offline — internet check karo.", null, false, "");
        }
    }

    private static JSONObject httpGetJson(String urlStr) throws Exception {
        return new JSONObject(httpGetText(urlStr));
    }

    private static String httpGetText(String urlStr) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(urlStr).openConnection();
        conn.setConnectTimeout(6000);
        conn.setReadTimeout(6000);
        conn.setRequestProperty("User-Agent", "JarvisAndroid/0.2");
        try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = br.readLine()) != null) sb.append(line).append('\n');
            return sb.toString();
        } finally {
            conn.disconnect();
        }
    }
}
