"use client";
import { useEffect, useState } from "react";
import { Palette } from "lucide-react";
import type {
  InvitationVariantResource as Variant,
  WorkspaceCreativeState,
} from "@weddingos/contracts";
import { Button, Modal } from "@/components/ui";
import { apiErrorMessage, weddingOsApi } from "@/lib/api/client";

export function StudioImport({
  workspaceId,
  design,
  active,
  variants,
  dirty,
  saving,
  apply,
}: {
  workspaceId: string;
  design: { palette: string[]; accent: string };
  active: Variant | null;
  variants: Variant[];
  dirty: boolean;
  saving: boolean;
  apply: (colors: string[], accent: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [source, setSource] = useState<WorkspaceCreativeState | null>(null);
  const [error, setError] = useState("");
  const [accent, setAccent] = useState("");
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    if (params.has("studio") && params.get("source") === workspaceId) {
      const timer = setTimeout(() => setOpen(true), 0);
      return () => clearTimeout(timer);
    }
  }, [workspaceId]);
  useEffect(() => {
    if (!open) return;
    let alive = true;
    weddingOsApi
      .creativeState(workspaceId)
      .then((value) => {
        if (!alive) return;
        const expected = new URLSearchParams(location.search).get("studio");
        if (expected && Number(expected) !== value.version) {
          setError(
            "Conceptul a fost modificat între timp. Închide și redeschide paleta pentru ultima versiune.",
          );
          return;
        }
        setSource(value);
        setAccent(value.palette[0]?.hex.toUpperCase() ?? "");
      })
      .catch((e) => {
        if (alive) setError(apiErrorMessage(e));
      });
    return () => {
      alive = false;
    };
  }, [open, workspaceId]);
  const close = () => {
    setOpen(false);
    setSource(null);
    setError("");
    const url = new URL(location.href);
    if (url.searchParams.has("studio")) {
      url.searchParams.delete("studio");
      url.searchParams.delete("source");
      history.replaceState(null, "", url);
    }
  };
  const all = [...new Set(source?.palette.map((c) => c.hex.toUpperCase()))];
  const colors = all.slice(0, 12);
  const inherited = variants.filter(
    (v) =>
      v.status === "active" &&
      !(v.draft?.overrides ?? v.published?.overrides)?.settings?.editorStyle,
  );
  return (
    <>
      <Button
        variant="outline"
        size="icon-sm"
        aria-label="Importă paleta din Studio"
        onClick={() => setOpen(true)}
      >
        <Palette className="size-4" />
      </Button>
      <Modal
        open={open}
        onClose={close}
        title="Paleta din Studio"
        description="Se modifică doar paleta și accentul din ciornă. Invitația publicată rămâne neschimbată."
        footer={
          <>
            <Button variant="ghost" onClick={close}>
              Renunță
            </Button>
            <Button
              disabled={!source || colors.length < 2 || saving}
              onClick={() => {
                apply(colors, accent);
                close();
              }}
            >
              Aplică în ciornă
            </Button>
          </>
        }
      >
        {error ? (
          <p role="alert">{error}</p>
        ) : !source ? (
          <p>Se încarcă…</p>
        ) : (
          <div className="grid gap-4 text-sm">
            <p>Acum · {design.accent}</p>
            <div className="flex h-8 overflow-hidden rounded-lg">
              {design.palette.map((c) => (
                <span
                  className="flex-1"
                  key={c}
                  title={c}
                  style={{ backgroundColor: c }}
                />
              ))}
            </div>
            <p>
              {source.conceptTitle || "Studio"} · v{source.version} · Alege
              accentul
            </p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {colors.map((c) => (
                <button
                  type="button"
                  className="flex items-center gap-2 rounded-lg border p-2 aria-pressed:ring-2"
                  key={c}
                  aria-pressed={accent === c}
                  onClick={() => setAccent(c)}
                >
                  <span
                    className="size-6 rounded-full border"
                    style={{ backgroundColor: c }}
                  />
                  {c}
                </button>
              ))}
            </div>
            {all.length > 12 && <p>Se importă primele 12 culori distincte.</p>}
            {colors.length < 2 && (
              <p>Salvează cel puțin două culori diferite în Studio.</p>
            )}
            <p>
              {active
                ? "Doar varianta " + active.name
                : "Invitația de bază" +
                  (inherited.length
                    ? " și variantele care moștenesc paleta · " +
                      inherited.map((v) => v.name).join(", ")
                    : "")}
            </p>
            {dirty && (
              <p>
                Modificările nesalvate vor fi salvate împreună cu paleta. Poți
                anula importul din editor.
              </p>
            )}
          </div>
        )}
      </Modal>
    </>
  );
}
