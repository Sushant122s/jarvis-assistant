package com.jarvis.assistant;

import android.content.Context;
import android.content.Intent;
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
import java.util.Locale;
import java.util.Set;
import java.util.UUID;

/**
 * Native Android STT (SpeechRecognizer) + TTS (paired laptop neural MP3 or offline TextToSpeech).
 */
public final class SpeechController {
    public interface Listener {
        void onMicPartial(String text);
        void onMicFinal(String text);
        void onMicError(String error);
        void onSpeakDone(boolean armFollowUp);
    }

    private final Context ctx;
    private final Listener listener;
    private final Handler main = new Handler(Looper.getMainLooper());
    private SpeechRecognizer recognizer;
    private TextToSpeech tts;
    private boolean ttsReady = false;
    private MediaPlayer player;
    private boolean lastArmFollowUp = false;

    public SpeechController(Context ctx, Listener listener) {
        this.ctx = ctx.getApplicationContext();
        this.listener = listener;
        initTts();
    }

    private void initTts() {
        tts = new TextToSpeech(ctx, status -> {
            ttsReady = (status == TextToSpeech.SUCCESS);
            if (ttsReady) {
                tts.setLanguage(new Locale("en", "IN"));
                tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                    @Override public void onStart(String id) {}
                    @Override public void onDone(String id) { main.post(() -> listener.onSpeakDone(lastArmFollowUp)); }
                    @Override public void onError(String id) { main.post(() -> listener.onSpeakDone(false)); }
                });
            }
        });
    }

    public void startMic() {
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
                    @Override public void onError(int err) { listener.onMicError("code_" + err); }
                    @Override public void onResults(Bundle results) {
                        ArrayList<String> list = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                        if (list != null && !list.isEmpty()) listener.onMicFinal(list.get(0));
                        else listener.onMicError("no_speech");
                    }
                    @Override public void onPartialResults(Bundle partial) {
                        ArrayList<String> list = partial.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                        if (list != null && !list.isEmpty()) listener.onMicPartial(list.get(0));
                    }
                    @Override public void onEvent(int t, Bundle b) {}
                });
            }
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "en-IN")
                    .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
            recognizer.startListening(intent);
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
        stopSpeaking();
        lastArmFollowUp = armFollowUp;
        if (text == null || text.trim().isEmpty()) {
            listener.onSpeakDone(false);
            return;
        }
        // Try neural edge-tts audio streamed from paired Windows Jarvis.exe when paired
        if (laptopHost != null && !laptopHost.isEmpty() && laptopToken != null && !laptopToken.isEmpty()) {
            new Thread(() -> {
                File tmp = new File(ctx.getCacheDir(), "neural_tts.mp3");
                if (RemoteLaptopClient.downloadNeuralTts(laptopHost, laptopToken, text, tmp)) {
                    main.post(() -> playMp3(tmp));
                } else {
                    main.post(() -> speakAndroidTts(text, persona));
                }
            }).start();
            return;
        }
        main.post(() -> speakAndroidTts(text, persona));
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

    private void speakAndroidTts(String text, Persona persona) {
        if (!ttsReady || tts == null) {
            listener.onSpeakDone(false);
            return;
        }
        try {
            tts.setSpeechRate(persona.ttsRate);
            tts.setPitch(persona.ttsPitch);
            Set<Voice> voices = tts.getVoices();
            if (voices != null) {
                boolean wantFemale = "female".equals(persona.personaGender);
                Voice best = null;
                for (Voice v : voices) {
                    Locale loc = v.getLocale();
                    if (loc == null) continue;
                    String lang = loc.getLanguage();
                    if (!"en".equals(lang) && !"hi".equals(lang)) continue;
                    String n = v.getName().toLowerCase(Locale.ROOT);
                    boolean isIn = "IN".equalsIgnoreCase(loc.getCountry());
                    boolean matchesGender = wantFemale
                            ? (n.contains("female") || n.contains("-ind-c") || n.contains("-ind-a") || n.contains("sfg"))
                            : (n.contains("male") || n.contains("-ind-d") || n.contains("-ind-b"));
                    if (isIn && matchesGender) { best = v; break; }
                    if (isIn && best == null) best = v;
                }
                if (best != null) tts.setVoice(best);
            }
            tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, UUID.randomUUID().toString());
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
