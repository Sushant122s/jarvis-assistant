# J.A.R.V.I.S. Feature Status Inventory

Classification: `VERIFIED WORKING` | `PARTIALLY WORKING` | `BROKEN` | `MISSING` | `UNVERIFIED`

| # | Feature | Platform | Status | Evidence / Notes |
| ---: | --- | --- | --- | --- |
| 1 | Persona calibration (`unknown`/Boy/Girl, custom name, mood palette) | Win + Android | `VERIFIED WORKING` | `test_persona.py`, `PersonaTest.java`, neutral empty-input fix verified |
| 2 | Hinglish/English/Hindi intent routing & mood detection | Win + Android | `VERIFIED WORKING` | `test_router.py`, `IntentRouterTest.java` (incl. Devanagari) |
| 3 | Offline Hinglish conversational engine | Win + Android | `VERIFIED WORKING` | Works with zero API key (`chat_engine.py`, `IntentRouter.java`) |
| 4 | Multi-step `TaskPlanner` + clarifications + `POST /api/plan` | Win + Android | `VERIFIED WORKING` | `test_planner_p3.py` (+7), `TaskPlannerTest.java` (+5); Android multi-step loop added |
| 5 | Gemini / Groq / OpenRouter / Ollama AI router & fallback trace | Win (+Groq Android) | `PARTIALLY WORKING` | Mock/parser/status tests pass; live API handshakes `UNVERIFIED` (requires user keys) |
| 6 | Speech-to-Text (`en-IN` / `hi-IN`) & neural/OS TTS + cleaner | Win + Android | `PARTIALLY WORKING` | Cleaners & locale detection tested; noisy-room field accuracy `UNVERIFIED` |
| 7 | Wake-word (screen-off offline neural) | Win + Android | `MISSING` | Requires lightweight wake-word model within RAM/battery limits |
| 8 | Dynamic installed app launcher (fuzzy + alias + package) | Android | `VERIFIED WORKING` | `PhoneActionsTest.java` + previously verified on 238 apps (Vivo V2321) |
| 9 | Device controls (`torch`, `volume`, `media_control`, `device_info`, `share_text`, `set_brightness`, `speakerphone`) | Android | `PARTIALLY WORKING` | Pure helpers & routing verified (`44/44` JUnit); physical hardware check pending |
| 10 | 1-Tap Android Permissions Checklist (11 live statuses) | Android | `UNVERIFIED` | Wired in `MainActivity.java` + `app.js` (`HUD_STATIC_CHECK=OK`); pending real device test |
| 11 | WhatsApp contact lookup, duplicate disambiguation, message draft & confirm | Android | `PARTIALLY WORKING` | Slot parsing, disambiguation formatting & confirm gate tested; live WhatsApp UI test pending |
| 12 | Instagram open + `@handle` profile link + Accessibility scroll/search | Android | `PARTIALLY WORKING` | Official link + `sanitizeHandle()` tested; live in-app reel/navigation check pending |
| 13 | YouTube search/play + Accessibility first-video auto-play | Android | `PARTIALLY WORKING` | Routing tested; real YouTube UI selector stability needs ongoing physical testing |
| 14 | Call & SMS workflows + speakerphone | Android | `PARTIALLY WORKING` | Confirm-gated `make_call`, `open_sms`, `speakerphone` tested; incoming call/end-call restricted by OS |
| 15 | Spotify play, Email/Gmail draft, Telegram draft, Gallery open | Android | `PARTIALLY WORKING` | Official intents + URL builder tested; live app-launch matrix pending |
| 16 | Memory search, Notes/To-Dos CRUD, Fact add/edit/delete, Duplicate-key guard, Export/Wipe | Win + Android | `VERIFIED WORKING` | End-to-end API + SQLite tested (`test_mission_fixes.py`); `HUD_STATIC_CHECK=OK` |
| 17 | Conversation history persistence (hydrate on startup) & Clear Chat | Win + Android | `VERIFIED WORKING` | `clear_turns` API + SQLite tested; UI hydration wired (`turnsHydrated`) |
| 18 | Device pairing, 30-day token TTL, owner-scoped rotation, expiry & revoke | Win + Android | `VERIFIED WORKING` | Full lifecycle tested in `test_mission_fixes.py` & `test_security_p2.py` |
| 19 | Home LAN TLS cert pinning | Win + Android | `MISSING` | Tracked as `SEC-002`; currently HTTP on RFC1918 LAN only |
| 20 | Windows apps, volume, media, screenshot, stats, timers, top processes, organize undo | Win | `VERIFIED WORKING` | `test_actions.py`, `test_p6_windows.py`, live `Jarvis.exe` `v2.6.0` smoke test |
| 21 | Windows Life Hub, Research, Docs/PDF Q&A, Office docs, Routines, Agents, Dev Helper | Win | `VERIFIED WORKING` | `test_v1_modules.py`, `test_v5_modules.py`, `test_v13_modules.py` |
| 22 | Smart Home (Home Assistant), Telegram bot, IMAP/SMTP Email | Win | `PARTIALLY WORKING` | Opt-in clients implemented; dormant without user credentials/hardware |
| 23 | Midnight-navy 5-Tab HUD (`Home/Chat/Control/Tasks/Settings`), `EXECUTING` orb, Eco Mode | Win + Android | `PARTIALLY WORKING` | Static check (`204` IDs, `0` missing) + Gradle sync/lint pass; visual device review pending |
| 24 | Signed OTA (`v2.6.0` live), anti-rollback, backup/rollback swapper, ECDSA verifier | Win + Android | `PARTIALLY WORKING` | Live `latest.json` verified (`BOM=False`); release public key not pinned yet (`SEC-003`) |
| 25 | Heavy local 7B LLM / Whisper / AR / Robotics | Win + Android | `MISSING` | Out of scope on Pentium B960 (3.92 GB RAM) & ₹0 free-only policy |
| 26 | Known Broken Features | Win + Android | **0 confirmed** | None currently reproducing in `89` Python + `44` Android unit tests |
