"use client";

import { useEffect, useState } from "react";
import { weddingOsApi as api } from "@/lib/api/client";
import { useWorkspace } from "@/lib/api/workspace-context";
import { Card, CardContent, CardTitle } from "@/components/ui";

type Preview = { title: string; detail: string };

// Some module pages display only totals. Fetch the selected record with the
// normal workspace permission checks rather than displaying URL-supplied text.
async function readPreview(
  workspace: string,
  key: string,
  id: string,
  parent: string,
): Promise<Preview | null> {
  if (key === "copilotConversation") {
    const conversation = await api.copilotConversation(workspace, id);
    return {
      title: conversation.title,
      detail:
        conversation.messages?.at(-1)?.content ?? "Conversație fără mesaje",
    };
  }
  if (key === "copilotProposal") {
    const proposal = await api.copilotProposal(workspace, id);
    return { title: proposal.title, detail: proposal.summary };
  }
  const rows =
    key === "gallery"
      ? (await api.galleries(workspace)).items
      : key === "stop"
        ? (await api.transportStops(workspace)).items
        : key === "checkInSession"
          ? (await api.checkInSessions(workspace)).items
          : key === "announcement" && parent
            ? (await api.eventDayAnnouncements(workspace, parent)).items
            : key === "decision" && parent
              ? (await api.incidentDetail(workspace, parent)).decisions
              : [];
  const row = rows.find((item) => item.id === id);
  return row
    ? {
        title: String(row.name ?? row.title),
        detail: String(
          row.address ??
            row.body ??
            row.decision ??
            row.description ??
            row.status ??
            "",
        ),
      }
    : null;
}

export const previewKeys = new Set([
  "copilotConversation",
  "copilotProposal",
  "gallery",
  "stop",
  "checkInSession",
  "decision",
  "announcement",
]);

export function SearchPreview({
  type,
  id,
  parent,
}: {
  type: string;
  id: string;
  parent: string;
}) {
  const { currentWorkspace, demoMode } = useWorkspace();
  const [record, setRecord] = useState<Preview | null>();
  useEffect(() => {
    if (!currentWorkspace || demoMode) return;
    let cancelled = false;
    void readPreview(currentWorkspace.id, type, id, parent)
      .then((result) => {
        if (!cancelled) setRecord(result);
      })
      .catch(() => {
        if (!cancelled) setRecord(null);
      });
    return () => {
      cancelled = true;
    };
  }, [type, id, currentWorkspace, demoMode, parent]);
  if (demoMode) return null;
  return (
    <Card className="mx-auto mb-4 max-w-7xl" data-result-id={id} role="status">
      <CardContent className="space-y-1 break-words p-4">
        <p className="text-xs font-semibold text-muted">Rezultatul căutării</p>
        <CardTitle>
          {record?.title ??
            (record === null
              ? "Înregistrarea nu este disponibilă"
              : "Se încarcă…")}
        </CardTitle>
        {record?.detail && (
          <p className="whitespace-pre-line text-sm text-muted">
            {record.detail}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
