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

    @Test
    public void normalizeTranscriptFixesSplitBrandsAndFillers() {
        assertEquals("youtube kholo", SpeechController.normalizeTranscript("Hey Jarvis you tube kholo"));
        assertEquals("whatsapp open", SpeechController.normalizeTranscript("ok friday whats app open"));
        assertEquals("torch jalao", SpeechController.normalizeTranscript("bhai torch light jalao"));
        assertEquals("awaaz badhao", SpeechController.normalizeTranscript("awaj badhao"));
        assertEquals("alarm 7 baje", SpeechController.normalizeTranscript("alram 7 baje"));
        assertEquals("", SpeechController.normalizeTranscript("   "));
    }

    @Test
    public void scoreVoicePrefersHighQualityNeuralIndianVoice() {
        int neuralHi = SpeechController.scoreVoice("hi-in-x-hia-network", "hi", "IN", true, 400, "hi", true);
        int lowHi = SpeechController.scoreVoice("hi-in-x-hid-local", "hi", "IN", false, 100, "hi", false);
        int usFallback = SpeechController.scoreVoice("en-us-x-sfg-local", "en", "US", false, 200, "hi", true);
        assertTrue(neuralHi > lowHi);
        assertTrue(lowHi > usFallback);
        assertEquals(-1, SpeechController.scoreVoice("fr-fr-local", "fr", "FR", false, 400, "hi", true));
    }

    @Test
    public void cleanForSpeechReplacesUrlsCleanly() {
        String out = SpeechController.cleanForSpeech("Check https://example.com/test now & enjoy!");
        assertTrue(out.contains("link"));
        assertTrue(out.contains("and"));
        assertFalse(out.contains("https://"));
    }
}
