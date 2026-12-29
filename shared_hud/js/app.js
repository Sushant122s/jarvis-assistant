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
  let onboardGender = "boy";
  let bootDone = false;
  let activeTarget = "phone"; // Android only: "phone" | "laptop"
  let pendingOta = null;

  const PHONE_COMMANDS = [
    ["🔦 Torch ON", "torch on"],
    ["🌑 Torch OFF", "torch off"],
    ["💬 WhatsApp", "whatsapp kholo"],
    ["▶ YouTube", "youtube kholo"],
    ["📸 Camera", "camera kholo"],
    ["⏰ Alarm 7 AM", "alarm 7 am lagao"],
    ["🗺 Maps", "maps kholo"],
    ["📞 Dialer", "dialer kholo"],
    ["📶 Wi-Fi Settings", "wifi settings kholo"],
    ["🔵 Bluetooth", "bluetooth settings kholo"],
    ["🌦 Weather", "weather batao"],
    ["📰 Headlines", "news batao"],
    ["🔥 Roast Mode", "roast mode on"],
    ["😂 Funny Mode", "funny mode on"],
    ["🟡 Serious Mode", "serious mode on"],
    ["💠 Normal Mode", "normal mode on"],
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

  function renderPalette() {
    const grid = $("paletteGrid");
    if (!grid) return;
    grid.innerHTML = "";
    const paired = Boolean(state?.settings?.laptop_paired);
    let items;
    if (bridge.isAndroid) {
      items = (activeTarget === "laptop" && paired) ? LAPTOP_COMMANDS : PHONE_COMMANDS;
    } else {
      items = LAPTOP_COMMANDS;
    }
    items.forEach(([label, cmd, isDanger]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "pal-item" + (isDanger ? " danger" : "");
      b.textContent = label;
      b.onclick = () => {
        sfx.click();
        closeAllDrawers();
        sendCommand(cmd, false);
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
    $("statePill").textContent = mode.toUpperCase();
    $("btnMic").classList.toggle("listening", mode === "listening");
    $("btnStop").classList.toggle("hidden", mode !== "speaking");
  }

  function applyPersona(p) {
    if (!p) return;
    document.documentElement.setAttribute("data-mood", p.mood || "normal");
    $("assistantName").textContent = p.assistant_name || "F.R.I.D.A.Y.";
    $("bootName").textContent = p.assistant_name || "F.R.I.D.A.Y.";
    $("moodBadge").textContent = (p.mood_label || p.mood || "NORMAL").toUpperCase();
    document.querySelectorAll(".mood-chip").forEach((b) => {
      b.classList.toggle("active", b.dataset.mood === p.mood);
    });
    if (reactor) reactor.setMood(p.mood || "normal");
  }

  function appendMsg(role, text) {
    const feed = $("chatFeed");
    const div = document.createElement("div");
    div.className = `msg ${role}`;
    div.textContent = text;
    feed.appendChild(div);
    while (feed.children.length > 24) feed.firstChild.remove();
    feed.scrollTop = feed.scrollHeight;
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
    const honorific = p?.honorific || "Boss";
    const bat = state?.stats?.battery_percent;
    const ram = state?.stats?.ram_percent;
    const statPart = bat != null ? ` Battery ${bat}%, RAM ${Math.round(ram || 0)}%.` : "";
    return `${part}, ${honorific}.${statPart} Ready jab aap ho.`;
  }

  // --- Drawers & Modals ---
  function openDrawer(id) {
    sfx.click();
    closeAllDrawers();
    $("drawerBackdrop").classList.remove("hidden");
    $(id).classList.remove("hidden");
  }

  function closeAllDrawers() {
    $("drawerBackdrop").classList.add("hidden");
    ["paletteDrawer", "memoryDrawer", "settingsDrawer"].forEach((id) => $(id).classList.add("hidden"));
  }

  function showConfirm(promptText, pendingAction) {
    pendingConfirmAction = pendingAction;
    $("confirmPrompt").textContent = promptText;
    $("confirmModal").classList.remove("hidden");
    sfx.error();
  }

  function renderMemory(st) {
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
    (st.notes || []).forEach((n) => {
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
    (st.todos || []).forEach((t) => {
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
    (st.facts || []).forEach((f) => {
      const li = document.createElement("li");
      const sp = document.createElement("span");
      sp.textContent = `${f.key}: ${f.value}`;
      const btn = document.createElement("button");
      btn.className = "mini-btn";
      btn.textContent = "✕";
      btn.onclick = async () => {
        await bridge.delFact(f.id);
        refreshState();
      };
      li.append(sp, btn);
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
    $("geminiHint").textContent = s.gemini_configured
      ? "Gemini API connected (free tier key saved locally)."
      : "Not configured — offline mode active.";
    $("togSfx").checked = sfx.enabled;
    $("rngSfxVol").value = String(sfx.volume);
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
    }
    renderPalette();

    const devUl = $("devicesList");
    devUl.innerHTML = "";
    (st.devices || []).forEach((d) => {
      const li = document.createElement("li");
      const sp = document.createElement("span");
      sp.textContent = `📱 ${d.name}`;
      const btn = document.createElement("button");
      btn.className = "mini-btn";
      btn.textContent = "Revoke";
      btn.onclick = async () => {
        await bridge.revokeDevice(d.id);
        toast("Device unlinked");
        refreshState();
      };
      li.append(sp, btn);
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
  async function sendCommand(text, fromVoice = false) {
    const clean = (text || "").trim();
    if (!clean) return;
    $("cmdInput").value = "";
    appendMsg("user", clean);
    setReactorState("thinking");
    reactor?.pulse();

    try {
      const res = await bridge.chat(clean, activeTarget);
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

    // Mood chips
    document.querySelectorAll(".mood-chip").forEach((btn) => {
      btn.addEventListener("click", async () => {
        sfx.moodShift();
        const res = await bridge.setMood(btn.dataset.mood);
        if (res.persona) {
          applyPersona(res.persona);
          toast(`${res.persona.mood_label} mode active!`);
        }
      });
    });

    // Quick & Palette command buttons
    document.querySelectorAll("[data-cmd]").forEach((btn) => {
      btn.addEventListener("click", () => {
        sfx.click();
        closeAllDrawers();
        sendCommand(btn.dataset.cmd, false);
      });
    });

    // Drawers
    $("btnPalette").addEventListener("click", () => openDrawer("paletteDrawer"));
    $("btnMemory").addEventListener("click", () => { openDrawer("memoryDrawer"); refreshState(); });
    $("btnSettings").addEventListener("click", () => { openDrawer("settingsDrawer"); refreshState(); });
    $("drawerBackdrop").addEventListener("click", closeAllDrawers);
    document.querySelectorAll("[data-close-drawer]").forEach((b) => b.addEventListener("click", closeAllDrawers));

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

    // Memory CRUD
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
    $("btnSaveSettings").addEventListener("click", async () => {
      const patch = {
        custom_assistant_name: $("setCustomName").value.trim(),
        city: $("setCity").value.trim() || "Delhi",
        sfx_enabled: $("togSfx").checked,
        sfx_volume: parseFloat($("rngSfxVol").value),
        tts_enabled: $("togTts").checked,
        continuous_listen: $("togCont").checked,
        lan_enabled: $("togLan").checked,
      };
      const gKey = $("setGeminiKey").value.trim();
      if (gKey) patch.gemini_api_key = gKey;
      const pin = $("setLanPin").value.trim();
      if (pin) patch.lan_pin = pin;
      try {
        const res = await bridge.saveSettings(patch);
        $("setGeminiKey").value = "";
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

    // Android-only UI setup: Target Switcher (shown ONLY when paired!), Pairing, Native Events
    if (bridge.isAndroid) {
      $("targetSwitch").classList.add("hidden");
      $("winLanSection").classList.add("hidden");
      $("androidPairSection").classList.remove("hidden");
      $("btnSyncLaptop").classList.remove("hidden");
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

      const qBar = $("quickBar");
      const phoneChips = [
        ["Torch", "torch on"],
        ["WhatsApp", "whatsapp kholo"],
        ["YouTube", "youtube kholo"],
        ["Camera", "camera kholo"],
        ["Alarm", "alarm 7 am lagao"],
        ["Vol +", "volume badhao"],
        ["Weather", "weather batao"],
        ["Stats", "battery batao"],
      ];
      qBar.innerHTML = "";
      phoneChips.forEach(([label, cmd]) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "chip-btn";
        b.textContent = label;
        b.onclick = () => { sfx.click(); sendCommand(cmd, false); };
        qBar.appendChild(b);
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
