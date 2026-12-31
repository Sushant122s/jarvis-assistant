# J.A.R.V.I.S. Remaining Issues & Platform Limitations

- **Date:** 2026-12-31

## 1. Platform & Environment Blockers
1. **No Physical Android Device Attached (`adb devices -l` empty):** Cannot verify real speakerphone routing, runtime permission dialogs, WhatsApp/Instagram/YouTube/Spotify live UI navigation, or `v2.6.0` in-place OTA installation in this session.
2. **No Private Cloud AI Keys in Test Environment:** Live Gemini/Groq/OpenRouter calls remain `UNVERIFIED` by automated tests (free-tier keys belong strictly to the user).
3. **Android OS Restrictions (API 26–34 / Android 14–15):**
   - Silent Wi-Fi/Bluetooth/Mobile Data toggling is blocked (opens Settings panel instead).
   - Automatic WhatsApp/SMS sending without user tap is forbidden by policy and platform design.
   - True screen-off always-on wake-word is throttled by Android Doze and OEM battery managers (e.g., Vivo FuntouchOS).
   - Answering/ending arbitrary cellular calls requires default-dialer role (`RoleManager`) not appropriate for a general assistant.
   - Third-party app UI updates (Instagram, YouTube, WhatsApp) can break Accessibility selectors.
4. **Windows Host Constraints:** Pentium B960 (2 cores, 3.92 GB RAM) precludes Docker, local 7B LLMs, heavy AVD emulators, and heavy JVM security scanners.

## 2. Open Code & Security Items
- **`SEC-002` (High):** Implement optional self-signed TLS certificate pinning during QR LAN pairing.
- **`SEC-003` (High):** Generate offline ECDSA P-256 release signing keypair, pin the public key in `OtaUpdater.java` and `core_windows/ota.py`, and sign `latest.json`.
- **`SEC-009` (Low):** Optional local HUD loopback session token when App PIN Lock is off.
- **`SEC-011` (Low):** Flip `ReplayGuard` headers from optional-when-present to mandatory once old `<v2.3.0` clients are retired.
- **`ARCH-001` (Medium):** Incrementally split `core_windows/server.py` and `shared_hud/js/app.js` into focused modules.
- **`QA-001` (Low):** Add Robolectric/instrumented tests for `MemoryDbHelper`, `SecureStore`, and `JarvisAccessibilityService` when running on a device or higher-RAM CI runner.
- **`CI-001` (Info):** Upgrade GitHub Actions `actions/checkout@v4` & `actions/setup-python@v5` when Node 24-native versions are adopted.
- **`REL-002` (Info):** Package `v2.7.0` after physical-device QA of the latest mission fixes (`turnsHydrated`, `Clear Chat`, fact editing, multi-step runner, `speakerphone`, 11-row permissions checklist, owner-scoped token rotation).
