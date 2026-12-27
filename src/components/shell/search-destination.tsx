"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { SearchPreview, previewKeys } from "./search-preview";
import { useToast } from "@/components/ui";

// Most search results have an existing row or card. More specific targets
// (room inside a property, route inside a plan) take precedence.
const keys: Record<string, string[]> = {
  "/overview": ["copilotConversation", "copilotProposal"],
  "/invitations": ["campaign"],
  "/menus": ["allergyIssue", "menu"],
  "/accommodation": ["room", "property"],
  "/transport": ["route", "stop"],
  "/timeline": ["milestone", "phase"],
  "/team": ["member"],
  "/requests": ["rfq"],
  "/offers": ["offer"],
  "/contracts": ["contract"],
  "/bookings": ["booking"],
  "/budget": ["item"],
  "/payments": ["schedule"],
  "/reviews": ["review"],
  "/automations": ["rule"],
  "/moments": ["moment", "gallery"],
  "/event-day": [
    "item",
    "checklistItem",
    "decision",
    "incident",
    "announcement",
    "checkInSession",
  ],
};

export function SearchDestination({ children }: { children: ReactNode }) {
  const path = usePathname();
  const params = useSearchParams();
  const key = keys[path]?.find((name) => params.has(name));
  const id = key && params.get(key);
  const marker = useRef<HTMLSpanElement>(null);
  const { toast } = useToast();

  useEffect(() => {
    const root = marker.current?.parentElement;
    if (!root || !id) return;
    let active: HTMLElement | undefined;
    const reveal = () => {
      active = Array.from(
        root.querySelectorAll<HTMLElement>("[data-result-id]"),
      ).find(
        (node) => node.dataset.resultId === id && node.getClientRects().length,
      );
      if (!active) return;
      observer.disconnect();
      window.clearTimeout(timeout);
      active.dataset.searchMatch = "true";
      active.scrollIntoView({ block: "center", inline: "nearest" });
    };
    const observer = new MutationObserver(reveal);
    const timeout = window.setTimeout(() => {
      observer.disconnect();
      toast({
        title: "Rezultatul nu este disponibil în această listă.",
        variant: "warning",
      });
    }, 10000);
    observer.observe(root, { subtree: true, childList: true });
    reveal();
    return () => {
      observer.disconnect();
      window.clearTimeout(timeout);
      if (active) delete active.dataset.searchMatch;
    };
  }, [id, path, toast]);

  return (
    <>
      <span hidden ref={marker} />
      {key && id && previewKeys.has(key) && (
        <SearchPreview
          key={key + id}
          type={key}
          id={id}
          parent={params.get(key === "decision" ? "incident" : "plan") ?? ""}
        />
      )}
      {children}
    </>
  );
}
