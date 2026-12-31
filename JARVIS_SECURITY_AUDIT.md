# J.A.R.V.I.S. Security Audit Report

- **Date:** 2026-12-31
- **Baseline:** `ff1c6e2` (`v2.6.0`) + Mission hardening fixes

## 1. Verified Security Controls (`VERIFIED`)
- **Action Allowlist (No Arbitrary Shell):** `PhoneActions.ALLOWED_ACTIONS`, `GeminiClient.parsePayload()`, `brain_gemini.parse_llm_payload()`, and `actions_win.is_action_allowed()` reject `shell_exec` and destructive raw commands.
- **Confirmation Gates:** Calls (`make_call`), WhatsApp pre-fill with message (`open_whatsapp`), power actions (`shutdown`/`restart`/`sleep`), and `memory_wipe` require explicit user confirmation tap.
- **Secret Storage:** Windows uses fail-closed DPAPI (`security.protect_secret()`); Android uses Keystore AES-256-GCM (`SecureStore.java` with `.commit()`). Zero live API keys, tokens, `.jks`, or `.db` files tracked in Git.
- **PIN Brute-Force Protection:** Both `/api/pair` and `/api/security/unlock` enforce 5-fail / 60s HTTP `429` lockout.
- **Device Token Lifecycle (End-to-End Tested):** `pair` → `200` → 30-day TTL expiry → `rotate` → old token `401` / new token `200` → expired `401` → revoked `401` → invalid `401` (`tests/test_mission_fixes.py`).
- **Owner-Scoped Token Rotation (NEW Fix):** Non-loopback remote bearer tokens cannot rotate another `device_id` (HTTP `403` guard added in `core_windows/server.py`).
- **Replay Protection:** `security.ReplayGuard` validates `X-Jarvis-Timestamp` (±300s) and unique `X-Jarvis-Nonce`; Android `RemoteLaptopClient` attaches 128-bit `SecureRandom` nonces.
- **Scoped Network Security:** `network_security_config.xml` strictly enforces HTTPS on external cloud/AI/OTA domains; cleartext allowed only for dynamic home RFC1918 LAN pairing.
- **OTA Integrity:** HTTPS-only download, 64-hex SHA-256 verification, anti-rollback semver floor, PowerShell backup/rollback swapper with safe quoting, and pure-Java `SHA256withECDSA` verifier ready for pinned public key.
- **WebView Hardening:** `allowFileAccess=false`, `allowContentAccess=false`, `allowFileAccessFromFileURLs=false`, `allowUniversalAccessFromFileURLs=false`.

## 2. Open Security Risks (Tracked Honestly)
| ID | Severity | Finding | Current Mitigation | Planned Fix |
| --- | --- | --- | --- | --- |
| `SEC-002` | High | Home LAN pairing uses HTTP (no TLS cert pinning yet) | RFC1918 check, 6-digit PIN + 429 lockout, 30-day token TTL/rotation, owner-scoped rotate, ReplayGuard | Optional self-signed TLS cert pinned during QR pairing |
| `SEC-003` | High | Release `latest.json` lacks a live pinned ECDSA public key signature | HTTPS + SHA-256 + anti-rollback + `SHA256withECDSA` verifier implemented & unit-tested | Generate offline P-256 keypair, pin public key in app, sign manifests in release script |
| `SEC-009` | Low | Desktop loopback requests bypass bearer auth when App PIN Lock is off | Single-user desktop default; optional PBKDF2 App PIN Lock available | Inject per-session CSRF/bearer token into local HUD HTML |
| `SEC-011` | Low | `ReplayGuard` triggers only when timestamp/nonce headers are sent (for backward compatibility) | Android `v2.3.0+` always sends both headers | Make headers mandatory after all paired clients upgrade past `v2.2.0` |
