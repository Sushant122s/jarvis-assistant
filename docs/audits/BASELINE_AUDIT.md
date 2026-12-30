# Phase 0 — Complete Baseline Audit (`v2.1.0`)

- **Audit Date:** 2026-12-30
- **Repository:** `https://github.com/Sushant122s/jarvis-assistant`
- **Local `HEAD`:** `fa3f845` (`master`, 8 commits ahead of `origin/master`)
- **Remote `origin/master`:** `99ac8f5` (`v0.4.0`) — **CRITICAL DRIFT** (see `RELEASE_RECONCILIATION.md`)
- **Safety Backup Tag Created:** `backup-pre-p0-fa3f845` (local, preserves pre-migration state)
- **Tracked Files:** `88`
- **Host Constraints:** Windows 10, Pentium B960 (2 cores, 3.92 GB RAM), Python 3.13, JDK 21, Gradle 8.9, Android SDK 34

---

## 1. Repository Architecture Overview

| Layer | Path | Key Characteristics |
| --- | --- | --- |
| Windows Core | `core_windows/` (33 `.py` files + `build_exe.ps1` + `requirements.txt`) | Stdlib HTTP server (`server.py`, 1252 lines), modular engines (`brain_gemini.py`, `brain_router.py`, `memory.py`, `life.py`, `agents.py`, `scheduler.py`, `workflows.py`, `media_research.py`, `system_extras.py`, `dev_helper.py`, `voice.py`, `ota.py`, `security.py`, etc.), PyInstaller packaging. |
| Shared HUD | `shared_hud/` (6 files) | Single HTML/CSS/JS source of truth (`index.html`, `css/hud.css`, `js/app.js` 1372 lines, `js/bridge.js`, `js/reactor.js`, `js/sfx.js`), auto-copied into Android `assets/hud/` via Gradle `syncSharedHud`. |
| Android App | `android_app/` (19 `.java` main files + 4 JUnit test files) | Pure Java zero-AndroidX (`minSdk 26`, `targetSdk 34`, `versionCode 11`, `versionName 2.1.0`), hardened local WebView, SQLite memory, Keystore AES-256-GCM `SecureStore`, Foreground microphone service, optional Floating Orb, Accessibility Service, Notification Listener, OTA updater. |
| Tests & CI | `tests/` (12 Python files), `android_app/app/src/test/`, `.github/workflows/ci.yml` | 67 Python `unittest` tests + 22 Android JUnit tests. CI exists locally in `.github/workflows/ci.yml` but has **not executed on GitHub** for `v0.5.0`–`v2.1.0` because commits remain unpushed. |
| Release Artifacts | `dist/Jarvis/Jarvis.exe`, `dist/android/Jarvis-Android-v2.1.0.apk`, `dist/release/` | Windows zip `28,872,692 B` (`67247c76...cfae`), Android APK `111,302 B` (`9a715fe6...ce9c`), BOM-free UTF-8 `latest.json` live on GitHub Releases. |

---

## 2. Structural & Code Quality Findings

| ID | Area | File & Line | Severity | Evidence | Root Cause | Proposed Fix | Dependency | Test Required | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `REL-001` | Release / Git | `origin/master` vs local `master` | **Critical** | `origin/master` is `99ac8f5` (`v0.4.0`), all remote tags `v0.4.0`–`v2.1.0` point to `99ac8f5`, while local `master` is `fa3f845` (8 commits ahead). | `git push` failed in non-TTY shell while `gh release create` uploaded binaries and tagged remote `origin/master`. | Owner pushes `master` from interactive TTY; P1 adds CI-driven release tagging tied to pushed commit SHA. | Interactive Git auth | `git ls-remote --tags` matches `master` | OPEN (Owner action for push) |
| `VER-001` | Versioning | `README.md:18,32-33` | Low | `README.md` still references `Jarvis-Android-v2.0.0.apk` while code/release are `2.1.0`. | Manual version updates across 5 files (`config.py`, `Config.java`, `build.gradle`, `build_apk.ps1`, `README.md`). | P1 introduces single authoritative `VERSION` file + sync check test. | None | Version consistency test | OPEN |
| `ARCH-001` | Maintainability | `shared_hud/js/app.js` (1372 lines), `core_windows/server.py` (1252 lines) | Medium | Monolithic controller and HTTP handler combine routing, state, UI drawers, and API endpoints. | Rapid iterative feature delivery across `v0.5.0`–`v2.1.0`. | Incrementally split routes (`routes/*.py`) and HUD drawers (`js/drawers/*.js`) during P1–P3 without breaking API contracts. | Baseline tests green | Full regression suite | OPEN |
| `ARCH-002` | Build / CI | `.github/workflows/ci.yml:16,34` | Medium | Python CI skips `edge-tts`, `psutil`, `pystray`; Android Gradle uses `lint { abortOnError = false }` (`android_app/app/build.gradle:55`). | Minimal CI stub added in `v1.1.0` and never pushed/exercised. | P1 enforces Lint error gate, adds full dependency checks, artifact checksums, and release workflow triggered only on green tests. | `REL-001` push | Green GitHub Actions run | OPEN |
| `BUILD-001` | Android Signing | `android_app/build_apk.ps1:9-23` | Medium | Script regenerates `release.jks` automatically if `release.jks` or `keystore.properties` is missing. | Convenience fallback from initial setup. | Fail hard when keystore is missing unless explicit `-GenerateNewKeystore` flag is passed. | None | Script dry-run check | OPEN |
| `OTA-001` | Windows OTA | `core_windows/ota.py:159-175` | Medium | `generate_swapper_script()` overwrites in-place with no rollback backup and does not escape single quotes in PowerShell paths. | Minimal Phase 1 swapper implementation. | P1 creates timestamped backup dir, escapes paths safely, validates new exe launch, and rolls back on failure. | None | Unit test for rollback & quoting | OPEN |
| `QA-001` | Test Coverage | `android_app/app/src/test/` | Low | 22 JUnit tests cover 4 classes (`IntentRouter`, `Persona`, `GeminiClient`, `OtaUpdater`). Zero unit tests for `SecureStore`, `MemoryDbHelper`, `RemoteLaptopClient`, `SpeechController.cleanForSpeech`. | Unit tests focused on pure Java logic without Robolectric. | Extract pure helpers (`cleanForSpeech`, `RemoteLaptopClient` URL validation) and test them in P1/P2/P5. | None | JUnit XML 0 failures | OPEN |
| `AND-001` | Android Permissions | `Vivo V2321` live check | Low | `JarvisAccessibilityService` enabled, `SYSTEM_ALERT_WINDOW` allowed, `JarvisNotificationListener` currently OFF on device. | Notification Access is opt-in and user has not toggled it yet. | Keep opt-in; surface clear status inside Settings. | User toggle | Live device check | EXPECTED |

---

## 3. Baseline Verification Status (Pre-P0 Changes)

| Check | Result | Exact Evidence |
| --- | --- | --- |
| Python unit tests | `VERIFIED` | `67/67 OK` (`8.635s`, `PY_EXIT=0` at `fa3f845`) |
| Android JUnit tests | `VERIFIED` | `22/22` (`failures=0, errors=0, skipped=0`) |
| Android Lint | `VERIFIED` | `errors=0, warnings=36` |
| APK Signature | `VERIFIED` | `apksigner verify --print-certs`: `CN=Jarvis Local, O=Personal, C=IN`, cert SHA-256 `7af5145c2b9e623f2c7008d29caa19b18c03cb28380b73cf5a05c955329a3fc0` |
| Windows `Jarvis.exe` | `VERIFIED` | Smoke test `HEALTH=2.1.0`, SHA-256 `6BEC3D37E068096E190F402FB9EFD060EAC849CC96684D3F5ADC80F261534E59` |
| Live GitHub `latest.json` | `VERIFIED` | `BOM: False`, `windows=2.1.0`, `android=2.1.0`, HTTPS URLs, valid 64-char SHA-256 |
| Remote Git CI (`ci.yml`) | `NOT RUN` | Commits `54f29bc`..`fa3f845` not yet pushed to `origin/master` |
| Live Gemini API handshake | `NOT RUN` | Requires user's own private API key on device (never requested in chat) |
| Keystore Backup Check | `VERIFIED LOCAL` | `android_app/release.jks` (`True`) & `android_app/keystore.properties` (`True`), both confirmed gitignored |

---

## 4. Prioritized Repair Plan

1. **P0 (Immediate — Safe Docs & Low-Risk Fix):** Complete baseline audit docs (`docs/audits/*`, `docs/progress/PHASE_0_REPORT.md`), create backup tag `backup-pre-p0-fa3f845`, fix `README.md` `v2.0.0`→`v2.1.0` doc drift, verify no secret leakage.
2. **P1 (Stability & Release Foundation):** Single authoritative `VERSION` file, guard `build_apk.ps1` against accidental key regeneration, add Windows OTA backup/rollback + PS escaping, enforce Gradle Lint `abortOnError`, fix CI workflow, reconcile remote tags once owner pushes `master`.
3. **P2 (Security Hardening):** Replace global `usesCleartextTraffic="true"` with scoped `network_security_config.xml`, add brute-force lockout to `/api/security/unlock`, refuse silent plaintext fallback in `security.protect_secret()`, add detached Ed25519 manifest signature design, token expiry/rotation + TLS option for LAN server.
4. **P3–P12 (Incremental Product Hardening):** Modularize `server.py` & `app.js`, add offline helper unit tests, deepen Android/Windows workflows, shared offline queue, performance telemetry on Pentium B960, final release validation.
