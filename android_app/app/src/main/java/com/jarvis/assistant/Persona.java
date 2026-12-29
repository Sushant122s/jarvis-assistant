package com.jarvis.assistant;

import org.json.JSONException;
import org.json.JSONObject;

public final class Persona {
    public final String userGender;
    public final String assistantName;
    public final String personaGender;
    public final String honorific;
    public final String mood;
    public final String moodLabel;
    public final String accentColor;
    public final float ttsRate;
    public final float ttsPitch;

    private Persona(String userGender, String assistantName, String personaGender,
                    String honorific, String mood, String moodLabel,
                    String accentColor, float ttsRate, float ttsPitch) {
        this.userGender = userGender;
        this.assistantName = assistantName;
        this.personaGender = personaGender;
        this.honorific = honorific;
        this.mood = mood;
        this.moodLabel = moodLabel;
        this.accentColor = accentColor;
        this.ttsRate = ttsRate;
        this.ttsPitch = ttsPitch;
    }

    public static Persona build(String userGenderRaw, String customName, String moodRaw) {
        String g = "girl".equalsIgnoreCase(userGenderRaw) || "female".equalsIgnoreCase(userGenderRaw)
                ? "girl" : "boy";
        String m = Config.MOOD_COLORS.containsKey(moodRaw) ? moodRaw : "normal";
        String cleanCustom = customName == null ? "" : customName.trim();
        if (cleanCustom.length() > 32) cleanCustom = cleanCustom.substring(0, 32);

        String name;
        String pGender;
        String honorific;
        if ("boy".equals(g)) {
            name = cleanCustom.isEmpty() ? "F.R.I.D.A.Y." : cleanCustom;
            pGender = "female";
            honorific = "Boss";
        } else {
            name = cleanCustom.isEmpty() ? "J.A.R.V.I.S." : cleanCustom;
            pGender = "male";
            honorific = "Ma'am";
        }

        String label;
        float rate;
        float pitch;
        switch (m) {
            case "funny": label = "Funny"; rate = 1.10f; pitch = 1.06f; break;
            case "roast": label = "Roast"; rate = 1.14f; pitch = 0.96f; break;
            case "serious": label = "Serious"; rate = 0.94f; pitch = 0.95f; break;
            default: label = "Normal"; rate = 1.02f; pitch = 1.0f; break;
        }
        String color = Config.MOOD_COLORS.get(m);
        return new Persona(g, name, pGender, honorific, m, label, color, rate, pitch);
    }

    public JSONObject toJson() {
        JSONObject o = new JSONObject();
        try {
            o.put("user_gender", userGender);
            o.put("assistant_name", assistantName);
            o.put("persona_gender", personaGender);
            o.put("honorific", honorific);
            o.put("mood", mood);
            o.put("mood_label", moodLabel);
            o.put("accent_color", accentColor);
        } catch (JSONException ignored) {}
        return o;
    }

    public String buildSystemPrompt(String memorySummary) {
        return "You are " + assistantName + ", an ultra-sharp Iron Man-style mobile AI assistant "
                + "with a " + personaGender + " persona. Always address the user naturally as '" + honorific + "'. "
                + "Match Hinglish/Hindi/English naturally. Current mood: " + mood + ". "
                + "Keep task confirmations crisp (1-2 lines). If asked to joke or roast, keep it witty and friendly.\n"
                + "MEMORY:\n" + (memorySummary == null || memorySummary.isEmpty() ? "None yet." : memorySummary) + "\n"
                + "ALLOWED ACTIONS: torch, open_app, volume_change, volume_mute, system_stats, set_alarm, set_timer, "
                + "dial_number, make_call, open_sms, open_whatsapp, add_note, list_notes, add_todo, list_todos, "
                + "web_search, open_url, get_weather, get_news, open_settings, switch_persona, set_mood, stop_speaking, memory_wipe.\n"
                + "Respond ONLY with valid JSON: "
                + "{\"intent\":\"task|chat|mix\",\"mood\":\"normal|funny|roast|serious\","
                + "\"reply\":\"short natural reply\",\"action\":null|{\"name\":\"<allowed>\",\"args\":{}},"
                + "\"memory_updates\":[{\"key\":\"k\",\"value\":\"v\"}]}";
    }
}
