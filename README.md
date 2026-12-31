# J.A.R.V.I.S. / F.R.I.D.A.Y. — Personal Aura Assistant

A lightweight, **₹0 free-only** Iron Man–style personal assistant for **Windows (`.exe`)** and **Android (`.apk`)**, sharing one glowing Arc Reactor HUD (`shared_hud/`).

## Features
- **Auto-Persona & Real Human Voice**
  - **Boy / Male user** → **`F.R.I.D.A.Y.`** (female persona, `hi-IN-SwaraNeural` / `en-IN-NeerjaNeural`, calls you **Boss / Sir**).
  - **Girl / Female user** → **`J.A.R.V.I.S.`** (male persona, `hi-IN-MadhurNeural` / `en-IN-PrabhatNeural`, calls you **Ma'am**).
  - Neural voice via `edge-tts` online (and streamed from paired laptop to Android); automatic offline OS TTS fallback.
- **4 Mood-Reactive Aura Themes**
  - **Normal** (`#00E5FF` Cyan), **Funny / Majakiya** (`#B388FF` Electric Purple), **Roast** (`#FF3D00` Fire Red), **Serious** (`#FFD54F` Gold).
  - Auto-detects mood and intent (**Task / Chat / Mix**) from Hinglish, Hindi, and English.
- **Local Learning & Memory**
  - Learns your speaking style/slang, facts, notes, to-dos, and recent turns in local SQLite (`%APPDATA%\Jarvis\jarvis_memory.db` on Windows; app internal storage on Android).
  - Full view, edit, delete, JSON export/import, and confirm-gated wipe.
- **Safe System Powers**
  - **Windows (`Jarvis.exe`):** Apps open/close, volume/media, screenshot preview, CPU/RAM/Disk/Battery stats, folders/file search, clipboard, timers, Open-Meteo weather, RSS news, web search, and confirm-gated power actions (`sleep`/`restart`/`shutdown`).
  - **Android (`Jarvis-Android-v2.8.0.apk`):** Midnight-navy **5-Tab HUD** (`Home`, `Chat`, `Control`, `Tasks`, `Settings`) with glowing electric-blue/cyan/violet orb & real `EXECUTING` state, **persistent chat history + Clear Chat**, **Memory Search + Fact Add/Edit**, **11-row 1-Tap Permissions Checklist**, Eco Mode, **Neutral/Boy/Girl onboarding**, **multi-step Hinglish `TaskPlanner` runner & clarifications**, **`speakerphone`, `set_brightness` (`WRITE_SETTINGS`), duplicate-contact disambiguation**, **priority app intents (Spotify, Email draft, Telegram, Gallery, Instagram `@handle`)**, **OTA anti-rollback + `SHA256withECDSA` verifier**, **Gemini `3.5-flash-lite` editable Model Name + Key + Test Connection + auto plain-text retry**, **`open_app_and_do` / `search_in_app` / YouTube play**, **`device_info` / `media_control` / `share_text`**, **structured screen reader**, **bilingual `hi-IN`/`en-IN` STT**, dynamic ALL-apps launcher, **Calendar, SMS inbox, File/Photo search, QR scanner hook, Biometric Lock**, Battery-aware Background Voice Service + Floating Orb, Accessibility in-app control, and Wi-Fi + PIN + replay-protected + owner-scoped 30-day token TTL/rotation remote laptop link (`Test Link` RTT ping).
- **Optional Smart AI Brain:** Add your own **free Gemini API key** inside **⚙ Settings → AI Brain** (stored locally / encrypted in Android Keystore — never hardcoded or committed to Git). *Note: free tier has rate limits.*
- **OTA Update Foundation:** Dormant until you publish a public GitHub repo. Uses `latest.json` + HTTPS-only download + mandatory **SHA-256 verification** before updating.

---

## Quick Start

### Windows (`Jarvis.exe`)
1. Run `dist\Jarvis\Jarvis.exe`.
2. Skip or watch the boot animation, pick **Boy (F.R.I.D.A.Y.)** or **Girl (J.A.R.V.I.S.)**, and enter your name.
3. Press **`Ctrl+Space`** anytime to summon the HUD; tap the Arc Reactor or mic to speak, **`Esc` / Stop** to interrupt.
4. Close the window to keep Jarvis running in the system tray (right-click tray → **Quit Jarvis** to exit).

### Android (`Jarvis-Android-v2.8.0.apk`)
1. Copy `dist\android\Jarvis-Android-v2.8.0.apk` to your Android 8.0+ phone and install (or run `adb install dist\android\Jarvis-Android-v2.8.0.apk`).
2. To control your laptop over home Wi-Fi:
   - On Windows: **⚙ Settings → Enable LAN Remote Mode**, set a **6-digit PIN**, and **Save Settings**.
   - On Android: **⚙ Settings → Pair with Windows Laptop**, enter the laptop's `IP:port` and **6-digit PIN**, then tap **Pair Laptop**.

> **Backup your Android signing key:** Back up `android_app\release.jks` and `android_app\keystore.properties` somewhere safe **outside Git**. Losing them prevents in-place OTA updates without uninstalling.

---

## Security & Privacy Notes
- Zero secrets hardcoded in code, `.exe`, `.apk`, or Git.
- AI responses cannot execute raw shell commands — all actions pass a strict typed allowlist.
- Destructive actions (`sleep`, `restart`, `shutdown`, `memory_wipe`, `make_call`) always require an **explicit UI tap/click confirmation**.
- Windows LAN server is **OFF by default** (`127.0.0.1` only); when enabled, requires a salted PBKDF2 6-digit PIN exchanged for a persistent revocable Bearer token with brute-force lockout (5 fails → 60s). Use only on trusted home Wi-Fi.
- Android WebView serves only bundled local assets (`file:///android_asset/hud/`) with external navigation routed to the system browser.

---

## Local Testing & Rebuilding

```powershell
# Python unit tests (Windows core)
python -m unittest discover -s tests -v

# Rebuild Windows Jarvis.exe
powershell -NoProfile -ExecutionPolicy Bypass -File core_windows\build_exe.ps1

# Test, lint, and rebuild signed Android APK (low-RAM safe: --no-daemon)
powershell -NoProfile -ExecutionPolicy Bypass -File android_app\build_apk.ps1

# Bundle local release zip + APK + SHA256SUMS.txt + OTA latest.json
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\prepare_release.ps1 -Repo "<owner>/<repo>"
```

---

## Publishing Later to GitHub Releases (OTA Activation)
1. Create a public GitHub repository (`<owner>/<repo>`).
2. Double-check `git status` shows **no** `.env`, `config.json`, `*.db`, `release.jks`, or `keystore.properties`.
3. Set `OTA_REPO = "<owner>/<repo>"` in `core_windows/config.py` and `android_app/app/src/main/java/com/jarvis/assistant/Config.java` (or enter in Settings).
4. Rebuild `.exe` and `.apk`, then run:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\prepare_release.ps1 -Repo "<owner>/<repo>" -Changelog "What's new..."
   ```
5. Push your repo and create a GitHub Release uploading **all 4 files** from `dist\release\`:
   - `Jarvis-Windows-vX.Y.Z.zip`
   - `Jarvis-Android-vX.Y.Z.apk`
   - `SHA256SUMS.txt`
   - `latest.json`
6. Users can now tap **Check Updates** inside Jarvis to verify SHA-256 and update cleanly!
