import { useEffect, useRef } from "react";

const CHARS = "01010123456789ABCDEF";
const FONT_SIZE = 14;
const COLUMN_GAP = 22;
const STEP_INTERVAL_MS = 90;

export default function TerminalBackground() {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;

    const ctx = canvas.getContext("2d");
    if (!ctx) return undefined;

    const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (motionQuery.matches) return undefined;

    const rootStyles = getComputedStyle(document.documentElement);
    const tealColor = rootStyles.getPropertyValue("--success").trim() || "#2dd4bf";
    const monoFont =
      rootStyles.getPropertyValue("--font-mono").trim() || "monospace";

    let width = 0;
    let height = 0;
    let drops = [];
    let rafId = 0;
    let lastStep = 0;

    function setup() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;

      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      const columns = Math.max(1, Math.floor(width / COLUMN_GAP));
      drops = Array.from({ length: columns }, () =>
        Math.floor(Math.random() * (height / FONT_SIZE)),
      );
    }

    function drawFrame(timestamp) {
      rafId = window.requestAnimationFrame(drawFrame);

      if (document.hidden || timestamp - lastStep < STEP_INTERVAL_MS) {
        return;
      }
      lastStep = timestamp;

      // Fade existing glyphs back to transparent so the canvas never occludes --bg.
      ctx.save();
      ctx.globalCompositeOperation = "destination-out";
      ctx.fillStyle = "rgba(0, 0, 0, 0.05)";
      ctx.fillRect(0, 0, width, height);
      ctx.restore();

      ctx.fillStyle = tealColor;
      ctx.font = `${FONT_SIZE}px ${monoFont}`;

      for (let i = 0; i < drops.length; i += 1) {
        const char = CHARS[Math.floor(Math.random() * CHARS.length)];
        const x = i * COLUMN_GAP;
        const y = drops[i] * FONT_SIZE;

        ctx.fillText(char, x, y);

        if (y > height && Math.random() > 0.975) {
          drops[i] = 0;
        } else {
          drops[i] += 1;
        }
      }
    }

    setup();
    rafId = window.requestAnimationFrame(drawFrame);
    window.addEventListener("resize", setup);

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", setup);
    };
  }, []);

  return <canvas ref={canvasRef} className="terminal-bg" aria-hidden="true" />;
}
