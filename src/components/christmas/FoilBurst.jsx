import { useEffect, useRef } from "react";

const COLORS = ["#ddb970", "#f0dcae", "#b23a48", "#f4f1e8", "#a8803c"];

/** One short burst of foil from the centre of the gift, then nothing. */
export default function FoilBurst({ className = "" }) {
  const ref = useRef(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas.getContext("2d");
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    ctx.scale(dpr, dpr);

    const bits = Array.from({ length: 84 }, (_, i) => {
      const angle = -Math.PI / 2 + (Math.random() - 0.5) * 2.5;
      const speed = 260 + Math.random() * 460;
      return {
        x: w / 2,
        y: h * 0.48,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        w: 4 + Math.random() * 5,
        h: 7 + Math.random() * 9,
        spin: Math.random() * 6.28,
        turn: 4 + Math.random() * 8,
        color: COLORS[i % COLORS.length],
      };
    });

    let frame = 0;
    let last = performance.now();
    let age = 0;
    const draw = (now) => {
      const dt = Math.min((now - last) / 1000, 0.04);
      last = now;
      age += dt;
      ctx.clearRect(0, 0, w, h);
      ctx.globalAlpha = Math.max(0, Math.min(1, (3 - age) / 0.9));
      for (const b of bits) {
        const drag = Math.pow(0.22, dt);
        b.vx *= drag;
        b.vy = b.vy * drag + 330 * dt;
        b.x += b.vx * dt + Math.sin(b.spin) * 0.6;
        b.y += b.vy * dt;
        b.spin += b.turn * dt;
        ctx.save();
        ctx.translate(b.x, b.y);
        ctx.rotate(b.spin * 0.6);
        ctx.scale(1, Math.cos(b.spin)); // foil flashing as it turns over
        ctx.fillStyle = b.color;
        ctx.fillRect(-b.w / 2, -b.h / 2, b.w, b.h);
        ctx.restore();
      }
      if (age < 3) frame = requestAnimationFrame(draw);
      else ctx.clearRect(0, 0, w, h);
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, []);

  return <canvas ref={ref} aria-hidden="true" className={`pointer-events-none absolute ${className}`} />;
}
