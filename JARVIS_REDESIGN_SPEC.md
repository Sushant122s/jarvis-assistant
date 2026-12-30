# J.A.R.V.I.S. Redesign Specification (Phase B — UI/UX System)

- **Design Reference:** Owner moodboard (`media_1798647572432_ec9ee474.jpg`) — dark midnight navy, luminous electric-blue/cyan/violet 3D-feel AI orb, clean glassmorphic cards, sleek bottom navigation, calm minimal hierarchy.
- **Original Identity:** Inspired by advanced personal AI companions; zero copyrighted Marvel logos or third-party app branding.
- **Architecture Principle:** Single shared UI (`shared_hud/`) rendered inside both the Windows desktop app and Android hardened local WebView (`syncSharedHud`).

---

## 1. Visual Design Tokens

| Token | Default Value | Role |
| --- | --- | --- |
| `--bg-0` | `#040814` | Deep midnight black-navy canvas base |
| `--bg-1` | `#071226` | Ambient radial navy depth |
| `--bg-2` | `#0d1533` | Subtle violet-tinted nebula horizon |
| `--accent` | `#00e5ff` | Primary cyan highlight (idle / normal / interactive) |
| `--accent-2` | `#2979ff` | Electric blue gradient companion |
| `--accent-3` | `#7c4dff` | Subtle violet depth halo & orb shimmer |
| `--panel` | `rgba(9, 19, 41, 0.66)` | Glassmorphic card surface |
| `--panel-strong` | `rgba(6, 13, 30, 0.92)` | Anchored navigation / composer / modal glass |
| `--border-soft` | `rgba(64, 156, 255, 0.22)` | Hairline luminous card border |
| `--text` | `#eef6ff` | High-contrast primary typography |
| `--muted` | `#8ea9c9` | Secondary labels & metadata |
| `--danger` | `#ff4d6d` | Destructive / emergency / error states |

### Dynamic Mood Overrides (Backend-Driven)
- `normal` → Cyan `#00E5FF` + Electric Blue `#2979FF` + Violet `#7C4DFF`
- `funny` → Bright Violet `#B388FF` + Cyan `#00E5FF`
- `roast` → Amber-Red `#FF4520` + Orange `#FF9100`
- `serious` → Warm Gold `#FFD54F` + Deep Teal `#00B8D4`

### Eco / Low-Resource Mode (`html[data-eco="on"]`)
Disables `backdrop-filter` blur, scanlines, drifting grid, and heavy transitions so Pentium B960 (2 cores, 4 GB RAM) and budget Android phones stay responsive.

---

## 2. Luminous AI Core Orb States (`reactor.js`)

The central orb reflects **actual runtime state** — never a misleading fake loop:

| State | Visual Behaviour | Trigger |
| --- | --- | --- |
| `IDLE` | Calm breathing electric-blue/cyan core with subtle violet outer halo and slow orbit | Default ready state |
| `LISTENING` | Inward particle pull, bright pulsing audio ring, radar sweep | Active microphone / continuous listening |
| `THINKING` | High-speed counter-rotating arcs + scanning wedge | Waiting on Gemini/Groq/offline reasoning |
| `EXECUTING` | Crisp cyan-violet energy burst, accelerated orbital diamond nodes, dual shockwave ring | Executing phone/laptop action or task |
| `SPEAKING` | Real-time amplitude-modulated 48-bar visualizer ring | Active `edge-tts` / Android TTS playback |

---

## 3. Clean 5-Tab Navigation Architecture

Replacing the crowded 6-icon mobile topbar with a sleek, thumb-friendly **5-tab bottom navigation bar**:

1. **Home (`home`)**
   - Minimal status header: online dot, assistant name (`J.A.R.V.I.S.` / `F.R.I.D.A.Y.`), optional user-name badge, target pill (`PHONE` / `LAPTOP` — Android only when paired), battery & clock.
   - Luminous centered AI orb (`#reactorTrigger`) + real state pill (`IDLE / LISTENING / THINKING / EXECUTING / SPEAKING`).
   - Crisp live reply caption (`#liveCaption`).
   - Compact glass telemetry strip (CPU/RAM/DISK/POWER on Windows; DISK/POWER on Android).
   - Minimal recent activity card (last 2 messages; tap to jump to `Chat`).
   - Unified composer dock (`Mic`, `Always-On ∞`, `Stop`, `Text Input`, `Send`) directly above the bottom tab bar.

2. **Chat (`chat`)**
   - Dedicated full-height scrollable conversation history (`#chatFeed`).
   - Unified composer dock stays visible so users can converse naturally by voice or text without leaving the transcript.
   - Clear hint showing active engine status / offline readiness.

3. **Control (`control`)**
   - Clean 2-column (mobile) / 3-column (desktop) glass action grid (`#controlGrid`) populated dynamically with **real platform actions only**:
     - **Android Phone:** Torch ON/OFF, WhatsApp, YouTube, Play Song, Camera, Alarm 7 AM, Maps, Device Info, Media Play/Pause, Read Notifications, Read Screen, Scroll Down/Up, Scan QR, Calendar Events, Read SMS, Apps Count, Clipboard, BTC Price, Back, Home, Wi-Fi Settings, Roast/Funny Mode.
     - **Windows Laptop:** Chrome, Notepad, Calculator, VS Code, Downloads, Screenshot, Volume Mute, Play/Pause, Weather, News, Processes (top CPU/RAM), Roast/Funny/Serious/Normal Mode, Lock Screen, Shutdown (confirmation-gated).
   - On Android paired with Windows, shows target switch (`PHONE` / `LAPTOP`) cleanly inside the Control header too.
   - On Windows, shows compact drawer launch cards for `Life Hub`, `Agents & Research`, and `Security & Alerts` (hidden automatically on Android).

4. **Tasks (`tasks`)**
   - First-class real **Notes** CRUD (`#noteInput`, `#addNoteBtn`, `#notesList`).
   - First-class real **To-Do List** CRUD (`#todoInput`, `#addTodoBtn`, `#todosList`).
   - Learned style/slang tags (`#styleTags`) & Saved Facts (`#factsList`) with delete controls.
   - Real utility row: `Sync Laptop` (Android only), `Export JSON`, `Wipe Memory` (confirmation-gated).
   - On Windows: direct launcher cards to `Life Hub` (Expenses, Habits, Goals, Birthdays, Shopping) and `Agents & Workflows`.

5. **Settings (`settings`)**
   - Clean scrollable glass sections preserving **every existing real control**:
     - Persona Profile (Boy / Girl / Neutral, Custom Name, City)
     - AI Brain (`gemini-3.5-flash-lite` default, Model Name, API Key, Test Connection, Groq / OpenRouter / Ollama / Offline note)
     - Audio & Voice (SFX, Volume, Speed, Pitch, TTS, Continuous Mic, **Eco / Low-Resource Mode**)
     - Android Background & Permissions (FGS toggle, Floating Bubble, Accessibility, Notification Access, Biometric Lock, STT Language) — hidden on Windows
     - Laptop Pairing & `Test Link` RTT latency check — hidden on Windows
     - Windows LAN QR Pairing — hidden on Android
     - Diagnostics, OTA Update Check & Save Settings
     - Concise **About J.A.R.V.I.S.** card (version, local privacy promise, zero paid-API policy)

---

## 4. Sub-Screens & Drawers Kept Active
- **Boot Overlay** & **First-Run Onboarding** (persona & optional user name)
- **Confirm Modal** (explicit tap gate for destructive actions like wipe/shutdown)
- **Screenshot Preview Modal**
- **Windows-Only Slide-Over Drawers:** `Life Hub`, `Agents & Research`, `Security & Alerts` (accessible from `Control` and `Tasks` tabs on Windows)
