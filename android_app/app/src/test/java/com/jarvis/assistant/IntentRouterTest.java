package com.jarvis.assistant;

import static org.junit.Assert.*;
import org.junit.Test;

public class IntentRouterTest {
    private final Persona boy = Persona.build("boy", "", "normal");

    @Test
    public void emptyInputSafe() {
        IntentRouter.Route r = IntentRouter.route("   ", "normal", "phone", boy);
        assertTrue(r.empty);
        assertFalse(r.needsLlm);
        assertNull(r.actionName);
    }

    @Test
    public void phoneTorchAndAppCommands() {
        IntentRouter.Route tOn = IntentRouter.route("torch on karo", "normal", "phone", boy);
        assertEquals("torch", tOn.actionName);
        assertTrue(tOn.actionArgs.optBoolean("on"));

        IntentRouter.Route tOff = IntentRouter.route("torch band karo", "normal", "phone", boy);
        assertEquals("torch", tOff.actionName);
        assertFalse(tOff.actionArgs.optBoolean("on"));

        IntentRouter.Route wa = IntentRouter.route("whatsapp kholo", "normal", "phone", boy);
        assertEquals("open_app", wa.actionName);
        assertEquals("whatsapp", wa.actionArgs.optString("app"));
    }

    @Test
    public void laptopAutoRoutingWorks() {
        IntentRouter.Route r = IntentRouter.route("laptop par chrome kholo", "normal", "phone", boy);
        assertEquals("laptop", r.target);
        assertEquals("remote_laptop_chat", r.actionName);
    }

    @Test
    public void moodSwitchesAndMixIntent() {
        IntentRouter.Route roast = IntentRouter.route("roast mode on", "normal", "phone", boy);
        assertEquals("roast", roast.mood);
        assertTrue(roast.moodChanged);

        IntentRouter.Route mix = IntentRouter.route("dimaag kharab hai, ek gaana baja de", "normal", "phone", boy);
        assertEquals("mix", mix.intent);
        assertEquals("serious", mix.mood);
        assertEquals("web_search", mix.actionName);
    }

    @Test
    public void callRoutesToConfirmGatedMakeCall() {
        IntentRouter.Route r = IntentRouter.route("call 9876543210", "normal", "phone", boy);
        assertEquals("make_call", r.actionName);
        assertEquals("9876543210", r.actionArgs.optString("number"));
    }
}
