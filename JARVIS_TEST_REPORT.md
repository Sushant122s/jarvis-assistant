# J.A.R.V.I.S. Test Report

- **Date:** 2026-12-31
- **Environment:** Windows 10 (Pentium B960, 2 cores, 3.92 GB RAM), Python 3.13, JDK 21, Gradle 8.9 (`--no-daemon`), Android SDK 34.

## 1. Executed & Verified Automated Results

| Suite | Command | Status | Exact Output |
| --- | --- | --- | --- |
| Shared HUD static integrity | Python AST/regex check | `VERIFIED` | `HTML_IDS: 204 APP_REFS: 185 MISSING_IDS: []`, `app.js: 0 0`, `bridge.js: 0 0`, `HUD_STATIC_CHECK=OK` (`HUD_EXIT=0`) |
| Python unit & API integration tests (`18` files) | `python -m unittest discover -s tests -q` | `VERIFIED` | `Ran 89 tests in 17.371s — OK` (`PY_EXIT=0`) |
| Android sync, JUnit & strict Lint (`8` test files) | `gradle :app:syncSharedHud :app:testDebugUnitTest :app:lintDebug --no-daemon --console=plain` | `VERIFIED` | `BUILD SUCCESSFUL in 3m 24s` (`GRADLE_EXIT=0`), `TOTAL_JUNIT: tests=44 failures=0 errors=0 skipped=0`, `LINT: errors=0 warnings=40` |
| Release `v2.7.0` APK & EXE | `assembleRelease` + `build_exe.ps1` | `VERIFIED` | APK `128,198 B` (`3DB0AEDA3F6B5811D1172B7981662CB9B98DF6C9BAA3EA653B8224988139A58D`), signer `7af5145c...3fc0`; EXE `D560A0C3...9074` smoke `HEALTH=2.7.0 PROCS_OK=True PLAN_ACTION=make_call CLEAR_OK=True` |
| Prior release `v2.6.0` APK & EXE (`ff1c6e2`) | `assembleRelease` + `build_exe.ps1` | `VERIFIED` | APK `125,006 B` (`015A31D8...FACB`), EXE smoke `HEALTH=2.6.0 PROCS_OK=True PLAN_ACTION=make_call PLAN_CONFIRM=True` |
| GitHub Actions CI (`v2.6.0` & `master`) | `gh run list --limit 3` | `VERIFIED` | `52823441556` (`v2.6.0`, `success` in `40s`), `52823126065` (`master`, `success` in `1m 10s`), `52820228443` (`success` in `1m 42s`) |

## 2. Not Run / Pending Verification
- **Physical Android device checks (`UNVERIFIED`):** No USB device attached (`adb devices -l` returned empty). Live hardware checks pending for: speakerphone routing on real calls, 11-row permission checklist prompts, multi-step WhatsApp→YouTube execution timing, duplicate-contact picker UI, brightness toggle, and Accessibility selectors across Instagram/YouTube/WhatsApp/Spotify.
- **Live cloud AI provider calls (`UNVERIFIED`):** Requires user's own private Gemini/Groq/OpenRouter keys on device (never requested or stored in repo).
- **Release `v2.7.0` binary packaging:** Not yet bumped/rebuilt in this mission commit; current published GitHub OTA release remains `v2.6.0` until next release bump.

## 3. Warnings Disclosed (Not Hidden)
- Android Lint reports `0` errors and `40` warnings (`abortOnError = true`).
- `javac` notes deprecated API usage in `MainActivity.java` (legacy Android API compatibility shims for `minSdk 26`).
- GitHub Actions notes Node.js 20 deprecation warning on `actions/checkout@v4` and `actions/setup-python@v5`.
