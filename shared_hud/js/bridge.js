/* Unified Transport Bridge (Windows HTTP API + Android WebView NativeBridge) */
(function () {
  const isAndroid = Boolean(window.AndroidBridge && typeof window.AndroidBridge.invoke === "function");
  const pending = new Map();
  let seq = 1;

  // Callback invoked from Android MainActivity Java code
  window.__jarvisResolve = function (reqId, jsonStr) {
    const entry = pending.get(reqId);
    if (!entry) return;
    pending.delete(reqId);
    try {
      const parsed = JSON.parse(jsonStr);
      if (parsed && parsed.__error) entry.reject(new Error(parsed.__error));
      else entry.resolve(parsed);
    } catch (e) {
      entry.reject(new Error("Invalid bridge response"));
    }
  };

  // Native Android event hook (speech recognition transcripts, speaking state, alarms)
  window.__jarvisEvent = function (type, payloadJson) {
    let payload = {};
    try { payload = payloadJson ? JSON.parse(payloadJson) : {}; } catch (_) {}
    window.dispatchEvent(new CustomEvent("jarvis:native", { detail: { type, payload } }));
  };

  function nativeCall(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = String(seq++);
      pending.set(id, { resolve, reject });
      try {
        window.AndroidBridge.invoke(id, method, JSON.stringify(params || {}));
      } catch (err) {
        pending.delete(id);
        reject(err);
      }
    });
  }

  async function req(method, path, body) {
    const opts = { method, headers: { "Content-Type": "application/json" } };
    if (body !== undefined) opts.body = JSON.stringify(body);
    const res = await fetch(path, opts);
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const j = await res.json();
        if (j.error) msg = j.error;
      } catch (_) {}
      throw new Error(msg);
    }
    return res.json();
  }

  window.JarvisBridge = {
    isAndroid,
    getState: () => (isAndroid ? nativeCall("getState") : req("GET", "/api/state")),
    getTimers: () => (isAndroid ? nativeCall("getTimers") : req("GET", "/api/timers")),
    chat: (text, target = "phone") =>
      isAndroid ? nativeCall("chat", { text, target }) : req("POST", "/api/chat", { text }),
    action: (name, args = {}, confirmed = false, target = "phone") =>
      isAndroid
        ? nativeCall("action", { name, args, confirmed, target })
        : req("POST", "/api/action", { name, args, confirmed }),
    onboarding: (user_gender, user_name) =>
      isAndroid
        ? nativeCall("onboarding", { user_gender, user_name })
        : req("POST", "/api/onboarding", { user_gender, user_name }),
    switchPersona: (user_gender) =>
      isAndroid
        ? nativeCall("switchPersona", { user_gender })
        : req("POST", "/api/persona/switch", { user_gender }),
    setMood: (mood) =>
      isAndroid ? nativeCall("setMood", { mood }) : req("POST", "/api/mood", { mood }),
    saveSettings: (patch) =>
      isAndroid ? nativeCall("saveSettings", patch) : req("POST", "/api/settings", patch),
    testGemini: (api_key, model) =>
      isAndroid ? nativeCall("testGemini", { api_key, model }) : req("POST", "/api/ai/test", { api_key, model }),
    addNote: (text) =>
      isAndroid ? nativeCall("addNote", { text }) : req("POST", "/api/memory/note", { text }),
    delNote: (id) =>
      isAndroid ? nativeCall("delNote", { id }) : req("DELETE", `/api/memory/note/${id}`),
    addTodo: (text) =>
      isAndroid ? nativeCall("addTodo", { text }) : req("POST", "/api/memory/todo", { text }),
    toggleTodo: (id) =>
      isAndroid ? nativeCall("toggleTodo", { id }) : req("POST", "/api/memory/todo/toggle", { id }),
    delTodo: (id) =>
      isAndroid ? nativeCall("delTodo", { id }) : req("DELETE", `/api/memory/todo/${id}`),
    addFact: (key, value) =>
      isAndroid ? nativeCall("addFact", { key, value }) : req("POST", "/api/memory/fact", { key, value }),
    updateFact: (id, key, value) =>
      isAndroid ? nativeCall("updateFact", { id, key, value }) : req("POST", "/api/memory/fact/update", { id, key, value }),
    delFact: (id) =>
      isAndroid ? nativeCall("delFact", { id }) : req("DELETE", `/api/memory/fact/${id}`),
    clearTurns: () =>
      isAndroid ? nativeCall("clearTurns") : req("POST", "/api/memory/turns/clear", {}),
    requestPermission: (key) =>
      isAndroid ? nativeCall("requestPermission", { key }) : Promise.resolve({ ok: false }),
    exportMemory: () =>
      isAndroid ? nativeCall("exportMemory") : req("POST", "/api/memory/export", {}),
    wipeMemory: (confirmed) =>
      isAndroid ? nativeCall("wipeMemory", { confirmed }) : req("POST", "/api/memory/wipe", { confirmed }),
    rotateDevice: (id) => (isAndroid ? Promise.resolve({ ok: false }) : req("POST", "/api/devices/rotate", { device_id: id })),
    revokeDevice: (id) => (isAndroid ? Promise.resolve({ ok: true }) : req("DELETE", `/api/devices/${id}`)),
    checkOta: () => (isAndroid ? nativeCall("checkOta") : req("GET", "/api/ota/check")),
    applyOta: (url, sha256) =>
      isAndroid ? nativeCall("applyOta", { url, sha256 }) : req("POST", "/api/ota/apply", { url, sha256 }),
    getPairQr: () => (isAndroid ? Promise.resolve({ ok: false }) : req("GET", "/api/pair/qr")),
    syncNow: () => (isAndroid ? nativeCall("syncNow") : Promise.resolve({ ok: false })),

    // v0.5.0 Life Hub, Agents, Research, Security & Smart Home (Windows Core)
    getLife: () => (isAndroid ? Promise.resolve({ ok: false }) : req("GET", "/api/life")),
    addExpense: (amount, category, note) => req("POST", "/api/life/expense", { amount, category, note }),
    delExpense: (id) => req("DELETE", `/api/life/expense/${id}`),
    addHabit: (name) => req("POST", "/api/life/habit", { name }),
    doneHabit: (id) => req("POST", "/api/life/habit/done", { id }),
    delHabit: (id) => req("DELETE", `/api/life/habit/${id}`),
    addGoal: (title, due_date) => req("POST", "/api/life/goal", { title, due_date }),
    toggleGoal: (id) => req("POST", "/api/life/goal/toggle", { id }),
    delGoal: (id) => req("DELETE", `/api/life/goal/${id}`),
    addBirthday: (name, month_day) => req("POST", "/api/life/birthday", { name, month_day }),
    delBirthday: (id) => req("DELETE", `/api/life/birthday/${id}`),
    addShopping: (item) => req("POST", "/api/life/shopping", { item }),
    toggleShopping: (id) => req("POST", "/api/life/shopping/toggle", { id }),
    delShopping: (id) => req("DELETE", `/api/life/shopping/${id}`),

    getAgents: () => req("GET", "/api/agents"),
    startWorkflow: (workflow, params = {}) => req("POST", "/api/agents/start", { workflow, params }),
    cancelWorkflow: (id) => req("POST", "/api/agents/cancel", { id }),
    listReports: () => req("GET", "/api/research/reports"),
    getReport: (name) => req("GET", `/api/research/report/${encodeURIComponent(name)}`),
    convertCurrency: (amount, from, to) => req("GET", `/api/research/currency?amount=${encodeURIComponent(amount)}&from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`),

    getAudit: () => req("GET", "/api/security/audit"),
    emergencyStop: () => req("POST", "/api/security/emergency_stop", {}),
    fullBackup: () => req("POST", "/api/security/backup", {}),
    getAlerts: () => (isAndroid ? Promise.resolve({ ok: true, alerts: [] }) : req("GET", "/api/alerts")),
    listHaEntities: () => req("GET", "/api/smarthome/entities"),
    callHaService: (entity_id, action) => req("POST", "/api/smarthome/service", { entity_id, action }),
    translateText: (text, target) => req("POST", "/api/translate", { text, target }),
    getCrypto: (coin = "bitcoin", vs = "inr") => req("GET", `/api/research/crypto?coin=${encodeURIComponent(coin)}&vs=${encodeURIComponent(vs)}`),
    createOfficeDoc: (kind, title, body, bullets = []) => req("POST", "/api/office/create", { kind, title, body, bullets }),
    weeklyReport: () => req("POST", "/api/life/weekly_report", {}),

    // v1.3.0 YouTube Summary, Doc Q&A, Screen Clip, Toast, Audio Devices, Dev Helper, Routines, Retention & App Lock
    summarizeYoutube: (url) => req("POST", "/api/media/youtube", { url }),
    askDocument: (path, question) => req("POST", "/api/docs/ask", { path, question }),
    captureClip: (frames = 5) => req("POST", "/api/system/clip", { frames }),
    sendDesktopNotify: (title, message) => req("POST", "/api/system/notify", { title, message }),
    listAudioDevices: () => req("GET", "/api/audio/devices"),
    cleanupOldData: (days = 30) => req("POST", "/api/security/cleanup", { days }),
    setAppPin: (pin) => req("POST", "/api/security/pin", { pin }),
    unlockAppPin: (pin) => req("POST", "/api/security/unlock", { pin }),
    gitSummary: (path = ".") => req("POST", "/api/dev/git", { path }),
    analyzeLog: (text) => req("POST", "/api/dev/log", { text }),
    listGithubIssues: (repo) => req("GET", `/api/dev/github?repo=${encodeURIComponent(repo)}`),
    listRoutines: () => req("GET", "/api/workflows"),
    addRoutine: (name, trigger_phrase, steps) => req("POST", "/api/workflows/add", { name, trigger_phrase, steps }),
    runRoutine: (id) => req("POST", "/api/workflows/run", { id }),
    delRoutine: (id) => req("DELETE", `/api/workflows/${id}`),

    // Android-only native helpers
    pairLaptop: (host, pin) => (isAndroid ? nativeCall("pairLaptop", { host, pin }) : Promise.resolve({ ok: false })),
    unpairLaptop: () => (isAndroid ? nativeCall("unpairLaptop") : Promise.resolve({ ok: true })),
    pingLaptop: () => (isAndroid ? nativeCall("pingLaptop") : Promise.resolve({ ok: true, latency_ms: 0 })),
    startBgMode: () => (isAndroid ? nativeCall("startBgMode") : Promise.resolve({ ok: false })),
    stopBgMode: () => (isAndroid ? nativeCall("stopBgMode") : Promise.resolve({ ok: true })),
    openAccessibilitySettings: () => (isAndroid ? nativeCall("openAccessibilitySettings") : Promise.resolve({ ok: false })),
    openAppInfo: () => (isAndroid ? nativeCall("openAppInfo") : Promise.resolve({ ok: false })),
    openNotifSettings: () => (isAndroid ? nativeCall("openNotifSettings") : Promise.resolve({ ok: false })),
    openOverlaySettings: () => (isAndroid ? nativeCall("openOverlaySettings") : Promise.resolve({ ok: false })),
    startNativeMic: () => (isAndroid ? nativeCall("startMic") : Promise.resolve({ ok: false })),
    stopNativeMic: () => (isAndroid ? nativeCall("stopMic") : Promise.resolve({ ok: false })),
    speakNative: (text, armFollowUp) =>
      isAndroid ? nativeCall("speak", { text, armFollowUp }) : Promise.resolve({ ok: false }),
    stopNativeSpeak: () => (isAndroid ? nativeCall("stopSpeak") : Promise.resolve({ ok: true })),

    async fetchTTSAudio(text) {
      if (isAndroid) return { ok: false, engine: "native" };
      try {
        const res = await fetch("/api/tts", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text }),
        });
        const ct = res.headers.get("Content-Type") || "";
        if (res.ok && ct.includes("audio/")) {
          const blob = await res.blob();
          return { ok: true, engine: "edge-tts", url: URL.createObjectURL(blob) };
        }
        return { ok: false, engine: "fallback" };
      } catch (_) {
        return { ok: false, engine: "fallback" };
      }
    },
  };
})();
