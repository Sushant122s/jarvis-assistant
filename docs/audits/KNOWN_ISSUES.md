# Known Issues Register (`v2.1.0` Phase 0)

| ID | Severity | Area | Summary | Status | Target Phase |
| --- | --- | --- | --- | --- | --- |
| `REL-001` | **Critical** | Git / Release | Remote `origin/master` & all tags (`v0.4.0`–`v2.1.0`) point to `99ac8f5` (`v0.4.0`), while local `master` is 8 commits ahead (`fa3f845`) and binaries are genuine `v2.1.0`. | OPEN (needs interactive `git push origin master`) | P0/P1 |
| `SEC-001` | **High** | Android Network | Replaced global `usesCleartextTraffic="true"` with scoped `res/xml/network_security_config.xml` enforcing HTTPS on all external APIs/OTA domains + `RemoteLaptopClient.isAllowedLanHost()` RFC1918/HTTPS guard. | PARTIAL (external HTTPS enforced; LAN TLS pending) | P2b |
| `SEC-002` | **High** | LAN Sync / Auth | Added `security.ReplayGuard` (5-min timestamp + nonce replay check) on remote auth. LAN transport TLS + token expiry/rotation still queued for P2b. | PARTIAL (P2) | P2b |
| `SEC-003` | **High** | OTA Integrity | Added `ota.verify_manifest_integrity()` (HTTPS URL + 64-hex SHA-256 + `source_commit` + anti-rollback floor). Detached Ed25519 signature awaits `cryptography` / OpenSSL signing key provisioning (no fake crypto). | PARTIAL (P2) | P2b |
| `SEC-004` | **Medium** | Android Signing | `build_apk.ps1` previously auto-regenerated `release.jks` if missing. Guard added in P0: now fails hard unless `-GenerateNewKeystore` is explicitly passed. | FIXED (P0) | P0 |
| `SEC-005` | **Medium** | Windows OTA | `generate_swapper_script()` now escapes PowerShell single quotes, creates a timestamped backup dir, verifies executable after extraction, and rolls back automatically on failure. | FIXED (P1) | P1 |
| `SEC-006` | **Medium** | Gradle / CI | `lint { abortOnError = true }` enabled and verified (0 errors); `minifyEnabled = false` retained pending R8 rules review. | PARTIAL (P1) | P1/P2 |
| `SEC-007` | **Medium** | Security / Auth | `POST /api/security/unlock` now enforces brute-force lockout (5 wrong PINs → 60s HTTP 429) isolated under `unlock:<ip>`. | FIXED (P2) | P2 |
| `SEC-008` | **Medium** | Secrets at Rest | `core_windows/security.py:protect_secret()` now fails closed (`RuntimeError`) when DPAPI is unavailable or fails, refusing plaintext storage unless `allow_insecure_fallback=True`. | FIXED (P2) | P2 |
| `ARCH-001` | **Medium** | Maintainability | Monolithic `shared_hud/js/app.js` (1372 lines) and `core_windows/server.py` (1252 lines). | OPEN | P1–P3 |
| `ARCH-002` | **Medium** | CI Coverage | `.github/workflows/ci.yml` updated with full Python deps, tag↔`VERSION` match check, and strict Lint gate. Awaiting owner `git push origin master` to execute on GitHub. | READY (awaiting push) | P1 |
| `QA-001` | **Low** | Test Coverage | Android JUnit expanded to 27 tests covering `IntentRouter`, `Persona`, `GeminiClient`, `OtaUpdater`, `RemoteLaptopClient`, and `SpeechController`. Only Android-framework classes (`SecureStore`, `MemoryDbHelper`) remain for instrumented/Robolectric tests. | PARTIAL (P4) | P5/P12 |
| `VER-001` | **Low** | Docs / Version | `README.md:18,32-33` drifted to `v2.0.0`. Updated to `v2.1.0` in P0. | FIXED (P0) | P0 |
| `AND-001` | **Low** | Android Live State | `JarvisNotificationListener` is OFF on Vivo V2321 (opt-in user toggle). | EXPECTED | User Toggle |
| `HW-001` | **Info** | Hardware Limits | 3.92 GB RAM / 2-core Pentium B960 prevents heavy local 7B+ LLMs, local Whisper, or heavy CV models. | PERMANENT CONSTRAINT | — |
