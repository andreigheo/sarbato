"use client";

import { useLayoutEffect, useRef } from "react";
import styles from "./product-first-control-room.module.css";

const threadChargeMs = 440;
const threadFadeMs = 240;

export function HeroThread() {
  const threadRef = useRef<HTMLDivElement>(null);
  const chargeRef = useRef<SVGSVGElement>(null);
  const chargePathRef = useRef<SVGPathElement>(null);
  const chargeEndRef = useRef<SVGCircleElement>(null);

  useLayoutEffect(() => {
    const thread = threadRef.current;
    const hero = thread?.closest<HTMLElement>("[data-hero-thread-space]");
    const start = hero?.querySelector<HTMLElement>("[data-hero-thread-start]");
    const end = hero?.querySelector<HTMLElement>("[data-hero-thread-end]");
    const chargeSvg = chargeRef.current;
    const chargePath = chargePathRef.current;
    const chargeEnd = chargeEndRef.current;

    if (
      !thread ||
      !hero ||
      !start ||
      !end ||
      !chargeSvg ||
      !chargePath ||
      !chargeEnd
    )
      return;

    let motionFrame: number | null = null;
    let fadeTimer: number | null = null;
    let pathLength = 0;
    let renderedProgress = 0;
    let active = true;

    const renderChargeProgress = (progress: number) => {
      if (pathLength <= 0) return;

      renderedProgress = Math.min(1, Math.max(0, progress));
      const point = chargePath.getPointAtLength(pathLength * renderedProgress);

      chargePath.style.strokeDashoffset = `${pathLength * (1 - renderedProgress)}`;
      chargeEnd.setAttribute("cx", `${point.x}`);
      chargeEnd.setAttribute("cy", `${point.y}`);
      chargeEnd.style.opacity = renderedProgress > 0.002 ? "1" : "0";
    };

    const stopMotion = () => {
      if (motionFrame !== null) window.cancelAnimationFrame(motionFrame);
      motionFrame = null;
    };

    const animateCharge = () => {
      stopMotion();
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        renderChargeProgress(1);
        return;
      }

      // Keep the tip moving at near-constant speed until the final approach.
      const startedAt = performance.now();
      const tick = (now: number) => {
        const t = Math.max(0, Math.min(1, (now - startedAt) / threadChargeMs));
        renderChargeProgress(t * (1.5 - 0.5 * t * t));
        motionFrame = t < 1 ? window.requestAnimationFrame(tick) : null;
      };
      motionFrame = window.requestAnimationFrame(tick);
    };

    const update = () => {
      const height = thread.getBoundingClientRect().height;
      const charge = end.querySelector<HTMLElement>(
        "[data-hero-thread-charge]",
      );
      const chargeRect = charge?.getBoundingClientRect();
      const heroRect = hero.getBoundingClientRect();
      const startRect = start.getBoundingClientRect();
      const endRect = end.getBoundingClientRect();
      const startX = startRect.left + startRect.width / 2 - heroRect.left;
      const endX = endRect.left - heroRect.left;

      thread.style.setProperty("--thread-left", `${startX}px`);
      thread.style.setProperty(
        "--thread-top",
        `${startRect.bottom - heroRect.top}px`,
      );
      thread.style.setProperty(
        "--thread-width",
        `${Math.max(0, endX - startX)}px`,
      );
      thread.dataset.ready = "true";

      if (end.dataset.showcaseView === "returning") return;

      if (end.dataset.showcaseView !== "invitation" || !height || !chargeRect) {
        stopMotion();
        thread.dataset.charging = "false";
        renderedProgress = 0;
        return;
      }

      const baseEndY = (height * 14) / 82;
      const targetX =
        chargeRect.left + chargeRect.width / 2 - heroRect.left - endX;
      const targetY =
        chargeRect.top +
        chargeRect.height / 2 -
        heroRect.top -
        (startRect.bottom - heroRect.top) -
        baseEndY;

      if (targetX <= 0 || targetY <= 0) {
        stopMotion();
        renderedProgress = 0;
        thread.dataset.charging = "false";
        return;
      }

      const underRun = Math.min(24, Math.max(14, targetY * 0.22));
      const floorY = targetY + underRun;
      const curveWidth = Math.max(1, targetX);
      const curveHeight = Math.max(1, floorY + 2);
      const firstTurnX = Math.min(curveWidth * 0.42, 118);
      const approachX = Math.max(firstTurnX + 12, curveWidth - 34);
      const path = [
        "M 0 0",
        `C ${firstTurnX * 0.42} 0 ${firstTurnX * 0.38} ${floorY} ${firstTurnX} ${floorY}`,
        `L ${approachX} ${floorY}`,
        `C ${curveWidth - 9} ${floorY} ${curveWidth} ${targetY + 10} ${curveWidth} ${targetY}`,
      ].join(" ");

      chargeSvg.style.left = `${endX - startX}px`;
      chargeSvg.style.top = `${baseEndY}px`;
      chargeSvg.style.width = `${curveWidth}px`;
      chargeSvg.style.height = `${curveHeight}px`;
      chargeSvg.setAttribute("viewBox", `0 0 ${curveWidth} ${curveHeight}`);
      chargePath.setAttribute("d", path);
      pathLength = chargePath.getTotalLength();
      chargePath.style.strokeDasharray = `${pathLength}`;
      chargeSvg.style.setProperty("--thread-charge-length", `${pathLength}`);
      renderChargeProgress(renderedProgress);

      if (thread.dataset.charging !== "true") {
        thread.dataset.charging = "true";
        animateCharge();
      }
    };

    const onViewChange = () => {
      stopMotion();
      if (fadeTimer !== null) window.clearTimeout(fadeTimer);

      if (end.dataset.showcaseView === "returning") {
        if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
          thread.dataset.charging = "false";
          renderChargeProgress(0);
          return;
        }

        thread.dataset.charging = "fading";
        fadeTimer = window.setTimeout(() => {
          if (!active) return;
          thread.dataset.charging = "false";
          renderChargeProgress(0);
          fadeTimer = null;
        }, threadFadeMs);
        return;
      }

      // The final phone transform is applied with the view attribute.
      update();
    };

    const observer = new ResizeObserver(update);
    observer.observe(hero);
    observer.observe(start);
    observer.observe(end);
    const mutationObserver = new MutationObserver(onViewChange);
    mutationObserver.observe(end, {
      attributes: true,
      attributeFilter: ["data-showcase-view"],
    });

    void document.fonts.ready.then(() => {
      if (active) update();
    });
    update();

    return () => {
      active = false;
      stopMotion();
      if (fadeTimer !== null) window.clearTimeout(fadeTimer);
      observer.disconnect();
      mutationObserver.disconnect();
    };
  }, []);

  return (
    <div
      ref={threadRef}
      className={styles.heroThread}
      data-testid="hero-thread"
      aria-hidden
    >
      <svg
        className={styles.heroThreadCurve}
        viewBox="0 0 260 82"
        preserveAspectRatio="none"
      >
        <path d="M0 0 C0 56 14 70 53 70 C124 70 202 14 260 14" />
      </svg>
      <span className={styles.heroThreadDot} />
      <svg
        ref={chargeRef}
        className={styles.heroThreadCharge}
        preserveAspectRatio="none"
        aria-hidden
      >
        <path ref={chargePathRef} className={styles.heroThreadChargePath} />
        <circle
          ref={chargeEndRef}
          className={styles.heroThreadChargeEnd}
          r="4.5"
        />
      </svg>
    </div>
  );
}
