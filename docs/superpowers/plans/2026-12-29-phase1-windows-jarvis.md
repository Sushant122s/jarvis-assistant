# Phase 1: J.A.R.V.I.S. / F.R.I.D.A.Y. Windows Core + Aura HUD + `Jarvis.exe` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete Phase 1 Windows desktop assistant (`Jarvis.exe`) featuring a top-class "aura farming" Iron Man–style animated HUD (`shared_hud/`), automatic gender-adaptive persona (`F.R.I.D.A.Y.` / `J.A.R.V.I.S.`), 4 mood-reactive themes, offline-first Hinglish intent routing, local SQLite learning memory, realistic neural voice (`edge-tts`) with offline fallback, typed Windows system actions, optional Gemini free-tier brain, PIN-protected LAN API (ready for Phase 2 Android pairing), and dormant GitHub Releases OTA updater.

**Architecture:** A single zero-build HTML/CSS/JS Arc Reactor HUD (`shared_hud/`) communicates with a lightweight Python 3.13 stdlib HTTP server (`core_windows/server.py`) running on `127.0.0.1` (and optionally `0.0.0.0` with salted PIN auth when LAN Remote Mode is enabled). All user data (SQLite DB, config, API key) lives in `%APPDATA%\Jarvis\`, keeping binaries cleanly replaceable by OTA updates. Packaged via PyInstaller one-folder build into `dist\Jarvis\Jarvis.exe`.

**Tech Stack:** Python 3.13 (stdlib `http.server`, `sqlite3`, `urllib.request`, `hashlib`, `unittest`), optional lightweight packages: `edge-tts`, `psutil`, `pillow`, `pystray`, `pyinstaller` (verify install size & free OSS licenses). Frontend: Vanilla HTML5 / CSS3 (GPU-composited animations) / JS / Canvas 2D / Web Audio API (no Node.js, no bundler).

**Spec:** [2026-12-29-jarvis-friday-design.md](file:///c:/Users/susha/Desktop/jarvis/docs/superpowers/specs/2026-12-29-jarvis-friday-design.md)

## Global Constraints
- Strictly **₹0 free-only** tools and services; zero paid APIs or cloud servers.
- Laptop target: **Pentium B960, 2 cores, 3.92 GB RAM** — keep idle memory low, animations GPU-composited (`transform`/`opacity`) with capped particle counts so 2-core CPUs stay smooth.
- **No Node.js / npm**; **no hardcoded API keys/secrets** in repo, `.exe`, or logs.
- **No raw shell execution** from LLM output; every Windows action goes through the typed allowlist in `core_windows/actions_win.py`.
- Destructive/sensitive actions (`lock`, `sleep`, `restart`, `shutdown`, `memory_wipe`) require **explicit UI tap/click confirmation** (`requires_confirm: True`), never voice-only confirmation.
- **Local Git only** during development (no GitHub push / public repo creation).
- All user data lives under `%APPDATA%\Jarvis\` (overridable via `JARVIS_DATA_DIR` env var for tests).
- `APP_VERSION = "0.1.0"`, `OTA_REPO = ""` (dormant dev mode until published).
- Windows offline STT uses text input / quick-action buttons (no bundled Vosk/Whisper).
- Barge-in while speaking uses tap/click/`Esc`/`Ctrl+Space` (no live mic echo loop).

## Review Focus
1. **Corrupt or unreadable `jarvis_memory.db`** on startup must auto-backup the corrupt file and initialize a clean DB with a warning flag instead of crashing.
2. **Malicious/hallucinated LLM action** (e.g., `{"action": {"name": "shell_exec", "args": {"cmd": "rm -rf"}}}` or malformed JSON) must be rejected safely without throwing or executing anything.
3. **Brute-force LAN PIN guesses & unauthenticated LAN calls** (from non-`127.0.0.1` IP without valid bearer token) must return `401`/`429` with lockout after repeated failures, while localhost HUD requests work seamlessly.
4. **Tampered OTA artifact or invalid manifest** (SHA-256 mismatch, downgrade version, malformed URL non-HTTPS) must abort, delete any temp download, and return a clear error.
5. **Empty, whitespace-only, or rapid duplicate commands & `edge-tts` / Gemini HTTP 429 timeouts** must degrade gracefully with zero crashes and crisp Hinglish status messages.

---

### File Structure
- `.gitignore` — ignores `.env`, `config.json`, `*.db`, `*.jks`, `*.keystore`, `dist/`, `build/`, `__pycache__/`, `tts_cache/`, `screenshots/`.
- `core_windows/__init__.py`
- `core_windows/config.py` — constants (`APP_VERSION`, `OTA_REPO`, mood color map, paths), load/save `config.json` in data dir.
- `core_windows/persona.py` — Boy/Girl → `F.R.I.D.A.Y.`/`J.A.R.V.I.S.`, honorifics, neural voice IDs, mood tuning & system prompt builder.
- `core_windows/memory.py` — SQLite DB (profile, style/slang, facts, turns, notes, todos, timers, paired devices), caps, export/import, wipe, corrupt-DB recovery.
- `core_windows/router.py` — offline rule-based `TASK`/`CHAT`/`MIX` classifier, mood detector, Hinglish offline reply bank.
- `core_windows/actions_win.py` — typed Windows action allowlist, confirm flags, system stats, screenshot, volume/media, apps, folders, search, weather (Open-Meteo), RSS news, timers.
- `core_windows/brain_gemini.py` — optional Gemini free-tier REST client (`urllib`), 8s timeout, strict JSON + allowlist filter.
- `core_windows/voice.py` — `edge-tts` async synthesis + temp cache cleanup + Windows SAPI offline fallback (`System.Speech` / browser `speechSynthesis` hint).
- `core_windows/ota.py` — `latest.json` manifest checker, semver compare, HTTPS-only download, SHA-256 verify, detached Windows update helper script generator.
- `core_windows/server.py` — HTTP API server (`127.0.0.1` default, optional LAN with salted/hashed PIN + revocable persistent tokens + rate limit), serves `shared_hud/`.
- `core_windows/main.py` — launcher: starts server, opens Edge/Chrome `--app` window (browser fallback), system tray (`pystray` optional), global `Ctrl+Space` hotkey, graceful shutdown.
- `core_windows/requirements.txt` — minimal pinned free dependencies.
- `core_windows/build_exe.ps1` — PyInstaller one-folder build script (`dist/Jarvis/Jarvis.exe`).
- `shared_hud/index.html` — Arc Reactor HUD, cinematic boot overlay, onboarding, quick palette, memory/settings/diagnostics/LAN-pair drawers, confirmation modal, OTA banner.
- `shared_hud/css/hud.css` — 4 mood themes (Cyan, Electric Purple, Fire Red, Gold), GPU-composited aura farming animations, glassmorphism, responsive layout (works on Windows desktop & Phase 2 Android screen sizes).
- `shared_hud/js/sfx.js` — Web Audio API synthesized sci-fi SFX (boot power-up, mic blip, click, hover tick, swoosh, error, alarm).
- `shared_hud/js/reactor.js` — Canvas 2D multi-layer Arc Reactor + orbiting telemetry + particle field + audio-reactive waveform (low-CPU cap for 2-core laptop).
- `shared_hud/js/bridge.js` — clean transport adapter (Windows HTTP now; Android `window.AndroidBridge` hook ready for Phase 2).
- `shared_hud/js/app.js` — HUD state machine, Web Speech API STT + continuous follow-up + interrupt, TTS playback + fallback, confirmations, drawers, toast notifications.
- `tests/test_persona.py`, `tests/test_memory.py`, `tests/test_router.py`, `tests/test_actions.py`, `tests/test_brain_gemini.py`, `tests/test_ota.py`, `tests/test_server.py`.

---

### Task 1: Project Bootstrap & Config Module

**Files:**
- Create: `.gitignore`
- Create: `core_windows/__init__.py`
- Create: `core_windows/config.py`
- Create: `core_windows/requirements.txt`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces:
  - `APP_VERSION: str = "0.1.0"`
  - `OTA_REPO: str = ""`
  - `MOODS: dict[str, dict[str, str]]` (`normal`, `funny`, `roast`, `serious` with exact hex colors from spec: `#00E5FF`, `#B388FF`, `#FF3D00`, `#FFD54F`)
  - `get_data_dir() -> Path` (reads `JARVIS_DATA_DIR` or `%APPDATA%\Jarvis`, creates dir)
  - `load_config() -> dict` / `save_config(cfg: dict) -> None` (persists `config.json` in data dir; never stores secrets in repo)
  - `default_config() -> dict`

- [ ] **Step 1: Initialize local Git repo and create `.gitignore` + `core_windows/requirements.txt`**
  - Run `git init` locally (no remote, no push).
  - Add `.gitignore` covering secrets, DB, caches, build artifacts, `*.jks`, `*.keystore`, `local.properties`, `dist/`, `build/`.
  - `core_windows/requirements.txt`: `edge-tts`, `psutil`, `pillow`, `pystray`, `pyinstaller`.
- [ ] **Step 2: Write failing test `tests/test_config.py`**
  - Verify `APP_VERSION == "0.1.0"`, `OTA_REPO == ""`, `MOODS` contains all 4 exact hex codes, `load_config()` returns defaults when missing, `save_config()` round-trips into temp `JARVIS_DATA_DIR`, and corrupt `config.json` falls back cleanly to defaults.
- [ ] **Step 3: Run test to verify it fails**
  - Run: `python -m unittest tests/test_config.py -v`
- [ ] **Step 4: Implement `core_windows/__init__.py` and `core_windows/config.py`**
- [ ] **Step 5: Run test to verify it passes & commit**
  - Run: `python -m unittest tests/test_config.py -v`
  - Commit: `git add .gitignore core_windows/__init__.py core_windows/config.py core_windows/requirements.txt tests/test_config.py && git commit -m "chore: bootstrap project and config module"`

---

### Task 2: Persona & Auto-Naming Engine

**Files:**
- Create: `core_windows/persona.py`
- Test: `tests/test_persona.py`

**Interfaces:**
- Consumes: `core_windows.config.MOODS`
- Produces:
  - `build_persona(user_gender: str, custom_name: str = "", mood: str = "normal") -> dict` returning `{assistant_name, persona_gender, honorific, honorific_options, voice_hi, voice_en, voice_rate, voice_pitch, mood, accent_color}`
  - `BOY` (`user_gender="boy"`) → `F.R.I.D.A.Y.`, `female`, `Boss`/`Sir`, `hi-IN-SwaraNeural` / `en-IN-NeerjaNeural`
  - `GIRL` (`user_gender="girl"`) → `J.A.R.V.I.S.`, `male`, `Ma'am`, `hi-IN-MadhurNeural` / `en-IN-PrabhatNeural`
  - `build_system_prompt(persona: dict, memory_summary: str) -> str`

- [ ] **Step 1: Write failing test `tests/test_persona.py`**
  - Verify Boy→`F.R.I.D.A.Y.`/female/`Boss`/`Swara`, Girl→`J.A.R.V.I.S.`/male/`Ma'am`/`Madhur`, custom name override preserves voice & honorific, invalid mood falls back to `normal`, and mood tuning differs across `normal`/`funny`/`roast`/`serious`.
- [ ] **Step 2: Run test to verify it fails**
  - Run: `python -m unittest tests/test_persona.py -v`
- [ ] **Step 3: Implement `core_windows/persona.py`**
- [ ] **Step 4: Run test to verify it passes & commit**

---

### Task 3: Local SQLite Memory & Learning Store

**Files:**
- Create: `core_windows/memory.py`
- Test: `tests/test_memory.py`

**Interfaces:**
- Consumes: `core_windows.config.get_data_dir`
- Produces class `MemoryStore(db_path: Path | None = None)`:
  - `recovered_from_corruption: bool`
  - Profile: `get_profile() -> dict`, `update_profile(**fields) -> dict`
  - Style/Slang: `learn_from_text(text: str) -> None`, `get_style_snapshot() -> dict` (capped top 20 slang/phrases)
  - Facts: `add_fact(key: str, value: str) -> dict`, `list_facts() -> list[dict]`, `delete_fact(fact_id: int) -> bool`
  - Conversation log: `add_turn(role: str, text: str, mood: str, intent: str) -> None`, `recent_turns(limit: int = 12) -> list[dict]` (rolling cap 200 rows)
  - Notes & To-Do: `add_note(text: str)`, `list_notes()`, `delete_note(note_id: int)`, `add_todo(text: str)`, `list_todos()`, `toggle_todo(todo_id: int)`, `delete_todo(todo_id: int)`
  - Paired devices: `register_device(name: str, token_hash: str) -> dict`, `verify_device_token_hash(token_hash: str) -> dict | None`, `list_devices() -> list[dict]`, `revoke_device(device_id: int) -> bool`
  - Summary & Portability: `build_compact_summary() -> str`, `export_all() -> dict`, `import_all(payload: dict) -> None`, `wipe_user_memory() -> None` (preserves paired devices or optional flag)

- [ ] **Step 1: Write failing test `tests/test_memory.py`**
  - Cover CRUD for facts/notes/todos/turns, style learning cap (<=20 items), rolling turn cap, JSON export/import round-trip, wipe, paired device verify/revoke, and **Review Focus #1: corrupt SQLite file auto-backs up to `*.corrupt.<ts>` and sets `recovered_from_corruption=True`**.
- [ ] **Step 2: Run test to verify it fails**
  - Run: `python -m unittest tests/test_memory.py -v`
- [ ] **Step 3: Implement `core_windows/memory.py`**
- [ ] **Step 4: Run test to verify it passes & commit**

---

### Task 4: Offline Intent Router, Mood Detector & Hinglish Reply Bank

**Files:**
- Create: `core_windows/router.py`
- Test: `tests/test_router.py`

**Interfaces:**
- Produces:
  - `route_input(text: str, current_mood: str = "normal", persona: dict | None = None) -> dict` returning `{intent: "task"|"chat"|"mix", mood: str, mood_changed: bool, action: dict | None, local_reply: str | None, needs_llm: bool, empty: bool}`
  - Recognizes Hinglish/English/Hindi patterns for:
    - Voice stop/cancel (`stop`, `chup`, `ruko`)
    - Persona switch (`switch persona`, `main ladka hoon`, `main ladki hoon`)
    - Mood switches (`roast mode`, `serious ho jao`, `funny mode`, `normal mode`)
    - Mood cues (sad/stressed→`serious`, roast request/tease→`roast`, joke/bore/masti→`funny`)
    - Task commands: open/close app, volume up/down/set/mute, media play/pause/next/prev, screenshot, battery/cpu/ram/disk/status, folder open, timer, note add/list, todo add/list, google/youtube search, weather, news, clipboard read, lock/sleep/restart/shutdown
    - Mix detection (e.g., `"dimaag kharab hai, ek gaana baja de"` → `intent="mix"`, `mood="serious"`, `action={"name":"web_search",...}`)
  - Crisp, Iron Man–style Hinglish/English offline replies parameterized by honorific (`Boss`/`Sir`/`Ma'am`) and mood.

- [ ] **Step 1: Write failing test `tests/test_router.py`**
  - Assert `TASK`, `CHAT`, `MIX`, manual mood switch, stress→`serious`, roast cue→`roast`, `"laptop shutdown karo"`→action `power_action` `shutdown`, **Review Focus #5: empty/whitespace input returns `empty=True` with gentle reply**.
- [ ] **Step 2: Run test to verify it fails**
  - Run: `python -m unittest tests/test_router.py -v`
- [ ] **Step 3: Implement `core_windows/router.py`**
- [ ] **Step 4: Run test to verify it passes & commit**

---

### Task 5: Windows Typed Action Allowlist (`actions_win.py`)

**Files:**
- Create: `core_windows/actions_win.py`
- Test: `tests/test_actions.py`

**Interfaces:**
- Produces:
  - `ALLOWED_ACTIONS: set[str]`
  - `CONFIRM_REQUIRED_ACTIONS: set[str] = {"power_action", "memory_wipe"}` (for `lock` optionally no confirm or confirm; `sleep`/`restart`/`shutdown` ALWAYS require confirm)
  - `is_action_allowed(name: str) -> bool`
  - `execute_action(name: str, args: dict, *, confirmed: bool = False, memory: MemoryStore | None = None, dry_run: bool = False) -> dict` returning `{ok: bool, summary: str, data: dict, requires_confirm: bool, confirm_prompt: str}`
  - Actions: `open_app`, `close_app`, `volume_change`, `volume_mute`, `media_control`, `screenshot`, `system_stats`, `open_folder`, `search_files`, `clipboard_get`, `clipboard_set`, `set_timer`, `add_note`, `list_notes`, `add_todo`, `list_todos`, `web_search`, `open_url` (strict `http`/`https` only!), `get_weather` (Open-Meteo), `get_news` (RSS), `power_action` (`lock`/`sleep`/`restart`/`shutdown`), `stop_speaking`, `switch_persona`, `set_mood`, `memory_wipe`.
  - Uses `psutil` when available with stdlib fallback so stats work reliably even in minimal environments.

- [ ] **Step 1: Write failing test `tests/test_actions.py`**
  - Verify unknown action (`shell_exec`, `rm_rf`, `eval`) is rejected (`ok=False`), `open_url("file:///...")` and `javascript:` are rejected, `power_action(action="shutdown", confirmed=False)` returns `requires_confirm=True` without running, `system_stats` returns cpu/ram/disk/battery keys, `add_note`/`list_notes` round-trip with temp `MemoryStore`, and `dry_run=True` never spawns OS processes.
- [ ] **Step 2: Run test to verify it fails**
  - Run: `python -m unittest tests/test_actions.py -v`
- [ ] **Step 3: Implement `core_windows/actions_win.py`**
- [ ] **Step 4: Run test to verify it passes & commit**

---

### Task 6: Optional Gemini Free-Tier REST Client (`brain_gemini.py`)

**Files:**
- Create: `core_windows/brain_gemini.py`
- Test: `tests/test_brain_gemini.py`

**Interfaces:**
- Consumes: `core_windows.actions_win.is_action_allowed`, `core_windows.persona.build_system_prompt`
- Produces:
  - `parse_llm_payload(raw_text: str) -> dict` (strips markdown fences, parses JSON safely, validates `action.name` against `is_action_allowed`, nulls out disallowed actions)
  - `ask_gemini(user_text: str, persona: dict, memory_summary: str, recent_turns: list[dict], api_key: str, model: str = "gemini-2.5-flash", timeout: int = 8) -> dict` returning `{ok: bool, error: str | None, intent: str, mood: str, reply: str, action: dict | None, memory_updates: list[dict]}`
  - Uses stdlib `urllib.request` (zero SDK bloat). Never logs `api_key`. Handles HTTP 429, 401/403, timeout, offline cleanly.

- [ ] **Step 1: Write failing test `tests/test_brain_gemini.py`**
  - Mock `urllib.request.urlopen`: verify structured JSON parsing, markdown-fenced JSON parsing, **Review Focus #2: hallucinated `shell_exec` action is stripped to `None`**, malformed JSON falls back safely without crashing, empty `api_key` returns `ok=False, error="missing_key"`, HTTP 429 returns `ok=False, error="rate_limited"`.
- [ ] **Step 2: Run test to verify it fails**
  - Run: `python -m unittest tests/test_brain_gemini.py -v`
- [ ] **Step 3: Implement `core_windows/brain_gemini.py`**
- [ ] **Step 4: Run test to verify it passes & commit**

---

### Task 7: Natural Voice Engine (`voice.py`)

**Files:**
- Create: `core_windows/voice.py`
- Test: `tests/test_voice.py`

**Interfaces:**
- Consumes: `core_windows.config.get_data_dir`
- Produces:
  - `select_voice(persona: dict, text: str) -> str` (uses Hindi/Hinglish neural voice when Devanagari or Hinglish markers appear, Indian English neural voice otherwise)
  - `synthesize_neural_mp3(text: str, persona: dict) -> dict` returning `{ok: bool, engine: "edge-tts"|"fallback", audio_path: str | None, error: str | None}`
  - `cleanup_old_cache(max_files: int = 20) -> int`
  - Auto-falls back gracefully when `edge-tts` is unavailable, offline, or times out (frontend then speaks via Web Speech / OS SAPI fallback).

- [ ] **Step 1: Write failing test `tests/test_voice.py`**
  - Verify Hinglish/Devanagari picks `hi-IN-*` voice, Boy→female (`Swara`/`Neerja`), Girl→male (`Madhur`/`Prabhat`), empty text returns `ok=False`, missing/failing `edge-tts` returns `engine="fallback"` cleanly, `cleanup_old_cache` trims oldest files.
- [ ] **Step 2: Run test to verify it fails**
  - Run: `python -m unittest tests/test_voice.py -v`
- [ ] **Step 3: Implement `core_windows/voice.py`**
- [ ] **Step 4: Run test to verify it passes & commit**

---

### Task 8: OTA Update Checker & SHA-256 Verifier (`ota.py`)

**Files:**
- Create: `core_windows/ota.py`
- Test: `tests/test_ota.py`

**Interfaces:**
- Consumes: `core_windows.config.APP_VERSION`, `core_windows.config.OTA_REPO`
- Produces:
  - `compare_semver(local_v: str, remote_v: str) -> int` (`1` if remote newer, `0` equal, `-1` older)
  - `verify_sha256(file_path: Path, expected_hex: str) -> bool`
  - `check_for_update(current_version: str = APP_VERSION, ota_repo: str = OTA_REPO, platform: str = "windows") -> dict` returning `{status: "dev_mode"|"up_to_date"|"update_available"|"error", latest_version: str, download_url: str, sha256: str, changelog: str, error: str | None}`
  - `download_and_verify(url: str, expected_sha256: str, dest_path: Path) -> dict` (enforces `https://`, streams download, deletes file immediately on SHA-256 mismatch)
  - `generate_swapper_script(zip_path: Path, app_dir: Path, exe_name: str = "Jarvis.exe") -> Path` (writes detached `.ps1` script that waits for PID exit, preserves `%APPDATA%\Jarvis\`, extracts safely, relaunches)

- [ ] **Step 1: Write failing test `tests/test_ota.py`**
  - Cover empty `ota_repo`→`dev_mode`, semver comparisons (`0.1.0` vs `0.2.0`, `0.10.0` vs `0.2.0`, downgrade), **Review Focus #4: SHA-256 mismatch deletes file & rejects, non-HTTPS URL rejected**, valid manifest mock returns `update_available`, swapper script generated cleanly.
- [ ] **Step 2: Run test to verify it fails**
  - Run: `python -m unittest tests/test_ota.py -v`
- [ ] **Step 3: Implement `core_windows/ota.py`**
- [ ] **Step 4: Run test to verify it passes & commit**

---

### Task 9: Localhost + Optional PIN-Auth LAN HTTP Server (`server.py`)

**Files:**
- Create: `core_windows/server.py`
- Test: `tests/test_server.py`

**Interfaces:**
- Consumes: `config`, `persona`, `memory`, `router`, `actions_win`, `brain_gemini`, `voice`, `ota`
- Produces class `JarvisServer`:
  - Binds `127.0.0.1:<port>` by default (auto-picks free port starting from `8765`), or `0.0.0.0:<port>` when `lan_enabled=True`.
  - Auth helper: `hash_pin(pin: str, salt: str) -> str`, rate limiter (5 bad attempts → 60s lockout, HTTP `429`), persistent revocable device tokens (`Bearer <token>`). Localhost (`127.0.0.1` / `::1`) is allowed for HUD; non-localhost requires valid token for every `/api/*` route except `/api/pair` and `/api/health`.
  - Routes:
    - `GET /` & `/hud/*` (serves `shared_hud/` safely, blocking path traversal!)
    - `GET /api/health` (version, online status, persona, mood, engine status)
    - `GET /api/state` (profile, persona, mood, stats, notes, todos, timers, diagnostics, devices)
    - `POST /api/chat` (`{text, source}` → Intent Router → optional Gemini → action execute/confirm → neural TTS metadata)
    - `POST /api/action` (`{name, args, confirmed}` → typed allowlist)
    - `POST /api/tts` (`{text}` → streams MP3 or returns `{engine:"fallback"}`)
    - `GET/POST /api/settings`, `POST /api/onboarding`, `POST /api/persona/switch`, `POST /api/mood`
    - `GET/POST/DELETE /api/memory`, `POST /api/memory/export`, `POST /api/memory/import`, `POST /api/memory/wipe`
    - `POST /api/pair` (LAN PIN exchange), `DELETE /api/devices/<id>` (revoke)
    - `GET /api/ota/check`, `GET /api/screenshot/<file>` (safe basename only!)

- [ ] **Step 1: Write failing test `tests/test_server.py`**
  - Spin up server on ephemeral port (`0`), test: health/state on localhost, `/api/chat` returns valid response & updates mood, `/api/action` rejects unknown action, **Review Focus #3: simulated remote IP without token gets `401`, wrong PIN 5 times returns `429` lockout, valid PIN returns token that works and fails after revoke**, path traversal `/hud/../../config.json` returns `403`/`404`.
- [ ] **Step 2: Run test to verify it fails**
  - Run: `python -m unittest tests/test_server.py -v`
- [ ] **Step 3: Implement `core_windows/server.py`**
- [ ] **Step 4: Run test to verify it passes & commit**

---

### Task 10: Top-Class "Aura Farming" Shared HUD (`shared_hud/`)

**Files:**
- Create: `shared_hud/index.html`
- Create: `shared_hud/css/hud.css`
- Create: `shared_hud/js/sfx.js`
- Create: `shared_hud/js/reactor.js`
- Create: `shared_hud/js/bridge.js`
- Create: `shared_hud/js/app.js`

**Top-Class "Aura Farming" Animation Requirements:**
- **Cinematic Boot Sequence (2.2s, skippable on tap):** Scanline sweep, segmented Arc Reactor power-up rings lighting up sequentially, radial telemetry lock-in, glowing assistant name reveal (`F.R.I.D.A.Y.` / `J.A.R.V.I.S.`), power-up Web Audio synth chord + time-aware greeting.
- **Multi-Layer Animated Arc Reactor (`reactor.js` — Canvas 2D, DPR-capped <=1.5 & ~40 lightweight particles for silky smooth low-CPU on 2 cores):**
  - Core plasma sphere with radial pulse & energy glow
  - 5 counter-rotating segmented holographic rings (ticks, chevrons, arcs, dashed orbital tracks)
  - Dynamic state choreography:
    - *Idle:* slow hypnotic breathing + drifting aura embers/sparks
    - *Listening:* high-velocity inward suction rings + reactive ring jitter
    - *Thinking:* double-helix orbiting nodes + radar sweep arc
    - *Speaking:* 48-bar circular audio-reactive visualizer ring syncing smoothly with voice energy + rhythmic shockwave ripples
- **Mood Morph Transitions (smooth 600ms CSS variable interpolation):**
  - Normal: Electric Cyan (`#00E5FF`)
  - Funny: Electric Purple (`#B388FF`)
  - Roast: Fire Red (`#FF3D00`)
  - Serious: Sovereign Gold (`#FFD54F`)
- **Atmospheric Depth:** Subtle animated hexagonal/dot matrix grid backdrop, corner Stark-HUD tactical brackets, chromatic flicker on alert/roast, glassmorphism command feed with glowing slide-in messages, smooth drawer transitions (`transform` + `opacity` only), magnetic hover micro-blips, `prefers-reduced-motion` respectful fallback.
- **Complete Interactive UI:**
  - First-run **Onboarding Overlay** (choose **Boy → F.R.I.D.A.Y.** or **Girl → J.A.R.V.I.S.**, optional user name).
  - Live CPU / RAM / Disk / Battery radial mini-gauges flanking the reactor.
  - Mic button (Web Speech API + continuous follow-up toggle), **Stop/Interrupt** button (`Esc`), text command input.
  - Quick Action bar + **Command Palette drawer** (all powers in 1 tap).
  - **Memory Drawer** (facts, learned style/slang, notes, todos, export/import, wipe with confirm modal).
  - **Settings & Diagnostics Drawer** (persona, custom name, mood, Gemini API key entry masked, SFX volume, continuous listen toggle, LAN Remote Mode toggle + 6-digit PIN + paired device revoke list, OTA check button, engine health pills).
  - **Confirmation Modal** (for Shutdown/Restart/Sleep/Memory Wipe — explicit click required!).
  - **OTA Update Banner** (when update available).
  - Responsive layout so the exact same `shared_hud/` looks elite on both Windows desktop AND Phase 2 Android phone screens!

- [ ] **Step 1: Build `shared_hud/index.html` and `shared_hud/css/hud.css`**
- [ ] **Step 2: Build `shared_hud/js/sfx.js` and `shared_hud/js/reactor.js`**
- [ ] **Step 3: Build `shared_hud/js/bridge.js` and `shared_hud/js/app.js`**
- [ ] **Step 4: Syntax-check all JS files (or headless browser/server smoke check) and visually verify HUD in browser**
  - Verify server serves all assets with HTTP 200 and zero console/JS errors.
- [ ] **Step 5: Commit `shared_hud/`**

---

### Task 11: Windows Launcher, Tray/Hotkey, `Jarvis.exe` Packaging & Full Verification

**Files:**
- Create: `core_windows/main.py`
- Create: `core_windows/build_exe.ps1`

**Interfaces:**
- `core_windows/main.py`:
  - Starts `JarvisServer` cleanly.
  - Opens Edge/Chrome in slim `--app=http://127.0.0.1:<port>/` window (auto-detects `msedge.exe`/`chrome.exe`, falls back to `webbrowser.open`).
  - Runs optional Windows system tray icon (`pystray` + `Pillow` generated glowing Arc Reactor icon) with menu: **Open HUD**, **Toggle Mic / Listen**, **Quit Jarvis**.
  - Registers optional global hotkey `Ctrl+Space` via lightweight Windows `RegisterHotKey` (`ctypes.windll.user32` — zero heavy keyboard hook libs!) to summon HUD.
  - Supports `--headless-check` flag for automated smoke verification (starts server, queries `/api/health`, exits cleanly with code 0).
- `core_windows/build_exe.ps1`:
  - Installs only minimal packages from `requirements.txt` if missing.
  - Runs PyInstaller `--onedir --noconsole --name Jarvis --add-data "..\shared_hud;shared_hud"` producing `dist\Jarvis\Jarvis.exe`.

- [ ] **Step 1: Install lightweight Python dependencies (`edge-tts`, `psutil`, `pillow`, `pystray`, `pyinstaller`)**
- [ ] **Step 2: Implement `core_windows/main.py` and `core_windows/build_exe.ps1`**
- [ ] **Step 3: Run full `unittest` suite**
  - Run: `python -m unittest discover -s tests -v`
  - Expected: ALL tests PASS (exact counts recorded).
- [ ] **Step 4: Smoke-test `python core_windows/main.py --headless-check` & inspect live HUD visually via browser subagent**
- [ ] **Step 5: Build `dist\Jarvis\Jarvis.exe` via `build_exe.ps1` and smoke-test `dist\Jarvis\Jarvis.exe --headless-check` + SHA-256 report**
- [ ] **Step 6: Commit all Phase 1 changes locally (no push to GitHub)**

---

### Self-Review Checklist
- Spec coverage: All Phase 1 requirements covered (shared HUD, Boy/Girl auto-persona & voice, 4 mood themes, intent router, SQLite learning memory, neural voice + fallback, SFX, typed Windows actions, confirm gates, optional Gemini, PIN LAN auth ready for Phase 2, dormant OTA + SHA-256, `Jarvis.exe`, top-class aura farming animations).
- Review Focus coverage: All 5 critical failure modes mapped to explicit unit tests in Tasks 3, 4, 6, 8, and 9.
- Type/interface consistency: `JarvisServer` routes, `MemoryStore`, `build_persona`, `route_input`, `execute_action`, `ask_gemini`, `check_for_update` signatures match across tasks.
- Phase 2 (`Jarvis.apk`) intentionally gets its own dedicated plan once Phase 1 is verified running smoothly.
