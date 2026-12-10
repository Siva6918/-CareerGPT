import { useEffect, useRef, useState } from "react";
import { UI_CONFIG } from "../config/ui";

/*
 * Note: DOM text itself cannot be physically distorted by CSS, so this component
 * renders expanding concentric water rings on a fixed canvas overlay (paired with
 * an optional WebGL water displacement shader on the Landing hero background).
 */
export default function PondRipple({ enabled = UI_CONFIG.enableRipple }) {
  const canvasRef = useRef(null);
  const [debugInfo, setDebugInfo] = useState({
    show: false,
    reducedMotion: false,
    activeCount: 0,
    lastPos: "—",
  });

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const showDebug = params.get("ripple-debug") === "1";
    const reducedMotion = Boolean(
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches
    );

    if (import.meta.env.DEV) {
      console.info(`[PondRipple] mounted | enabled=${enabled} | prefers-reduced-motion=${reducedMotion}`);
    }

    setDebugInfo((prev) => ({ ...prev, show: showDebug, reducedMotion }));

    if (!enabled) return undefined;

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
    const MAX_RIPPLES = 8;
    const DURATION_MS = 3000;
    let lastMoveTime = 0;
    let lastX = -999;
    let lastY = -999;
    let rafId = null;

    const spawnRipple = (x, y, maxRadius = 130) => {
      if (ripples.length >= MAX_RIPPLES) {
        ripples.shift();
      }
      ripples.push({
        x,
        y,
        start: performance.now(),
        maxRadius,
      });
    };

    const onPointerMove = (e) => {
      if (e.pointerType === "touch") return;
      const now = performance.now();
      if (now - lastMoveTime < 180) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      if (dx * dx + dy * dy < 45 * 45) return;
      lastMoveTime = now;
      lastX = e.clientX;
      lastY = e.clientY;
      spawnRipple(e.clientX, e.clientY, 130);
      if (showDebug) {
        setDebugInfo((prev) => ({
          ...prev,
          lastPos: `${Math.round(e.clientX)}, ${Math.round(e.clientY)}`,
        }));
      }
    };

    const onPointerDown = (e) => {
      lastX = e.clientX;
      lastY = e.clientY;
      spawnRipple(e.clientX, e.clientY, 190);
      if (showDebug) {
        setDebugInfo((prev) => ({
          ...prev,
          lastPos: `${Math.round(e.clientX)}, ${Math.round(e.clientY)} (click)`,
        }));
      }
    };

    let lastDebugSync = 0;
    const render = (now) => {
      if (document.hidden) {
        rafId = null;
        return;
      }
      ctx.clearRect(0, 0, width, height);

      for (let i = ripples.length - 1; i >= 0; i -= 1) {
        const r = ripples[i];
        const elapsed = now - r.start;
        const t = elapsed / DURATION_MS;
        if (t >= 1) {
          ripples.splice(i, 1);
          continue;
        }
        // Slow, calm water-bubble expansion
        const eased = 1 - Math.pow(1 - t, 3);
        const fadeIn = Math.min(1, t * 6);
        const alpha = 0.42 * fadeIn * Math.pow(1 - t, 1.4);
        const rad = Math.max(8, r.maxRadius * eased);

        // Translucent water-bubble fill (hollow center, soft glowing rim)
        const grad = ctx.createRadialGradient(r.x, r.y, rad * 0.45, r.x, r.y, rad);
        grad.addColorStop(0, "rgba(34, 197, 255, 0)");
        grad.addColorStop(0.75, `rgba(34, 197, 255, ${(alpha * 0.14).toFixed(3)})`);
        grad.addColorStop(1, `rgba(34, 197, 255, ${(alpha * 0.35).toFixed(3)})`);
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(r.x, r.y, rad, 0, Math.PI * 2);
        ctx.fill();

        // Single clean outer bubble rim
        ctx.beginPath();
        ctx.arc(r.x, r.y, rad, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(34, 197, 255, ${alpha.toFixed(3)})`;
        ctx.lineWidth = 1.6;
        ctx.stroke();

        // Subtle specular water-bubble highlight arc
        ctx.beginPath();
        ctx.arc(r.x, r.y, rad * 0.84, Math.PI * 1.12, Math.PI * 1.38);
        ctx.strokeStyle = `rgba(234, 241, 255, ${(alpha * 0.7).toFixed(3)})`;
        ctx.lineWidth = 1.4;
        ctx.lineCap = "round";
        ctx.stroke();
      }

      if (showDebug && now - lastDebugSync > 120) {
        lastDebugSync = now;
        setDebugInfo((prev) => ({ ...prev, activeCount: ripples.length }));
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

  return (
    <>
      {enabled && (
        <canvas
          ref={canvasRef}
          aria-hidden="true"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 9999,
            pointerEvents: "none",
            mixBlendMode: "screen",
          }}
        />
      )}
      {debugInfo.show && (
        <div
          className="fixed bottom-3 right-3 z-[10000] rounded-[10px] border border-[var(--border)] bg-surface/95 px-3 py-2 font-mono text-xs text-text shadow-lg"
        >
          <div>ripple: {enabled ? "on" : "off"}</div>
          <div>reduced-motion: {String(debugInfo.reducedMotion)}</div>
          <div>active: {debugInfo.activeCount}</div>
          <div>pos: {debugInfo.lastPos}</div>
        </div>
      )}
    </>
  );
}
