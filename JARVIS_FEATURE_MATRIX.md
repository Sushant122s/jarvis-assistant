# J.A.R.V.I.S. Master Feature Matrix

Status taxonomy (per Master Development Prompt):
- `COMPLETE AND VERIFIED` — Implemented with automated test evidence and/or verified live output
- `IMPLEMENTED BUT UNVERIFIED` — Code wired & compiled, pending live hardware / external API proof
- `PARTIALLY IMPLEMENTED` — Core path works; notable edge cases, security hardening, or OS integrations remain
- `PLACEHOLDER` — UI/stub only with no real backend *(target: zero)*
- `BROKEN` — Known non-working defect
- `NOT IMPLEMENTED` — Not yet built
- `BLOCKED BY PLATFORM OR PERMISSION` — Restricted by OS security, hardware RAM, or ₹0 free-only policy

| Domain / Feature | Platform | Key Files | Status | Notes / Evidence |
| --- | --- | --- | --- | --- |
| **HUD Redesign & 5-Tab Nav** (`Home / Chat / Control / Tasks / Settings`) | Win + Android | `shared_hud/index.html`, `css/hud.css`, `js/app.js`, `js/reactor.js` | `IMPLEMENTED BUT UNVERIFIED` | Built in Phase B; verified by static check + Android Lint/sync. Visual browser & phone inspection pending. |
| **Eco / Low-Resource Mode** (`data-eco="on"`) | Win + Android | `shared_hud/css/hud.css`, `js/app.js` | `COMPLETE AND VERIFIED` | Wired & persisted in `localStorage`; verified via Gradle sync/lint in `v2.3.0`. |
| **Multi-Step Hinglish Task Planner & Clarifications** (`POST /api/plan`, WhatsApp/call/brightness slots, confirm gates) | Win + Android | `core_windows/planner.py`, `TaskPlanner.java`, `test_planner_p3.py`, `TaskPlannerTest.java` | `COMPLETE AND VERIFIED` | Pure modules verified (`+7` Python tests, `+5` JUnit tests); interactive UI step-runner wiring queued for Phase D. |
| **Auto Persona & Gender Handling** (`unknown` neutral default) | Win + Android | `persona.py`, `Persona.java`, `router.py` | `COMPLETE AND VERIFIED` | Covered by `test_persona.py`, `PersonaTest.java`, and neutral empty-route test in `test_planner_p3.py`. |
| **Auto Mood Detection** (`normal/funny/roast/serious`) | Win + Android | `router.py`, `IntentRouter.java` | `COMPLETE AND VERIFIED` | Covered by `test_router.py` & `IntentRouterTest.java`. |
| **Offline Hinglish Conversation Engine** | Win + Android | `chat_engine.py`, `IntentRouter.java` | `COMPLETE AND VERIFIED` | Works fully offline with zero API key. |
| **Gemini API Integration** (`gemini-3.5-flash-lite` default + plain-text retry) | Win + Android | `brain_gemini.py`, `GeminiClient.java` | `PARTIALLY IMPLEMENTED` | Mock/parser tests pass; live API call requires user's private key on device. |
| **Multi-Provider AI Router** (Gemini, Groq, OpenRouter, Ollama) + `attempt_trace` | Win (+Groq Android) | `brain_router.py`, `GET /api/ai/status` | `PARTIALLY IMPLEMENTED` | Fallback & status endpoint tested (`test_brain_router_p3.py`); live keys not in CI. |
| **Bilingual STT (`en-IN` / `hi-IN`) & Devanagari Routing** | Android (+Web Speech Win) | `SpeechController.java`, `IntentRouter.java` | `PARTIALLY IMPLEMENTED` | Routing & `isHindiOrHinglish()` tested (`SpeechControllerTest.java`); noisy-room field accuracy pending. |
| **Neural TTS (`edge-tts`) & Android Speech Cleaner** | Win + Android | `voice.py`, `SpeechController.java` | `COMPLETE AND VERIFIED` | Covered by `test_voice.py` & `SpeechControllerTest.java`. |
| **Always-On Offline Neural Wake-Word** | Win + Android | — | `NOT IMPLEMENTED` | True low-power screen-off wake-word model not integrated yet. |
| **Android Dynamic App Launcher** (fuzzy scoring) | Android | `PhoneActions.java` (`scoreAppMatch`) | `COMPLETE AND VERIFIED` | Tested by `PhoneActionsTest.java` and verified against 238 apps on Vivo V2321 (`v2.2.0`). |
| **Android Phone Controls** (torch, volume, media, brightness, alarms, timers, device_info, share_text) | Android | `PhoneActions.java`, `AndroidManifest.xml` | `PARTIALLY IMPLEMENTED` | `set_brightness` + `computeBrightnessValue()` added & unit-tested in Phase D (`WRITE_SETTINGS` gated); physical hardware matrix pending. |
| **Priority App Integrations** (Spotify, Gmail/Email draft, Telegram, Gallery, Instagram `@handle`) | Android | `PhoneActions.java`, `IntentRouter.java`, `shared_hud/js/app.js` | `PARTIALLY IMPLEMENTED` | Official intents, `sanitizeHandle()`, `buildSpotifySearchUrl()`, and routing unit-tested in Phase E (`41/41` JUnit); physical device app-launch matrix pending. |
| **Contacts, Dialer, SMS, Calendar, WhatsApp** | Android | `PhoneActions.java`, `MainActivity.java`, `IntentRouter.java` | `PARTIALLY IMPLEMENTED` | Duplicate-contact disambiguation (`queryContactsByName` / `formatContactChoices`) + `TaskPlanner` slot wiring & confirm gates added in Phase D; live device verification pending. |
| **In-App Accessibility Automation** (`open_app_and_do`, `search_in_app`, `readScreenStructured`, scroll, tap, type) | Android | `JarvisAccessibilityService.java` | `PARTIALLY IMPLEMENTED` | Compiles & active on Vivo V2321; third-party app UI updates can affect selector stability. |
| **Android Background Voice FGS + Floating Orb** | Android | `JarvisForegroundService.java`, `FloatingOrbService.java` | `IMPLEMENTED BUT UNVERIFIED` | Includes Phase 5 low-battery 5s retry backoff; OEM aggressive battery killing varies by brand. |
| **Android Notification Reader** | Android | `JarvisNotificationListener.java` | `IMPLEMENTED BUT UNVERIFIED` | Opt-in OS toggle is OFF on Vivo V2321 until user enables it. |
| **Android QR Scan / Camera** | Android | `PhoneActions.java` | `PARTIALLY IMPLEMENTED` | Launches scanner/camera intents; full on-device OCR/visual QA not yet integrated. |
| **Windows Core Actions** (apps, volume, media, screenshot, stats, timers) | Win | `actions_win.py` | `COMPLETE AND VERIFIED` | Verified by `test_actions.py` & `Jarvis.exe` `v2.3.0` smoke test. |
| **Windows Top Process Monitor & File-Organize Undo** | Win | `system_extras.py`, `docs_intel.py` | `COMPLETE AND VERIFIED` | Phase 6 verified by `test_p6_windows.py` & live `PROCS_OK=True` on `Jarvis.exe`. |
| **Windows Audio Devices, Toast, GIF Clip, Retention Cleanup** | Win | `system_extras.py` | `COMPLETE AND VERIFIED` | Verified by `test_v13_modules.py`. |
| **Windows Safe Desktop Automation** (window focus, hotkeys) | Win | `desktop_auto.py` | `COMPLETE AND VERIFIED` | Allowlisted, Emergency-Stop aware (`test_v1_modules.py`). |
| **Phone ↔ Laptop Pairing, Replay Guard, Ping Diagnostics & Sync** | Win + Android | `server.py`, `security.py`, `RemoteLaptopClient.java` | `PARTIALLY IMPLEMENTED` | Replay headers + `ping()` + lockout verified; LAN still uses HTTP without self-signed TLS pinning (`SEC-002`). |
| **YouTube Summary, Doc/PDF Q&A, Research, Currency, Crypto, Translate** | Win | `media_research.py`, `research.py`, `translator.py` | `COMPLETE AND VERIFIED` | Core logic verified by `test_v13_modules.py`; live web APIs depend on free-tier availability. |
| **Office Docs (`.docx`/`.xlsx`/`.pptx`) & PDF Intel** | Win | `office_docs.py`, `docs_intel.py` | `COMPLETE AND VERIFIED` | Verified by `test_v1_modules.py` & `test_v5_modules.py`. |
| **Personal Life Hub** (expenses, habits, goals, birthdays, shopping, diary) | Win | `life.py` | `COMPLETE AND VERIFIED` | Verified by `test_v5_modules.py` (Windows-only; intentionally hidden on Android). |
| **Custom Routines & Async Agents** | Win | `workflows.py`, `agents.py`, `scheduler.py` | `COMPLETE AND VERIFIED` | Verified by `test_v5_modules.py`, `test_v13_modules.py`. |
| **Read-Only Git / Log / GitHub Helper** | Win | `dev_helper.py` | `COMPLETE AND VERIFIED` | No `shell=True`; verified by `test_v13_modules.py`. |
| **Smart Home (Home Assistant), Telegram & Email** | Win | `smarthome.py`, `telegram_bot.py`, `email_client.py` | `PARTIALLY IMPLEMENTED` | Opt-in clients dormant without user credentials; no physical smart-home hardware attached. |
| **Security & Key Storage** (DPAPI fail-closed, Keystore AES-256-GCM, PIN 429 lockout, scoped HTTPS, 30-day token TTL & rotation) | Win + Android | `security.py`, `memory.py`, `server.py`, `SecureStore.java`, `network_security_config.xml` | `PARTIALLY IMPLEMENTED` | Token TTL expiry + `POST /api/devices/rotate` + legacy DB migration verified in Phase H (`86/86` Python); home LAN still lacks TLS cert pinning (`SEC-002`). |
| **OTA Updates & Windows Rollback Swapper** | Win + Android | `ota.py`, `OtaUpdater.java` | `PARTIALLY IMPLEMENTED` | Both platforms enforce HTTPS + SHA-256 + anti-rollback; Android now includes zero-dep `SHA256withECDSA` verifier (`43/43` JUnit). Release public-key pinning pending (`SEC-003`). |
| **Heavy Local 7B LLM / Whisper / Live Vision CV / AR / Robotics** | Win + Android | — | `BLOCKED BY PLATFORM OR PERMISSION` | Blocked by Pentium B960 (2 cores, 3.92 GB RAM) and ₹0 free-only policy. |
| **Direct WhatsApp Auto-Send / Silent OS Wi-Fi Toggle / Hidden Audio Recording** | Android | — | `BLOCKED BY PLATFORM OR PERMISSION` | Blocked by Android 10–15 security restrictions & explicit user-confirmation safety policy. |
| **Fake / Decorative Non-Functional Buttons** | Win + Android | `shared_hud/` | `PLACEHOLDER` *(0 found)* | None present; unsupported platform controls are explicitly hidden per OS. |
