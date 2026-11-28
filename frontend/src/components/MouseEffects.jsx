import { useEffect, useRef, useState } from "react";

const RIPPLE_DURATION_MS = 550;

export function updateSpotlight(event) {
  const el = event.currentTarget;
  const rect = el.getBoundingClientRect();
  el.style.setProperty("--mouse-x", `${event.clientX - rect.left}px`);
  el.style.setProperty("--mouse-y", `${event.clientY - rect.top}px`);
}

export default function MouseEffects() {
  const glowRef = useRef(null);
  const [ripples, setRipples] = useState([]);

  useEffect(() => {
    const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    if (!finePointer.matches || reducedMotion.matches) {
      return undefined;
    }

    let targetX = -999;
    let targetY = -999;
    let currentX = -999;
    let currentY = -999;
    let visible = false;
    let rafId = 0;

    function tick() {
      rafId = window.requestAnimationFrame(tick);
      const glow = glowRef.current;
      if (!glow || !visible) return;

      currentX += (targetX - currentX) * 0.18;
      currentY += (targetY - currentY) * 0.18;
      glow.style.transform = `translate3d(${currentX.toFixed(1)}px, ${currentY.toFixed(1)}px, 0)`;
    }

    function handleMouseMove(event) {
      targetX = event.clientX;
      targetY = event.clientY;
      if (!visible) {
        currentX = targetX;
        currentY = targetY;
        visible = true;
        if (glowRef.current) {
          glowRef.current.style.opacity = "1";
        }
      }
    }

    function handleMouseLeave() {
      visible = false;
      if (glowRef.current) {
        glowRef.current.style.opacity = "0";
      }
    }

    function handleClick(event) {
      const id = `${Date.now()}-${Math.random()}`;
      setRipples((prev) => [
        ...prev.slice(-4),
        { id, x: event.clientX, y: event.clientY },
      ]);
      window.setTimeout(() => {
        setRipples((prev) => prev.filter((item) => item.id !== id));
      }, RIPPLE_DURATION_MS);
    }

    rafId = window.requestAnimationFrame(tick);
    window.addEventListener("mousemove", handleMouseMove, { passive: true });
    document.addEventListener("mouseleave", handleMouseLeave);
    window.addEventListener("click", handleClick, { passive: true });

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseleave", handleMouseLeave);
      window.removeEventListener("click", handleClick);
    };
  }, []);

  return (
    <>
      <div ref={glowRef} className="mouse-glow" aria-hidden="true" />
      {ripples.map((ripple) => (
        <span
          key={ripple.id}
          className="click-ripple"
          aria-hidden="true"
          style={{
            transform: `translate3d(${ripple.x}px, ${ripple.y}px, 0)`,
          }}
        />
      ))}
    </>
  );
}
