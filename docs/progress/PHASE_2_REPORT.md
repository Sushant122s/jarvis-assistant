# PHASE 2 PROGRESS REPORT — Security Architecture

- **Phase / Task ID:** `P2` (`SEC-001`, `SEC-002`, `SEC-003`, `SEC-007`, `SEC-008`)
- **Date:** 2026-12-30
- **Repository:** `https://github.com/Sushant122s/jarvis-assistant`

---

## 1. Files Created / Changed
- Created: `android_app/app/src/main/res/xml/network_security_config.xml` (explicit HTTPS-only on all external cloud/AI/research/OTA domains)
- Created: `tests/test_security_p2.py` (ReplayGuard, DPAPI fail-closed, OTA anti-rollback/integrity, `/api/security/unlock` 5-fail lockout)
- Created: `android_app/app/src/test/java/com/jarvis/assistant/RemoteLaptopClientTest.java` (RFC1918/localhost/HTTPS host validation)
- Created: `docs/progress/PHASE_2_REPORT.md`
- Updated: `android_app/app/src/main/AndroidManifest.xml` (removed global `usesCleartextTraffic="true"`, wired `@xml/network_security_config`)
- Updated: `android_app/app/src/main/java/com/jarvis/assistant/RemoteLaptopClient.java` (added & enforced `isAllowedLanHost()` in `pair()`)
- Updated: `core_windows/security.py` (fail-closed DPAPI + thread-safe `ReplayGuard`)
- Updated: `core_windows/server.py` (integrated `attempt_unlock()` 5-fail/60s lockout + optional timestamp/nonce replay validation in `_require_auth()`)
- Updated: `core_windows/ota.py` (added `verify_manifest_integrity()` anti-rollback + SHA-256 + `source_commit` validation)
- Updated: `docs/audits/KNOWN_ISSUES.md`

## 2. What Was Fixed & Root Causes
1. **`SEC-007` (Fixed):** `POST /api/security/unlock` verified PIN without rate limiting. Reused server lockout buckets (`unlock:<ip>`, 5 wrong PINs → 60s HTTP `429` + audit log).
2. **`SEC-008` (Fixed):** `protect_secret()` silently returned plaintext if DPAPI failed or ran outside Windows. Now fails closed with `RuntimeError`.
3. **`SEC-001` (Partial — External HTTPS Enforced):** Global `usesCleartextTraffic="true"` replaced by scoped `network_security_config.xml` + `RemoteLaptopClient.isAllowedLanHost()`. Cleartext remains allowed in `base-config` *solely* for dynamic home-LAN RFC1918 `Jarvis.exe` pairing until P2b LAN TLS pinning.
4. **`SEC-002` (Partial — Replay Guard Live):** Added thread-safe `ReplayGuard` enforcing 5-minute timestamp window + duplicate nonce rejection when headers are supplied (backwards-compatible with `v2.1.0` clients). Full LAN TLS + token rotation remain queued for P2b.
5. **`SEC-003` (Partial — Anti-Rollback Live):** Added `ota.verify_manifest_integrity()`. Detached Ed25519 signing requires owner-provisioned signing key + `cryptography`/OpenSSL (honestly deferred — no fake crypto).

## 3. Verification Evidence
- **Python Unit Tests (`VERIFIED`):** `python -m unittest discover -s tests -q` → `Ran 73 tests in 9.758s — OK` (`PY_EXIT=0`).
- **Android JUnit & Strict Lint Gate (`VERIFIED`):** `GRADLE_EXIT=0` (`BUILD SUCCESSFUL in 2m 12s`, `abortOnError = true`), `TOTAL_JUNIT: tests=23 failures=0 errors=0 skipped=0`, `LINT: errors=0 warnings=38`.
- **Secret Hygiene:** Zero live secrets/tokens/keystores touched or staged.

## 4. Remaining Items & Next Recommended Task
- **Owner Action (`REL-001`):** Push local `master` from an interactive terminal (`git push origin master`) to sync Phase 0–2 commits and trigger remote CI.
- **P2b Deferred Security Items:** Self-signed LAN TLS certificate pinned via QR pairing, token expiry/rotation, and detached Ed25519 release-manifest signing.
- **Next Recommended Phase:** **Phase 3 — Modular AI Brain & Multi-Provider Diagnostics** (or rebuild/publish `v2.2.0` once owner wants the P0–P2 hardening shipped in binaries).
