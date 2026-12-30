# J.A.R.V.I.S. / F.R.I.D.A.Y. `v2.0.0` Redesign Spec

## 1. Intent & Why
Real-world testing on Vivo V2321 (Android 15) revealed five high-impact gaps:
1. Gemini failed silently because Android lacked a **Model Name** input, defaulted to `gemini-2.5-flash` with a tight `320`-token cap + strict JSON mode, hid real HTTP error text, and had no **Test Connection** button.
2. Home screen had visual clutter (`Normal / Funny / Roast / Serious` chips + 8 quick-action chips) instead of a clean Stark HUD with **100% automatic backend mood detection**.
3. `"open youtube and play <song>"` only opened search results rather than playing the video.
4. Screen reading (`readScreenText(500)`) returned truncated, unstructured text and STT locked a single locale (`en-IN` OR `hi-IN`) instead of handling mixed Hindi/English/Hinglish.
5. Assistant blindly defaulted to `"boy"` (`Boss/Sir`) and mixed feminine/masculine Hindi self-verbs instead of verifying user gender first.

## 2. Goals, Non-Goals & Constraints
- **Goals:**
  - **Approach A (Selected):** Ultra-clean minimal Arc Reactor Home HUD + single crisp caption/transcript + sleek bottom Voice/Text dock + collapsible drawers.
  - **Permanent Gemini Config (`gemini-3.5-flash-lite` default):** Editable **API Key** + **Model Name** (quick picks: `gemini-3.5-flash-lite`, `gemini-2.5-flash-lite`, `gemini-2.5-flash`, `gemini-2.0-flash`) stored permanently in **Android Keystore AES-256-GCM** / **Windows DPAPI**, with a real **Test Connection** button showing exact HTTP status/error.
  - **Offline-First Guarantee:** Zero API key required for core device control, app launching, YouTube play, screen reading, alarms/timers, calendar/SMS, weather/news, notes/todos, and improved offline Hinglish chat.
  - **100% Backend Auto-Mood & Empathy:** Automatically detects casual chat, humor/mood-fresh, friendly roast, stress/advice (`pareshani`), and mixed task+chat requests.
  - **Accurate Gender & Honorific Handling:** Default `user_gender = "unknown"` until explicitly chosen in Onboarding, Settings, or voice (`"main ladka hoon"` / `"main ladki hoon"`). Neutral mode avoids guessing `Sir`/`Ma'am`.
  - **Real Multi-Step YouTube Play & Structured Screen Reading:**
    - `"open youtube and play <song>"` opens YouTube search AND auto-taps the first playable video result via Accessibility Service (skipping search bar/ads).
    - `JarvisAccessibilityService.readScreenStructured(2000)` returns active app package, input fields, clickable labels, and deduplicated visible text — injected into Gemini context when user references the current app/screen.
  - **Bilingual Hindi / English / Hinglish STT:** Android 13+ multi-language auto-detection (`hi-IN` + `en-IN`) + multi-candidate selection.
- **Non-Goals:** Paid APIs, heavy on-device 7B LLMs/Whisper, silent OS security bypasses.
- **Constraints:** ₹0 free-only, low-RAM laptop safe (`--no-daemon`), no hardcoded secrets, confirm gates for destructive actions.

## 3. Approaches Considered
- **Approach A (Picked — Clean Stark Minimal + Full Gemini AI Core):** Minimal Arc Reactor home screen, zero mode-chip clutter, all tools in drawers, backend auto-mood, full editable Gemini settings + Test Connection.
- **Approach B (Compact Dashboard Home):** Keeps 3–4 shortcut chips on home screen — rejected because user explicitly asked for a clean home screen.

## 4. Implementation Scope (Calls Made)
- `android_app/.../Config.java`, `core_windows/config.py`: Default `gemini_model = "gemini-3.5-flash-lite"`, allow `user_gender = "unknown"`, bump to `2.0.0` (`versionCode = 10`).
- `android_app/.../Persona.java`, `core_windows/persona.py`: Neutral honorific & grammar when `"unknown"`; male verbs for `J.A.R.V.I.S.` (`Ma'am`), female verbs for `F.R.I.D.A.Y.` (`Boss`/`Sir`); list ALL `v1.3`/`v2.0` actions in Gemini system prompt.
- `android_app/.../GeminiClient.java`, `core_windows/brain_gemini.py`: Increase `maxOutputTokens` to `650`, use `x-goog-api-key` header, parse real API error JSON message, support `testConnection()`, strip thinking-token truncation issues gracefully (plain-text JSON extraction fallback).
- `android_app/.../JarvisAccessibilityService.java`: Add `readScreenStructured(int maxChars)` + `clickFirstYouTubeVideo()` helper.
- `android_app/.../PhoneActions.java`, `IntentRouter.java`, `JarvisForegroundService.java`: Add `youtube_play` multi-step action, explicit `switch_persona` voice detection (neutral until confirmed), fix `JarvisForegroundService` handling of `switch_persona` & live screen context injection.
- `android_app/.../SpeechController.java`: Multi-language `hi-IN`/`en-IN` recognition hints (`EXTRA_LANGUAGE_DETECTION_ALLOWED_LANGUAGES` on API 33+, `MAX_RESULTS=3`) + smarter candidate picking.
- `android_app/.../MainActivity.java`, `core_windows/server.py`: Expose/save `gemini_model`, add `testGemini` / `/api/ai/test`, pass structured screen context to Gemini when relevant.
- `shared_hud/index.html`, `shared_hud/css/hud.css`, `shared_hud/js/app.js`, `shared_hud/js/bridge.js`:
  - Remove `mood-bar`, `moodBadge`, and `quickBar` clutter from home screen (clean Stark Minimal layout).
  - Add top AI status pill (`GEMINI` / `GROQ` / `OFFLINE`).
  - Add `Model Name` input + presets (`gemini-3.5-flash-lite`, `gemini-2.5-flash-lite`, `gemini-2.5-flash`, `gemini-2.0-flash`) + `Test Connection` button inside Settings.
  - Onboarding: no pre-selected gender + explicit **Neutral / Skip** option so `Sir`/`Ma'am` is never wrongly assumed.

## 5. Verification Plan
- Python `unittest` suite (including `gemini-3.5-flash-lite` default, neutral/boy/girl persona tests, error parsing, `2.0.0` health).
- Android JUnit (`IntentRouterTest`, `PersonaTest`, `GeminiClientTest`, `OtaUpdaterTest`) + Lint (`0` errors).
- Rebuild `Jarvis.exe` + signed `Jarvis-Android-v2.0.0.apk` + smoke-test `/api/health` → `2.0.0` + publish GitHub Release `v2.0.0` + verify live BOM-free `latest.json`.
