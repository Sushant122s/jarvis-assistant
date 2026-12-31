/* J.A.R.V.I.S. / F.R.I.D.A.Y. HUD Controller */
(function () {
  const $ = (id) => document.getElementById(id);
  const sfx = window.JarvisSFX;
  const bridge = window.JarvisBridge;

  let reactor = null;
  let state = null;
  let pendingConfirmAction = null;
  let recognition = null;
  let isListening = false;
  let isSpeaking = false;
  let activeAudio = null;
  let activeAudioUrl = null;
  let energyRaf = null;
  let audioCtxAna = null;
  let continuousListen = true;
  let alwaysOn = false;
  let alwaysOnRetryTimer = null;
  let onboardGender = "unknown";
  let bootDone = false;
  let activeTarget = "phone"; // Android only: "phone" | "laptop"
  let activeTab = "home";
  let pendingOta = null;
  let chatHistoryCount = 0;
  let turnsHydrated = false;
  let editingFactId = null;
  const recentMessages = [];

  const PHONE_COMMANDS = [
    ["🔦 Torch ON", "torch on"],
    ["🌑 Torch OFF", "torch off"],
    ["💬 WhatsApp", "whatsapp kholo"],
    ["▶ YouTube", "youtube kholo"],
    ["🎵 Play Song", "open youtube and play kesariya"],
    ["🎧 Spotify", "spotify par arijit singh play karo"],
    ["✉ Email Draft", "gmail compose draft"],
    ["🖼 Gallery", "gallery kholo"],
    ["📸 Camera", "camera kholo"],
    ["⏰ Alarm 7 AM", "alarm 7 am lagao"],
    ["🗺 Maps", "maps kholo"],
    ["ℹ Device Info", "device info"],
    ["⏯ Media Play/Pause", "media play pause"],
    ["🔊 Speaker ON", "speakerphone on"],
    ["🔈 Speaker OFF", "speakerphone off"],
    ["🔔 Notifications", "notifications padho"],
    ["👁 Read Screen", "screen padho"],
    ["📜 Scroll Down", "scroll down"],
    ["📜 Scroll Up", "scroll up"],
    ["📷 Scan QR", "scan qr"],
    ["📅 Events", "calendar events batao"],
    ["💬 Read SMS", "sms padho"],
    ["📊 Apps Count", "kitne apps hain"],
    ["📋 Clipboard", "clipboard"],
    ["₿ BTC Price", "bitcoin price"],
    ["⬅ Back", "back jao"],
    ["🏠 Home", "home jao"],
    ["📶 Wi-Fi Settings", "wifi settings kholo"],
    ["🔥 Roast Mode", "roast mode on"],
    ["😂 Funny Mode", "funny mode on"],
  ];

  const LAPTOP_COMMANDS = [
    ["🌐 Open Chrome", "chrome kholo"],
    ["📝 Open Notepad", "notepad kholo"],
    ["🧮 Calculator", "calculator kholo"],
    ["💻 VS Code", "vscode kholo"],
    ["📂 Downloads", "downloads kholo"],
    ["📸 Screenshot", "screenshot lo"],
    ["🔇 Mute Toggle", "volume mute"],
    ["⏯ Play / Pause", "play pause"],
    ["🌦 Weather", "weather batao"],
    ["📰 Headlines", "news batao"],
    ["🔥 Roast Mode", "roast mode on"],
    ["😂 Funny Mode", "funny mode on"],
    ["🟡 Serious Mode", "serious mode on"],
    ["💠 Normal Mode", "normal mode on"],
    ["🔒 Lock Screen", "lock laptop"],
    ["⏻ Shutdown", "shutdown laptop", true],
  ];

  function switchTab(name) {
    const allowed = new Set(["home", "chat", "control", "tasks", "settings"]);
    const target = allowed.has(name) ? name : "home";
    activeTab = target;
    const idMap = {
      home: "tabHome",
      chat: "tabChat",
      control: "tabControl",
      tasks: "tabTasks",
      settings: "tabSettings",
    };
    document.querySelectorAll(".tab-view").forEach((v) => v.classList.remove("active"));
    $(idMap[target])?.classList.add("active");
    document.querySelectorAll(".nav-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === target);
    });
    const dock = $("cmdDock");
    if (dock) dock.classList.toggle("hidden", target !== "home" && target !== "chat");
    if (target === "home" && reactor) {
      setTimeout(() => reactor.resize(), 40);
    }
    if (target === "control") renderPalette();
    if (target === "tasks" || target === "settings") refreshState();
  }

  function renderPalette() {
    const grid = $("controlGrid");
    if (!grid) return;
    grid.innerHTML = "";
    const paired = Boolean(state?.settings?.laptop_paired);
    let items;
    if (bridge.isAndroid) {
      items = (activeTarget === "laptop" && paired) ? LAPTOP_COMMANDS : PHONE_COMMANDS;
      if ($("controlPlatformBadge")) {
        $("controlPlatformBadge").textContent = (activeTarget === "laptop" && paired) ? "LAPTOP" : "ANDROID";
      }
      if ($("controlPlatformSub")) {
        $("controlPlatformSub").textContent = (activeTarget === "laptop" && paired)
          ? "Sending authorized commands to paired laptop"
          : "Direct actions supported on your phone";
      }
    } else {
      items = LAPTOP_COMMANDS;
      if ($("controlPlatformBadge")) $("controlPlatformBadge").textContent = "WINDOWS";
      if ($("controlPlatformSub")) $("controlPlatformSub").textContent = "Allowlisted desktop actions & controls";
    }
    items.forEach(([label, cmd, isDanger]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "pal-item" + (isDanger ? " danger" : "");
      b.textContent = label;
      b.onclick = () => {
        sfx.click();
        switchTab("home");
        sendCommand(cmd, false, true);
      };
      grid.appendChild(b);
    });
  }

  function scheduleAlwaysOnRearm(delayMs = 600) {
    if (alwaysOnRetryTimer) clearTimeout(alwaysOnRetryTimer);
    if (!alwaysOn) return;
    alwaysOnRetryTimer = setTimeout(() => {
      if (alwaysOn && !isListening && !isSpeaking) startListening();
    }, delayMs);
  }

  const CIRC = 2 * Math.PI * 32; // ~201.06

  function toast(msg, isErr = false) {
    const el = document.createElement("div");
    el.className = "toast";
    if (isErr) el.style.borderColor = "#ff4560";
    el.textContent = msg;
    $("toastStack").appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s ease";
      setTimeout(() => el.remove(), 260);
    }, 3200);
  }

  function setGauge(circleId, valId, pct) {
    const c = $(circleId);
    const v = $(valId);
    if (!c || !v) return;
    if (pct === null || pct === undefined) {
      c.style.strokeDashoffset = CIRC;
      v.textContent = "AC";
      return;
    }
    const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
    c.style.strokeDashoffset = CIRC * (1 - clamped / 100);
    v.textContent = `${Math.round(clamped)}%`;
  }

  function setReactorState(mode) {
    if (reactor) reactor.setState(mode);
    const pill = $("statePill");
    if (pill) {
      pill.textContent = mode.toUpperCase();
      pill.dataset.state = mode;
    }
    $("btnMic")?.classList.toggle("listening", mode === "listening");
    $("btnStop")?.classList.toggle("hidden", mode !== "speaking");
  }

  function applyPersona(p) {
    if (!p) return;
    document.documentElement.setAttribute("data-mood", p.mood || "normal");
    $("assistantName").textContent = p.assistant_name || "J.A.R.V.I.S.";
    $("bootName").textContent = p.assistant_name || "J.A.R.V.I.S.";
    if (reactor) reactor.setMood(p.mood || "normal");
  }

  function appendMsg(role, text) {
    const feed = $("chatFeed");
    if (feed) {
      const div = document.createElement("div");
      div.className = `msg ${role}`;
      div.textContent = text;
      feed.appendChild(div);
      while (feed.children.length > 60) feed.firstChild.remove();
      feed.scrollTop = feed.scrollHeight;
    }
    chatHistoryCount += 1;
    if ($("chatCount")) $("chatCount").textContent = `${chatHistoryCount} msg${chatHistoryCount === 1 ? "" : "s"}`;

    recentMessages.push({ role, text });
    if (recentMessages.length > 2) recentMessages.shift();
    const rec = $("recentLines");
    if (rec) {
      rec.innerHTML = "";
      recentMessages.forEach((m) => {
        const line = document.createElement("div");
        line.className = `recent-line ${m.role}`;
        line.textContent = `${m.role === "user" ? "You: " : ""}${m.text}`;
        rec.appendChild(line);
      });
    }
  }

  function setCaption(text) {
    const cap = $("liveCaption");
    cap.style.animation = "none";
    void cap.offsetWidth;
    cap.textContent = `"${text}"`;
    cap.style.animation = "captionIn 0.3s ease";
  }

  function updateClock() {
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, "0");
    const mm = String(now.getMinutes()).padStart(2, "0");
    $("topClock").textContent = `${hh}:${mm}`;
  }

  function timeGreeting(p) {
    const h = new Date().getHours();
    const part = h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
    const honorific = p?.honorific && p.user_gender !== "unknown" ? `, ${p.honorific}` : (p?.honorific ? `, ${p.honorific}` : "");
    const bat = state?.stats?.battery_percent;
    const ram = state?.stats?.ram_percent;
    const statPart = bat != null ? ` Battery ${bat}%, RAM ${Math.round(ram || 0)}%.` : "";
    return `${part}${honorific}.${statPart} Ready hoon — kuch bolke try karo.`;
  }

  // --- Drawers & Modals ---
  function openDrawer(id) {
    sfx.click();
    if (id === "settingsDrawer") { switchTab("settings"); return; }
    if (id === "memoryDrawer") { switchTab("tasks"); return; }
    if (id === "paletteDrawer") { switchTab("control"); return; }
    closeAllDrawers();
    const target = $(id);
    if (!target) return;
    $("drawerBackdrop").classList.remove("hidden");
    target.classList.remove("hidden");
  }

  function closeAllDrawers() {
    $("drawerBackdrop").classList.add("hidden");
    ["lifeDrawer", "agentsDrawer", "securityDrawer"].forEach((id) => {
      const el = $(id);
      if (el) el.classList.add("hidden");
    });
  }

  function showConfirm(promptText, pendingAction) {
    pendingConfirmAction = pendingAction;
    $("confirmPrompt").textContent = promptText;
    $("confirmModal").classList.remove("hidden");
    sfx.error();
  }

  function renderMemory(st) {
    const query = ($("memorySearchInput")?.value || "").trim().toLowerCase();
    const tags = $("styleTags");
    tags.innerHTML = "";
    const toks = st.style?.top_tokens || [];
    if (!toks.length) {
      tags.innerHTML = '<span class="hint-text">Baat karo — style seekhna shuru hoga!</span>';
    } else {
      toks.forEach((t) => {
        const sp = document.createElement("span");
        sp.className = "tag";
        sp.textContent = t;
        tags.appendChild(sp);
      });
    }

    const notesUl = $("notesList");
    notesUl.innerHTML = "";
    (st.notes || [])
      .filter((n) => !query || String(n.text || "").toLowerCase().includes(query))
      .forEach((n) => {
        const li = document.createElement("li");
        const sp = document.createElement("span");
        sp.textContent = n.text;
        const btn = document.createElement("button");
        btn.className = "mini-btn";
        btn.textContent = "✕";
        btn.onclick = async () => {
          await bridge.delNote(n.id);
          refreshState();
        };
        li.append(sp, btn);
        notesUl.appendChild(li);
      });

    const todosUl = $("todosList");
    todosUl.innerHTML = "";
    (st.todos || [])
      .filter((t) => !query || String(t.text || "").toLowerCase().includes(query))
      .forEach((t) => {
        const li = document.createElement("li");
        if (t.done) li.classList.add("done");
        const sp = document.createElement("span");
        sp.textContent = `${t.done ? "☑" : "☐"} ${t.text}`;
        sp.style.cursor = "pointer";
        sp.onclick = async () => {
          await bridge.toggleTodo(t.id);
          refreshState();
        };
        const btn = document.createElement("button");
        btn.className = "mini-btn";
        btn.textContent = "✕";
        btn.onclick = async () => {
          await bridge.delTodo(t.id);
          refreshState();
        };
        li.append(sp, btn);
        todosUl.appendChild(li);
      });

    const factsUl = $("factsList");
    factsUl.innerHTML = "";
    (st.facts || [])
      .filter((f) => !query || `${f.key} ${f.value}`.toLowerCase().includes(query))
      .forEach((f) => {
        const li = document.createElement("li");
        const sp = document.createElement("span");
        sp.textContent = `${f.key}: ${f.value}`;
        const acts = document.createElement("div");
        acts.className = "inline-form";
        const editBtn = document.createElement("button");
        editBtn.className = "mini-btn";
        editBtn.textContent = "✎";
        editBtn.title = "Edit fact";
        editBtn.onclick = () => {
          editingFactId = f.id;
          $("factKeyInput").value = f.key;
          $("factValInput").value = f.value;
          $("addFactBtn").textContent = "Update";
          $("factValInput").focus();
        };
        const btn = document.createElement("button");
        btn.className = "mini-btn";
        btn.textContent = "✕";
        btn.onclick = async () => {
          await bridge.delFact(f.id);
          if (editingFactId === f.id) {
            editingFactId = null;
            $("factKeyInput").value = "";
            $("factValInput").value = "";
            $("addFactBtn").textContent = "Save";
          }
          refreshState();
        };
        acts.append(editBtn, btn);
        li.append(sp, acts);
        factsUl.appendChild(li);
      });
  }

  function renderSettings(st) {
    const s = st.settings || {};
    continuousListen = Boolean(s.continuous_listen);
    sfx.enabled = Boolean(s.sfx_enabled);
    sfx.volume = Number(s.sfx_volume ?? 0.65);

    $("setCustomName").value = s.custom_assistant_name || "";
    $("setCity").value = s.city || "Delhi";
    if ($("setGeminiModel") && !$("setGeminiModel").matches(":focus")) {
      $("setGeminiModel").value = s.gemini_model || "gemini-3.5-flash-lite";
    }
    if ($("setGeminiKey")) {
      $("setGeminiKey").placeholder = s.gemini_configured
        ? "Saved ✓ (leave blank to keep, or paste new key)"
        : "Paste Gemini API key (optional — free tier)";
    }
    if ($("setAiProvider")) $("setAiProvider").value = s.ai_provider || "auto";
    if ($("setMonthlyBudget")) $("setMonthlyBudget").value = s.monthly_budget ? String(s.monthly_budget) : "";
    if ($("setHaUrl")) $("setHaUrl").value = s.ha_url || "";
    if ($("togIncognito")) $("togIncognito").checked = Boolean(s.incognito_mode);
    const activeProvs = [];
    if (s.gemini_configured) activeProvs.push(`Gemini (${s.gemini_model || "gemini-3.5-flash-lite"})`);
    if (s.groq_configured) activeProvs.push("Groq");
    if (s.openrouter_configured) activeProvs.push("OpenRouter");
    if (s.ollama_url) activeProvs.push("Ollama");
    $("geminiHint").textContent = activeProvs.length
      ? `Saved & encrypted: ${activeProvs.join(", ")} — tap Test to verify live.`
      : "No API key needed for normal offline device use! Add free Gemini key anytime for smarter chat.";
    const aiPill = $("aiStatusPill");
    if (aiPill) {
      const uname = (s.user_name || "").trim();
      if (uname) {
        aiPill.textContent = uname.toUpperCase();
        aiPill.classList.remove("hidden");
        aiPill.classList.toggle("live", Boolean(s.gemini_configured || s.groq_configured));
      } else {
        aiPill.textContent = "";
        aiPill.classList.add("hidden");
      }
    }
    $("togSfx").checked = sfx.enabled;
    $("rngSfxVol").value = String(sfx.volume);
    if ($("rngVoiceRate") && s.voice_rate_mul != null) $("rngVoiceRate").value = String(s.voice_rate_mul);
    if ($("rngVoicePitch") && bridge.isAndroid && s.voice_pitch_mul != null) {
      $("rngVoicePitch").value = String(Math.round((Number(s.voice_pitch_mul) - 1.0) * 50));
    }
    $("togTts").checked = Boolean(s.tts_enabled);
    $("togCont").checked = continuousListen;
    $("togLan").checked = Boolean(s.lan_enabled);
    $("lanInfo").textContent = s.lan_enabled
      ? `LAN URL: http://${s.lan_ip}:${s.lan_port} (${s.lan_pin_set ? "PIN set" : "Set 6-digit PIN!"})`
      : "LAN URL: Disabled (localhost only)";

    if (!bridge.isAndroid) {
      const qrBox = $("pairQrBox");
      if (s.lan_enabled) {
        bridge.getPairQr().then((qr) => {
          if (qr.ok && qr.svg) {
            qrBox.innerHTML = qr.svg;
          } else {
            qrBox.innerHTML = "";
          }
        }).catch(() => { qrBox.innerHTML = ""; });
      } else {
        qrBox.innerHTML = "";
      }
    }

    const paired = Boolean(s.laptop_paired);
    if (bridge.isAndroid) {
      $("pairStatus").textContent = paired
        ? `Paired with ${s.laptop_host || "Laptop"}`
        : "Not paired — standalone phone mode.";
      $("btnUnpairLaptop").classList.toggle("hidden", !paired);
      // Hide Laptop switcher cleanly when not paired so mobile & laptop stay separated!
      $("targetSwitch").classList.toggle("hidden", !paired);
      if (!paired) activeTarget = "phone";
      if (s.laptop_host && !$("pairHost").value) $("pairHost").value = s.laptop_host;

      if ($("setSttLang")) $("setSttLang").value = s.stt_lang || "en-IN";
      if ($("togAppLock")) $("togAppLock").checked = Boolean(s.app_lock_enabled);
      if ($("bgStatusText")) {
        const bgOn = Boolean(s.bg_mode);
        $("bgStatusText").textContent = bgOn
          ? (s.bg_running ? "Background Mode: ACTIVE (listening in bg)" : "Background Mode: ON (starts when leaving app)")
          : "Background Mode: OFF";
      }
      if ($("btnToggleBg")) {
        $("btnToggleBg").textContent = s.bg_mode ? "Stop Background Mode" : "Start Background Mode";
      }
      if ($("permSummary")) {
        const a = s.accessibility_enabled ? "ON" : "OFF";
        const n = s.notif_enabled ? "ON" : "OFF";
        const o = s.overlay_enabled ? "ON" : "OFF";
        $("permSummary").textContent = `Accessibility: ${a} · Notifications: ${n} · Bubble: ${o}`;
      }
      const pList = $("permChecklist");
      if (pList && s.permissions) {
        pList.innerHTML = "";
        const labels = [
          ["mic", "Microphone (Voice)"],
          ["contacts", "Contacts (Call / WhatsApp)"],
          ["call", "Direct Phone Call"],
          ["calendar", "Calendar Events"],
          ["sms", "Read SMS Inbox"],
          ["camera", "Camera / QR"],
          ["post_notifications", "Notifications Banner"],
          ["write_settings", "Brightness Control"],
          ["accessibility", "Accessibility (In-App)"],
          ["notif_listener", "Notification Reader"],
          ["overlay", "Floating Bubble"],
        ];
        labels.forEach(([key, label]) => {
          const granted = Boolean(s.permissions[key]);
          const li = document.createElement("li");
          const sp = document.createElement("span");
          sp.textContent = `${granted ? "✓" : "○"} ${label}`;
          const btn = document.createElement("button");
          btn.className = "mini-btn";
          btn.textContent = granted ? "ON" : "Allow";
          btn.disabled = granted;
          btn.onclick = async () => {
            await bridge.requestPermission(key);
            setTimeout(refreshState, 900);
          };
          li.append(sp, btn);
          pList.appendChild(li);
        });
      }
    }
    renderPalette();

    const devUl = $("devicesList");
    devUl.innerHTML = "";
    (st.devices || []).forEach((d) => {
      const li = document.createElement("li");
      const sp = document.createElement("span");
      const expTxt = d.expires_at
        ? ` · exp ${new Date(Number(d.expires_at) * 1000).toISOString().slice(0, 10)}`
        : " · legacy";
      sp.textContent = `📱 ${d.name}${expTxt}`;
      const actions = document.createElement("div");
      actions.className = "inline-form";
      const rotBtn = document.createElement("button");
      rotBtn.className = "mini-btn";
      rotBtn.textContent = "Rotate";
      rotBtn.onclick = async () => {
        try {
          const r = await bridge.rotateDevice(d.id);
          if (r.ok) {
            toast(`Token rotated for ${d.name} — re-pair phone if needed.`);
            refreshState();
          } else {
            toast(r.error || "Rotate failed", true);
          }
        } catch (err) {
          toast(err.message, true);
        }
      };
      const btn = document.createElement("button");
      btn.className = "mini-btn";
      btn.textContent = "Revoke";
      btn.onclick = async () => {
        await bridge.revokeDevice(d.id);
        toast("Device unlinked");
        refreshState();
      };
      actions.append(rotBtn, btn);
      li.append(sp, actions);
      devUl.appendChild(li);
    });

    const dg = st.diagnostics || {};
    $("diagBox").innerHTML =
      `<div>Version: <strong>v${st.version}</strong></div>` +
      `<div>AI Brain: <strong>${dg.ai_status || "offline_rules"}</strong></div>` +
      `<div>Voice Engine: <strong>${dg.tts_engine || "ready"}</strong></div>` +
      `<div>OTA Status: <strong>${dg.ota_status || "dev_mode"}</strong></div>` +
      `<div>Uptime: <strong>${dg.uptime_seconds || 0}s</strong></div>`;
  }

  async function refreshState() {
    try {
      state = await bridge.getState();
      $("onlineDot").classList.remove("offline");
      applyPersona(state.persona);
      const stats = state.stats || {};
      setGauge("gCpu", "vCpu", stats.cpu_percent);
      setGauge("gRam", "vRam", stats.ram_percent);
      setGauge("gDisk", "vDisk", stats.disk_percent);
      setGauge("gBat", "vBat", stats.battery_percent);
      $("topBattery").textContent = stats.battery_percent != null
        ? `BAT ${stats.battery_percent}%${stats.battery_plugged ? "⚡" : ""}`
        : "AC POWER";

      renderMemory(state);
      renderSettings(state);

      if (!turnsHydrated && Array.isArray(state.turns) && state.turns.length > 0) {
        turnsHydrated = true;
        const feed = $("chatFeed");
        if (feed && feed.children.length === 0) {
          state.turns.forEach((t) => {
            if (t && t.text) appendMsg(t.role === "user" ? "user" : "assistant", t.text);
          });
        }
      }

      // Update proactive alert badge count
      const alerts = state.alerts || [];
      const badge = $("alertCount");
      if (badge) {
        badge.textContent = String(alerts.length);
        badge.classList.toggle("hidden", alerts.length === 0);
      }

      if (state.diagnostics?.memory_recovered) {
        toast("Memory DB recovered from backup after corruption.", true);
      }
      if ((state.fired_timers || []).length) {
        state.fired_timers.forEach((t) => {
          sfx.alarm();
          toast(`⏰ Timer finished: ${t.label}`);
          speakText(`${t.label} complete ho gaya, ${state.persona?.honorific || "Boss"}!`);
        });
      }
    } catch (_) {
      $("onlineDot").classList.add("offline");
    }
  }

  // --- Voice Output (edge-tts neural primary + Android native / Web Speech API fallback) ---
  function stopSpeaking() {
    isSpeaking = false;
    if (energyRaf) {
      cancelAnimationFrame(energyRaf);
      energyRaf = null;
    }
    if (bridge.isAndroid) {
      bridge.stopNativeSpeak();
    }
    if (activeAudio) {
      try {
        activeAudio.pause();
        activeAudio.currentTime = 0;
      } catch (_) {}
      activeAudio = null;
    }
    if (activeAudioUrl) {
      URL.revokeObjectURL(activeAudioUrl);
      activeAudioUrl = null;
    }
    if (window.speechSynthesis) {
      try { window.speechSynthesis.cancel(); } catch (_) {}
    }
    if (reactor) reactor.setEnergy(0);
    if (!isListening) setReactorState("idle");
  }

  function speakFallbackBrowser(text, onDone) {
    if (!window.speechSynthesis || state?.settings?.tts_enabled === false) {
      onDone();
      return;
    }
    const utt = new SpeechSynthesisUtterance(text);
    const voices = window.speechSynthesis.getVoices() || [];
    const wantFemale = state?.persona?.persona_gender === "female";
    const match = voices.find((v) =>
      (v.lang.startsWith("en-IN") || v.lang.startsWith("hi-IN")) &&
      (wantFemale ? /female|swara|neerja|heera|zira/i.test(v.name) : /male|madhur|prabhat|ravi|david|hemant/i.test(v.name))
    ) || voices.find((v) => v.lang.startsWith("en-IN") || v.lang.startsWith("hi-IN"));
    if (match) utt.voice = match;
    utt.lang = match ? match.lang : "en-IN";
    utt.rate = state?.persona?.mood === "funny" ? 1.08 : state?.persona?.mood === "serious" ? 0.94 : 1.0;

    isSpeaking = true;
    setReactorState("speaking");
    const anim = () => {
      if (!isSpeaking) return;
      reactor?.setEnergy(0.45 + Math.random() * 0.35);
      energyRaf = requestAnimationFrame(anim);
    };
    anim();

    utt.onend = () => { stopSpeaking(); onDone(); };
    utt.onerror = () => { stopSpeaking(); onDone(); };
    window.speechSynthesis.speak(utt);
  }

  async function speakText(text, armFollowUp = false) {
    if (!text || state?.settings?.tts_enabled === false) return;
    stopSpeaking();
    isSpeaking = true;
    setReactorState("speaking");

    if (bridge.isAndroid) {
      const anim = () => {
        if (!isSpeaking) return;
        reactor?.setEnergy(0.45 + Math.random() * 0.4);
        energyRaf = requestAnimationFrame(anim);
      };
      anim();
      bridge.speakNative(text, armFollowUp && continuousListen).catch(() => {
        stopSpeaking();
      });
      return;
    }

    const onDone = () => {
      if (alwaysOn) {
        scheduleAlwaysOnRearm(400);
      } else if (armFollowUp && continuousListen && !isListening && recognition) {
        setTimeout(() => { if (!isSpeaking && !isListening) startListening(); }, 300);
      }
    };

    const res = await bridge.fetchTTSAudio(text);
    if (!isSpeaking) {
      if (res.url) URL.revokeObjectURL(res.url);
      return;
    }

    if (res.ok && res.url) {
      activeAudioUrl = res.url;
      const audio = new Audio(res.url);
      activeAudio = audio;
      try {
        if (!audioCtxAna) {
          const AC = window.AudioContext || window.webkitAudioContext;
          if (AC) audioCtxAna = new AC();
        }
        if (audioCtxAna) {
          if (audioCtxAna.state === "suspended") await audioCtxAna.resume().catch(() => {});
          const src = audioCtxAna.createMediaElementSource(audio);
          const ana = audioCtxAna.createAnalyser();
          ana.fftSize = 64;
          src.connect(ana);
          ana.connect(audioCtxAna.destination);
          const bins = new Uint8Array(ana.frequencyBinCount);
          const loop = () => {
            if (!isSpeaking || activeAudio !== audio) return;
            ana.getByteFrequencyData(bins);
            const avg = bins.reduce((a, b) => a + b, 0) / (bins.length * 255);
            reactor?.setEnergy(Math.min(1, avg * 2.2));
            energyRaf = requestAnimationFrame(loop);
          };
          loop();
        }
      } catch (_) {}
      audio.onended = () => { stopSpeaking(); onDone(); };
      audio.onerror = () => { stopSpeaking(); speakFallbackBrowser(text, onDone); };
      audio.play().catch(() => { stopSpeaking(); speakFallbackBrowser(text, onDone); });
      return;
    }

    speakFallbackBrowser(text, onDone);
  }

  // --- Voice Input (Web Speech API on localhost) ---
  function initSpeechRec() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return null;
    const rec = new SR();
    rec.lang = "en-IN";
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    rec.continuous = false;

    rec.onstart = () => {
      isListening = true;
      setReactorState("listening");
      sfx.micOn();
    };

    rec.onresult = (evt) => {
      let interim = "";
      let finalTxt = "";
      for (let i = evt.resultIndex; i < evt.results.length; i++) {
        const chunk = evt.results[i][0].transcript;
        if (evt.results[i].isFinal) finalTxt += chunk;
        else interim += chunk;
      }
      if (interim) setCaption(interim);
      if (finalTxt.trim()) {
        $("cmdInput").value = finalTxt.trim();
        sendCommand(finalTxt.trim(), true);
      }
    };

    rec.onerror = (evt) => {
      isListening = false;
      if (evt.error !== "no-speech" && evt.error !== "aborted") {
        toast(`Mic issue (${evt.error}) — typing hamesha ready hai!`, true);
      }
      if (!isSpeaking) setReactorState("idle");
      if (alwaysOn && evt.error === "no-speech") scheduleAlwaysOnRearm(800);
    };

    rec.onend = () => {
      isListening = false;
      if (!isSpeaking) setReactorState("idle");
      if (alwaysOn && !isSpeaking) scheduleAlwaysOnRearm(700);
    };
    return rec;
  }

  function startListening() {
    if (isSpeaking) stopSpeaking();
    if (bridge.isAndroid) {
      isListening = true;
      setReactorState("listening");
      sfx.micOn();
      bridge.startNativeMic().catch((err) => {
        isListening = false;
        setReactorState("idle");
        toast(`Mic error: ${err.message}`, true);
      });
      return;
    }
    if (!recognition) recognition = initSpeechRec();
    if (!recognition) {
      toast("Browser mic unavailable — type ya quick buttons use karo.", true);
      return;
    }
    try {
      recognition.start();
    } catch (_) {}
  }

  function stopListening() {
    if (bridge.isAndroid) {
      bridge.stopNativeMic();
      sfx.micOff();
      isListening = false;
      if (!isSpeaking) setReactorState("idle");
      return;
    }
    if (recognition && isListening) {
      try { recognition.stop(); } catch (_) {}
      sfx.micOff();
    }
    isListening = false;
    if (!isSpeaking) setReactorState("idle");
  }

  // --- Send Command / Chat ---
  async function sendCommand(text, fromVoice = false, isAction = false) {
    const clean = (text || "").trim();
    if (!clean) return;
    $("cmdInput").value = "";
    appendMsg("user", clean);
    setReactorState(isAction ? "executing" : "thinking");
    reactor?.pulse();

    try {
      const res = await bridge.chat(clean, activeTarget);
      if (res.action_result) setReactorState("executing");
      const prevMood = state?.persona?.mood;
      if (res.persona) applyPersona(res.persona);
      if (prevMood && res.persona?.mood && prevMood !== res.persona.mood) {
        sfx.moodShift();
      } else {
        sfx.done();
      }

      if (res.action_result?.data?.stop) {
        stopSpeaking();
        setCaption(res.reply);
        appendMsg("assistant", res.reply);
        setReactorState("idle");
        return;
      }

      setCaption(res.reply);
      appendMsg("assistant", res.reply);
      if (res.ai_error) {
        toast(`AI issue: ${res.ai_error}`, true);
      }

      if (res.action_result?.data?.url && res.action_result?.data?.filename) {
        $("shotImg").src = `${res.action_result.data.url}?t=${Date.now()}`;
        $("shotModal").classList.remove("hidden");
      }

      if (res.requires_confirm && res.pending_action) {
        showConfirm(res.confirm_prompt || "Confirm this action?", res.pending_action);
      }

      await speakText(res.reply, fromVoice && !res.requires_confirm);
      refreshState();
    } catch (err) {
      sfx.error();
      setReactorState("idle");
      toast(`Error: ${err.message}`, true);
    }
  }

  // --- Boot Sequence ---
  function runBoot() {
    const sub = $("bootSub");
    const fill = $("bootBarFill");
    const steps = [
      [22, "SYNCING HOLOGRAPHIC MATRIX..."],
      [52, "LOADING PERSONA & MEMORY CORE..."],
      [82, "CALIBRATING ARC REACTOR OUTPUT..."],
      [100, "ALL SYSTEMS ONLINE."],
    ];
    let idx = 0;
    const finish = () => {
      if (bootDone) return;
      bootDone = true;
      $("bootOverlay").classList.add("done");
      setTimeout(() => $("bootOverlay").classList.add("hidden"), 620);
      if (state && !state.settings?.onboarded) {
        $("onboardingOverlay").classList.remove("hidden");
      } else if (state?.persona) {
        const greet = timeGreeting(state.persona);
        setCaption(greet);
        appendMsg("assistant", greet);
        speakText(greet, false);
      }
    };
    const tick = () => {
      if (bootDone) return;
      if (idx >= steps.length) {
        setTimeout(finish, 340);
        return;
      }
      const [pct, txt] = steps[idx++];
      fill.style.width = `${pct}%`;
      sub.textContent = txt;
      setTimeout(tick, 440);
    };
    $("bootOverlay").addEventListener("click", () => { sfx.boot(); finish(); }, { once: true });
    document.addEventListener("keydown", () => { if (!bootDone) { sfx.boot(); finish(); } }, { once: true });
    tick();
  }

  function wireEvents() {
    // Reactor click: interrupt speaking OR toggle mic
    const reactorClick = () => {
      if (isSpeaking) stopSpeaking();
      else if (isListening) stopListening();
      else startListening();
    };
    $("reactorTrigger").addEventListener("click", reactorClick);
    $("btnMic").addEventListener("click", reactorClick);
    $("btnStop").addEventListener("click", stopSpeaking);
    $("btnAlwaysOn").addEventListener("click", () => {
      alwaysOn = !alwaysOn;
      $("btnAlwaysOn").classList.toggle("on", alwaysOn);
      sfx.click();
      if (alwaysOn) {
        toast("Always-On Listening: ON ∞ (sunke kaam ya poochega!)");
        if (!isListening && !isSpeaking) startListening();
      } else {
        if (alwaysOnRetryTimer) clearTimeout(alwaysOnRetryTimer);
        stopListening();
        toast("Always-On Listening: OFF");
      }
    });

    $("btnSend").addEventListener("click", () => sendCommand($("cmdInput").value, false));
    $("cmdInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") sendCommand($("cmdInput").value, false);
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        stopSpeaking();
        closeAllDrawers();
        $("confirmModal").classList.add("hidden");
        $("shotModal").classList.add("hidden");
      }
      if (e.ctrlKey && e.code === "Space") {
        e.preventDefault();
        reactorClick();
      }
    });

    // AI status pill opens Settings tab directly
    $("aiStatusPill")?.addEventListener("click", () => switchTab("settings"));
    // 5-Tab Bottom Navigation Bar
    document.querySelectorAll(".nav-tab").forEach((tabBtn) => {
      tabBtn.addEventListener("click", () => {
        sfx.click();
        switchTab(tabBtn.dataset.tab);
      });
    });
    $("homeRecentPreview")?.addEventListener("click", () => {
      sfx.click();
      switchTab("chat");
    });
    // Gemini model quick-pick chips
    document.querySelectorAll("[data-model]").forEach((b) => {
      b.addEventListener("click", () => {
        sfx.click();
        if ($("setGeminiModel")) $("setGeminiModel").value = b.dataset.model;
      });
    });
    $("btnTestGemini")?.addEventListener("click", async () => {
      sfx.click();
      const key = $("setGeminiKey")?.value.trim() || "";
      const model = $("setGeminiModel")?.value.trim() || "gemini-3.5-flash-lite";
      $("geminiHint").textContent = `Testing ${model}...`;
      try {
        const r = await bridge.testGemini(key, model);
        if (r.ok) {
          sfx.done();
          $("geminiHint").textContent = `Connected ✓ ${r.model} replied: ${r.reply || "OK"}`;
          toast(`Gemini connected & saved (${r.model})!`);
          refreshState();
        } else {
          sfx.error();
          $("geminiHint").textContent = `Failed (${r.model}): ${r.error || "Unknown error"}`;
          toast(`Gemini failed: ${r.error}`, true);
        }
      } catch (err) {
        sfx.error();
        $("geminiHint").textContent = `Error: ${err.message}`;
      }
    });

    // Quick & Palette command buttons
    document.querySelectorAll("[data-cmd]").forEach((btn) => {
      btn.addEventListener("click", () => {
        sfx.click();
        closeAllDrawers();
        sendCommand(btn.dataset.cmd, false);
      });
    });

    // Drawers (secondary Windows suites)
    if ($("btnLife")) $("btnLife").addEventListener("click", () => { openDrawer("lifeDrawer"); refreshLife(); });
    if ($("btnAgents")) $("btnAgents").addEventListener("click", () => { openDrawer("agentsDrawer"); refreshAgentsAndReports(); });
    if ($("btnSecurity")) $("btnSecurity").addEventListener("click", () => { openDrawer("securityDrawer"); refreshSecurity(); });
    $("drawerBackdrop").addEventListener("click", closeAllDrawers);
    document.querySelectorAll("[data-close-drawer]").forEach((b) => b.addEventListener("click", closeAllDrawers));

    // v0.5.0 Life Hub / Agents / Research / Security real bindings
    async function refreshLife() {
      if (bridge.isAndroid) return;
      try {
        const d = await bridge.getLife();
        const es = d.expense_summary || {};
        $("expSummary").textContent = es.budget > 0 ? `₹${es.total} / ₹${es.budget} (${es.budget_pct}%)` : `₹${es.total || 0}`;
        const el = $("expList"); el.innerHTML = "";
        (d.expenses || []).slice(0, 15).forEach((x) => {
          const li = document.createElement("li");
          li.innerHTML = `<span>₹${x.amount} · ${x.category} ${x.note ? "— " + x.note : ""}</span>`;
          const b = document.createElement("button"); b.className = "mini-btn"; b.textContent = "✕";
          b.onclick = async () => { await bridge.delExpense(x.id); refreshLife(); };
          li.appendChild(b); el.appendChild(li);
        });
        const hl = $("habitList"); hl.innerHTML = "";
        (d.habits || []).forEach((h) => {
          const li = document.createElement("li");
          const sp = document.createElement("span"); sp.textContent = `🔥 ${h.streak}d · ${h.name}`;
          const row = document.createElement("div");
          const okb = document.createElement("button"); okb.className = "mini-btn"; okb.textContent = "✓"; okb.style.color = "var(--accent)";
          okb.onclick = async () => { await bridge.doneHabit(h.id); sfx.done(); refreshLife(); };
          const db = document.createElement("button"); db.className = "mini-btn"; db.textContent = "✕";
          db.onclick = async () => { await bridge.delHabit(h.id); refreshLife(); };
          row.append(okb, db); li.append(sp, row); hl.appendChild(li);
        });
        const gl = $("goalList"); gl.innerHTML = "";
        (d.goals || []).forEach((g) => {
          const li = document.createElement("li"); if (g.done) li.classList.add("done");
          const sp = document.createElement("span"); sp.textContent = `${g.done ? "☑" : "☐"} ${g.title} ${g.due_date ? "(" + g.due_date + ")" : ""}`;
          sp.style.cursor = "pointer"; sp.onclick = async () => { await bridge.toggleGoal(g.id); refreshLife(); };
          const db = document.createElement("button"); db.className = "mini-btn"; db.textContent = "✕";
          db.onclick = async () => { await bridge.delGoal(g.id); refreshLife(); };
          li.append(sp, db); gl.appendChild(li);
        });
        const bl = $("bdayList"); bl.innerHTML = "";
        (d.birthdays || []).forEach((bd) => {
          const li = document.createElement("li");
          li.innerHTML = `<span>🎂 ${bd.name} (${bd.month_day})</span>`;
          const db = document.createElement("button"); db.className = "mini-btn"; db.textContent = "✕";
          db.onclick = async () => { await bridge.delBirthday(bd.id); refreshLife(); };
          li.appendChild(db); bl.appendChild(li);
        });
        const sl = $("shopList"); sl.innerHTML = "";
        (d.shopping || []).forEach((it) => {
          const li = document.createElement("li"); if (it.done) li.classList.add("done");
          const sp = document.createElement("span"); sp.textContent = `${it.done ? "☑" : "☐"} ${it.item}`;
          sp.style.cursor = "pointer"; sp.onclick = async () => { await bridge.toggleShopping(it.id); refreshLife(); };
          const db = document.createElement("button"); db.className = "mini-btn"; db.textContent = "✕";
          db.onclick = async () => { await bridge.delShopping(it.id); refreshLife(); };
          li.append(sp, db); sl.appendChild(li);
        });
      } catch (err) { toast(err.message, true); }
    }

    async function refreshAgentsAndReports() {
      if (bridge.isAndroid) return;
      try {
        const [ag, rp] = await Promise.all([bridge.getAgents(), bridge.listReports()]);
        const al = $("agentsList"); al.innerHTML = "";
        (ag.tasks || []).forEach((t) => {
          const li = document.createElement("li");
          const sp = document.createElement("span");
          sp.textContent = `[${t.status.toUpperCase()} ${t.progress}%] ${t.workflow}: ${t.result_summary || "..."}`;
          li.appendChild(sp);
          if (t.status === "queued" || t.status === "running") {
            const cb = document.createElement("button"); cb.className = "mini-btn"; cb.textContent = "Cancel";
            cb.onclick = async () => { await bridge.cancelWorkflow(t.id); refreshAgentsAndReports(); };
            li.appendChild(cb);
          }
          al.appendChild(li);
        });
        const rl = $("reportsList"); rl.innerHTML = "";
        (rp.reports || []).forEach((r) => {
          const li = document.createElement("li");
          const sp = document.createElement("span"); sp.textContent = `📄 ${r.name}`; sp.style.cursor = "pointer";
          sp.onclick = async () => {
            const doc = await bridge.getReport(r.name);
            $("reportPreview").textContent = doc.content || "";
            $("reportPreview").classList.remove("hidden");
          };
          li.appendChild(sp); rl.appendChild(li);
        });
      } catch (err) { toast(err.message, true); }
    }

    async function refreshSecurity() {
      if (bridge.isAndroid) return;
      try {
        const [au, al, ha] = await Promise.all([bridge.getAudit(), bridge.getAlerts(), bridge.listHaEntities().catch(() => ({ entities: [] }))]);
        const alUl = $("alertsList"); alUl.innerHTML = "";
        if (!(al.alerts || []).length) alUl.innerHTML = "<li><span>All clear — no active alerts.</span></li>";
        (al.alerts || []).forEach((a) => {
          const li = document.createElement("li");
          li.innerHTML = `<span><strong>${a.title}</strong> — ${a.detail}</span>`;
          alUl.appendChild(li);
        });
        const haUl = $("haList"); haUl.innerHTML = "";
        if (!(ha.entities || []).length) haUl.innerHTML = "<li><span>Home Assistant not linked (set URL & Token in Settings).</span></li>";
        (ha.entities || []).forEach((e) => {
          const li = document.createElement("li");
          const sp = document.createElement("span"); sp.textContent = `${e.name} (${e.state})`;
          li.appendChild(sp);
          if (e.entity_id.startsWith("light.") || e.entity_id.startsWith("switch.") || e.entity_id.startsWith("fan.")) {
            const tb = document.createElement("button"); tb.className = "chip-btn"; tb.textContent = "Toggle";
            tb.onclick = async () => { await bridge.callHaService(e.entity_id, "toggle"); refreshSecurity(); };
            li.appendChild(tb);
          }
          haUl.appendChild(li);
        });
        const auUl = $("auditList"); auUl.innerHTML = "";
        (au.logs || []).slice(0, 20).forEach((l) => {
          const li = document.createElement("li");
          li.innerHTML = `<span>[${l.severity}] <strong>${l.event}</strong> ${l.detail}</span>`;
          auUl.appendChild(li);
        });
      } catch (err) { toast(err.message, true); }
    }

    if (!bridge.isAndroid) {
      $("addExpBtn")?.addEventListener("click", async () => {
        const amt = parseFloat($("expAmt").value); if (!amt) return;
        await bridge.addExpense(amt, $("expCat").value.trim() || "general", $("expNote").value.trim());
        $("expAmt").value = ""; $("expNote").value = ""; sfx.done(); refreshLife(); refreshState();
      });
      $("addHabitBtn")?.addEventListener("click", async () => {
        const v = $("habitInput").value.trim(); if (!v) return;
        await bridge.addHabit(v); $("habitInput").value = ""; sfx.done(); refreshLife();
      });
      $("addGoalBtn")?.addEventListener("click", async () => {
        const v = $("goalInput").value.trim(); if (!v) return;
        await bridge.addGoal(v, $("goalDate").value); $("goalInput").value = ""; sfx.done(); refreshLife();
      });
      $("addBdayBtn")?.addEventListener("click", async () => {
        const n = $("bdayName").value.trim(), d = $("bdayDate").value.trim(); if (!n || !d) return;
        await bridge.addBirthday(n, d); $("bdayName").value = ""; $("bdayDate").value = ""; sfx.done(); refreshLife();
      });
      $("addShopBtn")?.addEventListener("click", async () => {
        const v = $("shopInput").value.trim(); if (!v) return;
        await bridge.addShopping(v); $("shopInput").value = ""; sfx.done(); refreshLife();
      });
      document.querySelectorAll("[data-wf]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          sfx.click();
          await bridge.startWorkflow(btn.dataset.wf, {});
          toast(`Started workflow: ${btn.dataset.wf}`);
          setTimeout(refreshAgentsAndReports, 1200);
        });
      });
      $("btnResearch")?.addEventListener("click", async () => {
        const topic = $("researchTopic").value.trim(); if (!topic) return;
        $("researchTopic").value = "";
        await bridge.startWorkflow("research_topic", { topic });
        toast(`Researching "${topic}"...`);
        setTimeout(refreshAgentsAndReports, 1800);
      });
      $("btnConvert")?.addEventListener("click", async () => {
        const r = await bridge.convertCurrency($("curAmt").value || 1, $("curFrom").value || "USD", $("curTo").value || "INR");
        $("curResult").textContent = r.ok ? `${r.amount} ${r.from} = ${r.result} ${r.to} (${r.date})` : (r.error || "Offline");
      });
      $("btnTranslate")?.addEventListener("click", async () => {
        const txt = $("trText").value.trim(); if (!txt) return;
        const r = await bridge.translateText(txt, $("trLang").value);
        $("trResult").textContent = r.ok ? `${r.translated} (${r.engine})` : (r.error || "Offline");
      });
      $("btnBtc")?.addEventListener("click", async () => {
        const r = await bridge.getCrypto("bitcoin", "inr");
        $("toolResult").textContent = r.ok ? `BTC: ₹${r.price} (24h: ${r.change_24h}%)` : (r.error || "Offline");
      });
      $("btnMakeDocx")?.addEventListener("click", async () => {
        const topic = $("researchTopic").value.trim() || "Jarvis Notes";
        const r = await bridge.createOfficeDoc("docx", topic, $("liveCaption").textContent || "");
        $("toolResult").textContent = r.ok ? `Saved: ${r.name}` : (r.error || "Failed");
        refreshAgentsAndReports();
      });
      $("btnMakePptx")?.addEventListener("click", async () => {
        const topic = $("researchTopic").value.trim() || "Jarvis Deck";
        const r = await bridge.createOfficeDoc("pptx", topic, "", ["Auto-generated by J.A.R.V.I.S.", "Voice, Memory, Agents & OTA"]);
        $("toolResult").textContent = r.ok ? `Saved: ${r.name}` : (r.error || "Failed");
        refreshAgentsAndReports();
      });
      $("btnWeeklyRep")?.addEventListener("click", async () => {
        const r = await bridge.weeklyReport();
        $("toolResult").textContent = r.ok ? `Saved: ${r.name}` : "Failed";
        refreshAgentsAndReports();
      });
      async function refreshRoutines() {
        const ul = $("routinesList"); if (!ul) return;
        const r = await bridge.listRoutines().catch(() => ({ routines: [] }));
        ul.innerHTML = "";
        (r.routines || []).forEach((rt) => {
          const li = document.createElement("li");
          const sp = document.createElement("span");
          sp.textContent = `${rt.name} ("${rt.trigger_phrase}")`;
          const row = document.createElement("div");
          const runB = document.createElement("button"); runB.className = "mini-btn"; runB.textContent = "▶";
          runB.onclick = async () => { const res = await bridge.runRoutine(rt.id); toast(res.summary || "Done"); };
          const delB = document.createElement("button"); delB.className = "mini-btn"; delB.textContent = "✕";
          delB.onclick = async () => { await bridge.delRoutine(rt.id); refreshRoutines(); };
          row.append(runB, delB); li.append(sp, row); ul.appendChild(li);
        });
      }
      refreshRoutines();
      $("btnYtSum")?.addEventListener("click", async () => {
        const url = $("ytUrlInput").value.trim(); if (!url) return;
        $("mediaQaResult").textContent = "Summarizing YouTube...";
        const r = await bridge.summarizeYoutube(url);
        $("mediaQaResult").textContent = r.ok ? `${r.summary}${r.uncertainty ? " (" + r.uncertainty + ")" : ""}` : (r.error || "Failed");
      });
      $("btnDocAsk")?.addEventListener("click", async () => {
        const p = $("docPathInput").value.trim(), q = $("docQInput").value.trim(); if (!p || !q) return;
        const r = await bridge.askDocument(p, q);
        $("mediaQaResult").textContent = r.ok ? `${r.answer} [${r.confidence}]` : (r.error || "Failed");
      });
      $("btnClipGif")?.addEventListener("click", async () => {
        $("devResult").textContent = "Recording 5-frame clip...";
        const r = await bridge.captureClip(5);
        $("devResult").textContent = r.ok ? r.summary : (r.error || "Failed");
      });
      $("btnToastTest")?.addEventListener("click", async () => {
        const r = await bridge.sendDesktopNotify("J.A.R.V.I.S.", "Systems online — desktop notifications active!");
        $("devResult").textContent = r.ok ? r.summary : (r.error || "Failed");
      });
      $("btnAudioList")?.addEventListener("click", async () => {
        const r = await bridge.listAudioDevices();
        $("devResult").textContent = r.ok ? (`Audio: ${(r.devices || []).join(", ") || "none"}`) : (r.error || "Failed");
      });
      $("btnGitStatus")?.addEventListener("click", async () => {
        const r = await bridge.gitSummary($("gitPathInput").value.trim() || ".");
        $("devResult").textContent = r.ok ? `[${r.branch}] ${r.changed_count} changed · last: ${(r.recent_commits || [])[0] || "none"}` : (r.error || "Failed");
      });
      $("btnGhIssues")?.addEventListener("click", async () => {
        const repo = $("ghRepoInput").value.trim(); if (!repo) return;
        const r = await bridge.listGithubIssues(repo);
        $("devResult").textContent = r.ok ? `${(r.items || []).length} open item(s): ${(r.items || []).slice(0, 2).map((x) => "#" + x.number + " " + x.title).join(" | ")}` : (r.error || "Failed");
      });
      $("btnAddRoutine")?.addEventListener("click", async () => {
        const name = $("rtName").value.trim(), trig = $("rtTrig").value.trim(), act = $("rtAction").value;
        if (!name || !trig) return;
        const r = await bridge.addRoutine(name, trig, [{ name: act, args: {} }]);
        if (r.ok) { $("rtName").value = ""; $("rtTrig").value = ""; toast("Routine saved!"); refreshRoutines(); }
        else toast(r.error || "Failed", true);
      });
      $("btnRetentionClean")?.addEventListener("click", async () => {
        const days = parseInt($("retDaysInput")?.value || "30", 10) || 30;
        const r = await bridge.cleanupOldData(days);
        toast(r.summary || "Cleanup done.");
      });
      $("btnSetAppPin")?.addEventListener("click", async () => {
        const pin = $("appPinInput")?.value.trim() || "";
        const r = await bridge.setAppPin(pin);
        if (r.ok) {
          $("appPinInput").value = "";
          toast(r.app_pin_set ? "App Lock PIN enabled!" : "App Lock PIN cleared.");
        } else toast(r.error || "Invalid PIN", true);
      });
      $("btnEmergencyStop")?.addEventListener("click", async () => {
        stopSpeaking(); stopListening(); alwaysOn = false; $("btnAlwaysOn").classList.remove("on");
        const r = await bridge.emergencyStop();
        sfx.error();
        toast(`EMERGENCY STOP! Cancelled ${r.cancelled_tasks || 0} active task(s).`, true);
        refreshSecurity();
      });
      $("togIncognito")?.addEventListener("change", async (e) => {
        await bridge.saveSettings({ incognito_mode: e.target.checked });
        toast(e.target.checked ? "Incognito Mode ON — nothing logged." : "Incognito Mode OFF.");
      });
      $("btnFullBackup")?.addEventListener("click", async () => {
        const r = await bridge.fullBackup();
        const blob = new Blob([JSON.stringify(r, null, 2)], { type: "application/json" });
        const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "jarvis_full_backup.json"; a.click();
        toast(`Backup exported (SHA-256: ${r.sha256.slice(0, 10)}...)`);
      });
      $("btnRefreshHa")?.addEventListener("click", refreshSecurity);
    }

    // Onboarding
    document.querySelectorAll(".persona-choice").forEach((card) => {
      card.addEventListener("click", () => {
        sfx.click();
        onboardGender = card.dataset.gender;
        document.querySelectorAll(".persona-choice").forEach((c) => c.classList.toggle("active", c === card));
      });
    });
    $("onboardSubmit").addEventListener("click", async () => {
      sfx.boot();
      const res = await bridge.onboarding(onboardGender, $("onboardName").value.trim());
      $("onboardingOverlay").classList.add("hidden");
      if (res.persona) applyPersona(res.persona);
      await refreshState();
      const greet = timeGreeting(res.persona);
      setCaption(greet);
      appendMsg("assistant", greet);
      speakText(greet, false);
    });

    // Memory CRUD & live search
    $("btnClearChat")?.addEventListener("click", async () => {
      await bridge.clearTurns();
      const feed = $("chatFeed");
      if (feed) feed.innerHTML = "";
      recentMessages.length = 0;
      chatHistoryCount = 0;
      turnsHydrated = true;
      if ($("chatCount")) $("chatCount").textContent = "0 msgs";
      const rec = $("recentLines");
      if (rec) rec.innerHTML = '<div class="recent-line user">Chat cleared. Tap mic or type to begin.</div>';
      sfx.done();
      toast("Conversation history cleared.");
    });
    $("memorySearchInput")?.addEventListener("input", () => {
      if (state) renderMemory(state);
    });
    $("addFactBtn")?.addEventListener("click", async () => {
      const k = $("factKeyInput").value.trim();
      const v = $("factValInput").value.trim();
      if (!k || !v) return;
      try {
        if (editingFactId !== null) {
          await bridge.updateFact(editingFactId, k, v);
          toast(`Updated fact: ${k}`);
        } else {
          await bridge.addFact(k, v);
          toast(`Saved fact: ${k}`);
        }
        editingFactId = null;
        $("factKeyInput").value = "";
        $("factValInput").value = "";
        $("addFactBtn").textContent = "Save";
        sfx.done();
        refreshState();
      } catch (err) {
        sfx.error();
        toast(err.message, true);
      }
    });
    $("addNoteBtn").addEventListener("click", async () => {
      const val = $("noteInput").value.trim();
      if (!val) return;
      await bridge.addNote(val);
      $("noteInput").value = "";
      sfx.done();
      refreshState();
    });
    $("addTodoBtn").addEventListener("click", async () => {
      const val = $("todoInput").value.trim();
      if (!val) return;
      await bridge.addTodo(val);
      $("todoInput").value = "";
      sfx.done();
      refreshState();
    });
    $("btnExportMem").addEventListener("click", async () => {
      const res = await bridge.exportMemory();
      const blob = new Blob([JSON.stringify(res.backup, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "jarvis_memory_backup.json";
      a.click();
      toast("Memory backup downloaded!");
    });
    $("btnWipeMem").addEventListener("click", () => {
      showConfirm("Saari saved memory, facts, notes aur history delete kar doon?", { name: "memory_wipe", args: {} });
    });

    // Settings
    $("setBoy").addEventListener("click", async () => {
      const res = await bridge.switchPersona("boy");
      applyPersona(res.persona);
      sfx.moodShift();
      toast("Switched to F.R.I.D.A.Y. (Boss/Sir)");
      refreshState();
    });
    $("setGirl").addEventListener("click", async () => {
      const res = await bridge.switchPersona("girl");
      applyPersona(res.persona);
      sfx.moodShift();
      toast("Switched to J.A.R.V.I.S. (Ma'am)");
      refreshState();
    });
    $("setNeutral")?.addEventListener("click", async () => {
      const res = await bridge.switchPersona("unknown");
      applyPersona(res.persona);
      sfx.moodShift();
      toast("Switched to Neutral (no Sir/Ma'am)");
      refreshState();
    });
    $("btnSaveSettings").addEventListener("click", async () => {
      const patch = {
        custom_assistant_name: $("setCustomName").value.trim(),
        city: $("setCity").value.trim() || "Delhi",
        gemini_model: $("setGeminiModel")?.value.trim() || "gemini-3.5-flash-lite",
        ai_provider: $("setAiProvider")?.value || "auto",
        monthly_budget: parseFloat($("setMonthlyBudget")?.value || "0") || 0,
        ha_url: $("setHaUrl")?.value.trim() || "",
        telegram_chat_id: $("setTgChatId")?.value.trim() || "",
        email_address: $("setEmailAddr")?.value.trim() || "",
        voice_rate_mul: parseFloat($("rngVoiceRate")?.value || "1.0"),
        voice_pitch_offset: parseInt($("rngVoicePitch")?.value || "0", 10),
        voice_pitch_mul: Math.max(0.7, Math.min(1.4, 1.0 + (parseInt($("rngVoicePitch")?.value || "0", 10) / 50))),
        stt_lang: $("setSttLang")?.value || "en-IN",
        app_lock_enabled: Boolean($("togAppLock")?.checked),
        sfx_enabled: $("togSfx").checked,
        sfx_volume: parseFloat($("rngSfxVol").value),
        tts_enabled: $("togTts").checked,
        continuous_listen: $("togCont").checked,
        lan_enabled: $("togLan").checked,
      };
      const gKey = $("setGeminiKey").value.trim();
      if (gKey) patch.gemini_api_key = gKey;
      const groqK = $("setGroqKey")?.value.trim();
      if (groqK) patch.groq_api_key = groqK;
      const orK = $("setOpenrouterKey")?.value.trim();
      if (orK) patch.openrouter_api_key = orK;
      const haTok = $("setHaToken")?.value.trim();
      if (haTok) patch.ha_token = haTok;
      const tgTok = $("setTgToken")?.value.trim();
      if (tgTok) patch.telegram_bot_token = tgTok;
      const emPass = $("setEmailPass")?.value.trim();
      if (emPass) patch.email_app_password = emPass;
      const pin = $("setLanPin").value.trim();
      if (pin) patch.lan_pin = pin;
      try {
        const res = await bridge.saveSettings(patch);
        $("setGeminiKey").value = "";
        if ($("setGroqKey")) $("setGroqKey").value = "";
        if ($("setOpenrouterKey")) $("setOpenrouterKey").value = "";
        if ($("setHaToken")) $("setHaToken").value = "";
        $("setLanPin").value = "";
        applyPersona(res.persona);
        sfx.done();
        toast("Settings saved!");
        refreshState();
      } catch (err) {
        sfx.error();
        toast(err.message, true);
      }
    });
    $("btnCheckOta").addEventListener("click", async () => {
      const res = await bridge.checkOta();
      if (res.status === "update_available") {
        pendingOta = res;
        $("otaText").textContent = `Update v${res.latest_version} available: ${res.changelog}`;
        $("otaBanner").classList.remove("hidden");
        if (bridge.isAndroid && res.download_url) {
          toast("Tap OTA banner to download & install APK!");
        }
      } else if (res.status === "dev_mode") {
        toast("Dev Mode — GitHub OTA repo publish hone ke baad activate hoga.");
      } else if (res.status === "up_to_date") {
        toast(`Already up to date (v${res.current_version})`);
      } else {
        toast(`OTA check error: ${res.error || "offline"}`, true);
      }
    });
    $("otaDismiss").addEventListener("click", () => $("otaBanner").classList.add("hidden"));
    $("otaApply").addEventListener("click", async () => {
      if (!pendingOta?.download_url || !pendingOta?.sha256) {
        toast("No verified update package loaded.", true);
        return;
      }
      toast("Downloading & verifying SHA-256 update...");
      try {
        const r = await bridge.applyOta(pendingOta.download_url, pendingOta.sha256);
        if (r.ok) {
          toast(bridge.isAndroid ? "Installer opened!" : (r.will_restart ? "Updating & restarting Jarvis..." : "Update verified & swapper ready!"));
        } else {
          toast(r.error || "Update failed", true);
        }
      } catch (err) {
        toast(err.message, true);
      }
    });

    // Android-only UI setup: hide Windows-only Life/Agents/Security suites so zero dead buttons exist!
    if (bridge.isAndroid) {
      $("winControlHub")?.classList.add("hidden");
      $("btnLife")?.classList.add("hidden");
      $("btnAgents")?.classList.add("hidden");
      $("btnSecurity")?.classList.add("hidden");
      $("targetSwitch").classList.add("hidden");
      $("winLanSection").classList.add("hidden");
      $("androidBgSection")?.classList.remove("hidden");
      $("androidPairSection").classList.remove("hidden");
      $("btnSyncLaptop").classList.remove("hidden");
      $("btnToggleBg")?.addEventListener("click", async () => {
        sfx.click();
        try {
          if (state?.settings?.bg_mode) {
            await bridge.stopBgMode();
            toast("Background Mode stopped.");
          } else {
            const r = await bridge.startBgMode();
            if (r.ok) {
              sfx.done();
              toast(r.orb_started ? "Background Mode + Floating Bubble ON!" : "Background Mode ON! (Enable Bubble if needed)");
            } else {
              sfx.error();
              toast(r.error || "Could not start background mode", true);
            }
          }
          refreshState();
        } catch (err) {
          toast(err.message, true);
        }
      });
      $("btnAccessPerm")?.addEventListener("click", async () => {
        sfx.click();
        await bridge.openAccessibilitySettings();
        toast("Enable 'J.A.R.V.I.S. Control' for in-app actions!");
      });
      $("btnOpenAppInfo")?.addEventListener("click", async () => {
        sfx.click();
        await bridge.openAppInfo();
        toast("Tap ⋮ (top right) → Allow restricted settings!");
      });
      $("btnNotifPerm")?.addEventListener("click", async () => {
        sfx.click();
        await bridge.openNotifSettings();
        toast("Enable 'J.A.R.V.I.S. Notifications' to read alerts!");
      });
      $("btnOverlayPerm")?.addEventListener("click", async () => {
        sfx.click();
        await bridge.openOverlaySettings();
        toast("Allow 'Display over other apps' for floating bubble!");
      });
      $("btnSyncLaptop").addEventListener("click", async () => {
        toast("Syncing with laptop...");
        try {
          const r = await bridge.syncNow();
          if (r.ok) { sfx.done(); toast("Notes, To-Dos & Facts synced!"); refreshState(); }
          else { sfx.error(); toast(r.error || "Sync failed", true); }
        } catch (err) {
          sfx.error(); toast(err.message, true);
        }
      });
      $("targetSwitch").addEventListener("click", () => {
        sfx.click();
        activeTarget = activeTarget === "phone" ? "laptop" : "phone";
        $("targetSwitch").textContent = activeTarget === "laptop" ? "💻 LAPTOP" : "📱 PHONE";
        $("targetSwitch").classList.toggle("laptop", activeTarget === "laptop");
        renderPalette();
        toast(`Target switched to ${activeTarget.toUpperCase()}`);
      });

      $("btnPairLaptop").addEventListener("click", async () => {
        const host = $("pairHost").value.trim();
        const pin = $("pairPin").value.trim();
        if (!host || pin.length !== 6) {
          toast("Enter IP:port and 6-digit PIN!", true);
          return;
        }
        try {
          const r = await bridge.pairLaptop(host, pin);
          if (r.ok) {
            $("pairPin").value = "";
            sfx.done();
            toast("Laptop paired! Switch to 💻 LAPTOP anytime.");
            refreshState();
          } else {
            sfx.error();
            toast(r.error || "Pairing failed", true);
          }
        } catch (err) {
          sfx.error();
          toast(err.message, true);
        }
      });

      $("btnUnpairLaptop").addEventListener("click", async () => {
        await bridge.unpairLaptop();
        activeTarget = "phone";
        $("targetSwitch").textContent = "📱 PHONE";
        $("targetSwitch").classList.remove("laptop");
        toast("Laptop unpaired.");
        refreshState();
      });

      $("btnTestLaptopLink")?.addEventListener("click", async () => {
        sfx.click();
        $("pairStatus").textContent = "Testing connection...";
        try {
          const r = await bridge.pingLaptop();
          if (r.ok) {
            sfx.done();
            $("pairStatus").textContent = `Connected ✓ v${r.version || "?"} (${r.latency_ms}ms)`;
            toast(`Laptop online (${r.latency_ms}ms)!`);
          } else {
            sfx.error();
            $("pairStatus").textContent = `Offline: ${r.error || "unreachable"}`;
            toast(r.error || "Laptop offline", true);
          }
        } catch (err) {
          $("pairStatus").textContent = `Error: ${err.message}`;
        }
      });

      window.addEventListener("jarvis:native", (e) => {
        const { type, payload } = e.detail || {};
        if (type === "mic_partial" && payload.text) setCaption(payload.text);
        if (type === "mic_final" && payload.text) {
          isListening = false;
          $("cmdInput").value = payload.text;
          sendCommand(payload.text, true);
        }
        if (type === "mic_error") {
          isListening = false;
          if (!isSpeaking) setReactorState("idle");
          if (alwaysOn && payload.error === "code_7") {
            // No match/silence while Always-On -> politely check if user wants anything
            const ask = `Haan ${state?.persona?.honorific || "Boss"}, kuch karna hai kya?`;
            setCaption(ask);
            speakText(ask, false);
          } else if (payload.error && payload.error !== "code_7" && payload.error !== "code_6") {
            toast(`Mic: ${payload.error}`, true);
          }
          if (alwaysOn && !isSpeaking) scheduleAlwaysOnRearm(1000);
        }
        if (type === "speak_done") {
          stopSpeaking();
          if (alwaysOn && !isListening) {
            scheduleAlwaysOnRearm(450);
          } else if (payload.armFollowUp && continuousListen && !isListening) {
            setTimeout(() => { if (!isSpeaking && !isListening) startListening(); }, 300);
          }
        }
      });
    }

    // Confirm modal (explicit tap ONLY)
    $("confirmCancel").addEventListener("click", () => {
      pendingConfirmAction = null;
      $("confirmModal").classList.add("hidden");
    });
    $("confirmOk").addEventListener("click", async () => {
      const act = pendingConfirmAction;
      pendingConfirmAction = null;
      $("confirmModal").classList.add("hidden");
      if (!act) return;
      try {
        const res = act.name === "memory_wipe"
          ? await bridge.wipeMemory(true)
          : await bridge.action(act.name, act.args || {}, true, activeTarget);
        sfx.done();
        toast(res.summary || "Action executed.");
        refreshState();
      } catch (err) {
        sfx.error();
        toast(err.message, true);
      }
    });

    $("shotClose").addEventListener("click", () => $("shotModal").classList.add("hidden"));
  }

  async function init() {
    const ecoOn = localStorage.getItem("jarvis_eco_mode") === "1";
    document.documentElement.setAttribute("data-eco", ecoOn ? "on" : "off");
    const ecoToggle = $("togEcoMode");
    if (ecoToggle) {
      ecoToggle.checked = ecoOn;
      ecoToggle.addEventListener("change", (e) => {
        const on = Boolean(e.target.checked);
        localStorage.setItem("jarvis_eco_mode", on ? "1" : "0");
        document.documentElement.setAttribute("data-eco", on ? "on" : "off");
        toast(on ? "Eco / Low-Resource Mode: ON" : "Eco Mode: OFF (Full FX)");
      });
    }
    reactor = new window.ArcReactor($("reactorCanvas"));
    updateClock();
    setInterval(updateClock, 15000);
    wireEvents();
    await refreshState();
    runBoot();
    // Lightweight telemetry & timer polling
    setInterval(refreshState, 6000);
  }

  window.addEventListener("DOMContentLoaded", init);
})();
