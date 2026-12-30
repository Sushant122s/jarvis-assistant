package com.jarvis.assistant;

import java.io.BufferedReader;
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

    public static JSONObject parsePayload(String rawText, String defaultMood) {
        JSONObject out = new JSONObject();
        String text = rawText == null ? "" : rawText.trim();
        Matcher m = FENCE.matcher(text);
        String candidate = m.find() ? m.group(1).trim() : text;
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
                out.put("reply", text.length() > 500 ? text.substring(0, 500) : text);
                out.put("action", JSONObject.NULL);
                out.put("memory_updates", new JSONArray());
            } catch (Exception ignored2) {}
        }
        return out;
    }

    public static JSONObject ask(String userText, Persona persona, String memorySummary,
                                 JSONArray recentTurns, String apiKey, String model) {
        JSONObject fail = new JSONObject();
        try {
            if (apiKey == null || apiKey.trim().isEmpty()) {
                return fail.put("ok", false).put("error", "missing_key");
            }
            JSONArray contents = new JSONArray();
            if (recentTurns != null) {
                for (int i = Math.max(0, recentTurns.length() - 8); i < recentTurns.length(); i++) {
                    JSONObject t = recentTurns.optJSONObject(i);
                    if (t == null) continue;
                    String role = "assistant".equals(t.optString("role")) ? "model" : "user";
                    contents.put(new JSONObject().put("role", role)
                            .put("parts", new JSONArray().put(new JSONObject().put("text", t.optString("text")))));
                }
            }
            contents.put(new JSONObject().put("role", "user")
                    .put("parts", new JSONArray().put(new JSONObject().put("text", userText))));

            JSONObject payload = new JSONObject()
                    .put("system_instruction", new JSONObject().put("parts",
                            new JSONArray().put(new JSONObject().put("text", persona.buildSystemPrompt(memorySummary)))))
                    .put("contents", contents)
                    .put("generationConfig", new JSONObject()
                            .put("temperature", 0.75)
                            .put("maxOutputTokens", 320)
                            .put("responseMimeType", "application/json"));

            String mName = (model == null || model.trim().isEmpty()) ? "gemini-2.5-flash" : model.trim();
            URL url = new URL("https://generativelanguage.googleapis.com/v1beta/models/"
                    + mName + ":generateContent?key=" + apiKey.trim());
            HttpURLConnection conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setConnectTimeout(8000);
            conn.setReadTimeout(8000);
            conn.setRequestProperty("Content-Type", "application/json");
            try (OutputStream os = conn.getOutputStream()) {
                os.write(payload.toString().getBytes(StandardCharsets.UTF_8));
            }
            int code = conn.getResponseCode();
            if (code == 429) return fail.put("ok", false).put("error", "rate_limited");
            if (code == 401 || code == 403) return fail.put("ok", false).put("error", "invalid_key");
            if (code < 200 || code >= 300) return fail.put("ok", false).put("error", "http_" + code);

            StringBuilder sb = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = br.readLine()) != null) sb.append(line);
            }
            conn.disconnect();
            JSONObject resp = new JSONObject(sb.toString());
            String raw = resp.getJSONArray("candidates").getJSONObject(0)
                    .getJSONObject("content").getJSONArray("parts").getJSONObject(0).getString("text");
            return parsePayload(raw, persona.mood);
        } catch (Exception exc) {
            try { return fail.put("ok", false).put("error", "network_error"); }
            catch (Exception ignored) { return fail; }
        }
    }

    /** Call Groq Free Tier (OpenAI-compatible llama-3.3-70b-versatile — blazing fast Hinglish!). */
    public static JSONObject askGroq(String userText, Persona persona, String memorySummary,
                                     JSONArray recentTurns, String apiKey) {
        JSONObject fail = new JSONObject();
        try {
            if (apiKey == null || apiKey.trim().isEmpty()) {
                return fail.put("ok", false).put("error", "missing_key");
            }
            JSONArray messages = new JSONArray();
            messages.put(new JSONObject().put("role", "system").put("content", persona.buildSystemPrompt(memorySummary)));
            if (recentTurns != null) {
                for (int i = Math.max(0, recentTurns.length() - 8); i < recentTurns.length(); i++) {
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
                    .put("max_tokens", 320);

            HttpURLConnection conn = (HttpURLConnection) new URL("https://api.groq.com/openai/v1/chat/completions").openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setConnectTimeout(8000);
            conn.setReadTimeout(8000);
            conn.setRequestProperty("Content-Type", "application/json");
            conn.setRequestProperty("Authorization", "Bearer " + apiKey.trim());
            try (OutputStream os = conn.getOutputStream()) {
                os.write(payload.toString().getBytes(StandardCharsets.UTF_8));
            }
            int code = conn.getResponseCode();
            if (code == 429) return fail.put("ok", false).put("error", "rate_limited");
            if (code == 401 || code == 403) return fail.put("ok", false).put("error", "invalid_key");
            if (code < 200 || code >= 300) return fail.put("ok", false).put("error", "http_" + code);

            StringBuilder sb = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = br.readLine()) != null) sb.append(line);
            }
            conn.disconnect();
            JSONObject resp = new JSONObject(sb.toString());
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
        if (geminiKey != null && !geminiKey.trim().isEmpty()) {
            JSONObject g = ask(userText, persona, memorySummary, recentTurns, geminiKey, geminiModel);
            if (g.optBoolean("ok", false)) return g;
        }
        if (groqKey != null && !groqKey.trim().isEmpty()) {
            return askGroq(userText, persona, memorySummary, recentTurns, groqKey);
        }
        JSONObject out = new JSONObject();
        try { out.put("ok", false).put("error", "no_key"); } catch (Exception ignored) {}
        return out;
    }
}
