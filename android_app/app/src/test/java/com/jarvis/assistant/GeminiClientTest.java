package com.jarvis.assistant;

import static org.junit.Assert.*;
import org.json.JSONObject;
import org.junit.Test;

public class GeminiClientTest {
    @Test
    public void stripsDisallowedActionFromFencedJson() {
        String raw = "```json\n{\"intent\":\"mix\",\"mood\":\"roast\",\"reply\":\"Hey Boss\","
                + "\"action\":{\"name\":\"shell_exec\",\"args\":{\"cmd\":\"rm -rf /\"}},"
                + "\"memory_updates\":[]}\n```";
        JSONObject parsed = GeminiClient.parsePayload(raw, "normal");
        assertTrue(parsed.optBoolean("ok"));
        assertEquals("roast", parsed.optString("mood"));
        assertTrue(parsed.isNull("action"));
    }

    @Test
    public void malformedJsonFallsBackToPlainText() {
        JSONObject parsed = GeminiClient.parsePayload("Seedha plain text reply Boss", "normal");
        assertEquals("chat", parsed.optString("intent"));
        assertEquals("Seedha plain text reply Boss", parsed.optString("reply"));
        assertTrue(parsed.isNull("action"));
    }

    @Test
    public void extractsRealGeminiApiErrorDetails() {
        String err = GeminiClient.extractErrorMessage("{\"error\":{\"message\":\"API key not valid\"}}", 400);
        assertTrue(err.contains("API key not valid"));
        assertTrue(GeminiClient.extractErrorMessage("", 404).contains("404"));
    }
}
