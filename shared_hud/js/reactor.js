/* Top-Class Aura Farming Arc Reactor Canvas Engine
 * Multi-layer holographic rings, particle embers, radar sweep, audio-reactive visualizer,
 * shockwave pulses, and mood-nova flashes. Tuned for smooth 60fps on 2-core CPUs.
 */
(function () {
  const MOOD_RGB = {
    normal: [0, 229, 255],
    funny: [179, 136, 255],
    roast: [255, 61, 0],
    serious: [255, 213, 79],
  };

  class ArcReactor {
    constructor(canvas) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.state = "idle"; // idle | listening | thinking | speaking
      this.targetRgb = [...MOOD_RGB.normal];
      this.rgb = [...MOOD_RGB.normal];
      this.time = 0;
      this.lastTs = 0;
      this.audioEnergy = 0;
      this.ripples = [];
      this.novaAlpha = 0;
      this.particles = Array.from({ length: 34 }, () => this._spawnParticle(true));
      this.rafId = null;

      this.resize();
      window.addEventListener("resize", () => this.resize());
      this.start();
    }

    _spawnParticle(initial = false) {
      const angle = Math.random() * Math.PI * 2;
      const dist = initial ? 0.18 + Math.random() * 0.30 : 0.12 + Math.random() * 0.08;
      return {
        angle,
        dist,
        speed: 0.0012 + Math.random() * 0.0022,
        orbit: (Math.random() < 0.5 ? -1 : 1) * (0.004 + Math.random() * 0.01),
        size: 1.0 + Math.random() * 1.9,
        alpha: 0.25 + Math.random() * 0.65,
      };
    }

    resize() {
      const rect = this.canvas.parentElement.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      const size = Math.max(180, Math.round(Math.min(rect.width || 300, rect.height || 300)));
      this.canvas.width = Math.round(size * dpr);
      this.canvas.height = Math.round(size * dpr);
      this.size = size;
      this.dpr = dpr;
    }

    setState(newState) {
      if (this.state !== newState) {
        this.state = newState;
        this.pulse();
      }
    }

    setMood(mood) {
      const next = MOOD_RGB[mood] || MOOD_RGB.normal;
      this.targetRgb = [...next];
      this.novaAlpha = 0.75;
      this.pulse();
      this.pulse(0.08);
    }

    setEnergy(val) {
      this.audioEnergy = Math.max(0, Math.min(1, val || 0));
    }

    pulse(startRadius = 0.14) {
      this.ripples.push({ r: startRadius, alpha: 0.85, speed: 0.42 });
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
      }
      if (this.novaAlpha > 0) this.novaAlpha = Math.max(0, this.novaAlpha - dt * 1.4);
    }

    _col(alpha) {
      return `rgba(${Math.round(this.rgb[0])}, ${Math.round(this.rgb[1])}, ${Math.round(this.rgb[2])}, ${alpha})`;
    }

    _draw(dt) {
      const ctx = this.ctx;
      const S = this.size;
      const cx = S / 2;
      const cy = S / 2;
      const R = S * 0.46;

      ctx.save();
      ctx.scale(this.dpr, this.dpr);
      ctx.clearRect(0, 0, S, S);

      const speedMul =
        this.state === "thinking" ? 2.4 :
        this.state === "listening" ? 1.8 :
        this.state === "speaking" ? 1.55 : 0.85;

      const breath = 1 + Math.sin(this.time * (this.state === "speaking" ? 6.5 : 2.3)) *
        (this.state === "speaking" ? 0.05 + this.audioEnergy * 0.08 : 0.025);

      // 1. Ambient outer aura bloom
      const aura = ctx.createRadialGradient(cx, cy, R * 0.05, cx, cy, R * 1.08);
      aura.addColorStop(0, this._col(0.32 + this.novaAlpha * 0.35));
      aura.addColorStop(0.55, this._col(0.09));
      aura.addColorStop(1, this._col(0));
      ctx.fillStyle = aura;
      ctx.beginPath();
      ctx.arc(cx, cy, R * 1.08, 0, Math.PI * 2);
      ctx.fill();

      // 2. Shockwave ripples
      for (let i = this.ripples.length - 1; i >= 0; i--) {
        const rp = this.ripples[i];
        rp.r += rp.speed * dt;
        rp.alpha -= dt * 0.95;
        if (rp.alpha <= 0 || rp.r > 0.52) {
          this.ripples.splice(i, 1);
          continue;
        }
        ctx.strokeStyle = this._col(rp.alpha * 0.75);
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(cx, cy, S * rp.r, 0, Math.PI * 2);
        ctx.stroke();
      }

      // 3. Outer degree tick ring (slow clockwise)
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(this.time * 0.22 * speedMul);
      const tickCount = 60;
      for (let i = 0; i < tickCount; i++) {
        const a = (i / tickCount) * Math.PI * 2;
        const major = i % 5 === 0;
        const r1 = R * (major ? 0.89 : 0.93);
        const r2 = R * 0.99;
        ctx.strokeStyle = this._col(major ? 0.78 : 0.28);
        ctx.lineWidth = major ? 2 : 1;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * r1, Math.sin(a) * r1);
        ctx.lineTo(Math.cos(a) * r2, Math.sin(a) * r2);
        ctx.stroke();
      }
      ctx.restore();

      // 4. Segmented beveled arc ring (counter-clockwise)
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(-this.time * 0.55 * speedMul);
      ctx.lineWidth = 4.5;
      ctx.lineCap = "round";
      for (let i = 0; i < 3; i++) {
        const start = i * ((Math.PI * 2) / 3) + 0.14;
        ctx.strokeStyle = this._col(0.88);
        ctx.shadowColor = this._col(0.9);
        ctx.shadowBlur = 12;
        ctx.beginPath();
        ctx.arc(0, 0, R * 0.82, start, start + 1.32);
        ctx.stroke();
      }
      ctx.shadowBlur = 0;
      ctx.restore();

      // 5. Thinking radar sweep wedge
      if (this.state === "thinking" || this.state === "listening") {
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate(this.time * 2.8);
        ctx.fillStyle = this._col(0.20);
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.arc(0, 0, R * 0.80, 0, 0.75);
        ctx.closePath();
        ctx.fill();
        ctx.restore();
      }

      // 6. 48-bar circular audio-reactive visualizer ring
      ctx.save();
      ctx.translate(cx, cy);
      const bars = 48;
      const baseR = R * 0.64;
      for (let i = 0; i < bars; i++) {
        const a = (i / bars) * Math.PI * 2 + this.time * 0.3;
        let amp = 0.08 + 0.08 * Math.sin(this.time * 3.1 + i * 0.7);
        if (this.state === "speaking") {
          amp = 0.14 + (0.28 + this.audioEnergy * 0.55) * Math.abs(Math.sin(this.time * 12 + i * 0.55));
        } else if (this.state === "listening") {
          amp = 0.16 + 0.30 * Math.abs(Math.sin(this.time * 8 + i * 0.9));
        } else if (this.state === "thinking") {
          amp = 0.12 + 0.22 * Math.max(0, Math.sin(this.time * 7 - i * 0.35));
        }
        const len = R * 0.18 * amp;
        ctx.strokeStyle = this._col(0.45 + Math.min(0.55, amp));
        ctx.lineWidth = 2.2;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * baseR, Math.sin(a) * baseR);
        ctx.lineTo(Math.cos(a) * (baseR + len), Math.sin(a) * (baseR + len));
        ctx.stroke();
      }
      ctx.restore();

      // 7. Inner dashed orbital ring + rotating diamond nodes
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(this.time * 0.95 * speedMul);
      ctx.setLineDash([7, 9]);
      ctx.strokeStyle = this._col(0.65);
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(0, 0, R * 0.52, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2;
        const nx = Math.cos(a) * R * 0.52;
        const ny = Math.sin(a) * R * 0.52;
        ctx.fillStyle = "#ffffff";
        ctx.shadowColor = this._col(1);
        ctx.shadowBlur = 10;
        ctx.beginPath();
        ctx.arc(nx, ny, 3.2, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.shadowBlur = 0;
      ctx.restore();

      // 8. Ambient drifting aura embers / particles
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
        ctx.fillStyle = this._col(p.alpha * 0.8);
        ctx.beginPath();
        ctx.arc(px, py, p.size, 0, Math.PI * 2);
        ctx.fill();
      }

      // 9. Incandescent Arc Reactor Plasma Core
      const coreR = R * 0.34 * breath;
      const coreGrad = ctx.createRadialGradient(cx, cy, 1, cx, cy, coreR * 1.45);
      coreGrad.addColorStop(0, "rgba(255, 255, 255, 0.98)");
      coreGrad.addColorStop(0.28, this._col(0.95));
      coreGrad.addColorStop(0.65, this._col(0.45));
      coreGrad.addColorStop(1, this._col(0));
      ctx.fillStyle = coreGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR * 1.45, 0, Math.PI * 2);
      ctx.fill();

      // Core triangular Stark frame
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(-this.time * 0.35 * speedMul);
      ctx.strokeStyle = "rgba(255,255,255,0.85)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      for (let i = 0; i < 3; i++) {
        const a = (i / 3) * Math.PI * 2 - Math.PI / 2;
        const vx = Math.cos(a) * coreR * 0.72;
        const vy = Math.sin(a) * coreR * 0.72;
        if (i === 0) ctx.moveTo(vx, vy);
        else ctx.lineTo(vx, vy);
      }
      ctx.closePath();
      ctx.stroke();
      ctx.restore();

      ctx.restore();
    }
  }

  window.ArcReactor = ArcReactor;
})();
