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
        assertEquals("youtube_play", mix.actionName);
    }

    @Test
    public void dynamicAppOpenAndDeepInAppActions() {
        IntentRouter.Route swiggy = IntentRouter.route("swiggy kholo", "normal", "phone", boy);
        assertEquals("open_app", swiggy.actionName);
        assertEquals("swiggy", swiggy.actionArgs.optString("app").toLowerCase());

        IntentRouter.Route wa = IntentRouter.route("whatsapp par hello bhai bhejo", "normal", "phone", boy);
        assertEquals("open_whatsapp", wa.actionName);
        assertTrue(wa.actionArgs.optString("text").toLowerCase().contains("hello"));

        IntentRouter.Route maps = IntentRouter.route("maps par taj mahal dikhao", "normal", "phone", boy);
        assertEquals("maps_search", maps.actionName);
        assertTrue(maps.actionArgs.optString("query").toLowerCase().contains("taj mahal"));
    }

    @Test
    public void chatEngineNeverNagsAboutGeminiAndSupportsMoods() {
        IntentRouter.Route hi = IntentRouter.route("hello", "funny", "phone", boy);
        assertFalse(hi.localReply.toLowerCase().contains("gemini"));

        IntentRouter.Route roast = IntentRouter.route("mujhe roast kar", "normal", "phone", boy);
        assertEquals("roast", roast.mood);
        assertFalse(roast.localReply.toLowerCase().contains("gemini"));
    }

    @Test
    public void v1ActionsRouteCorrectly() {
        assertEquals("read_notifications", IntentRouter.route("notifications padho", "normal", "phone", boy).actionName);
        assertEquals("read_screen", IntentRouter.route("screen read", "normal", "phone", boy).actionName);
        assertEquals("nav_global", IntentRouter.route("back jao", "normal", "phone", boy).actionName);
        assertEquals("crypto_price", IntentRouter.route("bitcoin price", "normal", "phone", boy).actionName);
        assertEquals("translate", IntentRouter.route("translate hello to hindi", "normal", "phone", boy).actionName);
        assertEquals("clipboard_get", IntentRouter.route("clipboard", "normal", "phone", boy).actionName);
        assertEquals("take_screenshot", IntentRouter.route("screenshot lo", "normal", "phone", boy).actionName);
    }

    @Test
    public void callRoutesToConfirmGatedMakeCall() {
        IntentRouter.Route r = IntentRouter.route("call 9876543210", "normal", "phone", boy);
        assertEquals("make_call", r.actionName);
        assertEquals("9876543210", r.actionArgs.optString("number"));
    }

    @Test
    public void v12HinglishAppsInAppAndNaturalChat() {
        IntentRouter.Route insta = IntentRouter.route("bhai insta khol do", "normal", "phone", boy);
        assertEquals("open_app", insta.actionName);
        assertEquals("insta", insta.actionArgs.optString("app").toLowerCase());

        IntentRouter.Route zomato = IntentRouter.route("zomato chala do", "normal", "phone", boy);
        assertEquals("open_app", zomato.actionName);
        assertEquals("zomato", zomato.actionArgs.optString("app").toLowerCase());

        IntentRouter.Route ff = IntentRouter.route("free fire on karo", "normal", "phone", boy);
        assertEquals("open_app", ff.actionName);
        assertTrue(ff.actionArgs.optString("app").toLowerCase().contains("free fire"));

        IntentRouter.Route down = IntentRouter.route("scroll down", "normal", "phone", boy);
        assertEquals("scroll_screen", down.actionName);
        assertEquals("down", down.actionArgs.optString("direction"));

        IntentRouter.Route type = IntentRouter.route("type hello bhai", "normal", "phone", boy);
        assertEquals("type_text", type.actionName);
        assertEquals("hello bhai", type.actionArgs.optString("text"));

        IntentRouter.Route tap = IntentRouter.route("send dabao", "normal", "phone", boy);
        assertEquals("tap_text", tap.actionName);
        assertEquals("send", tap.actionArgs.optString("label").toLowerCase());

        IntentRouter.Route apps = IntentRouter.route("kitne apps hain", "normal", "phone", boy);
        assertEquals("list_apps", apps.actionName);

        IntentRouter.Route food = IntentRouter.route("khana kya khau", "normal", "phone", boy);
        assertNotNull(food.localReply);
        assertFalse(food.localReply.trim().isEmpty());

        IntentRouter.Route study = IntentRouter.route("padhai me mann nahi lag raha", "normal", "phone", boy);
        assertNotNull(study.localReply);
        assertFalse(study.localReply.trim().isEmpty());
    }

    @Test
    public void v13FeaturesRouteCorrectly() {
        assertEquals("scan_qr", IntentRouter.route("scan qr", "normal", "phone", boy).actionName);
        assertEquals("read_sms", IntentRouter.route("sms padho", "normal", "phone", boy).actionName);
        assertEquals("calendar_list", IntentRouter.route("calendar events batao", "normal", "phone", boy).actionName);
        IntentRouter.Route addCal = IntentRouter.route("calendar event add dentist", "normal", "phone", boy);
        assertEquals("calendar_add", addCal.actionName);
        assertTrue(addCal.actionArgs.optString("title").toLowerCase().contains("dentist"));
        IntentRouter.Route findF = IntentRouter.route("find file invoice", "normal", "phone", boy);
        assertEquals("search_files", findF.actionName);
        assertTrue(findF.actionArgs.optString("query").toLowerCase().contains("invoice"));
    }

    @Test
    public void v2YoutubePlayAndNeutralGender() {
        IntentRouter.Route yt = IntentRouter.route("open youtube and play kesariya", "normal", "phone", boy);
        assertEquals("youtube_play", yt.actionName);
        assertTrue(yt.actionArgs.optString("query").toLowerCase().contains("kesariya"));

        Persona neutral = Persona.build("unknown", "", "normal", "Alex");
        IntentRouter.Route stop = IntentRouter.route("stop", "normal", "phone", neutral);
        assertEquals("Alex", neutral.honorific);
        assertFalse(stop.localReply.toLowerCase().contains("boss"));
        assertFalse(stop.localReply.toLowerCase().contains("ma'am"));
        assertFalse(stop.localReply.toLowerCase().contains("sir"));
    }

    @Test
    public void v21MultiStepInAppActions() {
        IntentRouter.Route ig = IntentRouter.route("instagram kholo aur virat search karo", "normal", "phone", boy);
        assertEquals("open_app_and_do", ig.actionName);
        assertEquals("instagram", ig.actionArgs.optString("app").toLowerCase());
        assertEquals("search", ig.actionArgs.optString("step"));
        assertTrue(ig.actionArgs.optString("value").toLowerCase().contains("virat"));

        IntentRouter.Route scr = IntentRouter.route("amazon kholo aur neeche scroll karo", "normal", "phone", boy);
        assertEquals("open_app_and_do", scr.actionName);
        assertEquals("scroll", scr.actionArgs.optString("step"));

        IntentRouter.Route inApp = IntentRouter.route("search shoes", "normal", "phone", boy);
        assertEquals("search_in_app", inApp.actionName);
        assertEquals("shoes", inApp.actionArgs.optString("query").toLowerCase());
    }

    @Test
    public void p4DevanagariVoiceCommandsRouteCleanly() {
        IntentRouter.Route yt = IntentRouter.route("youtube खोलो", "normal", "phone", boy);
        assertEquals("open_app", yt.actionName);
        assertEquals("youtube", yt.actionArgs.optString("app").toLowerCase());

        IntentRouter.Route ig = IntentRouter.route("instagram खोल दो", "normal", "phone", boy);
        assertEquals("open_app", ig.actionName);
        assertEquals("instagram", ig.actionArgs.optString("app").toLowerCase());
    }

    @Test
    public void p5DeviceInfoMediaAndShareRouteCleanly() {
        assertEquals("device_info", IntentRouter.route("phone info batao", "normal", "phone", boy).actionName);
        assertEquals("device_info", IntentRouter.route("android version", "normal", "phone", boy).actionName);

        IntentRouter.Route next = IntentRouter.route("next song", "normal", "phone", boy);
        assertEquals("media_control", next.actionName);
        assertEquals("next", next.actionArgs.optString("command"));

        IntentRouter.Route prev = IntentRouter.route("pichla gaana", "normal", "phone", boy);
        assertEquals("media_control", prev.actionName);
        assertEquals("previous", prev.actionArgs.optString("command"));

        IntentRouter.Route pause = IntentRouter.route("pause", "normal", "phone", boy);
        assertEquals("media_control", pause.actionName);
        assertEquals("pause", pause.actionArgs.optString("command"));

        IntentRouter.Route share = IntentRouter.route("share hello from jarvis", "normal", "phone", boy);
        assertEquals("share_text", share.actionName);
        assertEquals("hello from jarvis", share.actionArgs.optString("text"));
    }

    @Test
    public void phaseEPriorityAppInteractionsRouteCleanly() {
        IntentRouter.Route sp = IntentRouter.route("spotify par arijit singh play karo", "normal", "phone", boy);
        assertEquals("spotify_play", sp.actionName);
        assertTrue(sp.actionArgs.optString("query").toLowerCase().contains("arijit"));

        IntentRouter.Route em = IntentRouter.route("email bhejo test@example.com hello boss", "normal", "phone", boy);
        assertEquals("compose_email", em.actionName);
        assertEquals("test@example.com", em.actionArgs.optString("to"));
        assertTrue(em.actionArgs.optString("body").toLowerCase().contains("hello"));

        IntentRouter.Route tg = IntentRouter.route("telegram par hello dost bhejo", "normal", "phone", boy);
        assertEquals("open_telegram", tg.actionName);
        assertTrue(tg.actionArgs.optString("text").toLowerCase().contains("hello"));

        IntentRouter.Route gal = IntentRouter.route("gallery kholo", "normal", "phone", boy);
        assertEquals("open_gallery", gal.actionName);

        IntentRouter.Route ig = IntentRouter.route("instagram par @virat.kohli", "normal", "phone", boy);
        assertEquals("open_instagram_profile", ig.actionName);
        assertEquals("virat.kohli", ig.actionArgs.optString("handle"));
    }

    @Test
    public void missionSpeakerphoneRoutesCleanly() {
        IntentRouter.Route spOn = IntentRouter.route("speakerphone on", "normal", "phone", boy);
        assertEquals("speakerphone", spOn.actionName);
        assertTrue(spOn.actionArgs.optBoolean("on"));

        IntentRouter.Route spOff = IntentRouter.route("speaker band karo", "normal", "phone", boy);
        assertEquals("speakerphone", spOff.actionName);
        assertFalse(spOff.actionArgs.optBoolean("on"));
    }

    @Test
    public void v28NaturalVoiceCommandsMatchAccurately() {
        IntentRouter.Route yt = IntentRouter.route("Hey Jarvis you tube par kesariya play karo", "normal", "phone", boy);
        assertEquals("youtube_play", yt.actionName);
        assertTrue(yt.actionArgs.optString("query").toLowerCase().contains("kesariya"));

        IntentRouter.Route tOn = IntentRouter.route("torch light jalao", "normal", "phone", boy);
        assertEquals("torch", tOn.actionName);
        assertTrue(tOn.actionArgs.optBoolean("on"));

        IntentRouter.Route tOff = IntentRouter.route("light band karo", "normal", "phone", boy);
        assertEquals("torch", tOff.actionName);
        assertFalse(tOff.actionArgs.optBoolean("on"));

        IntentRouter.Route br = IntentRouter.route("brightness 50", "normal", "phone", boy);
        assertEquals("set_brightness", br.actionName);
        assertEquals(50, br.actionArgs.optInt("level"));

        IntentRouter.Route brFull = IntentRouter.route("brightness full", "normal", "phone", boy);
        assertEquals("set_brightness", brFull.actionName);
        assertEquals(100, brFull.actionArgs.optInt("level"));

        IntentRouter.Route vol = IntentRouter.route("awaj badhao", "normal", "phone", boy);
        assertEquals("volume_change", vol.actionName);

        IntentRouter.Route nxt = IntentRouter.route("gaana badlo", "normal", "phone", boy);
        assertEquals("media_control", nxt.actionName);
        assertEquals("next", nxt.actionArgs.optString("command"));

        IntentRouter.Route stopM = IntentRouter.route("music band karo", "normal", "phone", boy);
        assertEquals("media_control", stopM.actionName);
        assertEquals("pause", stopM.actionArgs.optString("command"));

        IntentRouter.Route alm = IntentRouter.route("shaam 6 baje alarm", "normal", "phone", boy);
        assertEquals("set_alarm", alm.actionName);
        assertEquals(18, alm.actionArgs.optInt("hour"));
    }
}
