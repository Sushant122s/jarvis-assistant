package com.jarvis.assistant;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Persistent Foreground Voice Service (Android 14/15 compliant microphone FGS).
 * Stays alive in background when switching to WhatsApp, YouTube, Instagram, or ANY app,
 * executes voice commands directly (including in-app typing/scrolling/tapping via Accessibility),
 * and politely asks "kuch karna hai kya?" when idle/unclear!
 */
public final class JarvisForegroundService extends Service implements SpeechController.Listener {
    public static final String ACTION_START = "com.jarvis.assistant.BG_START";
    public static final String ACTION_STOP = "com.jarvis.assistant.BG_STOP";
    public static final String ACTION_LISTEN_NOW = "com.jarvis.assistant.BG_LISTEN";
    private static final String CHANNEL_ID = "jarvis_bg_voice";
    private static final int NOTIF_ID = 1001;

    private static volatile boolean running = false;
    public static boolean isRunning() { return running; }

    private Config cfg;
    private SecureStore secure;
    private MemoryDbHelper memory;
    private PhoneActions actions;
    private SpeechController speech;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService bg = Executors.newSingleThreadExecutor();
    private boolean pausedByUser = false;

    @Override
    public void onCreate() {
        super.onCreate();
        cfg = new Config(this);
        secure = new SecureStore(this);
        memory = new MemoryDbHelper(this);
        actions = new PhoneActions(this);
        speech = new SpeechController(this, this);
        createChannel();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String act = intent != null ? intent.getAction() : ACTION_START;
        if (ACTION_STOP.equals(act)) {
            stopSelf();
            return START_NOT_STICKY;
        }
        startForeground(NOTIF_ID, buildNotification("Listening in background..."));
        running = true;
        pausedByUser = false;
        FloatingOrbService.syncState(this, "listening");
        if (ACTION_LISTEN_NOW.equals(act) || ACTION_START.equals(act)) {
            main.postDelayed(() -> speech.startMic(cfg.getSttLang()), 350);
        }
        return START_STICKY;
    }

    private void createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel ch = new NotificationChannel(
                    CHANNEL_ID, "Jarvis Background Voice", NotificationManager.IMPORTANCE_LOW);
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(ch);
        }
    }

    private Notification buildNotification(String status) {
        Intent openIntent = new Intent(this, MainActivity.class);
        PendingIntent piOpen = PendingIntent.getActivity(this, 0, openIntent,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);

        Intent stopIntent = new Intent(this, JarvisForegroundService.class).setAction(ACTION_STOP);
        PendingIntent piStop = PendingIntent.getService(this, 1, stopIntent,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);

        Notification.Builder b = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);
        return b.setContentTitle(Persona.build(cfg.getUserGender(), cfg.getCustomAssistantName(), cfg.getMood(), cfg.getUserName()).assistantName + " Active")
                .setContentText(status)
                .setSmallIcon(R.drawable.ic_launcher_jarvis)
                .setContentIntent(piOpen)
                .addAction(0, "Stop", piStop)
                .setOngoing(true)
                .build();
    }

    private void updateNotif(String text) {
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm != null) nm.notify(NOTIF_ID, buildNotification(text));
    }

    @Override public void onMicPartial(String text) {
        updateNotif("Heard: " + text);
    }

    @Override
    public void onMicFinal(String text) {
        FloatingOrbService.syncState(this, "thinking");
        updateNotif("Processing: " + text);
        bg.execute(() -> {
            Persona p = Persona.build(cfg.getUserGender(), cfg.getCustomAssistantName(), cfg.getMood(), cfg.getUserName());
            IntentRouter.Route r = IntentRouter.route(text, p.mood, "phone", p);
            String reply = r.localReply == null ? "" : r.localReply;

            if ("laptop".equals(r.target)) {
                String host = cfg.getLaptopHost();
                String tok = secure.getSecret("laptop_token");
                if (!host.isEmpty() && !tok.isEmpty()) {
                    JSONObject rem = RemoteLaptopClient.chat(host, tok, text);
                    reply = rem.optBoolean("ok", false) ? rem.optString("reply", "Done on laptop.") : "Laptop offline hai, " + p.honorific + ".";
                } else {
                    reply = "Laptop paired nahi hai, " + p.honorific + ".";
                }
            } else if (r.actionName != null) {
                if ("stop_speaking".equals(r.actionName)) {
                    speech.stopSpeaking();
                    pausedByUser = true;
                    updateNotif("Paused (tap orb to resume)");
                    FloatingOrbService.syncState(this, "idle");
                    return;
                }
                if ("switch_persona".equals(r.actionName)) {
                    cfg.setUserGender(r.actionArgs.optString("user_gender", "unknown"));
                    p = Persona.build(cfg.getUserGender(), cfg.getCustomAssistantName(), cfg.getMood(), cfg.getUserName());
                    reply = "Online, " + p.honorific + ". Main " + p.assistantName + " hoon — ready!";
                } else if ("set_mood".equals(r.actionName)) {
                    cfg.setMood(r.actionArgs.optString("mood", "normal"));
                    p = Persona.build(cfg.getUserGender(), cfg.getCustomAssistantName(), cfg.getMood(), cfg.getUserName());
                    if (reply.isEmpty()) reply = p.moodLabel + " mode ON, " + p.honorific + ".";
                } else {
                    JSONObject res = actions.execute(r.actionName, r.actionArgs, false, memory, cfg.getCity());
                    reply = res.optBoolean("requires_confirm", false)
                            ? res.optString("confirm_prompt") + " Confirm karne ke liye Jarvis kholo."
                            : IntentRouter.formatTaskReply(res.optString("summary"), r.actionName, p.mood, p.honorific);
                }
            } else if (r.needsLlm) {
                String gemKey = secure.getSecret("gemini_api_key");
                String groqKey = secure.getSecret("groq_api_key");
                JarvisAccessibilityService acc = JarvisAccessibilityService.getInstance();
                String screenCtx = acc != null ? acc.readScreenStructured(1200) : "";
                JSONObject llm = GeminiClient.askBest(text, p, memory.buildCompactSummary(cfg.getUserName()), screenCtx,
                        memory.recentTurns(8), gemKey, cfg.getGeminiModel(), groqKey);
                if (llm.optBoolean("ok", false)) {
                    reply = llm.optString("reply", reply);
                    JSONObject act = llm.optJSONObject("action");
                    if (act != null) {
                        JSONObject res = actions.execute(act.optString("name"), act.optJSONObject("args"), false, memory, cfg.getCity());
                        if (!res.optBoolean("requires_confirm", false) && reply.isEmpty()) reply = res.optString("summary");
                    }
                }
            }

            if (reply.isEmpty()) reply = "Done, " + p.honorific + ".";
            if (!cfg.isIncognito()) {
                memory.addTurn("user", text, p.mood, r.intent);
                memory.addTurn("assistant", reply, p.mood, r.intent);
            }
            updateNotif(reply);
            FloatingOrbService.syncState(this, "speaking");
            speech.speak(reply, p, true, cfg.getLaptopHost(), secure.getSecret("laptop_token"),
                    cfg.getVoiceRateMul(), cfg.getVoicePitchMul());
        });
    }

    private long getBatteryAwareRetryMs(long defaultMs) {
        try {
            JSONObject st = actions.getStats();
            int bat = st.optInt("battery_percent", 100);
            boolean plugged = st.optBoolean("battery_plugged", false);
            if (!plugged && bat <= 15) return Math.max(defaultMs, 5000L);
        } catch (Exception ignored) {}
        return defaultMs;
    }

    @Override
    public void onMicError(String error) {
        if (pausedByUser || !running) return;
        // Silence / no match -> re-arm smoothly (battery-aware backoff when <=15% unplugged)
        FloatingOrbService.syncState(this, "idle");
        updateNotif("Listening in background...");
        main.postDelayed(() -> {
            if (running && !pausedByUser) speech.startMic(cfg.getSttLang());
        }, getBatteryAwareRetryMs(1200));
    }

    @Override
    public void onSpeakDone(boolean armFollowUp) {
        FloatingOrbService.syncState(this, "idle");
        if (running && !pausedByUser && armFollowUp) {
            main.postDelayed(() -> {
                if (running && !pausedByUser) {
                    FloatingOrbService.syncState(this, "listening");
                    speech.startMic(cfg.getSttLang());
                }
            }, 500);
        }
    }

    @Override
    public void onDestroy() {
        running = false;
        FloatingOrbService.syncState(this, "idle");
        speech.destroy();
        bg.shutdownNow();
        super.onDestroy();
    }

    @Override public IBinder onBind(Intent intent) { return null; }
}
