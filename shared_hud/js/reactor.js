/* J.A.R.V.I.S. Luminous Orbital AI Core (Phase B Design System)
 * Midnight-navy electric-blue / cyan / subtle-violet 3D-feel energy core.
 * Real runtime states only: idle | listening | thinking | executing | speaking.
 * Tuned for smooth 60fps even on 2-core low-RAM laptops and budget Android devices.
 */
(function () {
  const MOOD_RGB = {
    normal: [0, 229, 255],
    funny: [179, 136, 255],
    roast: [255, 69, 32],
    serious: [255, 213, 79],
  };

  const SECONDARY_RGB = {
    normal: [124, 77, 255],
    funny: [0, 229, 255],
    roast: [255, 145, 0],
    serious: [0, 184, 212],
  };

  class ArcReactor {
    constructor(canvas) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.state = "idle"; // idle | listening | thinking | executing | speaking
      this.mood = "normal";
      this.targetRgb = [...MOOD_RGB.normal];
      this.rgb = [...MOOD_RGB.normal];
      this.targetSec = [...SECONDARY_RGB.normal];
      this.sec = [...SECONDARY_RGB.normal];
      this.time = 0;
      this.lastTs = 0;
      this.audioEnergy = 0;
      this.ripples = [];
      this.novaAlpha = 0;
      this.particles = Array.from({ length: 30 }, () => this._spawnParticle(true));
      this.rafId = null;

      this.resize();
      window.addEventListener("resize", () => this.resize());
      this.start();
    }

    _spawnParticle(initial = false) {
      const angle = Math.random() * Math.PI * 2;
      const dist = initial ? 0.16 + Math.random() * 0.30 : 0.12 + Math.random() * 0.08;
      return {
        angle,
        dist,
        speed: 0.0011 + Math.random() * 0.0020,
        orbit: (Math.random() < 0.5 ? -1 : 1) * (0.004 + Math.random() * 0.011),
        size: 1.0 + Math.random() * 1.9,
        alpha: 0.25 + Math.random() * 0.65,
      };
    }

    resize() {
      const rect = this.canvas.parentElement?.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      const raw = rect ? Math.min(rect.width || 280, rect.height || 280) : 280;
      const size = Math.max(160, Math.round(raw));
      this.canvas.width = Math.round(size * dpr);
      this.canvas.height = Math.round(size * dpr);
      this.size = size;
      this.dpr = dpr;
    }

    setState(newState) {
      if (this.state !== newState) {
        this.state = newState;
        this.pulse();
        if (newState === "executing") this.pulse(0.06);
      }
    }

    setMood(mood) {
      this.mood = MOOD_RGB[mood] ? mood : "normal";
      this.targetRgb = [...MOOD_RGB[this.mood]];
      this.targetSec = [...SECONDARY_RGB[this.mood]];
      this.novaAlpha = 0.72;
      this.pulse();
      this.pulse(0.08);
    }

    setEnergy(val) {
      this.audioEnergy = Math.max(0, Math.min(1, val || 0));
    }

    pulse(startRadius = 0.14) {
      this.ripples.push({ r: startRadius, alpha: 0.82, speed: 0.44 });
    }

    start() {
      const loop = (ts) => {
        const dt = this.lastTs ? Math.min(0.05, (ts - this.lastTs) / 1000) : 0.016;
        this.lastTs = ts;
        this.time += dt;
        this._updateColor(dt);
        this._draw(dt);
        this.rafId = requestAnimationFrame(loop);
      };
      this.rafId = requestAnimationFrame(loop);
    }

    _updateColor(dt) {
      const k = Math.min(1, dt * 4.5);
      for (let i = 0; i < 3; i++) {
        this.rgb[i] += (this.targetRgb[i] - this.rgb[i]) * k;
        this.sec[i] += (this.targetSec[i] - this.sec[i]) * k;
      }
      if (this.novaAlpha > 0) this.novaAlpha = Math.max(0, this.novaAlpha - dt * 1.4);
    }

    _col(alpha) {
      return `rgba(${Math.round(this.rgb[0])}, ${Math.round(this.rgb[1])}, ${Math.round(this.rgb[2])}, ${alpha})`;
    }

    _sec(alpha) {
      return `rgba(${Math.round(this.sec[0])}, ${Math.round(this.sec[1])}, ${Math.round(this.sec[2])}, ${alpha})`;
    }

    _draw(dt) {
      const ctx = this.ctx;
      const S = this.size;
      const cx = S / 2;
      const cy = S / 2;
      const R = S * 0.455;

      ctx.save();
      ctx.scale(this.dpr, this.dpr);
      ctx.clearRect(0, 0, S, S);

      const speedMul =
        this.state === "executing" ? 2.9 :
        this.state === "thinking" ? 2.3 :
        this.state === "listening" ? 1.75 :
        this.state === "speaking" ? 1.55 : 0.8;

      const breath = 1 + Math.sin(this.time * (this.state === "speaking" ? 6.5 : 2.1)) *
        (this.state === "speaking" ? 0.055 + this.audioEnergy * 0.08 : 0.028);

      // 1. Dual-tone deep luminous halo (electric cyan-blue + subtle violet)
      const aura = ctx.createRadialGradient(cx, cy, R * 0.06, cx, cy, R * 1.12);
      aura.addColorStop(0, this._col(0.36 + this.novaAlpha * 0.30));
      aura.addColorStop(0.45, "rgba(41, 121, 255, 0.20)");
      aura.addColorStop(0.75, this._sec(0.11));
      aura.addColorStop(1, "rgba(4, 8, 20, 0)");
      ctx.fillStyle = aura;
      ctx.beginPath();
      ctx.arc(cx, cy, R * 1.12, 0, Math.PI * 2);
      ctx.fill();

      // 2. Shockwave ripples
      for (let i = this.ripples.length - 1; i >= 0; i--) {
        const rp = this.ripples[i];
        rp.r += rp.speed * dt;
        rp.alpha -= dt * 0.92;
        if (rp.alpha <= 0 || rp.r > 0.52) {
          this.ripples.splice(i, 1);
          continue;
        }
        ctx.strokeStyle = this.state === "executing" ? this._sec(rp.alpha * 0.85) : this._col(rp.alpha * 0.72);
        ctx.lineWidth = this.state === "executing" ? 2.4 : 1.8;
        ctx.beginPath();
        ctx.arc(cx, cy, S * rp.r, 0, Math.PI * 2);
        ctx.stroke();
      }

      // 3. Outer smooth plasma silk ribbons (inspired by 3D blue/violet orb)
      for (let layer = 0; layer < 2; layer++) {
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate(this.time * (layer === 0 ? 0.45 : -0.35) * speedMul);
        ctx.scale(1, layer === 0 ? 0.78 : 0.86);
        ctx.strokeStyle = layer === 0 ? this._col(0.42) : this._sec(0.38);
        ctx.lineWidth = layer === 0 ? 2.5 : 2;
        ctx.beginPath();
        ctx.arc(0, 0, R * (layer === 0 ? 0.88 : 0.80), 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }

      // 4. Outer segmented energy arcs (counter-rotating)
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(-this.time * 0.5 * speedMul);
      ctx.lineWidth = 3.6;
      ctx.lineCap = "round";
      for (let i = 0; i < 3; i++) {
        const start = i * ((Math.PI * 2) / 3) + 0.18;
        ctx.strokeStyle = i === 1 ? this._sec(0.86) : this._col(0.88);
        ctx.shadowColor = i === 1 ? this._sec(0.9) : this._col(0.9);
        ctx.shadowBlur = 12;
        ctx.beginPath();
        ctx.arc(0, 0, R * 0.78, start, start + 1.18);
        ctx.stroke();
      }
      ctx.shadowBlur = 0;
      ctx.restore();

      // 5. Thinking / Listening / Executing sweep wedge
      if (this.state === "thinking" || this.state === "listening" || this.state === "executing") {
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate(this.time * (this.state === "executing" ? 4.2 : 2.6));
        ctx.fillStyle = this.state === "executing" ? this._sec(0.24) : this._col(0.20);
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.arc(0, 0, R * 0.76, 0, 0.82);
        ctx.closePath();
        ctx.fill();
        ctx.restore();
      }

      // 6. 48-bar circular audio-reactive visualizer ring
      ctx.save();
      ctx.translate(cx, cy);
      const bars = 48;
      const baseR = R * 0.62;
      for (let i = 0; i < bars; i++) {
        const a = (i / bars) * Math.PI * 2 + this.time * 0.28;
        let amp = 0.08 + 0.07 * Math.sin(this.time * 2.8 + i * 0.7);
        if (this.state === "speaking") {
          amp = 0.14 + (0.30 + this.audioEnergy * 0.54) * Math.abs(Math.sin(this.time * 12 + i * 0.55));
        } else if (this.state === "listening") {
          amp = 0.18 + 0.30 * Math.abs(Math.sin(this.time * 8 + i * 0.9));
        } else if (this.state === "executing") {
          amp = 0.20 + 0.32 * Math.abs(Math.sin(this.time * 14 - i * 0.5));
        } else if (this.state === "thinking") {
          amp = 0.12 + 0.22 * Math.max(0, Math.sin(this.time * 7 - i * 0.35));
        }
        const len = R * 0.16 * amp;
        ctx.strokeStyle = i % 4 === 0 ? this._sec(0.55 + amp * 0.4) : this._col(0.45 + Math.min(0.55, amp));
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * baseR, Math.sin(a) * baseR);
        ctx.lineTo(Math.cos(a) * (baseR + len), Math.sin(a) * (baseR + len));
        ctx.stroke();
      }
      ctx.restore();

      // 7. Inner orbital ring + glowing nodes
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(this.time * 0.92 * speedMul);
      ctx.setLineDash([6, 8]);
      ctx.strokeStyle = this._col(0.62);
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.arc(0, 0, R * 0.50, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2;
        const nx = Math.cos(a) * R * 0.50;
        const ny = Math.sin(a) * R * 0.50;
        ctx.fillStyle = "#ffffff";
        ctx.shadowColor = i % 2 === 0 ? this._col(1) : this._sec(1);
        ctx.shadowBlur = 10;
        ctx.beginPath();
        ctx.arc(nx, ny, this.state === "executing" ? 3.8 : 2.9, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.shadowBlur = 0;
      ctx.restore();

      // 8. Ambient drifting embers
      for (let i = 0; i < this.particles.length; i++) {
        const p = this.particles[i];
        p.angle += p.orbit * speedMul;
        p.dist += (this.state === "listening" ? -1 : 1) * p.speed * speedMul;
        if (p.dist > 0.50 || p.dist < 0.08) {
          this.particles[i] = this._spawnParticle(false);
          if (this.state === "listening") this.particles[i].dist = 0.46;
        }
        const px = cx + Math.cos(p.angle) * S * p.dist;
        const py = cy + Math.sin(p.angle) * S * p.dist;
        ctx.fillStyle = i % 3 === 0 ? this._sec(p.alpha * 0.72) : this._col(p.alpha * 0.78);
        ctx.beginPath();
        ctx.arc(px, py, p.size, 0, Math.PI * 2);
        ctx.fill();
      }

      // 9. Luminous 3D-feel Sapphire/Cyan Plasma Sphere Core
      const coreR = R * 0.36 * breath;
      const coreGrad = ctx.createRadialGradient(
        cx - coreR * 0.24,
        cy - coreR * 0.28,
        coreR * 0.08,
        cx,
        cy,
        coreR * 1.42
      );
      coreGrad.addColorStop(0, "rgba(255, 255, 255, 0.96)");
      coreGrad.addColorStop(0.24, this._col(0.95));
      coreGrad.addColorStop(0.55, "rgba(41, 121, 255, 0.72)");
      coreGrad.addColorStop(0.82, this._sec(0.32));
      coreGrad.addColorStop(1, "rgba(4, 8, 20, 0)");
      ctx.fillStyle = coreGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR * 1.42, 0, Math.PI * 2);
      ctx.fill();

      // Subtle glass specular arc on orb
      ctx.save();
      ctx.translate(cx, cy);
      ctx.strokeStyle = "rgba(255, 255, 255, 0.48)";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.arc(0, 0, coreR * 0.78, Math.PI * 1.08, Math.PI * 1.62);
      ctx.stroke();
      ctx.restore();

      ctx.restore();
    }
  }

  window.ArcReactor = ArcReactor;
})();
