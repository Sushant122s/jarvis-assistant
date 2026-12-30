package com.jarvis.assistant;

import static org.junit.Assert.*;

import java.util.List;
import org.json.JSONObject;
import org.junit.Test;

public class TaskPlannerTest {
    @Test
    public void testSplitStepsPreservesSinglePlayPhrase() {
        List<String> multi = TaskPlanner.splitSteps(
                "Rahul ko WhatsApp par message bhejo hello aur uske baad YouTube par kesariya chalao");
        assertEquals(2, multi.size());
        assertTrue(multi.get(0).contains("WhatsApp"));
        assertTrue(multi.get(1).contains("YouTube"));

        List<String> single = TaskPlanner.splitSteps("open youtube and play kesariya");
        assertEquals(1, single.size());
    }

    @Test
    public void testWhatsAppExtractionHinglishAndEnglish() {
        JSONObject wa1 = TaskPlanner.extractWhatsAppMessage(
                "WhatsApp par mummy ko message bhejo ki main aa raha hoon");
        assertNotNull(wa1);
        assertEquals("mummy", wa1.optString("contact").toLowerCase());
        assertEquals("main aa raha hoon", wa1.optString("message").toLowerCase());

        JSONObject wa2 = TaskPlanner.extractWhatsAppMessage(
                "send whatsapp message to Aman saying meeting at 5");
        assertNotNull(wa2);
        assertEquals("Aman", wa2.optString("contact"));
        assertEquals("meeting at 5", wa2.optString("message"));
    }

    @Test
    public void testCallAndBrightnessExtraction() {
        JSONObject c = TaskPlanner.extractCallTarget("Papa ji ko phone lagao");
        assertNotNull(c);
        assertEquals("Papa ji", c.optString("contact"));
        assertNull(TaskPlanner.extractCallTarget("phone lagao"));

        JSONObject brDown = TaskPlanner.extractBrightnessCmd("phone ki brightness kam kar do");
        assertNotNull(brDown);
        assertEquals(-20, brDown.optInt("delta"));

        JSONObject brLvl = TaskPlanner.extractBrightnessCmd("brightness 40");
        assertNotNull(brLvl);
        assertEquals(40, brLvl.optInt("level"));
    }

    @Test
    public void testClarificationsForMissingSlots() {
        assertNotNull(TaskPlanner.detectClarification("phone lagao"));
        assertNotNull(TaskPlanner.detectClarification("whatsapp par message bhejo"));
        assertNotNull(TaskPlanner.detectClarification("mummy ko whatsapp par message bhejo"));
        assertNotNull(TaskPlanner.detectClarification("gaana chalao"));
        assertNotNull(TaskPlanner.detectClarification("alarm lagao"));
        assertNull(TaskPlanner.detectClarification("Papa ji ko phone lagao"));
    }

    @Test
    public void testBuildMultiStepPlanWithConfirmationGate() {
        Persona p = Persona.build("unknown", "", "normal", "");
        TaskPlanner.Plan plan = TaskPlanner.buildPlan(
                "Rahul ko WhatsApp par message bhejo hello aur uske baad YouTube par kesariya chalao",
                "normal",
                p);
        assertTrue(plan.multiStep);
        assertTrue(plan.requiresConfirm);
        assertFalse(plan.needsClarification);
        assertEquals(2, plan.steps.size());
        assertEquals("open_whatsapp", plan.steps.get(0).actionName);
        assertTrue(plan.steps.get(0).requiresConfirm);
        assertEquals("awaiting_confirmation", plan.steps.get(0).status);
        assertEquals("youtube_play", plan.steps.get(1).actionName);
        assertFalse(plan.steps.get(1).requiresConfirm);
    }
}
