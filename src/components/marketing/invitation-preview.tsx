"use client";

import { secondaryCta } from "@/content/marketing/sarbato";
import { createContext, useContext, useState, type ReactNode } from "react";

type Preview = "dashboard" | "invitation";

// Only the landing demo shares this response. It never writes to the guest API.
const InvitationContext = createContext<{
  confirmed: boolean;
  setConfirmed: (value: boolean) => void;
  selected: Preview | null;
  select: (view: Preview) => void;
} | null>(null);

export function InvitationPreview({ children }: { children: ReactNode }) {
  const [confirmed, setConfirmed] = useState(false);
  const [selected, select] = useState<Preview | null>(null);
  return (
    <InvitationContext.Provider
      value={{ confirmed, setConfirmed, selected, select }}
    >
      {children}
    </InvitationContext.Provider>
  );
}

export function useInvitationPreview() {
  const preview = useContext(InvitationContext);
  if (!preview) throw new Error("Missing InvitationPreview");
  return preview;
}

export function PreviewLink({
  children,
  view,
  className,
}: {
  children: ReactNode;
  view: Preview;
  className?: string;
}) {
  const { select } = useInvitationPreview();
  return (
    <a
      className={className}
      href={secondaryCta.href}
      onClick={() => select(view)}
    >
      {children}
    </a>
  );
}
