"use client";

import * as React from "react";
import { heroInvitation as copy } from "@/content/marketing/sarbato";
import envelope from "./hero-envelope.module.css";
import { useInvitationPreview } from "./invitation-preview";
import { HeroAssemblyInvitation } from "./hero-assembly-invitation";
import styles from "./product-first-control-room.module.css";

const revealDelayMs = 2000;
const settleMs = 2200;

export function HeroInvitationDemo({
  onPresentationComplete,
  onUserInteraction,
}: {
  onPresentationComplete: () => void;
  onUserInteraction: () => void;
}) {
  const { confirmed } = useInvitationPreview();
  const viewportRef = React.useRef<HTMLDivElement>(null);
  const [phase, setPhase] = React.useState<"closed" | "opening" | "open">(
    "closed",
  );

  React.useEffect(() => {
    if (phase === "open") return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const finish = () => setPhase("open");
    // The animation normally finishes first. Keep the card accessible if
    // CSS animations are disabled or cancelled mid-fold.
    const timer = window.setTimeout(
      () =>
        setPhase(motion.matches || phase === "opening" ? "open" : "opening"),
      motion.matches ? 0 : phase === "closed" ? revealDelayMs : 3500,
    );
    motion.addEventListener("change", finish);
    return () => {
      motion.removeEventListener("change", finish);
      window.clearTimeout(timer);
    };
  }, [phase]);

  const [autoScrollState, setAutoScrollState] = React.useState<
    "waiting" | "running" | "stopped" | "complete" | "disabled"
  >("waiting");

  const keepReply = confirmed || autoScrollState === "stopped";
  React.useEffect(() => {
    if (phase !== "open" || keepReply) return;
    const scroller = viewportRef.current?.querySelector<HTMLElement>(
      "[data-invitation-renderer]",
    );
    if (!scroller) return;

    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const disabledTimer = window.setTimeout(
        () => setAutoScrollState("disabled"),
        0,
      );
      return () => window.clearTimeout(disabledTimer);
    }

    let animationFrame = 0;
    let pauseTimer = 0;
    let cancelled = false;

    const stopAutoScroll = () => {
      if (cancelled) return;
      cancelled = true;
      window.cancelAnimationFrame(animationFrame);
      window.clearTimeout(pauseTimer);
      setAutoScrollState("stopped");
      onUserInteraction();
    };

    const interactionEvents: Array<keyof HTMLElementEventMap> = [
      "focusin",
      "pointerdown",
      "touchstart",
      "wheel",
      "keydown",
    ];
    interactionEvents.forEach((eventName) =>
      scroller.addEventListener(eventName, stopAutoScroll, { passive: true }),
    );

    const startTimer = window.setTimeout(() => {
      if (cancelled) return;
      const distance = scroller.scrollHeight - scroller.clientHeight;
      if (distance <= 0) {
        setAutoScrollState("complete");
        onPresentationComplete();
        return;
      }

      const program = scroller.querySelector<HTMLElement>("[data-program]");
      const programTop = program ? program.offsetTop : distance / 2;
      setAutoScrollState("running");

      // Give the schedule its own reading time, independent of screen size.
      const glideTo = (target: number, done: () => void) => {
        const from = scroller.scrollTop;
        const startedAt = performance.now();
        const advance = (now: number) => {
          if (cancelled) return;
          const progress = Math.min(1, Math.max(0, now - startedAt) / 2300);
          const eased = progress * progress * (3 - 2 * progress);
          scroller.scrollTop = from + (target - from) * eased;
          if (progress < 1) animationFrame = requestAnimationFrame(advance);
          else done();
        };
        animationFrame = requestAnimationFrame(advance);
      };

      glideTo(programTop, () => {
        pauseTimer = window.setTimeout(() => {
          glideTo(distance, () => {
            setAutoScrollState("complete");
            onPresentationComplete();
          });
        }, 3900);
      });
    }, settleMs);

    return () => {
      cancelled = true;
      window.clearTimeout(startTimer);
      window.cancelAnimationFrame(animationFrame);
      window.clearTimeout(pauseTimer);
      interactionEvents.forEach((eventName) =>
        scroller.removeEventListener(eventName, stopAutoScroll),
      );
    };
  }, [phase, onPresentationComplete, onUserInteraction, keepReply]);

  return (
    <div
      className={`${styles.heroInvitationStage} ${envelope.stage}`}
      data-reveal-variant="embedded"
      data-reveal-state={phase}
    >
      {phase !== "open" && (
        <>
          <div className={envelope.caption} aria-hidden>
            <span>{copy.event}</span>
            {copy.recipient}
          </div>
          <div className={envelope.back} aria-hidden>
            <div className={envelope.lining} data-reveal-envelope-flap-back />
          </div>
          <div className={envelope.pocket} aria-hidden>
            <span />
          </div>
          <div className={envelope.flap} data-reveal-envelope-flap aria-hidden>
            <span />
          </div>
          <button
            type="button"
            className={envelope.trigger}
            disabled={phase !== "closed"}
            onClick={() => setPhase("opening")}
          >
            <span className={envelope.seal} aria-hidden>
              <span>S</span>
            </span>
            <span className={envelope.prompt}>{copy.open}</span>
          </button>
        </>
      )}
      <div
        className={envelope.card}
        data-reveal-invitation
        inert={phase !== "open"}
        onAnimationEnd={(event) => {
          if (event.target === event.currentTarget) setPhase("open");
        }}
      >
        <div
          ref={viewportRef}
          className={styles.heroInvitationViewport}
          data-testid="hero-complete-invitation"
          data-auto-scroll={autoScrollState}
          aria-label={copy.label}
        >
          <HeroAssemblyInvitation />
        </div>
      </div>
    </div>
  );
}
