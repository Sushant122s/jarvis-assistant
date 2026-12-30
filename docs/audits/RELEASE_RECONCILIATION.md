# Release Reconciliation Report (`v0.4.0` Source vs `v2.1.0` Release)

- **Audit Date:** 2026-12-30
- **Repository:** `https://github.com/Sushant122s/jarvis-assistant`

---

## 1. Exact Root Cause of `master` (`v0.4.0`) vs Published `v2.1.0` Mismatch

| Surface | Observed Commit / Version | Evidence |
| --- | --- | --- |
| **GitHub `origin/master`** | **`99ac8f5`** (`v0.4.0`) | `gh api repos/Sushant122s/jarvis-assistant/branches/master` |
| **Local `master` (`HEAD`)** | **`fa3f845`** (`v2.1.0`, **8 commits ahead**) | `git branch -vv` → `[origin/master: ahead 8]` |
| **GitHub Remote Tags (`v0.4.0`–`v2.1.0`)** | **ALL point to `99ac8f5`!** | `gh api repos/Sushant122s/jarvis-assistant/tags` |
| **Published Release Binaries (`v2.1.0`)** | **Built from local `fa3f845` (`2.1.0`)** | Live `latest.json`: `windows.version=2.1.0`, `android.version=2.1.0`; Vivo V2321 installed `versionCode=11, versionName=2.1.0` |

### Why It Happened
1. During `v0.5.0` through `v2.1.0`, `git push origin master` failed in the non-TTY agent shell (`/dev/tty: No such device or address`).
2. `gh release create vX.Y.Z` succeeded using the already-authenticated GitHub CLI token, uploading locally built binaries (`dist/release/*`) while GitHub auto-created each tag (`v0.5.0` .. `v2.1.0`) on the **remote** default branch tip (`99ac8f5`).
3. Result: **Users downloading release binaries get genuine `v2.1.0`, while anyone browsing GitHub `master` or tags sees `v0.4.0`!**

---

## 2. Unpushed Local Commits (`origin/master..HEAD`)

Diff summary: **`66 files changed, 6846 insertions(+), 285 deletions(-)`**.

| Local Commit | Message | Corresponding Release |
| --- | --- | --- |
| `54f29bc` | `fix: write BOM-free UTF-8 latest.json for OTA manifest` | `v0.4.0` asset patch |
| `bffe400` | `feat: release v0.5.0 major update (...)` | `v0.5.0` |
| `fc30e5b` | `feat: release v1.0.0 (...)` | `v1.0.0` |
| `70951ef` | `feat: release v1.1.0 (...)` | `v1.1.0` |
| `605241b` | `feat: release v1.2.0 (...)` | `v1.2.0` |
| `50a50ad` | `feat: release v1.3.0 (...)` | `v1.3.0` |
| `3593736` | `feat: release v2.0.0 redesign (...)` | `v2.0.0` |
| `fa3f845` | `feat: release v2.1.0 (...)` | `v2.1.0` (Latest) |

---

## 3. Published Artifact & Signing Verification (`v2.1.0`)

- **`Jarvis-Windows-v2.1.0.zip`**
  - Size: `28,872,692 bytes`
  - SHA-256: `67247c76aae341e2c01c6b55db80dd2791db7dac8d19c326f26524607e19cfae`
  - Matches `dist/release/SHA256SUMS.txt` and live GitHub `latest.json` (`BOM: False`).
- **`Jarvis-Android-v2.1.0.apk`**
  - Size: `111,302 bytes`
  - SHA-256: `9a715fe6467709c3c8057ef446bb7e3980702717ec7416d9471b84945d66ce9c`
  - Verified signature (`apksigner verify --print-certs`):
    - DN: `CN=Jarvis Local, O=Personal, C=IN`
    - Cert SHA-256: `7af5145c2b9e623f2c7008d29caa19b18c03cb28380b73cf5a05c955329a3fc0`
- **Local Keystore Safety:**
  - `android_app/release.jks`: Present locally, **gitignored** (`.gitignore:8`).
  - `android_app/keystore.properties`: Present locally, **gitignored** (`.gitignore:7`).
  - **NOT modified or regenerated during Phase 0.**

---

## 4. Safe Reconciliation Steps (Non-Destructive)

- Safety tag created locally: **`backup-pre-p0-fa3f845`**.
- **Do NOT delete any existing GitHub release or asset.**
- Required owner step (interactive terminal with Git credential manager):
  1. `git push origin master` (syncs all 8 commits `54f29bc`..`fa3f845` + Phase 0 commits to GitHub `master` so CI runs automatically).
  2. Optionally verify & re-tag only future releases from CI after tests pass; do **not** force-move published tags without explicit owner decision.
