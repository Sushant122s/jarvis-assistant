# J.A.R.V.I.S. Next Development Roadmap

- **Date:** 2026-12-31
- **Current Live Release:** `v2.7.0` (`versionCode = 17`, includes persistent chat history, `Clear Chat`, saved-fact editing, multi-step `TaskPlanner` runner, `speakerphone`, 11-row permissions checklist, and owner-scoped `/api/devices/rotate`).

## Priority 1 — Physical-Device QA & `v2.7.0` Release
1. Build & publish `v2.7.0` (`versionCode = 17`) containing the mission fixes (chat history hydration, `Clear Chat`, fact editing, multi-step `TaskPlanner` runner, `speakerphone`, 11-row permissions checklist, owner-scoped token rotation).
2. Test on physical Vivo V2321 (Android 15):
   - In-place OTA upgrade from `v2.2.0`/`v2.6.0`
   - 5-tab navigation & Eco Mode visual layout
   - Permissions checklist granting flow
   - Duplicate-contact disambiguation + confirm modal for Call & WhatsApp
   - Speakerphone toggle & brightness control
   - Spotify, Email draft, Telegram, Gallery, Instagram `@handle`, YouTube playback
   - Real voice accuracy (Hindi / Hinglish / English) in noisy conditions
3. Fix any UI/timing bugs reported from real hardware.

## Priority 2 — Security Closure (`SEC-002`, `SEC-003`)
1. Generate an offline ECDSA P-256 release signing keypair (kept outside Git), pin the public key inside `OtaUpdater.java` & `core_windows/ota.py`, and sign `latest.json` automatically in `prepare_release.ps1`.
2. Add optional self-signed TLS certificate generation on Windows with SHA-256 fingerprint pinning embedded in the pairing QR code.
3. Make `X-Jarvis-Timestamp` / `X-Jarvis-Nonce` mandatory for all remote LAN requests (`SEC-011`).

## Priority 3 — Architecture & Deeper Intelligence
1. Modularize `core_windows/server.py` into route blueprints (`routes/memory.py`, `routes/devices.py`, `routes/ai.py`, etc.) and split `shared_hud/js/app.js` into per-tab modules.
2. Add lightweight offline wake-word evaluation (battery-safe foreground opt-in only) and on-device OCR/QR scanning (`ML Kit` / open-source alternative without paid billing).
3. Upgrade GitHub Actions workflow steps to Node 24-compatible action versions (`CI-001`).
