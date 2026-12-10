import { useEffect, useRef } from "react";
import { UI_CONFIG } from "../config/ui";

export default function HeroWebGLBg({ enabled = UI_CONFIG.enableRipple }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    if (!enabled) return undefined;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) return undefined;

    const canvas = canvasRef.current;
    if (!canvas) return undefined;

    let gl;
    try {
      gl = canvas.getContext("webgl", { alpha: true, antialias: false });
    } catch {
      return undefined;
    }
    if (!gl) return undefined;

    const vsSource = `
      attribute vec2 aPos;
      varying vec2 vUv;
      void main() {
        vUv = aPos * 0.5 + 0.5;
        gl_Position = vec4(aPos, 0.0, 1.0);
      }
    `;
    const fsSource = `
      precision mediump float;
      varying vec2 vUv;
      uniform float uTime;
      uniform vec2 uMouse;
      void main() {
        vec2 uv = vUv;
        float dist = distance(uv, uMouse);
        float wave = sin(dist * 28.0 - uTime * 3.2) * exp(-dist * 5.0) * 0.025;
        float glow = smoothstep(0.65, 0.0, dist) * 0.16;
        vec2 shifted = uv + vec2(wave, wave * 0.8);
        float band = 0.5 + 0.5 * sin(shifted.x * 6.0 + shifted.y * 4.0 + uTime * 0.6);
        vec3 base = vec3(0.02, 0.043, 0.122);
        vec3 accent = vec3(0.133, 0.773, 1.0);
        vec3 col = mix(base, accent, band * 0.10 + glow);
        gl_FragColor = vec4(col, 0.65);
      }
    `;

    const compile = (type, src) => {
      const sh = gl.createShader(type);
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      return gl.getShaderParameter(sh, gl.COMPILE_STATUS) ? sh : null;
    };

    const vs = compile(gl.VERTEX_SHADER, vsSource);
    const fs = compile(gl.FRAGMENT_SHADER, fsSource);
    if (!vs || !fs) return undefined;

    const program = gl.createProgram();
    gl.attachShader(program, vs);
    gl.attachShader(program, fs);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return undefined;

    gl.useProgram(program);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);

    const aPos = gl.getAttribLocation(program, "aPos");
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

    const uTime = gl.getUniformLocation(program, "uTime");
    const uMouse = gl.getUniformLocation(program, "uMouse");
    let mouse = [0.5, 0.5];

    const resize = () => {
      const rect = canvas.parentElement?.getBoundingClientRect();
      canvas.width = Math.max(1, Math.floor((rect?.width || window.innerWidth) * 0.5));
      canvas.height = Math.max(1, Math.floor((rect?.height || 500) * 0.5));
      gl.viewport(0, 0, canvas.width, canvas.height);
    };
    resize();

    const onMove = (e) => {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      mouse = [
        Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width)),
        Math.min(1, Math.max(0, 1 - (e.clientY - rect.top) / rect.height)),
      ];
    };

    let rafId = null;
    let inView = true;
    const start = performance.now();
    const draw = (now) => {
      if (document.hidden || !inView) {
        rafId = null;
        return;
      }
      gl.uniform1f(uTime, (now - start) * 0.001);
      gl.uniform2f(uMouse, mouse[0], mouse[1]);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      rafId = requestAnimationFrame(draw);
    };

    const obs =
      typeof IntersectionObserver !== "undefined"
        ? new IntersectionObserver(([entry]) => {
            inView = entry.isIntersecting;
            if (inView && rafId === null && !document.hidden) {
              rafId = requestAnimationFrame(draw);
            }
          })
        : null;
    if (obs) obs.observe(canvas);

    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", onMove, { passive: true });
    rafId = requestAnimationFrame(draw);

    return () => {
      if (rafId !== null) cancelAnimationFrame(rafId);
      obs?.disconnect();
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onMove);
    };
  }, [enabled]);

  if (!enabled) return null;

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full opacity-75"
    />
  );
}
