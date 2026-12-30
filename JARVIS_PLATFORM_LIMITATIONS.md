# J.A.R.V.I.S. Platform Limitations & Policy Constraints

- **Last Updated:** 2026-12-30
- **Purpose:** Transparently document real OS, hardware, policy, and environment limits so JARVIS never over-promises unsupported capabilities.

---

## 1. Android Platform Restrictions (API 26–34 / Android 14–15)
- **System Toggles (Wi-Fi / Bluetooth / Mobile Data):** Android 10+ forbids third-party apps from toggling Wi-Fi or radios silently; JARVIS opens the official Android settings panel instead.
- **Direct Auto-Sending Messages / Placing Sensitive Actions:** JARVIS enforces explicit confirmation gates for calls, SMS/WhatsApp sends, shutdown, and memory wipes. Hidden scraping or credential extraction is never used.
- **Background Listening & OEM Battery Killers:** Android 14/15 requires a visible `foregroundServiceType="microphone"` notification (`JarvisForegroundService`). Aggressive OEM battery managers (e.g., Vivo FuntouchOS, MIUI, ColorOS) can still suspend background services unless the user sets battery mode to Unrestricted.
- **No Hidden Recording:** Always-On listening is strictly opt-in, visibly indicated in the UI + notification, and never records secretly.
- **Screen-Off Neural Wake-Word:** Not implemented; continuous microphone recognition consumes battery and can be throttled by the OS when the screen is off.
- **Accessibility Service Fragility:** Third-party app updates (WhatsApp, YouTube, Instagram, Spotify) can change view hierarchies and break text/node selectors. JARVIS falls back cleanly to intents/explanations rather than pretending success.
- **Notification Access (`JarvisNotificationListener`):** Must be enabled manually by the user in Android Settings; notifications are kept in RAM only and never uploaded.
- **Runtime Permissions:** `RECORD_AUDIO`, `CAMERA`, `CALL_PHONE`, `READ_CONTACTS`, `READ_CALENDAR`, `READ_SMS`, `POST_NOTIFICATIONS`, and `SYSTEM_ALERT_WINDOW` all require explicit OS grants.

---

## 2. Windows Host & Hardware Constraints
- **Current Build/Test Machine:** Intel Pentium B960 (2 cores, 3.92 GB RAM, Windows 10).
- **No Heavy Local LLMs / Docker / AVD Emulators:** Running 7B+ local LLM models, local Whisper large, or Android emulators is impractical on 3.92 GB RAM. Cloud inference uses user-supplied free-tier keys (Gemini / Groq / OpenRouter) or optional remote Ollama.
- **Low-RAM Build Rule:** Gradle must always run sequentially with `--no-daemon`; Eco / Low-Resource Mode (`data-eco="on"`) is built into the HUD to drop heavy blur/grid FX on low-end GPUs.
- **Windows DPAPI Scope:** Secrets encrypted with `protect_secret()` are tied to the current Windows user profile (`CurrentUser` scope) and fail closed if DPAPI fails.

---

## 3. Strict ₹0 Free-Only & Privacy Policy
- Zero paid APIs, subscriptions, cloud servers, or billing-required SDKs are added.
- External free services (Gemini free tier, Groq free tier, OpenRouter free models, Open-Meteo, CoinGecko, Frankfurter, MyMemory, Wikipedia, GitHub Releases) are optional and subject to provider rate limits/uptime.
- Offline Hinglish chat, local notes/to-dos, local Windows/Android device controls, and memory work **without any API key**.

---

## 4. Network, Security & Release Constraints
- **Home LAN Pairing (`SEC-002`):** Pairing between Android and `Jarvis.exe` runs over local RFC1918 Wi-Fi HTTP with PIN lockout (5 fails/60s), bearer token auth, and timestamp+nonce replay headers, but does not yet enforce self-signed TLS certificate pinning. External cloud/AI/OTA domains strictly enforce HTTPS via `network_security_config.xml`.
- **OTA Manifest Signing (`SEC-003`):** OTA downloads verify HTTPS + SHA-256 + anti-rollback version floor, but do not yet carry detached Ed25519 asymmetric signatures.
- **Git Push & GitHub Release Environment Limits:**
  - Non-interactive agent shell cannot complete interactive Git HTTPS credential prompts (`git push origin master` fails with exit `128`). Owner must push `master` from an interactive terminal using Git Credential Manager.
  - Earlier `gh release create v2.3.0` encountered transient GitHub `HTTP 502` / SSL handshake timeout, leaving a Draft `v2.3.0`. Published live `Latest` release remains `v2.2.0` until retried.
