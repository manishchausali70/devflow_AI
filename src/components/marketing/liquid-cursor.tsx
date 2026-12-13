"use client";

import { useEffect, useRef } from "react";

type Ripple = { x: number; y: number; age: number };
type Spark = { x: number; y: number; vx: number; vy: number; age: number; life: number };

const cursorStyles = `
  .liquid-cursor-canvas {
    position: fixed;
    z-index: 80;
    inset: 0;
    width: 100vw;
    height: 100vh;
    opacity: 0;
    pointer-events: none;
    mix-blend-mode: screen;
    transition: opacity 180ms ease-out;
  }
  .liquid-cursor-canvas.is-visible { opacity: 1; }
  .liquid-magnetic-target {
    transition:
      translate 180ms cubic-bezier(.2,.7,.25,1),
      border-color 150ms ease,
      background 150ms ease,
      color 150ms ease,
      transform 150ms ease,
      filter 150ms ease,
      box-shadow 150ms ease;
  }
  .liquid-magnetic-active {
    translate: var(--liquid-magnet-x, 0px) var(--liquid-magnet-y, 0px);
  }
  .liquid-tilt-target {
    transform-style: preserve-3d;
    transition: transform 180ms cubic-bezier(.2,.7,.25,1);
  }
  .liquid-tilt-target.liquid-tilt-active {
    transform: perspective(1000px) rotateX(var(--liquid-tilt-x, 0deg)) rotateY(var(--liquid-tilt-y, 0deg));
    transition-duration: 90ms;
  }
  @media (hover: none), (pointer: coarse), (max-width: 760px), (prefers-reduced-motion: reduce) {
    .liquid-cursor-canvas { display: none !important; }
    .liquid-magnetic-target { translate: none !important; }
    .liquid-tilt-target { transform: none !important; transition: none !important; }
  }
`;

export default function LiquidCursor() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const context = canvas.getContext("2d");
    if (!context) return;
    const drawingContext: CanvasRenderingContext2D = context;

    const finePointer = window.matchMedia("(hover: hover) and (pointer: fine) and (min-width: 761px)");
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const ripples: Ripple[] = [];
    const sparks: Spark[] = [];
    const targetTimers = new Map<HTMLElement, number>();
    const cursor = { x: 0, y: 0, targetX: 0, targetY: 0, initialized: false };
    let activeMagnet: HTMLElement | null = null;
    let activeTilt: HTMLElement | null = null;
    let lastRippleAt = 0;
    let lastFrameAt = 0;
    let frame = 0;
    let width = 0;
    let height = 0;
    let listening = false;

    const resizeCanvas = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      const pixelRatio = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.round(width * pixelRatio);
      canvas.height = Math.round(height * pixelRatio);
      drawingContext.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    };

    const requestFrame = () => {
      if (!frame) frame = window.requestAnimationFrame(drawFrame);
    };

    const addRipple = (x: number, y: number) => {
      if (ripples.length >= 7) ripples.shift();
      ripples.push({ x, y, age: 0 });
    };

    const addSpark = (x: number, y: number) => {
      if (sparks.length >= 28) return;
      const angle = Math.random() * Math.PI * 2;
      const speed = 10 + Math.random() * 22;
      sparks.push({
        x,
        y,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        age: 0,
        life: 360 + Math.random() * 260,
      });
    };

    const scheduleTargetCleanup = (element: HTMLElement, classes: string[]) => {
      const previousTimer = targetTimers.get(element);
      if (previousTimer) window.clearTimeout(previousTimer);
      targetTimers.set(element, window.setTimeout(() => {
        element.classList.remove(...classes);
        element.style.removeProperty("--liquid-magnet-x");
        element.style.removeProperty("--liquid-magnet-y");
        element.style.removeProperty("--liquid-tilt-x");
        element.style.removeProperty("--liquid-tilt-y");
        targetTimers.delete(element);
      }, 220));
    };

    const activateTarget = (element: HTMLElement, classes: string[]) => {
      const previousTimer = targetTimers.get(element);
      if (previousTimer) {
        window.clearTimeout(previousTimer);
        targetTimers.delete(element);
      }
      element.classList.add(...classes);
    };

    const releaseMagnet = () => {
      if (!activeMagnet) return;
      const element = activeMagnet;
      activeMagnet = null;
      element.classList.remove("liquid-magnetic-active");
      scheduleTargetCleanup(element, ["liquid-magnetic-target"]);
    };

    const releaseTilt = () => {
      if (!activeTilt) return;
      const element = activeTilt;
      activeTilt = null;
      element.classList.remove("liquid-tilt-active");
      element.style.setProperty("--liquid-tilt-x", "0deg");
      element.style.setProperty("--liquid-tilt-y", "0deg");
      scheduleTargetCleanup(element, ["liquid-tilt-target"]);
    };

    function drawFrame(timestamp: number) {
      frame = 0;
      const delta = lastFrameAt ? Math.min(timestamp - lastFrameAt, 34) : 16;
      lastFrameAt = timestamp;
      drawingContext.clearRect(0, 0, width, height);

      cursor.x += (cursor.targetX - cursor.x) * 0.22;
      cursor.y += (cursor.targetY - cursor.y) * 0.22;

      const spotlight = drawingContext.createRadialGradient(cursor.x, cursor.y, 0, cursor.x, cursor.y, 170);
      spotlight.addColorStop(0, "rgba(110, 108, 244, 0.11)");
      spotlight.addColorStop(0.45, "rgba(91, 150, 232, 0.045)");
      spotlight.addColorStop(1, "rgba(42, 190, 220, 0)");
      drawingContext.fillStyle = spotlight;
      drawingContext.fillRect(cursor.x - 170, cursor.y - 170, 340, 340);

      for (let index = ripples.length - 1; index >= 0; index -= 1) {
        const ripple = ripples[index];
        ripple.age += delta;
        const progress = Math.min(ripple.age / 860, 1);
        if (progress === 1) {
          ripples.splice(index, 1);
          continue;
        }

        const radius = 5 + (1 - (1 - progress) ** 3) * 48;
        const opacity = (1 - progress) * 0.38;
        const color = drawingContext.createLinearGradient(
          ripple.x - radius,
          ripple.y - radius,
          ripple.x + radius,
          ripple.y + radius,
        );
        color.addColorStop(0, `rgba(157, 125, 255, ${opacity})`);
        color.addColorStop(0.52, `rgba(121, 152, 255, ${opacity * 0.9})`);
        color.addColorStop(1, `rgba(86, 220, 231, ${opacity})`);
        drawingContext.beginPath();
        for (let point = 0; point <= 40; point += 1) {
          const angle = (point / 40) * Math.PI * 2;
          const wave = 1 + Math.sin(angle * 3 + ripple.age * 0.007) * 0.028;
          const x = ripple.x + Math.cos(angle) * radius * wave;
          const y = ripple.y + Math.sin(angle) * radius * wave;
          if (point === 0) drawingContext.moveTo(x, y);
          else drawingContext.lineTo(x, y);
        }
        drawingContext.closePath();
        drawingContext.strokeStyle = color;
        drawingContext.lineWidth = 1.5 * (1 - progress) + 0.35;
        drawingContext.stroke();
      }

      for (let index = sparks.length - 1; index >= 0; index -= 1) {
        const spark = sparks[index];
        spark.age += delta;
        if (spark.age >= spark.life) {
          sparks.splice(index, 1);
          continue;
        }

        const seconds = delta / 1000;
        spark.x += spark.vx * seconds;
        spark.y += spark.vy * seconds;
        spark.vx *= 0.985;
        spark.vy *= 0.985;
        const alpha = (1 - spark.age / spark.life) * 0.75;
        drawingContext.beginPath();
        drawingContext.arc(spark.x, spark.y, 1.2, 0, Math.PI * 2);
        drawingContext.fillStyle = `rgba(154, 194, 255, ${alpha})`;
        drawingContext.shadowBlur = 8;
        drawingContext.shadowColor = `rgba(94, 195, 255, ${alpha})`;
        drawingContext.fill();
      }
      drawingContext.shadowBlur = 0;

      const cursorMoving = Math.hypot(cursor.targetX - cursor.x, cursor.targetY - cursor.y) > 0.6;
      if (ripples.length > 0 || sparks.length > 0 || cursorMoving) requestFrame();
      else lastFrameAt = 0;
    }

    const onPointerMove = (event: PointerEvent) => {
      if (event.pointerType !== "mouse") return;
      const { clientX: x, clientY: y } = event;
      const hadCursor = cursor.initialized;
      const distance = hadCursor ? Math.hypot(x - cursor.targetX, y - cursor.targetY) : 0;
      cursor.targetX = x;
      cursor.targetY = y;
      if (!hadCursor) {
        cursor.x = x;
        cursor.y = y;
        cursor.initialized = true;
      }

      const now = performance.now();
      if (!hadCursor || (distance > 20 && now - lastRippleAt > 38)) {
        addRipple(x, y);
        lastRippleAt = now;
      }
      if (distance > 3) {
        const sparkCount = Math.min(3, Math.floor(distance / 35) + 1);
        for (let index = 0; index < sparkCount; index += 1) {
          const ratio = (index + 1) / sparkCount;
          addSpark(x - (x - cursor.x) * ratio, y - (y - cursor.y) * ratio);
        }
      }

      canvas.classList.add("is-visible");
      const target = event.target instanceof Element ? event.target : null;
      const magnet = target?.closest(".button, .auth-card button, .landing-primary-button, .landing-secondary-button, .landing-nav-cta");
      if (magnet instanceof HTMLElement && magnet !== activeMagnet) releaseMagnet();
      if (magnet instanceof HTMLElement) {
        activeMagnet = magnet;
        activateTarget(magnet, ["liquid-magnetic-target", "liquid-magnetic-active"]);
        const bounds = magnet.getBoundingClientRect();
        magnet.style.setProperty("--liquid-magnet-x", `${Math.max(-5, Math.min(5, (x - bounds.left - bounds.width / 2) * 0.09))}px`);
        magnet.style.setProperty("--liquid-magnet-y", `${Math.max(-5, Math.min(5, (y - bounds.top - bounds.height / 2) * 0.09))}px`);
      } else if (activeMagnet) {
        releaseMagnet();
      }

      const tilt = target?.closest(".landing-preview-card, .landing-feature-card, .metric-card, .agent-card");
      if (tilt instanceof HTMLElement && tilt !== activeTilt) releaseTilt();
      if (tilt instanceof HTMLElement) {
        activeTilt = tilt;
        activateTarget(tilt, ["liquid-tilt-target", "liquid-tilt-active"]);
        const bounds = tilt.getBoundingClientRect();
        const horizontal = (x - bounds.left) / bounds.width - 0.5;
        const vertical = (y - bounds.top) / bounds.height - 0.5;
        tilt.style.setProperty("--liquid-tilt-x", `${-vertical * 3.2}deg`);
        tilt.style.setProperty("--liquid-tilt-y", `${horizontal * 3.2}deg`);
      } else if (activeTilt) {
        releaseTilt();
      }
      requestFrame();
    };

    const onPointerDown = (event: PointerEvent) => {
      if (event.pointerType !== "mouse") return;
      addRipple(event.clientX, event.clientY);
      requestFrame();
    };

    const onPointerLeave = () => {
      ripples.length = 0;
      sparks.length = 0;
      releaseMagnet();
      releaseTilt();
      cursor.initialized = false;
      canvas.classList.remove("is-visible");
      drawingContext.clearRect(0, 0, width, height);
      if (frame) window.cancelAnimationFrame(frame);
      frame = 0;
      lastFrameAt = 0;
    };

    const stopListening = () => {
      if (!listening) return;
      listening = false;
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("pointerleave", onPointerLeave);
      onPointerLeave();
    };

    const startListening = () => {
      if (listening) return;
      listening = true;
      resizeCanvas();
      window.addEventListener("pointermove", onPointerMove, { passive: true });
      window.addEventListener("pointerdown", onPointerDown, { passive: true });
      window.addEventListener("pointerleave", onPointerLeave);
    };

    const syncMotionPreference = () => {
      if (finePointer.matches && !reducedMotion.matches) startListening();
      else stopListening();
    };

    finePointer.addEventListener("change", syncMotionPreference);
    reducedMotion.addEventListener("change", syncMotionPreference);
    window.addEventListener("resize", resizeCanvas, { passive: true });
    syncMotionPreference();

    return () => {
      finePointer.removeEventListener("change", syncMotionPreference);
      reducedMotion.removeEventListener("change", syncMotionPreference);
      window.removeEventListener("resize", resizeCanvas);
      stopListening();
      for (const timer of targetTimers.values()) window.clearTimeout(timer);
      document.querySelectorAll(".liquid-magnetic-target, .liquid-tilt-target").forEach((element) => {
        element.classList.remove(
          "liquid-magnetic-target",
          "liquid-magnetic-active",
          "liquid-tilt-target",
          "liquid-tilt-active",
        );
        const target = element as HTMLElement;
        target.style.removeProperty("--liquid-magnet-x");
        target.style.removeProperty("--liquid-magnet-y");
        target.style.removeProperty("--liquid-tilt-x");
        target.style.removeProperty("--liquid-tilt-y");
      });
    };
  }, []);

  return (
    <>
      <canvas ref={canvasRef} className="liquid-cursor-canvas" aria-hidden="true" />
      <style>{cursorStyles}</style>
    </>
  );
}
