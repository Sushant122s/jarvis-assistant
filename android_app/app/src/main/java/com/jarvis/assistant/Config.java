package com.jarvis.assistant;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.HashMap;
import java.util.Map;

public final class Config {
    public static final String APP_VERSION = "2.5.0";
    public static final String DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite";
    public static final String OTA_REPO = "Sushant122s/jarvis-assistant";

    private static final String PREFS_NAME = "jarvis_prefs";

    public static final Map<String, String> MOOD_COLORS = new HashMap<>();
    static {
        MOOD_COLORS.put("normal", "#00E5FF");
        MOOD_COLORS.put("funny", "#B388FF");
        MOOD_COLORS.put("roast", "#FF3D00");
        MOOD_COLORS.put("serious", "#FFD54F");
    }

    private final SharedPreferences prefs;

    public Config(Context ctx) {
        this.prefs = ctx.getApplicationContext().getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
    }

    public boolean isOnboarded() { return prefs.getBoolean("onboarded", false); }
    public void setOnboarded(boolean v) { prefs.edit().putBoolean("onboarded", v).apply(); }

    public String getUserGender() {
        String g = prefs.getString("user_gender", "unknown");
        if ("girl".equalsIgnoreCase(g)) return "girl";
        if ("boy".equalsIgnoreCase(g)) return "boy";
        return "unknown";
    }
    public void setUserGender(String g) {
        String val = "girl".equalsIgnoreCase(g) ? "girl" : ("boy".equalsIgnoreCase(g) ? "boy" : "unknown");
        prefs.edit().putString("user_gender", val).apply();
    }

    public String getUserName() { return prefs.getString("user_name", ""); }
    public void setUserName(String n) { prefs.edit().putString("user_name", n == null ? "" : n.trim()).apply(); }

    public String getCustomAssistantName() { return prefs.getString("custom_assistant_name", ""); }
    public void setCustomAssistantName(String n) {
        prefs.edit().putString("custom_assistant_name", n == null ? "" : n.trim()).apply();
    }

    public String getMood() {
        String m = prefs.getString("mood", "normal");
        return MOOD_COLORS.containsKey(m) ? m : "normal";
    }
    public void setMood(String m) {
        String valid = MOOD_COLORS.containsKey(m) ? m : "normal";
        prefs.edit().putString("mood", valid).apply();
    }

    public String getCity() { return prefs.getString("city", "Delhi"); }
    public void setCity(String c) {
        prefs.edit().putString("city", (c == null || c.trim().isEmpty()) ? "Delhi" : c.trim()).apply();
    }

    public boolean isSfxEnabled() { return prefs.getBoolean("sfx_enabled", true); }
    public void setSfxEnabled(boolean v) { prefs.edit().putBoolean("sfx_enabled", v).apply(); }

    public float getSfxVolume() { return prefs.getFloat("sfx_volume", 0.65f); }
    public void setSfxVolume(float v) {
        prefs.edit().putFloat("sfx_volume", Math.max(0f, Math.min(1f, v))).apply();
    }

    public boolean isTtsEnabled() { return prefs.getBoolean("tts_enabled", true); }
    public void setTtsEnabled(boolean v) { prefs.edit().putBoolean("tts_enabled", v).apply(); }

    public boolean isContinuousListen() { return prefs.getBoolean("continuous_listen", true); }
    public void setContinuousListen(boolean v) { prefs.edit().putBoolean("continuous_listen", v).apply(); }

    public String getOtaRepo() { return prefs.getString("ota_repo", OTA_REPO); }
    public void setOtaRepo(String r) { prefs.edit().putString("ota_repo", r == null ? "" : r.trim()).apply(); }

    public String getLaptopHost() { return prefs.getString("laptop_host", ""); }
    public void setLaptopHost(String h) { prefs.edit().putString("laptop_host", h == null ? "" : h.trim()).apply(); }

    public boolean isIncognito() { return prefs.getBoolean("incognito_mode", false); }
    public void setIncognito(boolean v) { prefs.edit().putBoolean("incognito_mode", v).apply(); }

    public float getVoiceRateMul() { return prefs.getFloat("voice_rate_mul", 1.0f); }
    public void setVoiceRateMul(float v) { prefs.edit().putFloat("voice_rate_mul", Math.max(0.7f, Math.min(1.5f, v))).apply(); }

    public float getVoicePitchMul() { return prefs.getFloat("voice_pitch_mul", 1.0f); }
    public void setVoicePitchMul(float v) { prefs.edit().putFloat("voice_pitch_mul", Math.max(0.7f, Math.min(1.4f, v))).apply(); }

    public String getSttLang() { return prefs.getString("stt_lang", "en-IN"); }
    public void setSttLang(String l) { prefs.edit().putString("stt_lang", "hi-IN".equals(l) ? "hi-IN" : "en-IN").apply(); }

    public boolean isBgMode() { return prefs.getBoolean("bg_mode", false); }
    public void setBgMode(boolean v) { prefs.edit().putBoolean("bg_mode", v).apply(); }

    public boolean isAppLockEnabled() { return prefs.getBoolean("app_lock_enabled", false); }
    public void setAppLockEnabled(boolean v) { prefs.edit().putBoolean("app_lock_enabled", v).apply(); }

    public String getGeminiModel() {
        String m = prefs.getString("gemini_model", DEFAULT_GEMINI_MODEL);
        return (m == null || m.trim().isEmpty()) ? DEFAULT_GEMINI_MODEL : m.trim();
    }
    public void setGeminiModel(String m) {
        String val = (m == null || m.trim().isEmpty()) ? DEFAULT_GEMINI_MODEL : m.trim();
        prefs.edit().putString("gemini_model", val).apply();
    }
}
