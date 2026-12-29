/* Web Audio API Synthesized Sci-Fi SFX Engine (0 MB external assets, 100% offline) */
(function () {
  class JarvisSFX {
    constructor() {
      this.ctx = null;
      this.enabled = true;
      this.volume = 0.65;
    }

    ensure() {
      if (!this.enabled) return null;
      if (!this.ctx) {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return null;
        this.ctx = new AudioCtx();
      }
      if (this.ctx.state === "suspended") {
        this.ctx.resume().catch(() => {});
      }
      return this.ctx;
    }

    _tone(freqStart, freqEnd, dur, type = "sine", gainPeak = 0.16, delay = 0) {
      const ctx = this.ensure();
      if (!ctx) return;
      const t0 = ctx.currentTime + delay;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freqStart, t0);
      if (freqEnd !== freqStart) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(40, freqEnd), t0 + dur);
      }
      gain.gain.setValueAtTime(0.0001, t0);
      gain.gain.linearRampToValueAtTime(gainPeak * this.volume, t0 + 0.018);
      gain.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + dur + 0.03);
    }

    boot() {
      // Rising cinematic Arc Reactor power-up chord
      this._tone(110, 440, 0.75, "sawtooth", 0.08, 0.0);
      this._tone(220, 660, 0.65, "triangle", 0.12, 0.12);
      this._tone(523.25, 523.25, 0.55, "sine", 0.14, 0.42);
      this._tone(659.25, 659.25, 0.60, "sine", 0.12, 0.48);
      this._tone(783.99, 1046.5, 0.70, "sine", 0.14, 0.55);
    }

    click() {
      this._tone(920, 540, 0.055, "triangle", 0.1);
    }

    hover() {
      this._tone(1400, 1650, 0.03, "sine", 0.04);
    }

    micOn() {
      this._tone(520, 980, 0.11, "sine", 0.14, 0.0);
      this._tone(980, 1280, 0.09, "triangle", 0.1, 0.09);
    }

    micOff() {
      this._tone(880, 380, 0.12, "sine", 0.12);
    }

    done() {
      this._tone(587, 880, 0.1, "sine", 0.11, 0.0);
      this._tone(880, 1175, 0.14, "sine", 0.12, 0.08);
    }

    moodShift() {
      this._tone(320, 960, 0.22, "sawtooth", 0.06, 0.0);
      this._tone(640, 480, 0.24, "sine", 0.11, 0.08);
    }

    error() {
      this._tone(240, 160, 0.16, "sawtooth", 0.1, 0.0);
      this._tone(180, 120, 0.2, "sawtooth", 0.1, 0.14);
    }

    alarm() {
      for (let i = 0; i < 3; i++) {
        this._tone(880, 1320, 0.14, "triangle", 0.18, i * 0.28);
        this._tone(1320, 880, 0.12, "sine", 0.14, i * 0.28 + 0.14);
      }
    }
  }

  window.JarvisSFX = new JarvisSFX();
})();
