import { useEffect, useRef } from "react";
import { useReducedMotion } from "framer-motion";

/**
 * Quiet snowfall for the dark sections. Flakes drift aside for the pointer.
 * Runs only while on screen, and not at all under reduced motion.
 */
export default function Snow({ className = "" }) {
  const ref = useRef(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const canvas = ref.current;
    if (reduced || !canvas) return;
    const ctx = canvas.getContext("2d");
    const pointer = { x: -999, y: -999 };
    let flakes = [];
    let w = 0;
    let h = 0;
    let frame = 0;
    let last = 0;
    let visible = false;

    const makeFlake = () => {
      const depth = Math.random();
      return {
        x: Math.random() * w,
        y: Math.random() * h,
        r: 0.7 + depth * 1.9,
        fall: 14 + depth * 26,
        sway: 6 + Math.random() * 12,
        phase: Math.random() * 6.28,
        push: 0,
        alpha: 0.22 + depth * 0.5,
      };
    };

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = canvas.clientWidth;
      h = canvas.clientHeight;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const count = Math.min(w < 640 ? 34 : 80, Math.round((w * h) / 13000));
      flakes = Array.from({ length: count }, makeFlake);
    };

    const draw = (now) => {
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = "#fff";
      for (const f of flakes) {
        f.y += f.fall * dt;
        f.phase += dt * 0.8;
        const dx = f.x - pointer.x;
        const dy = f.y - pointer.y;
        if (dx * dx + dy * dy < 9000) f.push += Math.sign(dx || 1) * 130 * dt;
        f.push *= 0.96;
        f.x += (Math.cos(f.phase) * f.sway + f.push) * dt;
        if (f.y > h + 4) {
          f.y = -4;
          f.x = Math.random() * w;
        }
        ctx.globalAlpha = f.alpha;
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, 6.283);
        ctx.fill();
      }
      frame = requestAnimationFrame(draw);
    };

    const sync = () => {
      cancelAnimationFrame(frame);
      if (visible && !document.hidden) {
        last = performance.now();
        frame = requestAnimationFrame(draw);
      }
    };

    const onPointer = (e) => {
      if (!visible) return;
      const rect = canvas.getBoundingClientRect();
      pointer.x = e.clientX - rect.left;
      pointer.y = e.clientY - rect.top;
    };

    const sizes = new ResizeObserver(resize);
    const views = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      sync();
    });
    sizes.observe(canvas);
    views.observe(canvas);
    document.addEventListener("visibilitychange", sync);
    window.addEventListener("pointermove", onPointer, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      sizes.disconnect();
      views.disconnect();
      document.removeEventListener("visibilitychange", sync);
      window.removeEventListener("pointermove", onPointer);
    };
  }, [reduced]);

  if (reduced) return null;
  return (
    <canvas
      ref={ref}
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 h-full w-full ${className}`}
    />
  );
}
