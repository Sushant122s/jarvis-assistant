package com.jarvis.assistant;

import java.util.Arrays;
import java.util.Calendar;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONException;
import org.json.JSONObject;

public final class IntentRouter {
    public static final class Route {
        public final boolean empty;
        public final String intent;
        public final String mood;
        public final boolean moodChanged;
        public final String target; // "phone" | "laptop"
        public final String actionName;
        public final JSONObject actionArgs;
        public final String localReply;
        public final boolean needsLlm;

        public Route(boolean empty, String intent, String mood, boolean moodChanged, String target,
                     String actionName, JSONObject actionArgs, String localReply, boolean needsLlm) {
            this.empty = empty;
            this.intent = intent;
            this.mood = mood;
            this.moodChanged = moodChanged;
            this.target = target;
            this.actionName = actionName;
            this.actionArgs = actionArgs == null ? new JSONObject() : actionArgs;
            this.localReply = localReply;
            this.needsLlm = needsLlm;
        }
    }

    private static final Set<String> STOP_WORDS = new HashSet<>(Arrays.asList(
            "stop", "chup", "ruko", "bas", "quiet", "silence", "shut up"));

    private static final Pattern LAPTOP_HINT = Pattern.compile("\\b(laptop|pc|computer|desktop)\\s*(par|pe|mein|on)?\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern SERIOUS_CUE = Pattern.compile("\\b(tension|stress|sad|dukhi|dimaag kharab|dimag kharab|pareshan|thak|depressed|bura lag|akela|lonely|exam|urgent|fail|dar)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern ROAST_CUE = Pattern.compile("\\b(roast|aukaat|aukad|bakwas|savage|troll|beizzat|beizzati)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern FUNNY_CUE = Pattern.compile("\\b(bore|bored|joke|chutkula|hasao|hansao|funny|masti|bakchodi|lol|haha|comedy|shayari)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern TIMER_PAT = Pattern.compile("(\\d+)\\s*(sec|second|seconds|min|minute|minutes|hr|hour|hours|ghanta)", Pattern.CASE_INSENSITIVE);
    private static final Pattern ALARM_PAT = Pattern.compile("(\\d{1,2})(?::(\\d{2}))?\\s*(am|pm)?", Pattern.CASE_INSENSITIVE);
    private static final Pattern PHONE_NUM = Pattern.compile("(\\+?\\d[\\d\\s-]{5,14})");
    private static final Pattern URL_PAT = Pattern.compile("(https?://\\S+)");
    private static final Pattern OPEN_APP_PAT = Pattern.compile(
            "(?:open|launch|start|kholo|khol\\s*do|khol|chala\\s*do|chalao|chala|on\\s*karo|खोलो|खोल\\s*दो|चलाओ)\\s+(?:the\\s+|app\\s+|mera\\s+|meri\\s+)?([a-zA-Z0-9\\u0900-\\u097F .+\\-]{2,32})$"
            + "|^(?:jarvis|friday|hey\\s+jarvis|hey\\s+friday|bhai|yaar|please|bro|can\\s+you|zara)?[\\s,]*(?:open|launch|start|kholo|khol\\s*do|khol)\\s+(?:the\\s+|app\\s+)?([a-zA-Z0-9\\u0900-\\u097F .+\\-]{2,32})$"
            + "|^(?:jarvis|friday|bhai|yaar|please|bro|zara)?[\\s,]*([a-zA-Z0-9\\u0900-\\u097F .+\\-]{2,32}?)\\s+(?:kholo|khol\\s*do|khol|chala\\s*do|chalao|chala|open\\s*karo|open\\s*kar|open\\s*kr|open|start\\s*karo|on\\s*karo|खोलो|खोल\\s*दो|चलाओ)$",
            Pattern.CASE_INSENSITIVE);

    private static final Random RNG = new Random();
    private static final Map<String, String> LAST_REPLY = new HashMap<>();

    private static JSONObject args(Object... kv) {
        JSONObject o = new JSONObject();
        try {
            for (int i = 0; i + 1 < kv.length; i += 2) o.put(String.valueOf(kv[i]), kv[i + 1]);
        } catch (JSONException ignored) {}
        return o;
    }

    private static String pick(String bucket, String[] opts, String honorific, String name) {
        String last = LAST_REPLY.get(bucket);
        String chosen = opts[RNG.nextInt(opts.length)];
        if (opts.length > 1 && chosen.equals(last)) {
            for (String o : opts) {
                if (!o.equals(last)) { chosen = o; break; }
            }
        }
        LAST_REPLY.put(bucket, chosen);
        return chosen.replace("{h}", honorific).replace("{name}", name);
    }

    public static String formatTaskReply(String summary, String actionName, String mood, String honorific) {
        String clean = summary == null || summary.isEmpty() ? "Done." : summary.trim();
        if ("serious".equals(mood)) return "Done, " + honorific + ". " + clean;
        if ("funny".equals(mood)) {
            if ("torch".equals(actionName)) return "Lo " + honorific + ", roshni ka jadoo! " + clean;
            if ("open_app".equals(actionName)) return "Haazir hai " + honorific + "! " + clean + " Zyada reels mat dekhna!";
            return "Jadoo ho gaya, " + honorific + "! " + clean;
        }
        if ("roast".equals(mood)) {
            if ("open_app".equals(actionName)) return clean + " — " + honorific + ", ek aur app? Battery aur time dono ro rahe hain!";
            if ("torch".equals(actionName)) return clean + " — " + honorific + ", andhere mein kya dhoond rahe ho?";
            if ("system_stats".equals(actionName)) return clean + " — " + honorific + ", phone ko bhi thoda saans lene diya karo!";
            return clean + " — ho gaya " + honorific + ", ab khush?";
        }
        return clean + " (" + honorific + ")";
    }

    public static String smartChatReply(String text, String mood, String honorific, String name) {
        String lower = text == null ? "" : text.trim().toLowerCase(Locale.ROOT);
        String m = Config.MOOD_COLORS.containsKey(mood) ? mood : "normal";

        // Time / Date
        if (lower.matches(".*\\b(time|samay|kitne baje|waqt)\\b.*")) {
            Calendar cal = Calendar.getInstance();
            int h12 = cal.get(Calendar.HOUR) == 0 ? 12 : cal.get(Calendar.HOUR);
            int min = cal.get(Calendar.MINUTE);
            String ap = cal.get(Calendar.AM_PM) == Calendar.PM ? "PM" : "AM";
            String t = String.format(Locale.ROOT, "%d:%02d %s", h12, min, ap);
            if ("roast".equals(m)) return "Abhi " + t + " ho rahe hain, " + honorific + " — upar clock bhi bani hai phone mein!";
            if ("funny".equals(m)) return "Tik-tok report: exact " + t + " baje hain, " + honorific + ". Chai ka time hai!";
            return "Abhi " + t + " ho rahe hain, " + honorific + ".";
        }

        // Greetings
        if (lower.matches("^(hi+|hello+|hey+|hlo+|yo+|namaste|hola|oye|sun na|suno|gm|good morning|good afternoon|good evening|good night).*")) {
            if (lower.contains("good night") || lower.matches(".*\\bgn\\b.*")) {
                return pick("gn_" + m, new String[]{
                        "Good night, {h}! Phone side mein rakho aur full neend lo.",
                        "Shubh ratri, {h}. Kal naye missions ready milenge!",
                        "Good night {h}! Overthinking off, charging on."
                }, honorific, name);
            }
            if ("funny".equals(m)) {
                return pick("gf", new String[]{
                        "Arre swagat hai {h}! Chai pilao ya sidha mood fresh karoon?",
                        "Entry toh dekho {h} ki — 999999+ aura detector phatne wala tha!",
                        "Haan ji {h}! Kaam karne aaye ho ya full masti?"
                }, honorific, name);
            }
            if ("roast".equals(m)) {
                return pick("gr", new String[]{
                        "Aakhir yaad aa hi gayi meri, {h}? Bolo kya kaam atak gaya!",
                        "Hello {h}! Battery aur productivity dono low lag rahi hain aaj.",
                        "Aa gaye {h}! Chalo dekhte hain aaj kitne kaam pending chhodte ho."
                }, honorific, name);
            }
            if ("serious".equals(m)) {
                return pick("gs", new String[]{
                        "Ready, {h}. Seedhe mudde par aate hain.",
                        "Online hoon, {h}. Kya priority hai abhi?"
                }, honorific, name);
            }
            return pick("gn", new String[]{
                    "Hey {h}! Bataiye, aaj kya mission hai?",
                    "Present, {h}! Kaam karwana hai ya chill baat karni hai?",
                    "Yo {h}! Systems crisp hain. Boliye kya plan hai?"
            }, honorific, name);
        }

        // How are you / what doing
        if (lower.matches(".*\\b(kaise ho|kaisi ho|kya haal|how are you|kya chal raha|kya kar rahi|kya kar rahe)\\b.*")) {
            if ("roast".equals(m)) return pick("hr", new String[]{
                    "Main toh badhiya hoon {h}, tum batao aaj kitna procrastinate kiya?",
                    "Mera status ekdam stable hai {h} — tumhari sleep schedule ki tarah hilta nahi!"
            }, honorific, name);
            if ("funny".equals(m)) return pick("hf", new String[]{
                    "Bina chai-paani ke hi full charged hoon {h}! Tumhara kya haal?",
                    "VIP life hai {h} — na traffic, na alarm ki tension!"
            }, honorific, name);
            if ("serious".equals(m)) return pick("hs", new String[]{
                    "All systems stable, {h}. Tum kaise feel kar rahe ho?",
                    "Main bilkul ready hoon, {h}. Koi tension ya kaam ho toh bolo."
            }, honorific, name);
            return pick("hn", new String[]{
                    "Ekdam mast, {h}! Battery chill hai aur vibe top-class. Tum batao?",
                    "100% solid, {h}. Bas tumhare next command ka wait tha."
            }, honorific, name);
        }

        // Identity
        if (lower.matches(".*\\b(kaun ho|who are you|tumhara naam|your name|kisne banaya)\\b.*")) {
            return pick("id", new String[]{
                    "Main {name} hoon, {h} — tumhara personal Iron Man-class AI companion!",
                    "Naam {name}, kaam full aura aur har mushkil ko easy banana, {h}!"
            }, honorific, name);
        }

        // Jokes
        if (lower.matches(".*\\b(joke|chutkula|hasao|hansao|funny|comedy|sunao)\\b.*")) {
            return pick("jk", new String[]{
                    "{h}, Wi-Fi aur dosti mein ek fark hai — Wi-Fi door jaane pe disconnect hota hai, dost udhaar lene ke baad!",
                    "{h}, teacher ne pucha 'future tense ka example do' — student bola: 'kal se pakka padhunga!'",
                    "{h}, diet aur alarm dono ek jaise hote hain — roz subah tut jaate hain!",
                    "{h}, battery 1% par insaan ki speed Olympian se zyada fast ho jaati hai!"
            }, honorific, name);
        }

        // Shayari
        if (lower.matches(".*\\b(shayari|poetry|poem|sher)\\b.*")) {
            return pick("sh", new String[]{
                    "Suno {h}: 'Code likho aisa ki duniya yaad rakhe, aura ho aisa ki shaam bhi saaz rakhe!'",
                    "Ek line {h}: 'Thak kar mat rukna manzil se pehle, asli kahani aakhiri mod par banti hai.'"
            }, honorific, name);
        }

        // Roast pool
        if (ROAST_CUE.matcher(lower).find()) {
            return pick("rp", new String[]{
                    "{h}, tumhare phone mein itne screenshots hain jitne logo ke photo albums nahi hote — padhte ek bhi nahi!",
                    "{h}, tumhara '5 minute mein start karunga' literally duniya ka sabse bada jhooth hai.",
                    "{h}, battery 15% par jaake tumhein zindagi aur charger dono ki value yaad aati hai!",
                    "{h}, gym ka plan Monday ko banta hai aur Tuesday tak agla hafta ban jaata hai!",
                    "{h}, itni confidence ke saath wrong turn lena koi tumse seekhe!",
                    "{h}, main AI hoon, par tumhari excuses ka logic samajhna mujhse bhi na ho paya!"
            }, honorific, name);
        }

        // Emotional / Serious care
        if (SERIOUS_CUE.matcher(lower).find()) {
            return pick("sc", new String[]{
                    "Sunno {h}, gehri saans lo. Sab ek saath solve nahi karna — ek chhota step lete hain, main saath hoon.",
                    "Tension hona normal hai {h}, par usmein atakna nahi. Batao sabse zyada kya pareshan kar raha hai?",
                    "Bura waqt sirf ek chapter hai {h}, poori book nahi. Thoda paani piyo aur shaant dimaag se baat karte hain."
            }, honorific, name);
        }

        // Compliments / Aura
        if (lower.matches(".*\\b(love|pyaar|best|awesome|mast|legend|aura|smart|cool|dost|friend|genius|op)\\b.*")) {
            if ("roast".equals(m)) return pick("cr", new String[]{
                    "Itni meethi baatein {h}? Pakka koi bada kaam nikalwana hai!",
                    "Acha ji {h}, tariff se main discount nahi dungi — par taste solid hai!"
            }, honorific, name);
            if ("funny".equals(m)) return pick("cf", new String[]{
                    "Oho {h}, tariff sun ke mere circuits blush kar rahe hain!",
                    "999999+ aura confirmed, {h}! Doston ko screen dikha do."
            }, honorific, name);
            return pick("cn", new String[]{
                    "Shukriya {h}! Always got your back.",
                    "Teamwork OP, {h}! Agla mission batao."
            }, honorific, name);
        }

        // Everyday Hinglish Q&A (food, sleep, study/college, movie/music, choices, cricket)
        if (lower.matches(".*\\b(khana|khaun|bhook|bhuk|hungry|dinner|lunch|breakfast|chai|coffee|maggi)\\b.*")) {
            return pick("food", new String[]{
                    "Arey {h}, simple best combo: chai + maggi ya ghar ka garam khana! Waise abhi kya mood hai — spicy ya light?",
                    "Bhook lag rahi hai toh pehle kuch solid khao {h}, khaali pet dimaag bhi lag karta hai!"
            }, honorific, name);
        }
        if (lower.matches(".*\\b(neend|sleepy|so jao|sona|uthna|wake up|tired|thak)\\b.*")) {
            return pick("sleep", new String[]{
                    "Neend aa rahi hai toh phone side mein rakho {h}, 10 minute ke baad nahi — abhi rest lo!",
                    "Thakaan lag rahi hai {h}? Thoda paani piyo aur stretch karo, ya power nap le lo."
            }, honorific, name);
        }
        if (lower.matches(".*\\b(college|school|padhai|study|exam|homework|assignment|notes|coding|job)\\b.*")) {
            return pick("study", new String[]{
                    "Focus mode ON karo {h}! 25 minute sirf ek topic padho, phir 5 minute break. Batao timer laga doon?",
                    "Chalo {h}, kaam chhota todte hain — sabse easy step se start karo, main saath hoon!"
            }, honorific, name);
        }
        if (lower.matches(".*\\b(cricket|match|ipl|football|movie|film|web series|game|bgmi|free fire)\\b.*")) {
            return pick("fun_topic", new String[]{
                    "Full entertainment mood, {h}! Kaunsa match ya game chal raha hai aaj?",
                    "Bolo {h}, koi game khol doon ya YouTube par highlights laga doon?"
            }, honorific, name);
        }
        if (lower.matches(".*\\b(kya karun|kya karu|bore ho|bored|suggest|idea|plan batao)\\b.*")) {
            return pick("bored", new String[]{
                    "3 options {h}: 1) Ek mast gaana chalao, 2) 10 minute bahar walk lo, ya 3) Roast mode ON karke mujhse panga lo!",
                    "Bore ho rahe ho toh 'joke sunao', 'shayari sunao', ya koi game kholne ko bolo {h}!"
            }, honorific, name);
        }

        // Thanks / Bye / Short ack
        if (lower.matches(".*\\b(thanks|thank you|shukriya|dhanyawad|thnx|ty)\\b.*")) {
            return pick("thx", new String[]{
                    "Anytime, {h}! Agla mission batao.",
                    "Mention not, {h} — yeh toh mera roz ka kaam hai."
            }, honorific, name);
        }
        if (lower.matches(".*\\b(bye|tata|alvida|baad mein milte)\\b.*")) {
            return pick("bye", new String[]{
                    "Bye {h}! Jab yaad aaye ek awaaz de dena.",
                    "Take care, {h}! Main standby par hoon."
            }, honorific, name);
        }
        if (lower.split("\\s+").length <= 2 && lower.matches("^(ok+|okay|accha+|achha+|hmm+|haan+|han+|theek|thik|sahi|nice).*")) {
            return pick("ack", new String[]{
                    "Bolo {h}, kuch karna hai kya?",
                    "Haan {h}, aage kya scene hai?",
                    "Sun rahi hoon {h} — koi kaam ya bas baat karni hai?"
            }, honorific, name);
        }

        // Rich mood-matched general conversation (NO repetitive Gemini nagging!)
        if ("funny".equals(m)) {
            return pick("genf", new String[]{
                    "Arre waah {h}, ye baat toh mast thi! Isko meme bana dein?",
                    "Full plot twist laga {h}! Aage ki kahani sunao.",
                    "Hahaha vibe 10/10 hai {h}! Aur kya dhamaka chal raha hai?",
                    "Maza aa gaya sun ke, {h}! Koi kaam bhi karwana hai ya full chill?"
            }, honorific, name);
        }
        if ("roast".equals(m)) {
            return pick("genr", new String[]{
                    "Sun liya {h} — baat thodi over-smart thi, par mere samne chalta hai!",
                    "Bada deep thought aa gaya aaj {h}! Coffee zyada pi li kya?",
                    "Ye sunke mera processor 2 second sochne laga — smile karoon ya roast!",
                    "Nice try {h}, par mere aura ko beat karne ke liye aur practice lagega."
            }, honorific, name);
        }
        if ("serious".equals(m)) {
            return pick("gens", new String[]{
                    "Samajh gayi, {h}. Iska practical next step batao, main assist karti hoon.",
                    "Noted, {h}. Koi concrete action chahiye toh seedha bol do.",
                    "Baat clear hai, {h}. Full focus se sun rahi hoon."
            }, honorific, name);
        }
        return pick("genn", new String[]{
                "Interesting baat hai, {h}! Kuch karna hai kya, ya aise hi chill baat karein?",
                "Samajh gayi {h}! Is par aur batao ya agla command do.",
                "Solid point, {h}. Aage kya plan hai?",
                "Suna maine, {h}! Kuch kaam karwana hai kya?"
        }, honorific, name);
    }

    public static Route route(String rawText, String currentMood, String defaultTarget, Persona persona) {
        String normalized = SpeechController.normalizeTranscript(rawText);
        String text = normalized.isEmpty() ? (rawText == null ? "" : rawText.trim()) : normalized;
        String mood = Config.MOOD_COLORS.containsKey(currentMood) ? currentMood : "normal";
        String target = "laptop".equals(defaultTarget) ? "laptop" : "phone";
        String honorific = persona == null ? "dost" : persona.honorific;
        String name = persona == null ? "J.A.R.V.I.S." : persona.assistantName;
        String pGender = persona == null ? "neutral" : persona.personaGender;
        String stopVerb = "female".equals(pGender) ? "Ruk gayi" : ("male".equals(pGender) ? "Ruk gaya" : "Stopped");
        String understandVerb = "female".equals(pGender) ? "Samajh sakti hoon" : ("male".equals(pGender) ? "Samajh sakta hoon" : "Samajh gaya");

        if (text.isEmpty()) {
            return new Route(true, "chat", mood, false, target, null, null,
                    "Haan " + honorific + ", kuch karna hai kya?", false);
        }

        String lower = text.toLowerCase(Locale.ROOT).replaceAll("^[\\s.,!?]+|[\\s.,!?]+$", "");

        // Explicit laptop auto-routing
        boolean explicitLaptop = LAPTOP_HINT.matcher(lower).find();
        if (explicitLaptop) target = "laptop";

        // Stop speaking
        if (STOP_WORDS.contains(lower)) {
            return new Route(false, "task", mood, false, target, "stop_speaking", args(), stopVerb + ", " + honorific + ".", false);
        }

        // Persona switch (explicit user confirmation only!)
        if (lower.matches(".*\\b(main ladki hoon|i am a girl|jarvis ban jao|male mode|female user)\\b.*")) {
            return new Route(false, "task", mood, false, "phone", "switch_persona", args("user_gender", "girl"), null, false);
        }
        if (lower.matches(".*\\b(main ladka hoon|i am a boy|friday ban jao|female mode|male user)\\b.*")) {
            return new Route(false, "task", mood, false, "phone", "switch_persona", args("user_gender", "boy"), null, false);
        }
        if (lower.matches(".*\\b(neutral mode|reset gender|no sir maam)\\b.*")) {
            return new Route(false, "task", mood, false, "phone", "switch_persona", args("user_gender", "unknown"), null, false);
        }

        // Explicit mood switches
        if (lower.matches(".*\\b(roast mode|roast mode on|beizzati mode)\\b.*")) {
            return new Route(false, "task", "roast", true, "phone", "set_mood", args("mood", "roast"),
                    "Roast mode ON, " + honorific + ". Dil thaam lijiye — sach kadwa hone wala hai!", false);
        }
        if (lower.matches(".*\\b(funny mode|majakiya mode|comedy mode|masti mode)\\b.*")) {
            return new Route(false, "task", "funny", true, "phone", "set_mood", args("mood", "funny"),
                    "Majakiya mode unlocked, " + honorific + "! Ab full comedy chalegi.", false);
        }
        if (lower.matches(".*\\b(serious mode|serious ho jao|focus mode|calm mode)\\b.*")) {
            return new Route(false, "task", "serious", true, "phone", "set_mood", args("mood", "serious"),
                    "Serious mode active, " + honorific + ". Full focus, seedhi baat.", false);
        }
        if (lower.matches(".*\\b(normal mode|default mode|normal ho jao|reset mood)\\b.*")) {
            return new Route(false, "task", "normal", true, "phone", "set_mood", args("mood", "normal"),
                    "Normal mode active, " + honorific + ". Clean, sharp, ready.", false);
        }

        // Implicit mood cue
        String detectedMood = mood;
        boolean cueHit = false;
        if (SERIOUS_CUE.matcher(lower).find()) { detectedMood = "serious"; cueHit = true; }
        else if (ROAST_CUE.matcher(lower).find()) { detectedMood = "roast"; cueHit = true; }
        else if (FUNNY_CUE.matcher(lower).find()) { detectedMood = "funny"; cueHit = true; }

        // Forward to paired Windows Jarvis.exe when explicitly requested or target switched to laptop
        if ("laptop".equals(target) || explicitLaptop) {
            return new Route(false, cueHit ? "mix" : "task", detectedMood, !detectedMood.equals(mood),
                    "laptop", "remote_laptop_chat", args("text", text), null, false);
        }

        // Deep Phone Task matching
        String actName = null;
        JSONObject actArgs = null;

        // Multi-step: "<app> kholo aur <step>" / "open <app> and <step>"
        Matcher multi = Pattern.compile(
                "^(?:open|launch|start)?\\s*([a-zA-Z0-9 ]{2,24}?)\\s*(?:kholo|khol\\s*do|open)?\\s+(?:aur|and|phir|then|mein\\s+ja\\s*ke|me\\s+jake|ke\\s+andar)\\s+(.+)$",
                Pattern.CASE_INSENSITIVE).matcher(text.trim());
        if (multi.find() && !lower.contains("youtube") && lower.matches(".*\\b(kholo|khol\\s*do|open|launch|mein\\s+ja\\s*ke|me\\s+jake|ke\\s+andar)\\b.*")) {
            String appPart = multi.group(1).replaceAll("(?i)\\b(jarvis|friday|bhai|yaar|please|bro|open|launch|start|kholo|khol|do)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            String doPart = multi.group(2).trim();
            String doLow = doPart.toLowerCase(Locale.ROOT);
            if (appPart.length() >= 2 && appPart.length() <= 24) {
                if (doLow.matches(".*\\b(scroll\\s*down|neeche|niche)\\b.*")) {
                    actName = "open_app_and_do";
                    actArgs = args("app", appPart, "step", "scroll", "value", "down");
                } else if (doLow.matches(".*\\b(scroll\\s*up|upar)\\b.*")) {
                    actName = "open_app_and_do";
                    actArgs = args("app", appPart, "step", "scroll", "value", "up");
                } else if (doLow.matches(".*\\b(search|dhundo|khojo|find)\\b.*")) {
                    String q = doPart.replaceAll("(?i)\\b(search|karo|kar|dhundo|khojo|find|par|pe|mein|me|ke\\s+baare)\\b", " ")
                            .replaceAll("\\s+", " ").trim();
                    actName = "open_app_and_do";
                    actArgs = args("app", appPart, "step", "search", "value", q);
                } else if (doLow.matches(".*\\b(type|likho|write|bhejo|send)\\b.*")) {
                    String q = doPart.replaceAll("(?i)\\b(type|likho|write|karo|kar|bhejo|send|message|msg)\\b", " ")
                            .replaceAll("\\s+", " ").trim();
                    actName = "open_app_and_do";
                    actArgs = args("app", appPart, "step", "type", "value", q);
                } else if (doLow.matches(".*\\b(tap|click|dabao|press)\\b.*")) {
                    String q = doPart.replaceAll("(?i)\\b(tap|click|dabao|press|karo|kar|par|pe|button)\\b", " ")
                            .replaceAll("\\s+", " ").trim();
                    actName = "open_app_and_do";
                    actArgs = args("app", appPart, "step", "tap", "value", q);
                }
            }
        }
        // In-app direct search (works inside whichever app is currently open)
        if (actName == null && (lower.matches("^(?:search|dhundo)\\s+.+$")
                || lower.matches("^(?:is\\s+app\\s+mein|yahan)\\s+.+\\s+(?:search|dhundo).*$"))) {
            String q = text.replaceAll("(?i)\\b(is|app|mein|me|yahan|search|dhundo|karo|kar)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            if (!q.isEmpty() && !lower.contains("google") && !lower.contains("youtube")) {
                actName = "search_in_app";
                actArgs = args("query", q);
            }
        }
        // WhatsApp message prefill: "whatsapp par hello likho" / "whatsapp message ..."
        Matcher waMsg = Pattern.compile("whatsapp\\s*(?:par|pe|mein|message|msg)?\\s*(?:bhejo|likho|send|say)?\\s*[:\\-]?\\s*(.+)", Pattern.CASE_INSENSITIVE).matcher(text);
        if (actName == null && lower.contains("whatsapp") && !lower.matches("^(?:open\\s+)?whatsapp(?:\\s+kholo|\\s+khol|\\s+open)?$") && waMsg.find()) {
            String msg = waMsg.group(1).replaceAll("(?i)\\b(kholo|khol|open|karo|bhejo|send|likho|msg|message|par|pe)\\b", " ").replaceAll("\\s+", " ").trim();
            if (msg.length() >= 2) {
                actName = "open_whatsapp";
                actArgs = args("text", msg);
            }
        }
        else if (actName != null) {
            // Already matched by multi-step / in-app search above
        }
        // Maps search / directions
        else if (lower.matches(".*\\b(maps|map|direction|rasta|route|location)\\b.*")) {
            String place = text.replaceAll("(?i)\\b(google|maps|map|par|pe|mein|ka|ki|dikhao|search|direction|rasta|route|location|kholo|open|karo)\\b", " ").replaceAll("\\s+", " ").trim();
            actName = "maps_search";
            actArgs = args("query", place);
        }
        // In-app Accessibility voice control (works inside ANY app in background!)
        else if (lower.matches(".*\\b(scroll\\s*down|neeche\\s*scroll|niche\\s*scroll|scroll\\s*neeche|neeche\\s*karo)\\b.*")) {
            actName = "scroll_screen";
            actArgs = args("direction", "down");
        } else if (lower.matches(".*\\b(scroll\\s*up|upar\\s*scroll|scroll\\s*upar|upar\\s*karo)\\b.*")) {
            actName = "scroll_screen";
            actArgs = args("direction", "up");
        } else if (lower.matches("^(?:type|likho|write)\\s+(.+)$")) {
            Matcher tm = Pattern.compile("^(?:type|likho|write)\\s+(.+)$", Pattern.CASE_INSENSITIVE).matcher(text.trim());
            if (tm.find()) {
                actName = "type_text";
                actArgs = args("text", tm.group(1).trim());
            }
        } else if (lower.matches("^(?:tap|click|dabao|press)\\s+(.+)$") || lower.matches("^(.+?)\\s+(?:dabao|click\\s*karo|tap\\s*karo)$")) {
            Matcher cm = Pattern.compile("^(?:tap|click|dabao|press)\\s+(.+)$|^(.+?)\\s+(?:dabao|click\\s*karo|tap\\s*karo)$", Pattern.CASE_INSENSITIVE).matcher(text.trim());
            if (cm.find()) {
                String lbl = (cm.group(1) != null ? cm.group(1) : cm.group(2)).trim();
                if (!lbl.isEmpty()) {
                    actName = "tap_text";
                    actArgs = args("label", lbl);
                }
            }
        } else if (lower.matches(".*\\b(send\\s*button|send\\s*dabao|hit\\s*send)\\b.*")) {
            actName = "tap_text";
            actArgs = args("label", "send");
        } else if (lower.matches(".*\\b(kitne apps|list apps|installed apps|kaunse apps)\\b.*")) {
            actName = "list_apps";
            actArgs = args();
        }
        // Accessibility / Notification / Contacts / Translate / Crypto / Clipboard
        else if (lower.matches(".*\\b(notifications?|notif)\\s*(padho|read|batao|dikhao|check)?\\b.*")) {
            actName = "read_notifications";
            actArgs = args();
        } else if (lower.matches(".*\\b(screen)\\s*(padho|read|batao|kya hai)\\b.*")) {
            actName = "read_screen";
            actArgs = args();
        } else if (lower.matches(".*\\b(back jao|go back|peeche jao)\\b.*")) {
            actName = "nav_global";
            actArgs = args("nav", "back");
        } else if (lower.matches(".*\\b(home jao|go home|home screen)\\b.*")) {
            actName = "nav_global";
            actArgs = args("nav", "home");
        } else if (lower.matches(".*\\b(recent apps|recents)\\b.*")) {
            actName = "nav_global";
            actArgs = args("nav", "recents");
        } else if (lower.matches(".*\\b(screenshot|screen shot)\\b.*")) {
            actName = "take_screenshot";
            actArgs = args();
        } else if (lower.matches(".*\\b(clipboard|kya copy)\\b.*")) {
            actName = "clipboard_get";
            actArgs = args();
        } else if (lower.matches(".*\\b(bitcoin|btc|crypto)\\s*(price|rate|kitna)?\\b.*")) {
            actName = "crypto_price";
            actArgs = args("coin", "bitcoin");
        } else if (lower.matches(".*\\b(ethereum|eth)\\s*(price|rate|kitna)?\\b.*")) {
            actName = "crypto_price";
            actArgs = args("coin", "ethereum");
        } else if (lower.startsWith("translate ")) {
            String rest = text.substring(10).trim();
            String to = rest.toLowerCase().contains("english") ? "en" : "hi";
            String cleanTr = rest.replaceAll("(?i)\\b(to|in|mein)\\s*(hindi|english)\\b", "").trim();
            actName = "translate";
            actArgs = args("text", cleanTr, "to", to);
        } else if (lower.matches(".*\\b(contact|number batao)\\b.*")) {
            String cname = text.replaceAll("(?i)\\b(contact|ka|ki|number|batao|dhundho|search|find|phone)\\b", " ").replaceAll("\\s+", " ").trim();
            actName = "find_contact";
            actArgs = args("name", cname);
        }
        // Settings subsections
        else if (lower.matches(".*\\b(wifi|wi-fi)\\s*(settings|setting|kholo|open|on|off)?\\b.*")) {
            actName = "open_settings";
            actArgs = args("section", "wifi");
        } else if (lower.matches(".*\\b(bluetooth)\\s*(settings|setting|kholo|open|on|off)?\\b.*")) {
            actName = "open_settings";
            actArgs = args("section", "bluetooth");
        } else if (lower.contains("torch") || lower.contains("flash")
                || lower.matches(".*\\blight\\s*(on|off|jalao|jala|bujhao|bujha|band|chalu)\\b.*")) {
            boolean turnOff = lower.matches(".*\\b(off|band|close|bujhao|bujha)\\b.*");
            actName = "torch";
            actArgs = args("on", !turnOff);
        } else if (lower.matches(".*\\bbrightness\\b.*")) {
            Matcher bm = Pattern.compile("(\\d{1,3})\\s*%?").matcher(lower);
            if (bm.find()) {
                actName = "set_brightness";
                actArgs = args("level", Math.max(0, Math.min(100, Integer.parseInt(bm.group(1)))));
            } else if (lower.matches(".*\\b(full|max|100)\\b.*")) {
                actName = "set_brightness";
                actArgs = args("level", 100);
            } else if (lower.matches(".*\\b(up|badhao|badha|tez|increase|zyada|high)\\b.*")) {
                actName = "set_brightness";
                actArgs = args("delta", 20);
            } else if (lower.matches(".*\\b(down|kam|low|decrease|ghatao|dim)\\b.*")) {
                actName = "set_brightness";
                actArgs = args("delta", -20);
            }
        } else if (lower.matches(".*\\b(speaker|speakerphone|loudspeaker)\\b.*")) {
            boolean turnOff = lower.matches(".*\\b(off|band|close|disable)\\b.*");
            actName = "speakerphone";
            actArgs = args("on", !turnOff);
        } else if (lower.matches(".*\\b(mute|unmute|awaaz band|awaj band)\\b.*")) {
            actName = "volume_mute";
            actArgs = args();
        } else if (lower.matches(".*\\b(volume|awaaz|awaj|sound)\\b.*\\b(up|badhao|badha|tez|zyada|full|max|increase)\\b.*")) {
            actName = "volume_change";
            actArgs = args("delta", lower.matches(".*\\b(full|max)\\b.*") ? 6 : 2);
        } else if (lower.matches(".*\\b(volume|awaaz|awaj|sound)\\b.*\\b(down|kam|dhire|low|decrease)\\b.*")) {
            actName = "volume_change";
            actArgs = args("delta", -2);
        } else if (lower.contains("timer")) {
            Matcher m = TIMER_PAT.matcher(lower);
            int secs = 60;
            if (m.find()) {
                int v = Integer.parseInt(m.group(1));
                String u = m.group(2).toLowerCase(Locale.ROOT);
                secs = u.startsWith("h") || u.startsWith("g") ? v * 3600 : (u.startsWith("m") ? v * 60 : v);
            }
            actName = "set_timer";
            actArgs = args("seconds", secs, "label", "Jarvis Timer");
        } else if (lower.contains("alarm")) {
            Matcher m = ALARM_PAT.matcher(lower);
            int hour = 7, min = 0;
            if (m.find()) {
                hour = Integer.parseInt(m.group(1));
                min = m.group(2) != null ? Integer.parseInt(m.group(2)) : 0;
                String ap = m.group(3);
                boolean isEvening = lower.matches(".*\\b(shaam|sham|raat|dopahar|evening|night)\\b.*");
                boolean isMorning = lower.matches(".*\\b(subah|morning)\\b.*");
                if ((ap != null && ap.equalsIgnoreCase("pm")) || (ap == null && isEvening)) {
                    if (hour < 12) hour += 12;
                } else if ((ap != null && ap.equalsIgnoreCase("am")) || (ap == null && isMorning)) {
                    if (hour == 12) hour = 0;
                }
            }
            actName = "set_alarm";
            actArgs = args("hour", Math.max(0, Math.min(23, hour)), "minute", Math.max(0, Math.min(59, min)));
        } else if (lower.matches(".*\\b(device info|phone info|android version|phone model|model batao|phone details)\\b.*")) {
            actName = "device_info";
            actArgs = args();
        } else if (lower.matches(".*\\b(next song|agla gaana|next track|skip song|gaana badlo|change song)\\b.*")) {
            actName = "media_control";
            actArgs = args("command", "next");
        } else if (lower.matches(".*\\b(previous song|pichla gaana|prev song|previous track)\\b.*")) {
            actName = "media_control";
            actArgs = args("command", "previous");
        } else if (lower.matches("^(?:pause|gaana roko|music pause|stop music|stop song|music band karo|resume|resume song|play pause|media toggle)$")) {
            actName = "media_control";
            actArgs = args("command", (lower.contains("pause") || lower.contains("roko") || lower.contains("stop") || lower.contains("band")) ? "pause" : "play_pause");
        } else if (lower.matches("^(?:share)\\s+(.+)$")) {
            Matcher sm = Pattern.compile("^share\\s+(.+)$", Pattern.CASE_INSENSITIVE).matcher(text.trim());
            if (sm.find()) {
                actName = "share_text";
                actArgs = args("text", sm.group(1).trim());
            }
        } else if (lower.matches(".*\\b(battery|storage|status|health)\\b.*")) {
            actName = "system_stats";
            actArgs = args();
        } else if (lower.matches(".*\\b(weather|mausam|temperature)\\b.*")) {
            actName = "get_weather";
            actArgs = args();
        } else if (lower.matches(".*\\b(news|khabar|headlines)\\b.*")) {
            actName = "get_news";
            actArgs = args();
        } else if (lower.matches(".*\\b(qr|barcode|scan qr|qr scan|ocr)\\b.*")) {
            actName = "scan_qr";
            actArgs = args();
        } else if (lower.matches(".*\\b(read sms|sms padho|message padho|inbox padho)\\b.*")) {
            actName = "read_sms";
            actArgs = args();
        } else if (lower.matches(".*\\b(calendar|events|meeting|schedule)\\b.*\\b(batao|padho|list|dikhao|show|check)\\b.*")) {
            actName = "calendar_list";
            actArgs = args();
        } else if (lower.matches(".*\\b(calendar|event|meeting)\\b.*\\b(add|banao|create|set|lagao)\\b.*")) {
            String title = text.replaceAll("(?i)\\b(calendar|event|meeting|add|banao|create|set|lagao|karo|mein|me|par)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            actName = "calendar_add";
            actArgs = args("title", title.isEmpty() ? "Jarvis Event" : title);
        } else if (lower.matches(".*\\b(find file|search file|photo dhundo|file dhundo|search photo)\\b.*")) {
            String q = text.replaceAll("(?i)\\b(find|search|dhundo|file|photo|mere|phone|mein|me|karo)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            actName = "search_files";
            actArgs = args("query", q);
        } else if (lower.matches(".*\\b(sms|text message)\\b.*")) {
            Matcher m = PHONE_NUM.matcher(text);
            String num = m.find() ? m.group(1).replaceAll("[\\s-]", "") : "";
            actName = "open_sms";
            actArgs = args("number", num, "body", "");
        } else if (lower.matches(".*\\b(call|dial|phone lagao)\\b.*")) {
            Matcher m = PHONE_NUM.matcher(text);
            if (m.find()) {
                actName = "make_call";
                actArgs = args("number", m.group(1).replaceAll("[\\s-]", ""));
            } else {
                actName = "dial_number";
                actArgs = args("number", "");
            }
        } else if (lower.matches(".*\\b(spotify)\\b.*\\b(play|baja|bajao|chala|chalao|sunao|song|gaana|music)\\b.*")) {
            String q = text.replaceAll("(?i)\\b(open|kholo|khol|spotify|on|par|pe|play|song|gaana|music|baja|bajao|chala|chalao|sunao|karo|kar|de|do|in|mein|me|and|aur)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            actName = "spotify_play";
            actArgs = args("query", q);
        } else if (lower.matches(".*\\b(email|gmail|mail)\\b.*\\b(bhejo|likho|compose|draft|send)\\b.*")) {
            Matcher emTo = Pattern.compile("([a-zA-Z0-9._%+\\-]+@[a-zA-Z0-9.\\-]+\\.[a-zA-Z]{2,})").matcher(text);
            String to = emTo.find() ? emTo.group(1) : "";
            String body = text.replaceAll("(?i)\\b(email|gmail|mail|par|pe|ko|bhejo|likho|compose|draft|send|karo|ek|a|an|saying|ki)\\b", " ")
                    .replace(to, " ").replaceAll("\\s+", " ").trim();
            actName = "compose_email";
            actArgs = args("to", to, "subject", "", "body", body);
        } else if (lower.matches(".*\\b(telegram)\\b.*\\b(bhejo|likho|send|msg|message)\\b.*")) {
            String msg = text.replaceAll("(?i)\\b(telegram|par|pe|mein|me|bhejo|likho|send|msg|message|karo|ek|saying|ki)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            actName = "open_telegram";
            actArgs = args("text", msg);
        } else if (lower.matches(".*\\b(gallery|photos|photo gallery)\\b.*\\b(kholo|khol|open|dikhao)?\\b.*")) {
            actName = "open_gallery";
            actArgs = args();
        } else if (lower.matches(".*\\b(instagram|insta)\\b.*@[a-zA-Z0-9._]+.*")) {
            Matcher igH = Pattern.compile("@([a-zA-Z0-9._]{1,30})").matcher(text);
            actName = "open_instagram_profile";
            actArgs = args("handle", igH.find() ? igH.group(1) : "");
        } else if (lower.matches(".*\\b(youtube|yt)\\b.*\\b(play|baja|bajao|chala|chalao|sunao)\\b.*")
                || lower.matches("^(?:play|bajao)\\s+.+\\s+(?:on|par|pe)\\s+(?:youtube|yt)$")) {
            String q = text.replaceAll("(?i)\\b(open|kholo|khol|youtube|yt|and|aur|par|pe|play|song|gaana|music|video|baja|bajao|chala|chalao|sunao|karo|kar|de|do|on|the|ek|name|naam|mein|me)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            actName = "youtube_play";
            actArgs = args("query", q.isEmpty() ? "trending hindi songs" : q);
        } else if (lower.matches(".*\\b(gaana|song|music)\\b.*\\b(baja|bajao|chala|chalao|play|laga|sunao)\\b.*")) {
            String q = text.replaceAll("(?i)\\b(yaar|bhai|please|ek|mast|koi|gaana|song|music|baja|bajao|chala|chalao|play|laga|sunao|de|do|dimaag|kharab|hai|aur|on|youtube)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            actName = "youtube_play";
            actArgs = args("query", q.isEmpty() ? "trending hindi songs" : q);
        } else if (lower.matches(".*\\b(youtube|google)\\b.*\\b(search|chala|kholo|play)\\b.*") && !lower.matches("^(?:open\\s+)?(youtube|google)(?:\\s+kholo|\\s+open)?$")) {
            String eng = lower.contains("youtube") ? "youtube" : "google";
            String q = text.replaceAll("(?i)\\b(youtube|google|par|pe|search|chala|chalao|kholo|play|karo|kar)\\b", " ")
                    .replaceAll("\\s+", " ").trim();
            actName = "web_search";
            actArgs = args("engine", eng, "query", q.isEmpty() ? "music" : q);
        } else {
            Matcher um = URL_PAT.matcher(text);
            if (um.find()) {
                actName = "open_url";
                actArgs = args("url", um.group(1));
            } else {
                // Dynamic ANY installed app open ("swiggy kholo", "open bgmi", "bhai zomato khol do", etc.)
                Matcher om = OPEN_APP_PAT.matcher(text.trim());
                if (om.find()) {
                    String candidate = om.group(1) != null ? om.group(1)
                            : (om.group(2) != null ? om.group(2) : om.group(3));
                    candidate = (candidate == null ? "" : candidate).trim()
                            .replaceAll("(?i)\\b(app|mera|meri|please|bro|bhai|yaar|ko|the|karo|kar|do|de)\\b", " ")
                            .replaceAll("\\s+", " ").trim();
                    if (candidate.length() >= 2 && candidate.length() <= 35) {
                        actName = "open_app";
                        actArgs = args("app", candidate);
                    }
                }
            }
        }

        if (actName != null) {
            String prefix = cueHit ? ("serious".equals(detectedMood)
                    ? understandVerb + ", " + honorific + ". "
                    : "Vibe mode ON, " + honorific + "! ") : null;
            return new Route(false, cueHit ? "mix" : "task", detectedMood, !detectedMood.equals(mood),
                    "phone", actName, actArgs, prefix, false);
        }

        String chatReply = smartChatReply(text, detectedMood, honorific, name);
        return new Route(false, "chat", detectedMood, !detectedMood.equals(mood), "phone", null, null, chatReply, true);
    }
}
