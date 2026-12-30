package com.jarvis.assistant;

import static org.junit.Assert.*;
import org.junit.Test;

public class SpeechControllerTest {
    @Test
    public void cleanForSpeechNormalizesAcronymsSymbolsAndEmojis() {
        String out = SpeechController.cleanForSpeech("F.R.I.D.A.Y. ⚡ J.A.R.V.I.S. 32°C · ₹500 · $10 · 85% — ready!");
        assertTrue(out.contains("Friday"));
        assertTrue(out.contains("Jarvis"));
        assertTrue(out.contains("degree celsius"));
        assertTrue(out.contains("rupaye"));
        assertTrue(out.contains("dollars"));
        assertTrue(out.contains("percent"));
        assertFalse(out.contains("⚡"));
        assertFalse(out.contains("°C"));
        assertFalse(out.contains("₹"));
    }

    @Test
    public void cleanForSpeechPreservesDevanagariAndHandlesBlank() {
        String hi = SpeechController.cleanForSpeech("नमस्ते भाई, सब ठीक है!");
        assertTrue(hi.contains("नमस्ते"));
        assertTrue(hi.contains("भाई"));
        assertEquals("", SpeechController.cleanForSpeech("   "));
        assertEquals("", SpeechController.cleanForSpeech(null));
    }

    @Test
    public void detectsHindiHinglishVsPureEnglish() {
        assertTrue(SpeechController.isHindiOrHinglish("नमस्ते दोस्त"));
        assertTrue(SpeechController.isHindiOrHinglish("aaj mausam kaisa hai"));
        assertFalse(SpeechController.isHindiOrHinglish("CPU utilization is steady at 24 percent."));
        assertFalse(SpeechController.isHindiOrHinglish(""));
    }
}
