package com.jarvis.assistant;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;

public final class GeminiClient {
    private static final Pattern FENCE = Pattern.compile("```(?:json)?\\s*(.*?)\\s*```", Pattern.DOTALL | Pattern.CASE_INSENSITIVE);

    public static String extractErrorMessage(String rawBody, int httpCode) {
        try {
            JSONObject obj = new JSONObject(rawBody);
            JSONObject err = obj.optJSONObject("error");
            if (err != null) {
                String msg = err.optString("message", "").trim();
                if (!msg.isEmpty()) return "http_" + httpCode + ": " + (msg.length() > 140 ? msg.substring(0, 140) : msg);
            }
        } catch (Exception ignored) {}
        if (httpCode == 429) return "rate_limited (429): quota hit";
        if (httpCode == 401 || httpCode == 403) return "invalid_key (" + httpCode + "): API key rejected";
        if (httpCode == 404) return "model_not_found (404): Model Name check karo";
        return "http_" + httpCode;
    }

    private static String extractCandidateText(JSONObject resp) throws Exception {
        JSONArray parts = resp.getJSONArray("candidates").getJSONObject(0)
                .getJSONObject("content").getJSONArray("parts");
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < parts.length(); i++) {
            JSONObject p = parts.optJSONObject(i);
            if (p == null || p.optBoolean("thought", false)) continue;
            sb.append(p.optString("text", ""));
        }
        return sb.toString().trim();
    }

    public static JSONObject parsePayload(String rawText, String defaultMood) {
        JSONObject out = new JSONObject();
        String text = rawText == null ? "" : rawText.trim();
        Matcher m = FENCE.matcher(text);
        String candidate = m.find() ? m.group(1).trim() : text;
        if (!candidate.startsWith("{")) {
            int s = candidate.indexOf('{');
            int e = candidate.lastIndexOf('}');
            if (s >= 0 && e > s) candidate = candidate.substring(s, e + 1);
        }
        try {
            JSONObject obj = new JSONObject(candidate);
            String intent = obj.optString("intent", "chat").toLowerCase();
            if (!intent.equals("task") && !intent.equals("mix")) intent = "chat";
            String mood = obj.optString("mood", defaultMood).toLowerCase();
            if (!Config.MOOD_COLORS.containsKey(mood)) mood = defaultMood;
            String reply = obj.optString("reply", "").trim();

            JSONObject action = obj.optJSONObject("action");
            JSONObject safeAction = null;
            if (action != null && PhoneActions.isAllowed(action.optString("name", ""))) {
                safeAction = action;
            }
            out.put("ok", true);
            out.put("intent", intent);
            out.put("mood", mood);
            out.put("reply", reply);
            out.put("action", safeAction == null ? JSONObject.NULL : safeAction);
            out.put("memory_updates", obj.optJSONArray("memory_updates") == null ? new JSONArray() : obj.optJSONArray("memory_updates"));
        } catch (Exception ignored) {
            try {
                out.put("ok", true);
                out.put("intent", "chat");
                out.put("mood", Config.MOOD_COLORS.containsKey(defaultMood) ? defaultMood : "normal");
                out.put("reply", text.length() > 700 ? text.substring(0, 700) : text);
                out.put("action", JSONObject.NULL);
                out.put("memory_updates", new JSONArray());
            } catch (Exception ignored2) {}
        }
        return out;
    }

    private static String readStream(InputStream is) throws Exception {
        if (is == null) return "";
        StringBuilder sb = new StringBuilder();
        try (BufferedReader br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8))) {
            String line;
            while ((line = br.readLine()) != null) sb.append(line);
        }
        return sb.toString();
    }

    public static JSONObject ask(String userText, Persona persona, String memorySummary,
                                 JSONArray recentTurns, String apiKey, String model) {
        return ask(userText, persona, memorySummary, "", recentTurns, apiKey, model);
    }

    public static JSONObject ask(String userText, Persona persona, String memorySummary, String screenContext,
                                 JSONArray recentTurns, String apiKey, String model) {
        JSONObject first = askInternal(userText, persona, memorySummary, screenContext, recentTurns, apiKey, model, true);
        if (first.optBoolean("ok", false)) return first;
        String err = first.optString("error", "");
        // Some newer/preview Gemini models reject responseMimeType=application/json -> retry plain cleanly!
        if (err.startsWith("http_400") || err.contains("response_mime_type") || err.contains("JSON")) {
            JSONObject retry = askInternal(userText, persona, memorySummary, screenContext, recentTurns, apiKey, model, false);
            if (retry.optBoolean("ok", false)) return retry;
            return retry;
        }
        return first;
    }

    private static JSONObject askInternal(String userText, Persona persona, String memorySummary, String screenContext,
                                          JSONArray recentTurns, String apiKey, String model, boolean useJsonMime) {
        JSONObject fail = new JSONObject();
        try {
            if (apiKey == null || apiKey.trim().isEmpty()) {
                return fail.put("ok", false).put("error", "missing_key");
            }
            JSONArray contents = new JSONArray();
            if (recentTurns != null) {
                for (int i = Math.max(0, recentTurns.length() - 10); i < recentTurns.length(); i++) {
                    JSONObject t = recentTurns.optJSONObject(i);
                    if (t == null) continue;
                    String role = "assistant".equals(t.optString("role")) ? "model" : "user";
                    contents.put(new JSONObject().put("role", role)
                            .put("parts", new JSONArray().put(new JSONObject().put("text", t.optString("text")))));
                }
            }
            contents.put(new JSONObject().put("role", "user")
                    .put("parts", new JSONArray().put(new JSONObject().put("text", userText))));

            JSONObject genCfg = new JSONObject()
                    .put("temperature", 0.75)
                    .put("maxOutputTokens", 700);
            if (useJsonMime) genCfg.put("responseMimeType", "application/json");

            JSONObject payload = new JSONObject()
                    .put("system_instruction", new JSONObject().put("parts",
                            new JSONArray().put(new JSONObject().put("text", persona.buildSystemPrompt(memorySummary, screenContext)))))
                    .put("contents", contents)
                    .put("generationConfig", genCfg);

            String mName = (model == null || model.trim().isEmpty()) ? Config.DEFAULT_GEMINI_MODEL : model.trim();
            URL url = new URL("https://generativelanguage.googleapis.com/v1beta/models/" + mName + ":generateContent");
            HttpURLConnection conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setConnectTimeout(12000);
            conn.setReadTimeout(15000);
            conn.setRequestProperty("Content-Type", "application/json");
            conn.setRequestProperty("x-goog-api-key", apiKey.trim());
            try (OutputStream os = conn.getOutputStream()) {
                os.write(payload.toString().getBytes(StandardCharsets.UTF_8));
            }
            int code = conn.getResponseCode();
            if (code < 200 || code >= 300) {
                String errBody = readStream(conn.getErrorStream());
                conn.disconnect();
                return fail.put("ok", false).put("error", extractErrorMessage(errBody, code));
            }
            String body = readStream(conn.getInputStream());
            conn.disconnect();
            JSONObject resp = new JSONObject(body);
            JSONObject parsed = parsePayload(extractCandidateText(resp), persona.mood);
            parsed.put("provider", "gemini");
            parsed.put("model", mName);
            return parsed;
        } catch (Exception exc) {
            try { return fail.put("ok", false).put("error", "network_error: " + (exc.getMessage() == null ? "offline" : exc.getMessage())); }
            catch (Exception ignored) { return fail; }
        }
    }

    /** Lightweight live handshake test for Settings -> Test Connection button. */
    public static JSONObject testConnection(String apiKey, String model) {
        JSONObject out = new JSONObject();
        String mName = (model == null || model.trim().isEmpty()) ? Config.DEFAULT_GEMINI_MODEL : model.trim();
        try {
            if (apiKey == null || apiKey.trim().isEmpty()) {
                return out.put("ok", false).put("model", mName).put("error", "API key empty hai.");
            }
            JSONObject payload = new JSONObject()
                    .put("contents", new JSONArray().put(new JSONObject().put("role", "user")
                            .put("parts", new JSONArray().put(new JSONObject().put("text", "Reply with one word: OK")))))
                    .put("generationConfig", new JSONObject().put("maxOutputTokens", 64).put("temperature", 0.0));
            URL url = new URL("https://generativelanguage.googleapis.com/v1beta/models/" + mName + ":generateContent");
            HttpURLConnection conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setConnectTimeout(12000);
            conn.setReadTimeout(12000);
            conn.setRequestProperty("Content-Type", "application/json");
            conn.setRequestProperty("x-goog-api-key", apiKey.trim());
            try (OutputStream os = conn.getOutputStream()) {
                os.write(payload.toString().getBytes(StandardCharsets.UTF_8));
            }
            int code = conn.getResponseCode();
            if (code < 200 || code >= 300) {
                String errBody = readStream(conn.getErrorStream());
                conn.disconnect();
                return out.put("ok", false).put("model", mName).put("error", extractErrorMessage(errBody, code));
            }
            String body = readStream(conn.getInputStream());
            conn.disconnect();
            String reply = extractCandidateText(new JSONObject(body));
            return out.put("ok", true).put("model", mName).put("reply", reply.isEmpty() ? "OK" : reply);
        } catch (Exception exc) {
            try { return out.put("ok", false).put("model", mName).put("error", "network_error: " + (exc.getMessage() == null ? "offline" : exc.getMessage())); }
            catch (Exception ignored) { return out; }
        }
    }

    /** Call Groq Free Tier (OpenAI-compatible llama-3.3-70b-versatile). */
    public static JSONObject askGroq(String userText, Persona persona, String memorySummary,
                                     JSONArray recentTurns, String apiKey) {
        return askGroq(userText, persona, memorySummary, "", recentTurns, apiKey);
    }

    public static JSONObject askGroq(String userText, Persona persona, String memorySummary, String screenContext,
                                     JSONArray recentTurns, String apiKey) {
        JSONObject fail = new JSONObject();
        try {
            if (apiKey == null || apiKey.trim().isEmpty()) {
                return fail.put("ok", false).put("error", "missing_key");
            }
            JSONArray messages = new JSONArray();
            messages.put(new JSONObject().put("role", "system").put("content", persona.buildSystemPrompt(memorySummary, screenContext)));
            if (recentTurns != null) {
                for (int i = Math.max(0, recentTurns.length() - 10); i < recentTurns.length(); i++) {
                    JSONObject t = recentTurns.optJSONObject(i);
                    if (t == null) continue;
                    String role = "assistant".equals(t.optString("role")) ? "assistant" : "user";
                    messages.put(new JSONObject().put("role", role).put("content", t.optString("text")));
                }
            }
            messages.put(new JSONObject().put("role", "user").put("content", userText));

            JSONObject payload = new JSONObject()
                    .put("model", "llama-3.3-70b-versatile")
                    .put("messages", messages)
                    .put("temperature", 0.75)
                    .put("max_tokens", 500);

            HttpURLConnection conn = (HttpURLConnection) new URL("https://api.groq.com/openai/v1/chat/completions").openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setConnectTimeout(10000);
            conn.setReadTimeout(12000);
            conn.setRequestProperty("Content-Type", "application/json");
            conn.setRequestProperty("Authorization", "Bearer " + apiKey.trim());
            try (OutputStream os = conn.getOutputStream()) {
                os.write(payload.toString().getBytes(StandardCharsets.UTF_8));
            }
            int code = conn.getResponseCode();
            if (code < 200 || code >= 300) {
                String errBody = readStream(conn.getErrorStream());
                conn.disconnect();
                return fail.put("ok", false).put("error", extractErrorMessage(errBody, code));
            }
            String body = readStream(conn.getInputStream());
            conn.disconnect();
            JSONObject resp = new JSONObject(body);
            String raw = resp.getJSONArray("choices").getJSONObject(0).getJSONObject("message").getString("content");
            JSONObject parsed = parsePayload(raw, persona.mood);
            parsed.put("provider", "groq");
            return parsed;
        } catch (Exception exc) {
            try { return fail.put("ok", false).put("error", "network_error"); }
            catch (Exception ignored) { return fail; }
        }
    }

    /** Try Gemini first, auto-fallback to Groq free tier! */
    public static JSONObject askBest(String userText, Persona persona, String memorySummary,
                                     JSONArray recentTurns, String geminiKey, String geminiModel, String groqKey) {
        return askBest(userText, persona, memorySummary, "", recentTurns, geminiKey, geminiModel, groqKey);
    }

    public static JSONObject askBest(String userText, Persona persona, String memorySummary, String screenContext,
                                     JSONArray recentTurns, String geminiKey, String geminiModel, String groqKey) {
        String lastErr = "no_key";
        StringBuilder trace = new StringBuilder();
        if (geminiKey != null && !geminiKey.trim().isEmpty()) {
            JSONObject g = ask(userText, persona, memorySummary, screenContext, recentTurns, geminiKey, geminiModel);
            if (g.optBoolean("ok", false)) {
                trace.append("gemini:ok");
                try { g.put("provider_trace", trace.toString()); } catch (Exception ignored) {}
                return g;
            }
            lastErr = g.optString("error", lastErr);
            trace.append("gemini:").append(lastErr);
        }
        if (groqKey != null && !groqKey.trim().isEmpty()) {
            JSONObject q = askGroq(userText, persona, memorySummary, screenContext, recentTurns, groqKey);
            if (trace.length() > 0) trace.append(" -> ");
            if (q.optBoolean("ok", false)) {
                trace.append("groq:ok");
                try { q.put("provider_trace", trace.toString()); } catch (Exception ignored) {}
                return q;
            }
            lastErr = q.optString("error", lastErr);
            trace.append("groq:").append(lastErr);
        }
        JSONObject out = new JSONObject();
        try {
            out.put("ok", false).put("error", lastErr).put("provider_trace", trace.toString());
        } catch (Exception ignored) {}
        return out;
    }
}
