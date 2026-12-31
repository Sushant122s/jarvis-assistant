package com.jarvis.assistant;

import static org.junit.Assert.*;
import org.junit.Test;

public class PhoneActionsTest {
    @Test
    public void allowlistIncludesPhase5ActionsAndBlocksShell() {
        assertTrue(PhoneActions.isAllowed("device_info"));
        assertTrue(PhoneActions.isAllowed("media_control"));
        assertTrue(PhoneActions.isAllowed("speakerphone"));
        assertTrue(PhoneActions.isAllowed("set_brightness"));
        assertTrue(PhoneActions.isAllowed("spotify_play"));
        assertTrue(PhoneActions.isAllowed("compose_email"));
        assertTrue(PhoneActions.isAllowed("open_telegram"));
        assertTrue(PhoneActions.isAllowed("open_gallery"));
        assertTrue(PhoneActions.isAllowed("open_instagram_profile"));
        assertTrue(PhoneActions.isAllowed("share_text"));
        assertTrue(PhoneActions.isAllowed("open_app_and_do"));
        assertTrue(PhoneActions.isAllowed("search_in_app"));
        assertFalse(PhoneActions.isAllowed("shell_exec"));
        assertFalse(PhoneActions.isAllowed("rm_rf"));
        assertFalse(PhoneActions.isAllowed(null));
    }

    @Test
    public void phaseESanitizersAndSpotifyUrlWork() {
        assertEquals("virat.kohli", PhoneActions.sanitizeHandle("@@virat.kohli! "));
        assertEquals("", PhoneActions.sanitizeHandle("   "));
        assertEquals(30, PhoneActions.sanitizeHandle("abcdefghijklmnopqrstuvwxyz1234567890").length());
        assertEquals("https://open.spotify.com/search/arijit%20singh", PhoneActions.buildSpotifySearchUrl("arijit singh"));
        assertEquals("https://open.spotify.com/search/trending", PhoneActions.buildSpotifySearchUrl(""));
    }

    @Test
    public void computeBrightnessValueClampsLevelAndDelta() {
        assertEquals(102, PhoneActions.computeBrightnessValue(128, 40, null));
        assertEquals(10, PhoneActions.computeBrightnessValue(128, 0, null));
        assertEquals(255, PhoneActions.computeBrightnessValue(128, 150, null));
        assertEquals(179, PhoneActions.computeBrightnessValue(128, null, 20));
        assertEquals(10, PhoneActions.computeBrightnessValue(20, null, -50));
    }

    @Test
    public void formatContactChoicesHandlesZeroOneAndMultiple() {
        assertTrue(PhoneActions.formatContactChoices("Rahul", java.util.Collections.emptyList()).contains("nahi mila"));
        assertEquals("Rahul (999)", PhoneActions.formatContactChoices("Rahul", java.util.Collections.singletonList("Rahul (999)")));
        String multi = PhoneActions.formatContactChoices("Rahul", java.util.Arrays.asList("Rahul A (111)", "Rahul B (222)"));
        assertTrue(multi.contains("2 contacts"));
        assertTrue(multi.contains("1. Rahul A"));
        assertTrue(multi.contains("2. Rahul B"));
    }

    @Test
    public void scoreAppMatchHandlesAliasesSpacelessAndPackages() {
        assertEquals(100, PhoneActions.scoreAppMatch("Instagram", "com.instagram.android", "insta"));
        assertEquals(100, PhoneActions.scoreAppMatch("WhatsApp", "com.whatsapp", "wp"));
        assertEquals(100, PhoneActions.scoreAppMatch("Free Fire MAX", "com.dts.freefiremax", "freefiremax"));
        assertEquals(85, PhoneActions.scoreAppMatch("Google Pay", "com.google.android.apps.nbu.paisa.user", "google"));
        assertEquals(70, PhoneActions.scoreAppMatch("My Swiggy Instamart", "in.swiggy.android", "swiggy"));
        assertEquals(55, PhoneActions.scoreAppMatch("BGMI", "com.pubg.imobile", "imobile"));
        assertEquals(0, PhoneActions.scoreAppMatch("Calculator", "com.android.calculator", "spotify"));
        assertEquals(0, PhoneActions.scoreAppMatch("Calculator", "com.android.calculator", "   "));
    }
}
