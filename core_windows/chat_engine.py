"""Rich rotating offline Hinglish conversation engine (Normal / Funny / Roast / Serious)."""

from __future__ import annotations

import datetime
import random
import re
from typing import Any

_LAST_REPLY: dict[str, str] = {}


def _pick(bucket: str, options: list[str], honorific: str, name: str) -> str:
    if not options:
        return f"Haan {honorific}, boliye kya plan hai?"
    last = _LAST_REPLY.get(bucket)
    choices = [o for o in options if o != last] if len(options) > 1 else options
    raw = random.choice(choices)
    _LAST_REPLY[bucket] = raw
    return raw.format(h=honorific, name=name)


def smart_chat_reply(text: str, mood: str, honorific: str, name: str) -> str:
    """Return a natural, varied, mood-matched Hinglish reply without nagging about API keys."""
    lower = (text or "").strip().lower()
    m = mood if mood in ("normal", "funny", "roast", "serious") else "normal"

    # Time & Date
    if re.search(r"\b(time|samay|kitne baje|waqt)\b", lower):
        now = datetime.datetime.now().strftime("%I:%M %p")
        if m == "roast":
            return f"Abhi {now} ho rahe hain, {honorific} — ghadi bhi dekh liya karo, sirf mujhse mat poocho!"
        if m == "funny":
            return f"Tik-tok report: abhi exact {now} baje hain, {honorific}. Chai ka time lag raha hai!"
        return f"Abhi {now} ho rahe hain, {honorific}."

    if re.search(r"\b(date|tarikh|tareekh|aaj kaun sa din|day today)\b", lower):
        d = datetime.datetime.now().strftime("%A, %d %B %Y")
        return f"Aaj {d} hai, {honorific}."

    # Greetings
    if re.search(r"^(hi+|hello+|hey+|hlo+|yo+|namaste|hola|oye|sun na|suno|gm|good morning|good afternoon|good evening|good night)\b", lower):
        if "good night" in lower or re.search(r"\bgn\b", lower):
            return _pick(f"gn_{m}", [
                "Good night, {h}! Phone side mein rakho aur full neend lo — main guard duty par hoon.",
                "Shubh ratri, {h}. Kal naye missions ready milenge!",
                "Good night {h}! Overthinking off, charging on.",
            ], honorific, name)
        return _pick(f"greet_{m}", {
            "normal": [
                "Hey {h}! Bataiye, aaj kya mission hai?",
                "Present, {h}! Sun rahi hoon — kaam ya bakchodi?",
                "Yo {h}! Systems crisp hain. Boliye kya plan hai?",
                "Haan {h}, full focus ke saath online hoon. Kaho!",
            ],
            "funny": [
                "Arre swagat hai {h}! Chai pilao ya sidha mood fresh karoon?",
                "Entry toh dekho {h} ki — 999999+ aura detector phatne wala tha!",
                "Haan ji {h}! Kaam karne aaye ho ya mere saath timepass?",
                "Hello {h}! Warning: aaj main extra majakiya mood mein hoon.",
            ],
            "roast": [
                "Aakhir yaad aa hi gayi meri, {h}? Bolo kya kaam atak gaya!",
                "Hello {h}! Battery aur productivity dono low lag rahi hain aaj.",
                "Entry mast hai {h}, ab kaam bhi utna hi legend dikhao!",
                "Aa gaye {h}! Chalo dekhte hain aaj kitne pending kaam bacha ke rakhte ho.",
            ],
            "serious": [
                "Good to hear you, {h}. Boliye, kya priority hai?",
                "Ready, {h}. Seedhe mudde par aate hain.",
                "Online hoon, {h}. Kya solve karna hai abhi?",
            ],
        }[m], honorific, name)

    # How are you / status
    if re.search(r"\b(kaise ho|kaisi ho|kya haal|how are you|sab badhiya|kya chal raha|kya kar rahi|kya kar rahe)\b", lower):
        return _pick(f"how_{m}", {
            "normal": [
                "Ekdam mast, {h}! CPU chill hai aur vibe top-class. Tum batao?",
                "100% solid, {h}. Bas tumhare next command ka wait tha.",
                "Full energy mein hoon, {h}! Tumhara din kaisa ja raha hai?",
            ],
            "funny": [
                "Main toh bina chai-paani ke hi full charged rehti hoon, {h}! Tum apna batao?",
                "Ekdum VIP life hai {h} — na traffic, na alarm ki tension. Bas tumhare orders!",
                "Processor cool hai, dimaag sharp hai, aur jokes unlimited hain {h}!",
            ],
            "roast": [
                "Main toh badhiya hoon {h}, tum batao aaj kitna procrastinate kiya?",
                "Mera status ekdam stable hai {h} — tumhari sleep schedule ki tarah hilta nahi!",
                "Full charged hoon {h}, kaash tumhara focus bhi itna stable hota.",
            ],
            "serious": [
                "All systems normal, {h}. Tum kaise feel kar rahe ho aaj?",
                "Main bilkul ready hoon, {h}. Koi tension ya kaam ho toh seedha bolo.",
            ],
        }[m], honorific, name)

    # Identity / Creator
    if re.search(r"\b(kaun ho|who are you|tumhara naam|your name|kisne banaya|who made you)\b", lower):
        return _pick(f"id_{m}", [
            "Main {name} hoon, {h} — tumhara personal Iron Man-class AI companion!",
            "Naam {name}, kaam full aura aur har mushkil ko easy banana, {h}!",
            "Mujhe specially tumhare liye design kiya gaya hai, {h} — smart, fast, aur hamesha ready.",
        ], honorific, name)

    # Jokes / Funny
    if re.search(r"\b(joke|chutkula|hasao|hansao|funny|comedy|sunao)\b", lower):
        return _pick("joke", [
            "{h}, ek baar mera processor aur insaan ka dimaag race lage — insaan bola 'ruko pehle Instagram check kar loon'!",
            "{h}, Wi-Fi aur dosti mein ek fark hai — Wi-Fi door jaane pe disconnect hota hai, dost udhaar lene ke baad!",
            "{h}, teacher ne pucha 'future tense ka example do' — student bola: 'kal se pakka padhunga!'",
            "{h}, diet aur alarm dono ek jaise hote hain — roz subah tut jaate hain!",
            "{h}, phone battery 1% par insaan ki speed Olympian se zyada fast ho jaati hai!",
        ], honorific, name)

    # Shayari
    if re.search(r"\b(shayari|poetry|poem|sher|line sunao)\b", lower):
        return _pick("shayari", [
            "Suno {h}: 'Code likho aisa ki duniya yaad rakhe, aura ho aisa ki shaam bhi saaz rakhe!'",
            "Ek line {h} ke liye: 'Thak kar mat rukna kabhi manzil se pehle, asli kahani toh aakhiri mod par banti hai.'",
            "Wah wah mode {h}: 'Chai garma-garam aur irade buland, bas aisi hi rakho zindagi ki pasand!'",
        ], honorific, name)

    # Explicit Roast / Troll
    if re.search(r"\b(roast|troll|beizzat|beizzati|aukaat|aukad|bakwas|savage)\b", lower):
        return _pick("roast_pool", [
            "{h}, tumhare phone mein itne screenshots hain jitne logo ke photo albums nahi hote — padhte ek bhi nahi!",
            "{h}, tumhara '5 minute mein start karunga' literally international timezone ka sabse bada jhooth hai.",
            "{h}, Chrome mein 25 tabs khule hain aur kaam sirf 0.5 — NASA bhi confused hai!",
            "{h}, itni confidence ke saath wrong direction lena koi tumse seekhe!",
            "{h}, battery 15% par jaake tumhein zindagi aur charger dono ki value yaad aati hai.",
            "{h}, gym ka plan Monday ko banta hai aur Tuesday tak Monday agla hafta ban jaata hai!",
            "{h}, main AI hoon, par tumhari excuses ka logic samajhna mujhse bhi na ho paya!",
        ], honorific, name)

    # Emotional / Serious / Stress
    if re.search(r"\b(tension|stress|sad|dukhi|dimag kharab|dimaag kharab|pareshan|thak|depressed|bura lag|akela|lonely|exam|haar|fail|dar)\b", lower):
        return _pick("serious_care", [
            "Sunno {h}, gehri saans lo. Har cheez ek saath solve karni zaroori nahi — ek chhota step lete hain, main saath hoon.",
            "Tension lena normal hai {h}, par usmein atakna nahi. Batao sabse zyada kya pareshan kar raha hai?",
            "Main yahin hoon {h}. Thoda paani piyo, 2 minute aankhein band karo — phir shaant dimaag se baat karte hain.",
            "Bura waqt sirf ek chapter hai {h}, poori book nahi. Tumne pehle bhi mushkil cheezein paar ki hain.",
        ], honorific, name)

    # Compliments / Aura / Friendship
    if re.search(r"\b(love|pyaar|best|awesome|mast|legend|aura|smart|cool|dost|friend|genius|OP)\b", lower):
        return _pick(f"comp_{m}", {
            "normal": [
                "Shukriya {h}! Bas tumhara vibe hi itna strong hai.",
                "Always got your back, {h}. Teamwork OP!",
            ],
            "funny": [
                "Oho {h}, tariff sun ke mere circuits blush kar rahe hain!",
                "999999+ aura confirmed, {h}! Doston ko screen dikha do.",
            ],
            "roast": [
                "Acha ji {h}, tariff se kaam zyada fast nahi hoga — par haan, taste tumhara solid hai!",
                "Itni meethi baatein? Pakka koi bada kaam nikalwana hai na {h}?",
            ],
            "serious": [
                "Appreciate it, {h}. Main hamesha reliable rahungi.",
            ],
        }[m], honorific, name)

    # Thanks / Bye / OK
    if re.search(r"\b(thanks|thank you|shukriya|dhanyawad|thnx|ty)\b", lower):
        return _pick("thanks", [
            "Anytime, {h}! Isi baat par agla mission batao.",
            "Mention not, {h} — yeh toh mera roz ka kaam hai.",
            "Hamesha haazir, {h}!",
        ], honorific, name)

    if re.search(r"\b(bye|tata|alvida|chalta hu|chalti hu|baad mein milte)\b", lower):
        return _pick("bye", [
            "Bye {h}! Jab yaad aaye ek awaaz de dena.",
            "Chalo milte hain {h} — aura maintain rakhna!",
            "Take care, {h}! Main standby par hoon.",
        ], honorific, name)

    if re.search(r"^(ok+|okay|accha+|achha+|hmm+|haan+|han+|theek|thik|sahi|nice|cool|great)\b", lower) and len(lower.split()) <= 3:
        return _pick(f"ack_{m}", [
            "Bolo {h}, kuch karna hai kya?",
            "Haan {h}, aage kya scene hai?",
            "Sun rahi hoon {h} — koi kaam ya bas baat karni hai?",
            "Got it, {h}! Next command ready hai.",
        ], honorific, name)

    # General rotating conversation fallback (ZERO nagging about Gemini key!)
    return _pick(f"gen_{m}", {
        "normal": [
            "Interesting baat hai, {h}! Is par thoda aur batao — ya koi action lena hai?",
            "Samajh gayi {h}. Kuch specific karwana ho ya bas chill baat karni ho, dono ready hain!",
            "Solid point, {h}. Aage kya soch rahe ho?",
            "Suna maine, {h}! Aur detail do ya agla command bolo.",
        ],
        "funny": [
            "Arre waah {h}, ye baat toh mast thi! Isko meme bana dein kya?",
            "Full plot twist laga {h}! Aage ki kahani sunao.",
            "Hahaha samajh gayi {h}, dimaag full filmy chal raha hai aaj!",
            "Vibe toh 10/10 hai {h}! Aur kuch dhamaka hai?",
        ],
        "roast": [
            "Sun liya {h} — waise baat thodi over-smart thi, par chalta hai mere samne!",
            "Achha ji {h}, bada deep thought aa gaya aaj! Coffee zyada pi li kya?",
            "Hmm {h}, ye sunke mera CPU 2 second sochne lag gaya ki smile karoon ya roast!",
            "Nice try {h}, par mere aura ko beat karne ke liye thoda aur practice lagega.",
        ],
        "serious": [
            "Samajh gayi, {h}. Iska practical next step batao, main assist karne ko ready hoon.",
            "Noted, {h}. Koi concrete action chahiye toh seedha bol do.",
            "Baat clear hai, {h}. Full focus se sun rahi hoon.",
        ],
    }[m], honorific, name)
