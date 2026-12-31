# J.A.R.V.I.S. Implementation Report

- **Date:** 2026-12-31
- **Base Commit:** `ff1c6e2` (`v2.6.0`, checkpoint tag `backup-pre-mission-ff1c6e2`)
- **Scope:** Production-readiness fixes across Windows, Android, shared HUD, security, and tests.

## Changes Implemented

### 1. Memory Persistence, Fact Editing & Chat History (`core_windows/`, `android_app/`, `shared_hud/`)
- `core_windows/memory.py`: Added `update_fact(fact_id, key, value)` with duplicate-key rejection (`ValueError`) and `clear_turns()`.
- `core_windows/server.py`: Added `POST /api/memory/fact/update` (`200`/`400`/`404`) and `POST /api/memory/turns/clear`.
- `android_app/app/src/main/java/com/jarvis/assistant/MemoryDbHelper.java`: Added `updateFact(int id, String key, String value)` and `clearTurns()`.
- `android_app/app/src/main/java/com/jarvis/assistant/MainActivity.java`: Added `updateFact` and `clearTurns` bridge methods.
- `shared_hud/js/bridge.js`: Added `updateFact`, `clearTurns`, and `requestPermission`.
- `shared_hud/index.html` & `shared_hud/js/app.js`:
  - Hydrates persisted `st.turns` once into `#chatFeed` and `#recentLines` on startup (`turnsHydrated`).
  - Added `#btnClearChat` button on **Chat** tab.
  - Added inline `✎` Edit button on every row of `#factsList` wired to `#factKeyInput` / `#factValInput` / `#addFactBtn` (`Save` ↔ `Update`).

### 2. Android Multi-Step Execution, Speakerphone & Permission Panel
- `android_app/app/src/main/java/com/jarvis/assistant/PhoneActions.java`: Added `speakerphone` to `ALLOWED_ACTIONS` using `AudioManager.setCommunicationDevice()` on API 31+ with legacy fallback.
- `android_app/app/src/main/java/com/jarvis/assistant/IntentRouter.java`: Added Hinglish/English routing for `speakerphone on` / `speaker band karo` / `loudspeaker`.
- `android_app/app/src/main/java/com/jarvis/assistant/MainActivity.java`:
  - Wired `TaskPlanner.buildPlan()` multi-step execution loop in `handleChat()` — executes non-sensitive steps sequentially and halts cleanly at the first confirmation-gated or clarification step, returning `pending_action` and step-by-step summary.
  - Added `buildPermissionsStatus()` (11 live OS checks) inside `buildState().settings.permissions` and `requestPermissionByKey()` (official runtime request or Settings panel redirect).
- `shared_hud/index.html` & `shared_hud/js/app.js`: Added `#permChecklist` inside Android Settings with real `ON` / `Allow` buttons and `Speaker ON` / `Speaker OFF` quick-control cards.

### 3. Security Hardening
- `core_windows/server.py`: Hardened `POST /api/devices/rotate` to verify that non-loopback Bearer callers can only rotate **their own** `device_id` (returns HTTP `403` otherwise).

### 4. Automated Regression Tests
- Created `tests/test_mission_fixes.py` (+3 tests covering fact update/duplicate/404, turn persistence & clear, full end-to-end device token lifecycle, and cross-device rotation owner scoping).
- Updated `IntentRouterTest.java` (+1 test: `missionSpeakerphoneRoutesCleanly`) and `PhoneActionsTest.java` (`speakerphone` allowlist assertion).
