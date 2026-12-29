/* Unified Transport Bridge (Windows HTTP API now, AndroidBridge hook ready for Phase 2) */
(function () {
  const isAndroid = Boolean(window.AndroidBridge);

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
    getState: () => req("GET", "/api/state"),
    getTimers: () => req("GET", "/api/timers"),
    chat: (text) => req("POST", "/api/chat", { text }),
    action: (name, args = {}, confirmed = false) => req("POST", "/api/action", { name, args, confirmed }),
    onboarding: (user_gender, user_name) => req("POST", "/api/onboarding", { user_gender, user_name }),
    switchPersona: (user_gender) => req("POST", "/api/persona/switch", { user_gender }),
    setMood: (mood) => req("POST", "/api/mood", { mood }),
    saveSettings: (patch) => req("POST", "/api/settings", patch),
    addNote: (text) => req("POST", "/api/memory/note", { text }),
    delNote: (id) => req("DELETE", `/api/memory/note/${id}`),
    addTodo: (text) => req("POST", "/api/memory/todo", { text }),
    toggleTodo: (id) => req("POST", "/api/memory/todo/toggle", { id }),
    delTodo: (id) => req("DELETE", `/api/memory/todo/${id}`),
    delFact: (id) => req("DELETE", `/api/memory/fact/${id}`),
    exportMemory: () => req("POST", "/api/memory/export", {}),
    wipeMemory: (confirmed) => req("POST", "/api/memory/wipe", { confirmed }),
    revokeDevice: (id) => req("DELETE", `/api/devices/${id}`),
    checkOta: () => req("GET", "/api/ota/check"),

    async fetchTTSAudio(text) {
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
