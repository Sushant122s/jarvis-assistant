# J.A.R.V.I.S. Complete Forensic Audit

- **Repository:** `https://github.com/Sushant122s/jarvis-assistant`
- **Owner / Brand:** Sushant Pandey
- **Audit Baseline Commit:** `4ba1a32` (`HEAD`, `VERSION` = `2.3.0`, Android `versionCode` = `13`)
- **Remote `origin/master`:** `99ac8f5` (`v0.4.0` — local `master` is ahead because non-TTY `git push` cannot prompt for credentials)
- **Live Published GitHub Release:** `v2.2.0` (`v2.3.0` upload hit GitHub `HTTP 502` / SSL timeout, leaving a Draft)
- **Audit Date:** 2026-12-30
- **Hardware Context:** Windows 10 host (Intel Pentium B960, 2 cores, 3.92 GB RAM), Python 3.13, JDK 21, Gradle 8.9, Android SDK 34; physical Android test device Vivo V2321 (Android 15, last installed `v2.2.0`)

---

## 1. Repository Inventory & Line Counts

### 1.1 Windows Core (`core_windows/` — 31 Python files)
| File | Lines | Responsibility |
| --- | ---: | --- |
| `server.py` | 1416 | Stdlib HTTP API server (75+ `/api/*` routes), auth, pairing, replay guard, static HUD serving |
| `actions_win.py` | 522 | Allowlisted Windows actions (apps, volume, media, screenshot, stats, timers, weather, news) |
| `memory.py` | 445 | SQLite persistent memory (notes, to-dos, facts, style tokens, devices, audit logs) |
| `life.py` | 439 | Expenses, budget, habits, goals, birthdays, shopping, diary, weekly report |
| `router.py` | 356 | Hinglish/English/Hindi intent router and mood detection (`normal`, `funny`, `roast`, `serious`) |
| `ota.py` | 227 | GitHub Releases `latest.json` checker, SHA-256 check, anti-rollback check, PowerShell backup/rollback swapper |
| `media_research.py` | 227 | YouTube summary helper, feed alerts |
| `brain_gemini.py` | 217 | Gemini REST client (`gemini-3.5-flash-lite` default), structured payload parsing, plain-text retry |
| `chat_engine.py` | 214 | Rich offline Hinglish conversational engine across moods |
| `docs_intel.py` | 202 | Document Q&A, duplicate scan, safe folder organize with undo journal |
| `brain_router.py` | 197 | Multi-provider router (Gemini, Groq, OpenRouter, Ollama, offline fallback) + `attempt_trace` |
| `research.py` | 191 | Research reports, currency converter, crypto prices, Wikipedia lookup |
| `main.py` | 156 | Desktop launcher & tray lifecycle |
| `agents.py` | 155 | Async background workflow runner with cancel support |
| `system_extras.py` | 152 | Audio devices, desktop toast, GIF screen clip, top process monitor |
| `config.py` | 146 | Root `VERSION` reader, DPAPI-aware config persistence |
| `security.py` | 143 | Fail-closed DPAPI `protect_secret()`, `ReplayGuard` (timestamp+nonce), prompt-injection scanner |
| `office_docs.py` | 132 | `.docx`, `.xlsx`, `.pptx` generation/reading |
| `voice.py` | 128 | `edge-tts` neural TTS wrapper & speech cleaner |
| `scheduler.py` | 124 | Persistent reminders/scheduler |
| `desktop_auto.py` | 119 | Allowlisted window focus & hotkey automation |
| `persona.py` | 113 | Persona profiles (`unknown` neutral default, `boy`→F.R.I.D.A.Y., `girl`→J.A.R.V.I.S.) |
| `dev_helper.py` | 106 | Read-only Git status, log analyzer, GitHub issues lookup (no `shell=True`) |
| `workflows.py` | 103 | Custom routine builder with action allowlist |
| `proactive.py` | 100 | Low battery/budget/system proactive alert generator |
| `email_client.py` | 97 | TLS IMAP/SMTP client (opt-in, dormant without credentials) |
| `vision.py` | 94 | Image/screenshot analysis helper |
| `telegram_bot.py` | 77 | Opt-in Telegram bot polling (dormant without token) |
| `translator.py` | 68 | Free translation wrapper (MyMemory) |
| `smarthome.py` | 50 | Home Assistant REST client (opt-in, dormant without URL/token) |
| `__init__.py` | 0 | Package marker |

### 1.2 Shared HUD (`shared_hud/` — 6 files, single source of truth)
| File | Lines | Responsibility |
| --- | ---: | --- |
| `js/app.js` | 1482 | State management, voice loop, drawers, modals, settings, Android native events |
| `css/hud.css` | 586 | Current Stark HUD styles, mood themes, responsive mobile rules, Eco mode |
| `index.html` | 553 | DOM shell, boot/onboarding overlays, drawers, modals |
| `js/reactor.js` | 301 | Canvas Arc Reactor visualizer (`idle`, `listening`, `thinking`, `speaking`) |
| `js/bridge.js` | 188 | Unified transport (Windows HTTP API + Android `AndroidBridge`) |
| `js/sfx.js` | 93 | WebAudio procedural sci-fi sound effects |

### 1.3 Android App (`android_app/app/src/main/java/com/jarvis/assistant/` — 16 Java files)
| File | Lines | Responsibility |
| --- | ---: | --- |
| `PhoneActions.java` | 861 | 48+ action handlers (apps, torch, volume, media, alarms, contacts, dial, SMS, calendar, QR, Accessibility dispatch) |
| `IntentRouter.java` | 673 | Hinglish/Hindi/English intent recognition, Devanagari patterns, multi-step `open_app_and_do` |
| `MainActivity.java` | 575 | Hardened local WebView (`allowFileAccess=false`), JS bridge, biometric lock, runtime permissions |
| `GeminiClient.java` | 314 | HTTPS Gemini & Groq REST client, strict action allowlist stripping `shell_exec`, plain-text retry |
| `SpeechController.java` | 302 | Android `SpeechRecognizer` (en-IN/hi-IN) + `TextToSpeech` + `cleanForSpeech()` |
| `MemoryDbHelper.java` | 298 | Pure SQLite DB (notes, to-dos, facts, style tokens, chat history) |
| `JarvisAccessibilityService.java` | 254 | User-approved screen reader, scroll, tap text, type text, global nav |
| `JarvisForegroundService.java` | 223 | Microphone FGS for background listening + low-battery 5s retry backoff |
| `RemoteLaptopClient.java` | 211 | LAN pairing, RFC1918 host validation, `X-Jarvis-Timestamp`/`X-Jarvis-Nonce` replay headers, `ping()` |
| `Persona.java` | 140 | Gender/honorific/mood persona logic matching Windows |
| `OtaUpdater.java` | 132 | HTTPS APK download, SHA-256 verification, `ApkFileProvider` installer |
| `FloatingOrbService.java` | 126 | Optional overlay floating orb (requires `SYSTEM_ALERT_WINDOW`) |
| `Config.java` | 111 | SharedPreferences non-secret config + version metadata |
| `SecureStore.java` | 78 | Android Keystore AES-256-GCM encrypted key storage (`.commit()`) |
| `JarvisNotificationListener.java` | 50 | Optional RAM-only recent notifications reader |
| `ApkFileProvider.java` | 35 | Minimal zero-dependency `FileProvider` for OTA APK install |

---

## 2. Architecture & Code Quality Findings

1. **Monolithic UI Controller & Server (`ARCH-001`):** `shared_hud/js/app.js` (1482 lines) and `core_windows/server.py` (1416 lines) concentrate many features in single files. Future phases (Phase C–G) should split `server.py` into route modules and `app.js` into tab/view modules without breaking API contracts.
2. **Pre-Redesign HUD Navigation (`UI-001`):** The `v2.3.0` HUD puts 6 tiny emoji icon buttons in the mobile top bar and relies on right-side slide-over drawers for everything (`Command Palette`, `Memory`, `Life Hub`, `Agents`, `Security`, `Settings`). There is no clean bottom 5-tab navigation (`Home`, `Chat`, `Control`, `Tasks`, `Settings`), no full-screen chat view, and no `EXECUTING` visual orb state. **Addressed in Phase B.**
3. **Android App Parity Gap (`PAR-001`):** Windows-only modules (`Life Hub`, `Agents`, `Research Reports`, `Smart Home`, `Office Docs`, `Dev Helper`) are intentionally hidden on Android so zero dead buttons appear, keeping Android focused on genuine phone intelligence.
4. **Hardened Security Improvements Completed in Phases 0–8:**
   - Scoped `network_security_config.xml` enforces HTTPS on all external AI/OTA/research domains while temporarily permitting RFC1918 home LAN pairing (`SEC-001` mitigated).
   - Fail-closed `security.protect_secret()` refuses plaintext fallback on DPAPI failure (`SEC-008` fixed).
   - `POST /api/security/unlock` enforces 5-fail / 60s HTTP 429 lockout (`SEC-007` fixed).
   - `ReplayGuard` + Android `X-Jarvis-Timestamp` / `X-Jarvis-Nonce` headers protect paired LAN requests.
   - `ota.generate_swapper_script()` escapes PowerShell paths and creates backup/rollback copy (`SEC-005` fixed).
   - `android_app/build_apk.ps1` fails hard if `release.jks` is missing (`SEC-004` fixed).
   - Gradle `lint { abortOnError = true }` enforced (`SEC-006` fixed).
5. **Remaining Security & Quality Gaps:**
   - `SEC-002`: Home LAN pairing still uses plain HTTP (needs optional self-signed TLS cert pinned during QR pairing).
   - `SEC-003`: `latest.json` OTA manifest uses HTTPS + SHA-256 + anti-rollback version floor, but lacks a detached Ed25519 asymmetric signature.
   - `SEC-009`: Loopback desktop HTTP endpoints accept unauthenticated local-machine requests unless App PIN Lock is enabled.
   - `REL-001`: GitHub `origin/master` remains at `99ac8f5` (`v0.4.0`) due to non-TTY `git push` credential failure; remote CI has not run on `v0.5.0`–`v2.3.0`.
   - `QA-001`: Android `MemoryDbHelper`, `SecureStore`, duplicate-contact disambiguation, and live Gemini/Groq API handshakes lack automated test coverage.
   - `CLEANUP`: Stray empty root file ` + .commit.sha[0` created by an earlier PowerShell quoting error was removed safely during this audit.

---

## 3. Disconnected / Placeholder / Fake Control Check

- **Zero fake UI buttons found** in `shared_hud/index.html` after inspecting `app.js` and `bridge.js`.
- Windows-only drawers (`btnLife`, `btnAgents`, `btnSecurity`, `winLanSection`) are explicitly hidden on Android via `bridge.isAndroid`.
- Android-only sections (`androidBgSection`, `androidPairSection`, `btnSyncLaptop`) are hidden on Windows.
- `targetSwitch` (`PHONE`/`LAPTOP`) is hidden on Android unless `laptop_paired === true`.
- Minor cleanup opportunity: `shared_hud/js/app.js` still references `$("quickBar")` which is no longer present in `index.html` (safe null-check, removed during Phase B).

---

## 4. Next Phase Priority

1. **Phase B (Implemented in this batch):** Midnight-navy/electric-blue/cyan/violet glass design system, 5-tab bottom navigation (`Home`, `Chat`, `Control`, `Tasks`, `Settings`), real `EXECUTING` orb state, clean zero-clutter Home screen.
2. **Phase C:** Modularize `app.js` and improve natural Hindi/Hinglish multi-turn slot filling & clarification prompts.
3. **Phase D–E:** Physical-device verification of duplicate-contact disambiguation, SMS/Calendar runtime permission flows, Accessibility scripts across WhatsApp/YouTube/Spotify/Instagram/Maps.
4. **Phase H:** Self-signed LAN TLS cert pinning (`SEC-002`), detached Ed25519 OTA manifest signing (`SEC-003`), and interactive `git push origin master` (`REL-001`).
