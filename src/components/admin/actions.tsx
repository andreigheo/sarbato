"use client";
import { useState } from "react";
import { Button, Field, Input, Modal } from "@/components/ui";
import { weddingOsApi } from "@/lib/api/client";

type Question = {
  label: string;
  secret: boolean;
  resolve: (answer: string | null) => void;
};
export function useConfirmation() {
  const [question, set] = useState<Question | null>(null);
  function ask(label: string, secret = false) {
    return new Promise<string | null>((resolve) =>
      set({ label, secret, resolve }),
    );
  }
  function close(value: string | null) {
    question?.resolve(value);
    set(null);
  }
  async function authorize(purpose: string) {
    const password = await ask("Parola contului administrativ", true);
    if (!password) return false;
    const challenge = await weddingOsApi.createAdminStepUp(purpose, password);
    const code = await ask(
      "Cod din aplicația de autentificare sau cod de recuperare",
      true,
    );
    if (!code) return false;
    await weddingOsApi.verifyAdminStepUp(challenge.challengeId, code.trim());
    return true;
  }
  const dialog = question && (
    <Modal
      key={question.label}
      open
      title="Confirmă operația"
      onClose={() => close(null)}
    >
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          const value = String(
            new FormData(e.currentTarget).get("answer") ?? "",
          );
          if (question.secret || value.trim().length >= 8)
            close(question.secret ? value : value.trim());
        }}
      >
        <p className="text-sm break-words">{question.label}</p>
        <Field
          label={
            question.secret
              ? "Verificare"
              : "Motiv pentru jurnal (minimum 8 caractere)"
          }
        >
          <Input
            required
            minLength={question.secret ? 1 : 8}
            maxLength={1000}
            name="answer"
            aria-label={
              question.secret ? question.label : "Motiv pentru jurnal"
            }
            autoComplete="off"
            type={question.secret ? "password" : "text"}
          />
        </Field>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={() => close(null)}>
            Renunță
          </Button>
          <Button type="submit">Confirmă</Button>
        </div>
      </form>
    </Modal>
  );
  return { ask, authorize, dialog };
}
