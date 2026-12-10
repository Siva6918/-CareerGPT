import { useEffect, useRef } from "react";
import { UI_CONFIG } from "../config/ui";

/*
 * Note: DOM text itself cannot be physically distorted by CSS, so this component
 * renders expanding concentric water rings on a fixed canvas overlay (paired with
 * an optional WebGL water displacement shader on the Landing hero background).
 */
export default function PondRipple({ enabled = UI_CONFIG.enableRipple }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    if (!enabled) return undefined;
    const motionQuery = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    if (motionQuery?.matches) return undefined;

    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const ctx = canvas.getContext("2d");
    if (!ctx) return undefined;

    let width = window.innerWidth;
    let height = window.innerHeight;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();

    const ripples = [];
    const MAX_RIPPLES = 20;
    let lastMoveTime = 0;
    let lastX = -999;
    let lastY = -999;
    let rafId = null;

    const spawnRipple = (x, y, { maxRadius = 64, lineWidth = 1.6, alpha = 0.45 } = {}) => {
      if (ripples.length >= MAX_RIPPLES) {
        ripples.shift();
      }
      ripples.push({
        x,
        y,
        radius: 6,
        maxRadius,
        lineWidth,
        alpha,
        speed: maxRadius > 80 ? 1.85 : 1.35,
      });
    };

    const onPointerMove = (e) => {
      if (e.pointerType === "touch") return;
      const now = performance.now();
      if (now - lastMoveTime < 80) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      if (dx * dx + dy * dy < 24 * 24) return;
      lastMoveTime = now;
      lastX = e.clientX;
      lastY = e.clientY;
      spawnRipple(e.clientX, e.clientY, { maxRadius: 56, lineWidth: 1.4, alpha: 0.35 });
    };

    const onPointerDown = (e) => {
      spawnRipple(e.clientX, e.clientY, { maxRadius: 96, lineWidth: 2.0, alpha: 0.55 });
      setTimeout(() => {
        spawnRipple(e.clientX, e.clientY, { maxRadius: 120, lineWidth: 1.3, alpha: 0.35 });
      }, 90);
    };

    const render = () => {
      if (document.hidden) {
        rafId = null;
        return;
      }
      ctx.clearRect(0, 0, width, height);
      for (let i = ripples.length - 1; i >= 0; i -= 1) {
        const r = ripples[i];
        r.radius += r.speed;
        const progress = r.radius / r.maxRadius;
        if (progress >= 1) {
          ripples.splice(i, 1);
          continue;
        }
        const currentAlpha = r.alpha * (1 - progress);
        ctx.beginPath();
        ctx.arc(r.x, r.y, r.radius, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(34, 197, 255, ${currentAlpha.toFixed(3)})`;
        ctx.lineWidth = r.lineWidth * (1 - progress * 0.4);
        ctx.stroke();
      }
      rafId = requestAnimationFrame(render);
    };

    const onVisibilityChange = () => {
      if (!document.hidden && rafId === null) {
        rafId = requestAnimationFrame(render);
      }
    };

    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("pointerdown", onPointerDown, { passive: true });
    document.addEventListener("visibilitychange", onVisibilityChange);
    rafId = requestAnimationFrame(render);

    return () => {
      if (rafId !== null) cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [enabled]);

  if (!enabled) return null;

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-30"
    />
  );
}
