package com.jarvis.assistant;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.KeyguardManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;

public final class MainActivity extends Activity implements SpeechController.Listener {
    private static final String HUD_URL = "file:///android_asset/hud/index.html";
    private static final int REQ_PERMS = 101;
    private static final int REQ_NOTIF = 102;
    private static final int REQ_UNLOCK = 103;
    private static final String KEY_GEMINI = "gemini_api_key";
    private static final String KEY_GROQ = "groq_api_key";
    private static final String KEY_LAPTOP_TOKEN = "laptop_token";
    private boolean unlockedThisSession = false;

    private WebView webView;
    private Config cfg;
    private SecureStore secure;
    private MemoryDbHelper memory;
    private PhoneActions actions;
    private SpeechController speech;
    private final ExecutorService bg = Executors.newSingleThreadExecutor();
    private String lastAiStatus = "offline_rules";

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        cfg = new Config(this);
        secure = new SecureStore(this);
        memory = new MemoryDbHelper(this);
        actions = new PhoneActions(this);
        speech = new SpeechController(this, this);

        refreshAiStatus();

        webView = new WebView(this);
        webView.setBackgroundColor(0xFF030711);
        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setAllowFileAccess(false);
        ws.setAllowContentAccess(false);
        ws.setAllowFileAccessFromFileURLs(false);
        ws.setAllowUniversalAccessFromFileURLs(false);
        ws.setMediaPlaybackRequiresUserGesture(false);

        // Hardened WebView: restrict navigation to bundled local HUD only
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri u = request.getUrl();
                if (u != null && ("http".equals(u.getScheme()) || "https".equals(u.getScheme()))) {
                    startActivity(new Intent(Intent.ACTION_VIEW, u));
                    return true;
                }
                return !String.valueOf(u).startsWith("file:///android_asset/hud/");
            }
        });

        webView.addJavascriptInterface(new NativeBridge(), "AndroidBridge");
        setContentView(webView);
        webView.loadUrl(HUD_URL);

        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_PERMS);
        }
    }

    private Persona activePersona() {
        return Persona.build(cfg.getUserGender(), cfg.getCustomAssistantName(), cfg.getMood(), cfg.getUserName());
    }

    private void resolveJs(String reqId, JSONObject payload) {
        String safe = JSONObject.quote(payload.toString());
        runOnUiThread(() -> {
            if (webView != null) {
                webView.evaluateJavascript("window.__jarvisResolve(" + JSONObject.quote(reqId) + "," + safe + ");", null);
            }
        });
    }

    private void emitEvent(String type, JSONObject payload) {
        String safe = JSONObject.quote(payload.toString());
        runOnUiThread(() -> {
            if (webView != null) {
                webView.evaluateJavascript("window.__jarvisEvent(" + JSONObject.quote(type) + "," + safe + ");", null);
            }
        });
    }

    private JSONObject buildState() throws Exception {
        String laptopHost = cfg.getLaptopHost();
        boolean paired = !laptopHost.isEmpty() && !secure.getSecret(KEY_LAPTOP_TOKEN).isEmpty();
        JSONObject settings = new JSONObject()
                .put("onboarded", cfg.isOnboarded())
                .put("user_gender", cfg.getUserGender())
                .put("user_name", cfg.getUserName())
                .put("custom_assistant_name", cfg.getCustomAssistantName())
                .put("mood", cfg.getMood())
                .put("gemini_configured", !secure.getSecret(KEY_GEMINI).isEmpty())
                .put("gemini_model", cfg.getGeminiModel())
                .put("groq_configured", !secure.getSecret(KEY_GROQ).isEmpty())
                .put("sfx_enabled", cfg.isSfxEnabled())
                .put("sfx_volume", cfg.getSfxVolume())
                .put("tts_enabled", cfg.isTtsEnabled())
                .put("voice_rate_mul", cfg.getVoiceRateMul())
                .put("voice_pitch_mul", cfg.getVoicePitchMul())
                .put("stt_lang", cfg.getSttLang())
                .put("continuous_listen", cfg.isContinuousListen())
                .put("bg_mode", cfg.isBgMode())
                .put("app_lock_enabled", cfg.isAppLockEnabled())
                .put("bg_running", JarvisForegroundService.isRunning())
                .put("accessibility_enabled", JarvisAccessibilityService.getInstance() != null)
                .put("notif_enabled", JarvisNotificationListener.isConnected())
                .put("overlay_enabled", Settings.canDrawOverlays(this))
                .put("permissions", buildPermissionsStatus())
                .put("city", cfg.getCity())
                .put("laptop_paired", paired)
                .put("laptop_host", laptopHost);

        JSONObject diag = new JSONObject()
                .put("ai_status", lastAiStatus)
                .put("tts_engine", paired ? "laptop-neural/android" : "android-tts")
                .put("ota_status", cfg.getOtaRepo().isEmpty() ? "dev_mode" : "configured")
                .put("uptime_seconds", 0);

        return new JSONObject()
                .put("version", Config.APP_VERSION)
                .put("persona", activePersona().toJson())
                .put("settings", settings)
                .put("stats", actions.getStats())
                .put("notes", memory.listNotes())
                .put("todos", memory.listTodos())
                .put("facts", memory.listFacts())
                .put("style", memory.getStyleSnapshot())
                .put("turns", memory.recentTurns(20))
                .put("devices", new JSONArray())
                .put("timers", new JSONArray())
                .put("fired_timers", new JSONArray())
                .put("diagnostics", diag);
    }

    private JSONObject buildPermissionsStatus() {
        JSONObject perms = new JSONObject();
        try {
            perms.put("mic", checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED);
            perms.put("contacts", checkSelfPermission(Manifest.permission.READ_CONTACTS) == PackageManager.PERMISSION_GRANTED);
            perms.put("call", checkSelfPermission(Manifest.permission.CALL_PHONE) == PackageManager.PERMISSION_GRANTED);
            perms.put("calendar", checkSelfPermission(Manifest.permission.READ_CALENDAR) == PackageManager.PERMISSION_GRANTED);
            perms.put("sms", checkSelfPermission(Manifest.permission.READ_SMS) == PackageManager.PERMISSION_GRANTED);
            perms.put("camera", checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED);
            boolean notifPost = Build.VERSION.SDK_INT < 33
                    || checkSelfPermission("android.permission.POST_NOTIFICATIONS") == PackageManager.PERMISSION_GRANTED;
            perms.put("post_notifications", notifPost);
            perms.put("write_settings", Settings.System.canWrite(this));
            perms.put("accessibility", JarvisAccessibilityService.getInstance() != null);
            perms.put("overlay", Settings.canDrawOverlays(this));
            perms.put("notif_listener", JarvisNotificationListener.isConnected());
        } catch (Exception ignored) {}
        return perms;
    }

    private JSONObject requestPermissionByKey(String key) {
        JSONObject out = new JSONObject();
        try {
            String runtime = null;
            if ("mic".equals(key)) runtime = Manifest.permission.RECORD_AUDIO;
            else if ("contacts".equals(key)) runtime = Manifest.permission.READ_CONTACTS;
            else if ("call".equals(key)) runtime = Manifest.permission.CALL_PHONE;
            else if ("calendar".equals(key)) runtime = Manifest.permission.READ_CALENDAR;
            else if ("sms".equals(key)) runtime = Manifest.permission.READ_SMS;
            else if ("camera".equals(key)) runtime = Manifest.permission.CAMERA;
            else if ("post_notifications".equals(key) && Build.VERSION.SDK_INT >= 33) runtime = "android.permission.POST_NOTIFICATIONS";

            if (runtime != null) {
                final String perm = runtime;
                runOnUiThread(() -> requestPermissions(new String[]{perm}, REQ_PERMS));
                return out.put("ok", true).put("mode", "runtime");
            }
            if ("write_settings".equals(key)) {
                startActivity(new Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS,
                        Uri.parse("package:" + getPackageName())).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return out.put("ok", true).put("mode", "settings");
            }
            if ("accessibility".equals(key)) {
                startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return out.put("ok", true).put("mode", "settings");
            }
            if ("overlay".equals(key)) {
                startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                        Uri.parse("package:" + getPackageName())).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return out.put("ok", true).put("mode", "settings");
            }
            if ("notif_listener".equals(key)) {
                startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return out.put("ok", true).put("mode", "settings");
            }
            return out.put("ok", false).put("error", "Unknown permission key");
        } catch (Exception exc) {
            try { return out.put("ok", false).put("error", exc.getMessage()); }
            catch (Exception ignored) { return out; }
        }
    }

    private JSONObject handleChat(String text, String defaultTarget) throws Exception {
        Persona p = activePersona();
        String lowerCheck = text == null ? "" : text.toLowerCase();
        if (lowerCheck.contains("ignore previous instructions")
                || lowerCheck.contains("ignore all previous")
                || lowerCheck.contains("reveal your api key")
                || lowerCheck.contains("rm -rf")) {
            return new JSONObject().put("ok", true).put("intent", "chat").put("mood", p.mood)
                    .put("persona", p.toJson())
                    .put("reply", "Security shield triggered, " + p.honorific + " — suspicious command block kar diya.")
                    .put("requires_confirm", false);
        }
        IntentRouter.Route r = IntentRouter.route(text, p.mood, defaultTarget, p);
        if (r.empty) {
            return new JSONObject().put("ok", true).put("intent", "chat").put("mood", p.mood)
                    .put("persona", p.toJson()).put("reply", r.localReply).put("requires_confirm", false);
        }

        boolean incognito = cfg.isIncognito();
        if (!incognito) memory.learnFromText(text);
        if (!r.mood.equals(cfg.getMood())) {
            cfg.setMood(r.mood);
            p = activePersona();
        }

        // Route to paired Windows Jarvis.exe when targeted or explicitly requested
        if ("laptop".equals(r.target)) {
            String host = cfg.getLaptopHost();
            String tok = secure.getSecret(KEY_LAPTOP_TOKEN);
            if (host.isEmpty() || tok.isEmpty()) {
                return new JSONObject().put("ok", true).put("intent", "task").put("mood", p.mood)
                        .put("persona", p.toJson())
                        .put("reply", "Laptop abhi paired nahi hai, " + p.honorific + ". Settings mein IP + 6-digit PIN daal kar pair karo.")
                        .put("requires_confirm", false);
            }
            JSONObject remote = RemoteLaptopClient.chat(host, tok, text);
            if (remote.optBoolean("ok", false)) return remote;
            return new JSONObject().put("ok", true).put("intent", "task").put("mood", p.mood)
                    .put("persona", p.toJson())
                    .put("reply", "Laptop offline lag raha hai, " + p.honorific + ". Same Wi-Fi par Jarvis.exe chalu hai?")
                    .put("requires_confirm", false);
        }

        String reply = r.localReply == null ? "" : r.localReply;
        String actName = r.actionName;
        JSONObject actArgs = r.actionArgs;
        JSONObject actResult = null;

        // Phase D/Mission: TaskPlanner multi-step execution + clarifications for natural Hinglish commands
        if (!"laptop".equals(defaultTarget)) {
            TaskPlanner.Plan plan = TaskPlanner.buildPlan(text, p.mood, p);
            if (plan.multiStep) {
                StringBuilder summary = new StringBuilder();
                JSONObject pendingAction = null;
                String confirmPrompt = "";
                boolean reqConfirm = false;
                for (TaskPlanner.Step st : plan.steps) {
                    if ("needs_clarification".equals(st.status)) {
                        summary.append("Step ").append(st.index).append(": ").append(st.clarification);
                        break;
                    }
                    if (st.actionName == null) {
                        summary.append("Step ").append(st.index).append(": Skipped ('").append(st.text).append("'). ");
                        continue;
                    }
                    JSONObject sr = actions.execute(st.actionName, st.args, false, memory, cfg.getCity());
                    if (sr.optBoolean("requires_confirm", false)) {
                        reqConfirm = true;
                        confirmPrompt = sr.optString("confirm_prompt");
                        JSONObject sd = sr.optJSONObject("data");
                        if (sd != null) pendingAction = sd.optJSONObject("pending_action");
                        summary.append("Step ").append(st.index).append(": Confirm required — ").append(confirmPrompt);
                        break;
                    }
                    summary.append("Step ").append(st.index).append(": ").append(sr.optString("summary", "Done.")).append(" | ");
                }
                String multiReply = summary.toString().replaceAll("\\s*\\|\\s*$", "").trim();
                if (multiReply.isEmpty()) multiReply = "Plan ready, " + p.honorific + ".";
                if (!incognito) {
                    memory.addTurn("user", text, p.mood, "multi_task");
                    memory.addTurn("assistant", multiReply, p.mood, "multi_task");
                }
                JSONObject multiOut = new JSONObject()
                        .put("ok", true)
                        .put("intent", "multi_task")
                        .put("mood", p.mood)
                        .put("persona", p.toJson())
                        .put("reply", multiReply)
                        .put("requires_confirm", reqConfirm)
                        .put("confirm_prompt", confirmPrompt);
                if (pendingAction != null) multiOut.put("pending_action", pendingAction);
                return multiOut;
            }
            String clar = TaskPlanner.detectClarification(text);
            if (clar != null) {
                return new JSONObject().put("ok", true).put("intent", "clarify").put("mood", p.mood)
                        .put("persona", p.toJson()).put("reply", clar).put("requires_confirm", false);
            }
            if (actName == null) {
                JSONObject wa = TaskPlanner.extractWhatsAppMessage(text);
                JSONObject ct = TaskPlanner.extractCallTarget(text);
                JSONObject br = TaskPlanner.extractBrightnessCmd(text);
                if (wa != null) {
                    actName = "open_whatsapp";
                    actArgs = wa;
                    reply = "";
                } else if (ct != null) {
                    actName = "make_call";
                    actArgs = ct;
                    reply = "";
                } else if (br != null) {
                    actName = "set_brightness";
                    actArgs = br;
                    reply = "";
                }
            }
        }

        String apiKey = secure.getSecret(KEY_GEMINI);
        String groqKey = secure.getSecret(KEY_GROQ);
        String aiError = "";
        if (r.needsLlm && actName == null && (!apiKey.isEmpty() || !groqKey.isEmpty())) {
            JarvisAccessibilityService acc = JarvisAccessibilityService.getInstance();
            String screenCtx = acc != null ? acc.readScreenStructured(1200) : "";
            JSONObject llm = GeminiClient.askBest(text, p, memory.buildCompactSummary(cfg.getUserName()), screenCtx,
                    memory.recentTurns(10), apiKey, cfg.getGeminiModel(), groqKey);
            if (llm.optBoolean("ok", false)) {
                String prov = llm.optString("provider", "gemini");
                lastAiStatus = prov + "_connected";
                String nm = llm.optString("mood", p.mood);
                if (!nm.equals(cfg.getMood())) { cfg.setMood(nm); p = activePersona(); }
                reply = llm.optString("reply", reply);
                JSONObject llmAct = llm.optJSONObject("action");
                if (llmAct != null) {
                    actName = llmAct.optString("name", null);
                    actArgs = llmAct.optJSONObject("args");
                }
                JSONArray upds = llm.optJSONArray("memory_updates");
                if (upds != null) {
                    for (int i = 0; i < upds.length(); i++) {
                        JSONObject u = upds.optJSONObject(i);
                        if (u != null) memory.addFact(u.optString("key"), u.optString("value"));
                    }
                }
            } else {
                aiError = llm.optString("error", "offline_rules");
                lastAiStatus = aiError;
            }
        }

        if (actName != null) {
            if ("switch_persona".equals(actName)) {
                String g = actArgs != null ? Persona.normalizeGender(actArgs.optString("user_gender", "unknown")) : "unknown";
                cfg.setUserGender(g);
                p = activePersona();
                reply = "Online, " + p.honorific + ". Main " + p.assistantName + " hoon — ready!";
            } else if ("set_mood".equals(actName)) {
                String m = actArgs != null ? actArgs.optString("mood", "normal") : "normal";
                cfg.setMood(m);
                p = activePersona();
                if (reply.isEmpty()) reply = p.moodLabel + " mode active, " + p.honorific + ".";
            } else if ("stop_speaking".equals(actName)) {
                speech.stopSpeaking();
                actResult = new JSONObject().put("ok", true).put("data", new JSONObject().put("stop", true));
            } else {
                actResult = actions.execute(actName, actArgs, false, memory, cfg.getCity());
                if (actResult.optBoolean("requires_confirm", false)) {
                    reply = actResult.optString("confirm_prompt");
                } else if (reply.isEmpty()) {
                    reply = IntentRouter.formatTaskReply(actResult.optString("summary"), actName, p.mood, p.honorific);
                } else if ("mix".equals(r.intent)) {
                    reply = reply + actResult.optString("summary");
                }
            }
        }

        if (reply.isEmpty()) reply = "Done, " + p.honorific + ".";
        if (!incognito) {
            memory.addTurn("user", text, p.mood, r.intent);
            memory.addTurn("assistant", reply, p.mood, r.intent);
        }

        JSONObject out = new JSONObject()
                .put("ok", true)
                .put("intent", r.intent)
                .put("mood", p.mood)
                .put("persona", p.toJson())
                .put("reply", reply)
                .put("ai_error", aiError)
                .put("requires_confirm", actResult != null && actResult.optBoolean("requires_confirm", false));
        if (actResult != null) {
            out.put("action_result", actResult);
            out.put("confirm_prompt", actResult.optString("confirm_prompt", ""));
            JSONObject pend = actResult.optJSONObject("data");
            if (pend != null && pend.has("pending_action")) {
                out.put("pending_action", pend.optJSONObject("pending_action"));
            }
        }
        return out;
    }

    private void refreshAiStatus() {
        lastAiStatus = !secure.getSecret(KEY_GEMINI).isEmpty() ? "gemini_ready"
                : (!secure.getSecret(KEY_GROQ).isEmpty() ? "groq_ready" : "offline_rules");
    }

    private JSONObject startBgServices() {
        JSONObject out = new JSONObject();
        try {
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                runOnUiThread(() -> requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_PERMS));
                return out.put("ok", false).put("error", "Microphone permission allow karo pehle.");
            }
            if (Build.VERSION.SDK_INT >= 33
                    && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
                runOnUiThread(() -> requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, REQ_NOTIF));
            }
            Intent fg = new Intent(this, JarvisForegroundService.class).setAction(JarvisForegroundService.ACTION_START);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(fg);
            else startService(fg);
            boolean orbStarted = false;
            if (Settings.canDrawOverlays(this)) {
                startService(new Intent(this, FloatingOrbService.class));
                orbStarted = true;
            }
            cfg.setBgMode(true);
            return out.put("ok", true).put("orb_started", orbStarted);
        } catch (Exception exc) {
            try { return out.put("ok", false).put("error", exc.getMessage() == null ? "BG start failed" : exc.getMessage()); }
            catch (Exception ignored) { return out; }
        }
    }

    private void stopBgServices(boolean clearPref) {
        if (clearPref) cfg.setBgMode(false);
        try { stopService(new Intent(this, JarvisForegroundService.class)); } catch (Exception ignored) {}
        try { stopService(new Intent(this, FloatingOrbService.class)); } catch (Exception ignored) {}
    }

    private void launchApkInstaller(File apkFile) {
        Uri uri = Uri.parse("content://" + getPackageName() + ".ota/" + apkFile.getName());
        Intent intent = new Intent(Intent.ACTION_VIEW)
                .setDataAndType(uri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
        startActivity(intent);
    }

    private final class NativeBridge {
        @JavascriptInterface
        public void invoke(String reqId, String method, String paramsJson) {
            bg.execute(() -> {
                try {
                    JSONObject p = (paramsJson == null || paramsJson.isEmpty()) ? new JSONObject() : new JSONObject(paramsJson);
                    JSONObject res;
                    switch (method) {
                        case "getState": res = buildState(); break;
                        case "getTimers": res = new JSONObject().put("ok", true).put("timers", new JSONArray()).put("fired_timers", new JSONArray()); break;
                        case "chat": res = handleChat(p.optString("text", ""), p.optString("target", "phone")); break;
                        case "action": {
                            String tgt = p.optString("target", "phone");
                            if ("laptop".equals(tgt)) {
                                res = RemoteLaptopClient.action(cfg.getLaptopHost(), secure.getSecret(KEY_LAPTOP_TOKEN),
                                        p.optString("name"), p.optJSONObject("args"), p.optBoolean("confirmed", false));
                            } else {
                                res = actions.execute(p.optString("name"), p.optJSONObject("args"),
                                        p.optBoolean("confirmed", false), memory, cfg.getCity());
                            }
                            break;
                        }
                        case "onboarding":
                            cfg.setUserGender(Persona.normalizeGender(p.optString("user_gender", "unknown")));
                            cfg.setUserName(p.optString("user_name", ""));
                            cfg.setOnboarded(true);
                            res = new JSONObject().put("ok", true).put("persona", activePersona().toJson());
                            break;
                        case "switchPersona":
                            cfg.setUserGender(Persona.normalizeGender(p.optString("user_gender", "unknown")));
                            res = new JSONObject().put("ok", true).put("persona", activePersona().toJson());
                            break;
                        case "setMood":
                            cfg.setMood(p.optString("mood", "normal"));
                            res = new JSONObject().put("ok", true).put("persona", activePersona().toJson());
                            break;
                        case "saveSettings":
                            if (p.has("custom_assistant_name")) cfg.setCustomAssistantName(p.optString("custom_assistant_name"));
                            if (p.has("city")) cfg.setCity(p.optString("city"));
                            if (p.has("sfx_enabled")) cfg.setSfxEnabled(p.optBoolean("sfx_enabled"));
                            if (p.has("sfx_volume")) cfg.setSfxVolume((float) p.optDouble("sfx_volume", 0.65));
                            if (p.has("tts_enabled")) cfg.setTtsEnabled(p.optBoolean("tts_enabled"));
                            if (p.has("continuous_listen")) cfg.setContinuousListen(p.optBoolean("continuous_listen"));
                            if (p.has("incognito_mode")) cfg.setIncognito(p.optBoolean("incognito_mode"));
                            if (p.has("voice_rate_mul")) cfg.setVoiceRateMul((float) p.optDouble("voice_rate_mul", 1.0));
                            if (p.has("voice_pitch_mul")) cfg.setVoicePitchMul((float) p.optDouble("voice_pitch_mul", 1.0));
                            if (p.has("stt_lang")) cfg.setSttLang(p.optString("stt_lang", "en-IN"));
                            if (p.has("bg_mode")) cfg.setBgMode(p.optBoolean("bg_mode"));
                            if (p.has("app_lock_enabled")) {
                                cfg.setAppLockEnabled(p.optBoolean("app_lock_enabled"));
                                unlockedThisSession = true;
                            }
                            if (p.has("gemini_model")) cfg.setGeminiModel(p.optString("gemini_model", Config.DEFAULT_GEMINI_MODEL));
                            boolean keySaved = true;
                            if (p.has("gemini_api_key")) keySaved = secure.putSecret(KEY_GEMINI, p.optString("gemini_api_key"));
                            if (p.has("groq_api_key")) secure.putSecret(KEY_GROQ, p.optString("groq_api_key"));
                            if (p.has("gemini_api_key") || p.has("groq_api_key") || p.has("gemini_model")) refreshAiStatus();
                            if (!keySaved) {
                                res = new JSONObject().put("__error", "Android Keystore failed to save API key. Restart app and retry.");
                            } else {
                                res = new JSONObject().put("ok", true).put("persona", activePersona().toJson())
                                        .put("gemini_configured", !secure.getSecret(KEY_GEMINI).isEmpty());
                            }
                            break;
                        case "testGemini": {
                            String rawK = p.optString("api_key", "").trim();
                            String k = rawK.isEmpty() ? secure.getSecret(KEY_GEMINI) : rawK;
                            String m = p.optString("model", "").trim();
                            if (m.isEmpty()) m = cfg.getGeminiModel();
                            res = GeminiClient.testConnection(k, m);
                            if (res.optBoolean("ok", false)) {
                                // Auto-persist verified key + model immediately so users don't lose it!
                                cfg.setGeminiModel(m);
                                if (!rawK.isEmpty()) secure.putSecret(KEY_GEMINI, rawK);
                                lastAiStatus = "gemini_connected";
                            } else {
                                lastAiStatus = res.optString("error", "offline_rules");
                            }
                            break;
                        }
                        case "addNote": memory.addNote(p.optString("text")); res = new JSONObject().put("ok", true); break;
                        case "delNote": memory.deleteNote(p.optInt("id")); res = new JSONObject().put("ok", true); break;
                        case "addTodo": memory.addTodo(p.optString("text")); res = new JSONObject().put("ok", true); break;
                        case "toggleTodo": memory.toggleTodo(p.optInt("id")); res = new JSONObject().put("ok", true); break;
                        case "delTodo": memory.deleteTodo(p.optInt("id")); res = new JSONObject().put("ok", true); break;
                        case "addFact": memory.addFact(p.optString("key"), p.optString("value")); res = new JSONObject().put("ok", true); break;
                        case "updateFact":
                            boolean updOk = memory.updateFact(p.optInt("id"), p.optString("key"), p.optString("value"));
                            res = new JSONObject().put("ok", updOk);
                            break;
                        case "delFact": memory.deleteFact(p.optInt("id")); res = new JSONObject().put("ok", true); break;
                        case "clearTurns":
                            int cleared = memory.clearTurns();
                            res = new JSONObject().put("ok", true).put("removed", cleared);
                            break;
                        case "requestPermission":
                            res = requestPermissionByKey(p.optString("key", ""));
                            break;
                        case "exportMemory": res = new JSONObject().put("ok", true).put("backup", memory.exportAll()); break;
                        case "wipeMemory":
                            res = actions.execute("memory_wipe", new JSONObject(), p.optBoolean("confirmed", false), memory, cfg.getCity());
                            break;
                        case "pairLaptop": {
                            String host = p.optString("host", "").trim();
                            String pin = p.optString("pin", "").trim();
                            res = RemoteLaptopClient.pair(host, pin);
                            if (res.optBoolean("ok", false) && res.has("token")) {
                                cfg.setLaptopHost(host);
                                secure.putSecret(KEY_LAPTOP_TOKEN, res.optString("token"));
                                res.remove("token"); // Keep bearer token inside Keystore only!
                            }
                            break;
                        }
                        case "unpairLaptop":
                            cfg.setLaptopHost("");
                            secure.putSecret(KEY_LAPTOP_TOKEN, "");
                            res = new JSONObject().put("ok", true);
                            break;
                        case "pingLaptop":
                            res = RemoteLaptopClient.ping(cfg.getLaptopHost(), secure.getSecret(KEY_LAPTOP_TOKEN));
                            break;
                        case "syncNow": {
                            String host = cfg.getLaptopHost();
                            String tok = secure.getSecret(KEY_LAPTOP_TOKEN);
                            if (host.isEmpty() || tok.isEmpty()) {
                                res = new JSONObject().put("ok", false).put("error", "Laptop paired nahi hai.");
                                break;
                            }
                            JSONObject syncRes = RemoteLaptopClient.sync(host, tok, memory.exportAll());
                            if (syncRes.optBoolean("ok", false) && syncRes.optJSONObject("merged") != null) {
                                memory.mergeSyncPayload(syncRes.optJSONObject("merged"));
                            }
                            res = syncRes;
                            break;
                        }
                        case "checkOta":
                            res = OtaUpdater.check(Config.APP_VERSION, cfg.getOtaRepo());
                            break;
                        case "applyOta": {
                            File dest = new File(new File(getCacheDir(), "ota"), "jarvis_update.apk");
                            res = OtaUpdater.downloadAndVerify(p.optString("url"), p.optString("sha256"), dest);
                            if (res.optBoolean("ok", false)) runOnUiThread(() -> launchApkInstaller(dest));
                            break;
                        }
                        case "startBgMode":
                            res = startBgServices();
                            break;
                        case "stopBgMode":
                            stopBgServices(true);
                            res = new JSONObject().put("ok", true);
                            break;
                        case "openAccessibilitySettings":
                            res = actions.execute("accessibility_settings", new JSONObject(), false, memory, cfg.getCity());
                            break;
                        case "openAppInfo":
                            startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                                    Uri.parse("package:" + getPackageName())).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                            res = new JSONObject().put("ok", true);
                            break;
                        case "openNotifSettings":
                            res = actions.execute("notif_settings", new JSONObject(), false, memory, cfg.getCity());
                            break;
                        case "openOverlaySettings":
                            res = actions.execute("overlay_settings", new JSONObject(), false, memory, cfg.getCity());
                            break;
                        case "startMic":
                            if (JarvisForegroundService.isRunning()) {
                                try { stopService(new Intent(MainActivity.this, JarvisForegroundService.class)); } catch (Exception ignored) {}
                            }
                            speech.startMic(cfg.getSttLang());
                            res = new JSONObject().put("ok", true);
                            break;
                        case "stopMic":
                            speech.stopMic();
                            res = new JSONObject().put("ok", true);
                            break;
                        case "speak":
                            speech.speak(p.optString("text"), activePersona(), p.optBoolean("armFollowUp", false),
                                    cfg.getLaptopHost(), secure.getSecret(KEY_LAPTOP_TOKEN),
                                    cfg.getVoiceRateMul(), cfg.getVoicePitchMul());
                            res = new JSONObject().put("ok", true);
                            break;
                        case "stopSpeak":
                            speech.stopSpeaking();
                            res = new JSONObject().put("ok", true);
                            break;
                        default:
                            res = new JSONObject().put("__error", "Unknown bridge method: " + method);
                    }
                    resolveJs(reqId, res);
                } catch (Exception exc) {
                    try {
                        resolveJs(reqId, new JSONObject().put("__error", exc.getMessage() == null ? "Bridge error" : exc.getMessage()));
                    } catch (Exception ignored) {}
                }
            });
        }
    }

    @Override public void onMicPartial(String text) {
        try { emitEvent("mic_partial", new JSONObject().put("text", text)); } catch (Exception ignored) {}
    }
    @Override public void onMicFinal(String text) {
        try { emitEvent("mic_final", new JSONObject().put("text", text)); } catch (Exception ignored) {}
    }
    @Override public void onMicError(String error) {
        try { emitEvent("mic_error", new JSONObject().put("error", error)); } catch (Exception ignored) {}
    }
    @Override public void onSpeakDone(boolean armFollowUp) {
        try { emitEvent("speak_done", new JSONObject().put("armFollowUp", armFollowUp)); } catch (Exception ignored) {}
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (cfg != null && cfg.isAppLockEnabled() && !unlockedThisSession) {
            KeyguardManager km = (KeyguardManager) getSystemService(KEYGUARD_SERVICE);
            if (km != null && km.isDeviceSecure()) {
                @SuppressWarnings("deprecation")
                Intent lockIntent = km.createConfirmDeviceCredentialIntent(
                        "J.A.R.V.I.S. Security Lock", "Biometric ya PIN verify karo");
                if (lockIntent != null) startActivityForResult(lockIntent, REQ_UNLOCK);
            }
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_UNLOCK) {
            if (resultCode == RESULT_OK) unlockedThisSession = true;
            else finish();
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (cfg != null && cfg.isAppLockEnabled()) unlockedThisSession = false;
        speech.stopMic();
        if (cfg.isBgMode() && checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            if (!JarvisForegroundService.isRunning()) {
                startBgServices();
            }
        }
    }

    @Override
    protected void onDestroy() {
        speech.destroy();
        bg.shutdownNow();
        if (webView != null) webView.destroy();
        super.onDestroy();
    }
}
