package com.jarvis.assistant;

import android.content.Context;
import android.content.Intent;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;
import java.io.File;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;

/**
 * Native Android STT (SpeechRecognizer) + natural Hinglish-aware TTS (paired laptop neural MP3
 * or best installed hi-IN / en-IN voice) with speech-cleaning preprocessor.
 */
public final class SpeechController {
    public interface Listener {
        void onMicPartial(String text);
        void onMicFinal(String text);
        void onMicError(String error);
        void onSpeakDone(boolean armFollowUp);
    }

    private static final Pattern DEVANAGARI = Pattern.compile("[\\u0900-\\u097F]");
    private static final Set<String> HINGLISH_WORDS = new HashSet<>(Arrays.asList(
            "kya", "hai", "hain", "hoon", "hun", "nahi", "nhi", "bhai", "yaar", "arre", "are",
            "kaise", "kaisa", "kaisi", "karo", "kholo", "khol", "batao", "banao", "lagao", "aaj",
            "kal", "mausam", "gaana", "chup", "ruko", "mast", "badhiya", "bahut", "thoda", "dimaag",
            "samajh", "sakti", "sakta", "mera", "meri", "mere", "tum", "aap", "ji", "diya", "gaya",
            "gayi", "raha", "rahi", "bhi", "toh", "aur", "ek", "se", "haan", "han", "boliye",
            "bolo", "rupaye", "kuch", "karna", "chalo", "sun", "suno", "neend", "dost", "chai",
            "raat", "subah", "din", "kaam", "duniya", "zindagi", "waqt", "samay", "abhi", "zyada"
    ));

    private final Context ctx;
    private final Listener listener;
    private final Handler main = new Handler(Looper.getMainLooper());
    private SpeechRecognizer recognizer;
    private TextToSpeech tts;
    private boolean ttsReady = false;
    private MediaPlayer player;
    private boolean lastArmFollowUp = false;
    private String lastPartialText = "";

    public SpeechController(Context ctx, Listener listener) {
        this.ctx = ctx.getApplicationContext();
        this.listener = listener;
        initTts();
    }

    /** Clean acronyms, URLs, symbols, currencies, and emojis so TTS pronounces naturally. */
    public static String cleanForSpeech(String raw) {
        if (raw == null) return "";
        String s = raw;
        s = s.replaceAll("https?://\\S+", "link");
        s = s.replace("F.R.I.D.A.Y.", "Friday").replace("J.A.R.V.I.S.", "Jarvis");
        s = s.replace("°C", " degree celsius").replace("°F", " degree fahrenheit");
        s = s.replace("₹", " rupaye ").replace("$", " dollars ");
        s = s.replace("%", " percent ").replace("&", " and ");
        s = s.replace("—", ", ").replace("·", ", ").replace("|", ", ").replace("_", " ").replace("=", " equals ");
        s = s.replace("`", "").replace("*", "").replace("#", "");
        // Strip emojis / non-standard symbols while preserving Latin + Devanagari + punctuation
        s = s.replaceAll("[^\\p{L}\\p{N}\\p{M}\\s.,!?':;()\\-]", " ");
        s = s.replaceAll("\\.{2,}", ". ").replaceAll("\\s+", " ").trim();
        return s;
    }

    /**
     * Normalize noisy Android/Samsung STT transcripts so commands match reliably.
     * Fixes split brand names ("you tube" -> "youtube", "whats app" -> "whatsapp"),
     * common phonetic spellings, and leading assistant wake/filler words.
     */
    public static String normalizeTranscript(String raw) {
        if (raw == null) return "";
        String s = raw.trim().replaceAll("\\s+", " ");
        if (s.isEmpty()) return "";
        // Fix common split brand/command words from Google/Samsung STT
        s = s.replaceAll("(?i)\\byou\\s+tube\\b", "youtube");
        s = s.replaceAll("(?i)\\bwhat'?s\\s+app\\b", "whatsapp");
        s = s.replaceAll("(?i)\\binsta\\s+gram\\b", "instagram");
        s = s.replaceAll("(?i)\\bspot\\s+ify\\b", "spotify");
        s = s.replaceAll("(?i)\\btele\\s+gram\\b", "telegram");
        s = s.replaceAll("(?i)\\bface\\s+book\\b", "facebook");
        s = s.replaceAll("(?i)\\btorch\\s+light\\b", "torch");
        s = s.replaceAll("(?i)\\bflash\\s+light\\b", "flashlight");
        s = s.replaceAll("(?i)\\bspeaker\\s+phone\\b", "speakerphone");
        s = s.replaceAll("(?i)\\bloud\\s+speaker\\b", "loudspeaker");
        s = s.replaceAll("(?i)\\bawaj\\b", "awaaz");
        s = s.replaceAll("(?i)\\bvolum\\b", "volume");
        s = s.replaceAll("(?i)\\balram\\b", "alarm");
        s = s.replaceAll("(?i)\\bplay\\s+store\\b", "playstore");
        // Strip leading wake words / polite filler once ("hey jarvis open youtube" -> "open youtube")
        s = s.replaceFirst("(?i)^(?:hey|ok|okay|hi|hello|arre|are|sun\\s+na|suno)?[\\s,]*(?:jarvis|j\\.a\\.r\\.v\\.i\\.s\\.|friday|f\\.r\\.i\\.d\\.a\\.y\\.)[\\s,.:!?-]*", "");
        s = s.replaceFirst("(?i)^(?:bhai|yaar|bro|please|plz|zara|ek\\s+kaam\\s+karo)[\\s,]+", "");
        return s.trim();
    }

    /** Score an Android TTS Voice (higher is better: locale match, high quality, neural/network, gender). */
    public static int scoreVoice(String voiceName, String lang, String country, boolean networkRequired,
                                 int quality, String targetLang, boolean wantFemale) {
        if (lang == null || (!targetLang.equals(lang) && !("hi".equals(targetLang) && "en".equals(lang)))) {
            return -1;
        }
        String n = voiceName == null ? "" : voiceName.toLowerCase(Locale.ROOT);
        int score = 0;
        if (targetLang.equals(lang) && "IN".equalsIgnoreCase(country)) score += 60;
        else if ("IN".equalsIgnoreCase(country)) score += 30;
        else if (targetLang.equals(lang)) score += 10;

        // Strongly favor high-quality / neural / network Google or Samsung HD voices
        if (quality >= Voice.QUALITY_VERY_HIGH) score += 45;
        else if (quality >= Voice.QUALITY_HIGH) score += 35;
        else if (quality >= Voice.QUALITY_NORMAL) score += 15;
        if (n.contains("network") || n.contains("neural") || n.contains("wavenet") || n.contains("hd")) score += 25;
        if (!networkRequired) score += 6;

        boolean isFemName = n.contains("female") || n.contains("hia") || n.contains("hic") || n.contains("hie")
                || n.contains("end") || n.contains("ind-c") || n.contains("ind-a") || n.contains("sfg") || n.contains("ena");
        boolean isMaleName = n.contains("male") || n.contains("hib") || n.contains("hid") || n.contains("hif")
                || n.contains("ind-b") || n.contains("ind-d") || n.contains("enc") || n.contains("enb");
        if (wantFemale && isFemName) score += 30;
        if (!wantFemale && isMaleName) score += 30;
        return score;
    }

    /** Detect whether text is primarily Hindi / Hinglish so the hi-IN voice pronounces it cleanly. */
    public static boolean isHindiOrHinglish(String text) {
        if (text == null || text.isEmpty()) return false;
        if (DEVANAGARI.matcher(text).find()) return true;
        String[] words = text.toLowerCase(Locale.ROOT).split("[^a-zA-Z']+");
        int hits = 0;
        for (String w : words) {
            if (HINGLISH_WORDS.contains(w)) hits++;
        }
        return hits >= 1;
    }

    private void initTts() {
        tts = new TextToSpeech(ctx, status -> {
            ttsReady = (status == TextToSpeech.SUCCESS);
            if (ttsReady) {
                tts.setLanguage(new Locale("hi", "IN"));
                if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.LOLLIPOP) {
                    AudioAttributes attrs = new AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_ASSISTANT)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                            .build();
                    tts.setAudioAttributes(attrs);
                }
                tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                    @Override public void onStart(String id) {}
                    @Override public void onDone(String id) { main.post(() -> listener.onSpeakDone(lastArmFollowUp)); }
                    @Override public void onError(String id) { main.post(() -> listener.onSpeakDone(false)); }
                });
            }
        });
    }

    public void startMic() {
        startMic("en-IN");
    }

    public void startMic(String langCode) {
        main.post(() -> {
            stopSpeaking();
            if (!SpeechRecognizer.isRecognitionAvailable(ctx)) {
                listener.onMicError("Speech recognition unavailable");
                return;
            }
            if (recognizer == null) {
                recognizer = SpeechRecognizer.createSpeechRecognizer(ctx);
                recognizer.setRecognitionListener(new RecognitionListener() {
                    @Override public void onReadyForSpeech(Bundle b) {}
                    @Override public void onBeginningOfSpeech() {}
                    @Override public void onRmsChanged(float v) {}
                    @Override public void onBufferReceived(byte[] b) {}
                    @Override public void onEndOfSpeech() {}
                    @Override public void onError(int err) {
                        // Recover from transient no-match if partial speech was already captured
                        if ((err == SpeechRecognizer.ERROR_NO_MATCH || err == SpeechRecognizer.ERROR_SPEECH_TIMEOUT)
                                && !lastPartialText.isEmpty()) {
                            String recovered = normalizeTranscript(lastPartialText);
                            lastPartialText = "";
                            if (!recovered.isEmpty()) {
                                listener.onMicFinal(recovered);
                                return;
                            }
                        }
                        lastPartialText = "";
                        listener.onMicError("code_" + err);
                    }
                    @Override public void onResults(Bundle results) {
                        ArrayList<String> list = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                        String chosen = "";
                        if (list != null) {
                            // Use index 0 (highest confidence from recognizer), never a longer hallucination
                            for (String cand : list) {
                                if (cand != null && !cand.trim().isEmpty()) {
                                    chosen = cand.trim();
                                    break;
                                }
                            }
                        }
                        if (chosen.isEmpty() && !lastPartialText.isEmpty()) {
                            chosen = lastPartialText;
                        }
                        lastPartialText = "";
                        String normalized = normalizeTranscript(chosen);
                        if (!normalized.isEmpty()) listener.onMicFinal(normalized);
                        else listener.onMicError("no_speech");
                    }
                    @Override public void onPartialResults(Bundle partial) {
                        ArrayList<String> list = partial.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                        if (list != null && !list.isEmpty() && list.get(0) != null) {
                            lastPartialText = list.get(0).trim();
                            listener.onMicPartial(lastPartialText);
                        }
                    }
                    @Override public void onEvent(int t, Bundle b) {}
                });
            }
            String lang = (langCode == null || langCode.isEmpty()) ? "en-IN" : langCode;
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, lang)
                    .putExtra(RecognizerIntent.EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE, false)
                    .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
                    .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3);
            if (android.os.Build.VERSION.SDK_INT >= 33) {
                ArrayList<String> allowed = new ArrayList<>();
                allowed.add("en-IN");
                allowed.add("hi-IN");
                intent.putExtra("android.speech.extra.ENABLE_LANGUAGE_DETECTION", true);
                intent.putStringArrayListExtra("android.speech.extra.LANGUAGE_DETECTION_ALLOWED_LANGUAGES", allowed);
            }
            try {
                lastPartialText = "";
                recognizer.startListening(intent);
            } catch (Exception exc) {
                listener.onMicError("start_failed");
            }
        });
    }

    public void stopMic() {
        main.post(() -> {
            if (recognizer != null) {
                try { recognizer.stopListening(); } catch (Exception ignored) {}
            }
        });
    }

    public void speak(String text, Persona persona, boolean armFollowUp, String laptopHost, String laptopToken) {
        speak(text, persona, armFollowUp, laptopHost, laptopToken, 1.0f, 1.0f);
    }

    public void speak(String text, Persona persona, boolean armFollowUp, String laptopHost, String laptopToken,
                      float userRateMul, float userPitchMul) {
        stopSpeaking();
        lastArmFollowUp = armFollowUp;
        String cleaned = cleanForSpeech(text);
        if (cleaned.isEmpty()) {
            listener.onSpeakDone(false);
            return;
        }
        // Try neural edge-tts audio streamed from paired Windows Jarvis.exe when paired
        if (laptopHost != null && !laptopHost.isEmpty() && laptopToken != null && !laptopToken.isEmpty()) {
            new Thread(() -> {
                File tmp = new File(ctx.getCacheDir(), "neural_tts.mp3");
                if (RemoteLaptopClient.downloadNeuralTts(laptopHost, laptopToken, cleaned, tmp)) {
                    main.post(() -> playMp3(tmp));
                } else {
                    main.post(() -> speakAndroidTts(cleaned, persona, userRateMul, userPitchMul));
                }
            }).start();
            return;
        }
        main.post(() -> speakAndroidTts(cleaned, persona, userRateMul, userPitchMul));
    }

    private void playMp3(File f) {
        try {
            player = new MediaPlayer();
            player.setDataSource(f.getAbsolutePath());
            player.setOnCompletionListener(mp -> {
                releasePlayer();
                listener.onSpeakDone(lastArmFollowUp);
            });
            player.setOnErrorListener((mp, what, extra) -> {
                releasePlayer();
                listener.onSpeakDone(false);
                return true;
            });
            player.prepare();
            player.start();
        } catch (Exception ignored) {
            releasePlayer();
            listener.onSpeakDone(false);
        }
    }

    private void speakAndroidTts(String cleaned, Persona persona, float userRateMul, float userPitchMul) {
        if (!ttsReady || tts == null) {
            listener.onSpeakDone(false);
            return;
        }
        try {
            float baseRate = "female".equals(persona.personaGender) ? persona.ttsRate * 0.96f : persona.ttsRate * 0.98f;
            float basePitch = "female".equals(persona.personaGender) ? persona.ttsPitch * 1.02f : persona.ttsPitch * 0.97f;
            float rate = Math.max(0.65f, Math.min(1.55f, baseRate * userRateMul));
            float pitch = Math.max(0.70f, Math.min(1.45f, basePitch * userPitchMul));
            tts.setSpeechRate(rate);
            tts.setPitch(pitch);

            boolean wantHindi = isHindiOrHinglish(cleaned);
            String targetLang = wantHindi ? "hi" : "en";
            Locale targetLoc = new Locale(targetLang, "IN");
            tts.setLanguage(targetLoc);

            Set<Voice> voices = tts.getVoices();
            if (voices != null) {
                boolean wantFemale = "female".equals(persona.personaGender);
                Voice best = null;
                int bestScore = -1;
                for (Voice v : voices) {
                    Locale loc = v.getLocale();
                    if (loc == null) continue;
                    int score = scoreVoice(
                            v.getName(),
                            loc.getLanguage(),
                            loc.getCountry(),
                            v.isNetworkConnectionRequired(),
                            v.getQuality(),
                            targetLang,
                            wantFemale);
                    if (score > bestScore) { bestScore = score; best = v; }
                }
                if (best != null) tts.setVoice(best);
            }
            tts.speak(cleaned, TextToSpeech.QUEUE_FLUSH, null, UUID.randomUUID().toString());
        } catch (Exception ignored) {
            listener.onSpeakDone(false);
        }
    }

    private void releasePlayer() {
        if (player != null) {
            try { player.stop(); } catch (Exception ignored) {}
            try { player.release(); } catch (Exception ignored) {}
            player = null;
        }
    }

    public void stopSpeaking() {
        main.post(() -> {
            releasePlayer();
            if (tts != null) {
                try { tts.stop(); } catch (Exception ignored) {}
            }
        });
    }

    public void destroy() {
        stopSpeaking();
        if (recognizer != null) {
            try { recognizer.destroy(); } catch (Exception ignored) {}
            recognizer = null;
        }
        if (tts != null) {
            try { tts.shutdown(); } catch (Exception ignored) {}
            tts = null;
        }
    }
}
