# Feature Implementation Matrix (`v2.1.0` Audit)

Allowed statuses: `IMPLEMENTED_AND_TESTED`, `IMPLEMENTED_NOT_TESTED`, `PARTIALLY_IMPLEMENTED`, `NOT_IMPLEMENTED`, `BLOCKED`.

| Domain / Feature | Platform | Evidence Files | Status | Notes / Gaps |
| --- | --- | --- | --- | --- |
| Auto Persona (`unknown`/neutral default, Boy→`F.R.I.D.A.Y.`, Girl→`J.A.R.V.I.S.`) | Win + Android | `persona.py`, `Persona.java`, `test_persona.py`, `PersonaTest.java` | `IMPLEMENTED_AND_TESTED` | Default `unknown` prevents blind Sir/Ma'am. |
| Auto Mood Detection (normal/funny/roast/serious) | Win + Android | `router.py`, `IntentRouter.java`, `test_router.py`, `IntentRouterTest.java` | `IMPLEMENTED_AND_TESTED` | Moved fully into backend in `v2.0.0`. |
| Rich Offline Hinglish Conversation | Win + Android | `chat_engine.py`, `IntentRouter.java`, `test_router.py` | `IMPLEMENTED_AND_TESTED` | No API key required for core chat. |
| Gemini API Integration (`gemini-3.5-flash-lite` default) | Win + Android | `brain_gemini.py`, `GeminiClient.java`, `test_brain_gemini.py`, `GeminiClientTest.java` | `PARTIALLY_IMPLEMENTED` | Unit-tested with mocks/parsers; live user key handshake `NOT RUN` in automated tests; auto plain-text fallback added in `v2.1.0`. |
| Multi-Provider Router (Groq, OpenRouter, Ollama) | Win (+Groq on Android) | `brain_router.py`, `GeminiClient.java`, `test_v5_modules.py` | `PARTIALLY_IMPLEMENTED` | Fallback paths tested offline; live provider calls require user keys. |
| Speech-to-Text (`hi-IN` / `en-IN` bilingual hints) | Android (+Web Speech on Win) | `SpeechController.java`, `shared_hud/js/app.js` | `IMPLEMENTED_NOT_TESTED` | Implemented for API 33+; real noisy-room Hindi/Hinglish accuracy requires manual field testing. |
| Neural TTS (`edge-tts`) + Android TTS Cleaner | Win + Android | `voice.py`, `SpeechController.java`, `test_voice.py` | `IMPLEMENTED_AND_TESTED` | Windows cleaner & voice selection tested; Android `cleanForSpeech()` lacks dedicated JUnit test. |
| Screen-off Offline Neural Wake-Word | Win + Android | — | `NOT_IMPLEMENTED` | Requires lightweight wake-word model (deferred for 4 GB RAM/battery). |
| Android Dynamic App Launcher (aliases + fuzzy) | Android | `PhoneActions.java`, `IntentRouter.java`, `IntentRouterTest.java` | `IMPLEMENTED_AND_TESTED` | Verified against 238 installed launcher apps on Vivo V2321. |
| Multi-Step In-App Control (`open_app_and_do`, `search_in_app`, `youtube_play`) | Android | `JarvisAccessibilityService.java`, `PhoneActions.java`, `IntentRouter.java` | `PARTIALLY_IMPLEMENTED` | Routing unit-tested; real Accessibility timing varies per third-party app UI update. |
| Structured Screen Reading (`readScreenStructured`) | Android | `JarvisAccessibilityService.java` | `IMPLEMENTED_NOT_TESTED` | Replaces raw 500-char dump; requires interactive app matrix verification. |
| Android Background Voice FGS + Floating Orb | Android | `JarvisForegroundService.java`, `FloatingOrbService.java` | `IMPLEMENTED_NOT_TESTED` | Compiles cleanly & permissions allowed on Vivo; OEM battery killer resilience needs field testing. |
| Android Calendar / SMS / Files / QR / Biometric Lock | Android | `PhoneActions.java`, `MainActivity.java`, `IntentRouterTest.java` | `PARTIALLY_IMPLEMENTED` | Intent routing unit-tested; runtime permission prompts (`READ_CALENDAR`, `READ_SMS`) & Biometric lock need manual device verification. |
| Android Notification Reader | Android | `JarvisNotificationListener.java` | `IMPLEMENTED_NOT_TESTED` | Service OFF on Vivo until user enables OS toggle. |
| Windows App/Volume/Media/Screenshot/Stats/Timers | Win | `actions_win.py`, `test_actions.py` | `IMPLEMENTED_AND_TESTED` | Safe dry-run + live health verified. |
| Windows Audio Devices, Toast, GIF Clip, Retention Cleanup | Win | `system_extras.py`, `test_v13_modules.py` | `IMPLEMENTED_AND_TESTED` | Audio count `2` verified live on `.exe`. |
| Windows Safe Desktop Automation (hotkeys/windows) | Win | `desktop_auto.py`, `test_v1_modules.py` | `IMPLEMENTED_AND_TESTED` | Allowlisted, Emergency-Stop aware. |
| Phone ↔ Laptop Pairing, QR, Sync & Remote Chat | Win + Android | `server.py`, `RemoteLaptopClient.java`, `memory.py`, `test_server.py` | `PARTIALLY_IMPLEMENTED` | Local auth/PIN lockout/revoke/sync unit-tested; LAN uses HTTP (no TLS yet — see `SEC-002`). |
| YouTube Summary, Doc/PDF Q&A, Research Reports, Currency, Crypto, Translate | Win | `media_research.py`, `research.py`, `translator.py`, `test_v13_modules.py` | `IMPLEMENTED_AND_TESTED` | Core parsing & offline Q&A tested; live external APIs subject to free-tier uptime. |
| Office Docs (`.docx`/`.xlsx`/`.pptx`) & PDF Reader | Win | `office_docs.py`, `docs_intel.py`, `test_v1_modules.py`, `test_v5_modules.py` | `IMPLEMENTED_AND_TESTED` | Roundtrip creation & reading tested. |
| Personal Life Hub (Expenses, Habits, Goals, Birthdays, Shopping, Diary, Conflicts) | Win | `life.py`, `test_v5_modules.py`, `test_v1_modules.py` | `IMPLEMENTED_AND_TESTED` | SQLite CRUD & weekly report tested. |
| Custom Routine Builder (`workflows.py`) | Win | `workflows.py`, `test_v13_modules.py` | `IMPLEMENTED_AND_TESTED` | Rejects non-allowlisted actions. |
| Async Agents & Persistent Task Scheduler | Win | `agents.py`, `scheduler.py`, `test_v5_modules.py`, `test_v1_modules.py` | `IMPLEMENTED_AND_TESTED` | Background threads & cancel supported. |
| Read-Only Git / Log / GitHub Helper | Win | `dev_helper.py`, `test_v13_modules.py` | `IMPLEMENTED_AND_TESTED` | No `shell=True`, validated repo regex. |
| Home Assistant Smart Home Client | Win | `smarthome.py`, `test_v5_modules.py` | `PARTIALLY_IMPLEMENTED` | Real REST client; dormant without user HA URL/token; physical hardware unavailable. |
| Telegram Bot & TLS IMAP/SMTP Email | Win | `telegram_bot.py`, `email_client.py`, `test_v1_modules.py` | `PARTIALLY_IMPLEMENTED` | Dormant without user credentials; send confirmation gated. |
| Windows DPAPI & Android Keystore AES-256-GCM | Win + Android | `security.py`, `SecureStore.java` | `PARTIALLY_IMPLEMENTED` | Active; Windows `protect_secret()` fallback gap logged as `SEC-008`. |
| Windows App PIN Lock | Win | `server.py:1252-1280` | `PARTIALLY_IMPLEMENTED` | PBKDF2 hash stored; missing brute-force lockout (`SEC-007`). |
| Signed OTA Manifest & Rollback | Win + Android | `ota.py`, `OtaUpdater.java`, `test_ota.py`, `OtaUpdaterTest.java` | `PARTIALLY_IMPLEMENTED` | HTTPS + SHA-256 verified; lacks detached cryptographic signature & swapper rollback (`SEC-003`, `SEC-005`). |
| Heavy Local 7B LLM / Whisper / On-Device CV / AR / Robotics | Win + Android | — | `BLOCKED` | Blocked by 3.92 GB RAM / 2-core Pentium B960 hardware and ₹0 free-only policy. |
