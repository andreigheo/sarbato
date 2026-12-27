"use client";

import * as React from "react";
import type { ReactNode } from "react";
import { ArrowDown } from "lucide-react";
import { heroInvitation as copy } from "@/content/marketing/sarbato";
import { useInvitationPreview } from "./invitation-preview";
import { HeroInvitationDemo } from "./hero-invitation-demo";
import styles from "./product-first-control-room.module.css";

const dashboardDwellMs = 3000;
const phoneMorphMs = 520;
const invitationReviewMs = 3000;
const phoneReturnMs = 520;

type ShowcaseView = "dashboard" | "morphing" | "invitation" | "returning";

export function HeroShowcaseCycle({ dashboard }: { dashboard: ReactNode }) {
  const showcase = React.useRef<HTMLDivElement>(null);
  const [visible, setVisible] = React.useState(false);
  const [cycleView, setView] = React.useState<ShowcaseView>("dashboard");
  const [paused, setPaused] = React.useState(false);
  const { confirmed, selected } = useInvitationPreview();
  const view = selected ?? cycleView;
  const autoTransitionCancelled = paused || selected !== null || confirmed;
  const [invitationPresentationComplete, setInvitationPresentationComplete] =
    React.useState(false);

  React.useEffect(() => {
    const element = showcase.current;
    if (!element || autoTransitionCancelled) return;
    let inViewport = false;
    const syncVisibility = () => {
      const active = inViewport && !document.hidden;
      setVisible(active);
      if (!active) {
        setView("dashboard");
        setInvitationPresentationComplete(false);
      }
    };
    const observer = new IntersectionObserver(([entry]) => {
      inViewport = entry.isIntersecting;
      syncVisibility();
    });
    observer.observe(element);
    document.addEventListener("visibilitychange", syncVisibility);
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", syncVisibility);
    };
  }, [autoTransitionCancelled]);

  React.useEffect(() => {
    if (!visible || autoTransitionCancelled) return;
    let nextView: ShowcaseView | undefined;
    let delay = 0;

    if (view === "dashboard") {
      nextView = window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "invitation"
        : "morphing";
      delay = dashboardDwellMs;
    } else if (view === "morphing") {
      nextView = "invitation";
      delay = phoneMorphMs;
    } else if (view === "returning") {
      nextView = "dashboard";
      delay = phoneReturnMs;
    }

    if (!nextView) return;
    const timer = window.setTimeout(() => {
      if (nextView === "dashboard") setInvitationPresentationComplete(false);
      setView(nextView);
    }, delay);
    return () => window.clearTimeout(timer);
  }, [autoTransitionCancelled, view, visible]);

  React.useEffect(() => {
    if (
      autoTransitionCancelled ||
      view !== "invitation" ||
      !invitationPresentationComplete ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      return;

    const reviewTimer = window.setTimeout(
      () => setView("returning"),
      invitationReviewMs,
    );
    return () => window.clearTimeout(reviewTimer);
  }, [autoTransitionCancelled, invitationPresentationComplete, view]);

  const stopAutoCycle = React.useCallback(() => {
    setPaused(true);
  }, []);

  const finishInvitationPresentation = React.useCallback(() => {
    setInvitationPresentationComplete(true);
  }, []);

  return (
    <div
      ref={showcase}
      id="produs"
      tabIndex={-1}
      className={styles.heroShowcaseCycle}
      data-hero-thread-end
      data-testid="product-showcase"
      data-showcase-view={view}
      data-auto-cycle={
        !visible || autoTransitionCancelled ? "paused" : "running"
      }
      role="region"
      aria-label="Previzualizare produs Sarbato"
      onFocusCapture={(event) => {
        if (event.target !== event.currentTarget) stopAutoCycle();
      }}
      onPointerDownCapture={(event) => {
        if (view === "dashboard" && (event.target as Element).closest("a")) {
          stopAutoCycle();
        }
      }}
    >
      <div
        className={styles.heroShowcaseDashboard}
        inert={view !== "dashboard" ? true : undefined}
        aria-hidden={view !== "dashboard" || undefined}
      >
        {dashboard}
      </div>
      <div
        className={styles.heroShowcaseInvitation}
        inert={view !== "invitation" ? true : undefined}
        aria-hidden={view !== "invitation" || undefined}
      >
        {view !== "dashboard" ? (
          <div
            className={styles.heroPhoneShell}
            data-testid="hero-invitation-phone"
          >
            <div
              className={styles.heroPhoneScreen}
              data-testid="hero-invitation-screen"
            >
              <HeroInvitationDemo
                onPresentationComplete={finishInvitationPresentation}
                onUserInteraction={stopAutoCycle}
              />
            </div>
            <span
              className={styles.heroPhoneChargePort}
              data-hero-thread-charge
              aria-hidden
            />
          </div>
        ) : null}
      </div>
      {confirmed && view === "invitation" && (
        <a className={styles.replyLink} href="#invitatii">
          {copy.seeReply}
          <ArrowDown aria-hidden size={16} />
        </a>
      )}
    </div>
  );
}
