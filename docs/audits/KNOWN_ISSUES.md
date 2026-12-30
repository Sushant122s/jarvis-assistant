# Known Issues Register (`v2.1.0` Phase 0)

| ID | Severity | Area | Summary | Status | Target Phase |
| --- | --- | --- | --- | --- | --- |
| `REL-001` | **Critical** | Git / Release | Remote `origin/master` & all tags (`v0.4.0`–`v2.1.0`) point to `99ac8f5` (`v0.4.0`), while local `master` is 8 commits ahead (`fa3f845`) and binaries are genuine `v2.1.0`. | OPEN (needs interactive `git push origin master`) | P0/P1 |
| `SEC-001` | **High** | Android Network | Global `android:usesCleartextTraffic="true"` in `AndroidManifest.xml:40`. | OPEN | P2 |
| `SEC-002` | **High** | LAN Sync / Auth | Home Wi-Fi LAN server uses HTTP (no TLS), tokens lack expiry/rotation and replay nonce. | OPEN | P2 |
| `SEC-003` | **High** | OTA Integrity | `latest.json` lacks detached Ed25519 signature and anti-rollback check. | OPEN | P1/P2 |
| `SEC-004` | **Medium** | Android Signing | `build_apk.ps1` previously auto-regenerated `release.jks` if missing. Guard added in P0: now fails hard unless `-GenerateNewKeystore` is explicitly passed. | FIXED (P0) | P0 |
| `SEC-005` | **Medium** | Windows OTA | `generate_swapper_script()` now escapes PowerShell single quotes, creates a timestamped backup dir, verifies executable after extraction, and rolls back automatically on failure. | FIXED (P1) | P1 |
| `SEC-006` | **Medium** | Gradle / CI | `lint { abortOnError = true }` enabled and verified (0 errors); `minifyEnabled = false` retained pending R8 rules review. | PARTIAL (P1) | P1/P2 |
| `SEC-007` | **Medium** | Security / Auth | `POST /api/security/unlock` lacks brute-force rate limiting (5-fail lockout). | OPEN | P2 |
| `SEC-008` | **Medium** | Secrets at Rest | `core_windows/security.py:protect_secret()` falls back to plaintext on DPAPI failure. | OPEN | P2 |
| `ARCH-001` | **Medium** | Maintainability | Monolithic `shared_hud/js/app.js` (1372 lines) and `core_windows/server.py` (1252 lines). | OPEN | P1–P3 |
| `ARCH-002` | **Medium** | CI Coverage | `.github/workflows/ci.yml` updated with full Python deps, tag↔`VERSION` match check, and strict Lint gate. Awaiting owner `git push origin master` to execute on GitHub. | READY (awaiting push) | P1 |
| `QA-001` | **Low** | Test Coverage | Missing unit tests for `SecureStore`, `MemoryDbHelper`, `RemoteLaptopClient`, `SpeechController.cleanForSpeech()`. | OPEN | P1/P2 |
| `VER-001` | **Low** | Docs / Version | `README.md:18,32-33` drifted to `v2.0.0`. Updated to `v2.1.0` in P0. | FIXED (P0) | P0 |
| `AND-001` | **Low** | Android Live State | `JarvisNotificationListener` is OFF on Vivo V2321 (opt-in user toggle). | EXPECTED | User Toggle |
| `HW-001` | **Info** | Hardware Limits | 3.92 GB RAM / 2-core Pentium B960 prevents heavy local 7B+ LLMs, local Whisper, or heavy CV models. | PERMANENT CONSTRAINT | — |
