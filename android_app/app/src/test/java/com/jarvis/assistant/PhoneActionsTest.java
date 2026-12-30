package com.jarvis.assistant;

import static org.junit.Assert.*;
import org.junit.Test;

public class PhoneActionsTest {
    @Test
    public void allowlistIncludesPhase5ActionsAndBlocksShell() {
        assertTrue(PhoneActions.isAllowed("device_info"));
        assertTrue(PhoneActions.isAllowed("media_control"));
        assertTrue(PhoneActions.isAllowed("share_text"));
        assertTrue(PhoneActions.isAllowed("open_app_and_do"));
        assertTrue(PhoneActions.isAllowed("search_in_app"));
        assertFalse(PhoneActions.isAllowed("shell_exec"));
        assertFalse(PhoneActions.isAllowed("rm_rf"));
        assertFalse(PhoneActions.isAllowed(null));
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
