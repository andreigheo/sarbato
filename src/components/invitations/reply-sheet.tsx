"use client";
import * as React from "react";
import { Check, ChevronDown, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/form-controls";
import { artDirection } from "@/lib/invitations/atelier";
import {
  text,
  type InvitationEditorSnapshot,
} from "@/lib/invitations/editor-model";
import { interiors, pageNotes } from "@/lib/invitations/interiors";
import { isScene, sceneHue, sceneImage } from "@/lib/invitations/scenes";
import {
  availableQuestions,
  composeReply,
  initialReply,
  memberName,
  previewResource,
  replyStatus,
  replyTheme,
  setAnswer,
  stayEvent,
  type Reply,
  type ReplyPayload,
  type ReplyResource,
} from "@/lib/invitations/reply-model";
import {
  ensureReadableTextColor,
  readableTextColor,
} from "./invitation-experience";
import { invitationDisplayDeadline } from "./invitation-renderer";
import { Engraving } from "./engraving";
import styles from "./reply-sheet.module.css";

type Props = {
  snapshot?: InvitationEditorSnapshot;
  data: ReplyResource;
  back?: string;
  locked?: boolean;
  onSave?: (payload: ReplyPayload) => Promise<void>;
  onClose?: () => void;
  onComplete?: () => void;
};

function Picker({
  label,
  children,
  ...props
}: React.ComponentProps<typeof Select> & { label: string }) {
  return (
    <label className={styles.label}>
      <span>{label}</span>
      <span className={styles.pick}>
        <Select {...props}>{children}</Select>
        <ChevronDown size={18} aria-hidden />
      </span>
    </label>
  );
}

export function ReplySheet({
  snapshot,
  data,
  onSave,
  locked = false,
  back,
  onClose,
  onComplete,
}: Props) {
  const preview = !onSave;
  const theme = replyTheme(snapshot);
  const { id, hero, occasion } = theme;
  const { motif, focus } = artDirection(id);
  const family = id ? pageNotes[id][0] : "quiet";
  const { program, venue } = interiors[family];
  const design = snapshot?.design;
  const paper =
    (id === "nocturne" ? design?.background : design?.surface) ?? "#fffaf3";
  const ink = ensureReadableTextColor(paper, design?.text);
  const accent = design?.accent ?? ink;
  const titleColor = ensureReadableTextColor(paper, accent, 4.5);
  const actionInk = readableTextColor(accent);
  const date = preview
    ? invitationDisplayDeadline(theme.deadline)
    : data.deadline
      ? new Date(data.deadline).toLocaleString("ro-RO", {
          day: "numeric",
          month: "long",
          year: "numeric",
          hour: "2-digit",
          minute: "2-digit",
        })
      : "";
  const name = text(hero?.names) || text(hero?.title);
  const fields = availableQuestions(theme.fields, data.rsvpConfig);
  const access = /acces fără trepte/i.test(theme.body);
  const [reply, setReply] = React.useState(() => initialReply(data, fields));
  const [saved, setSaved] = React.useState(!!data.rsvp.submissionId);
  const [summary, setSummary] = React.useState<string[]>([]);
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState("");
  const {
    members,
    questions,
    events,
    config,
    enabled,
    separate,
    count,
    total,
    complete,
    attending,
    accepted,
    answer,
    menus,
    companionAllowed,
  } = replyStatus(data, reply);
  const displayPrompt =
    config.guestMessage !== false &&
    (config.allergyCollection !== false ||
      !/alerg|restricții alimentare/i.test(theme.body)) &&
    (config.accessibilityCollection !== false || !access) &&
    fields.length === theme.fields.length;
  const disabled = !data.allowEdits || locked || saving;
  const partner = reply.partner;
  const caption = preview
    ? "Simulare RSVP"
    : members.length > 1
      ? "Confirmarea familiei"
      : "Confirmare RSVP";
  const payload = composeReply(data, reply, fields);
  const busy = React.useRef(false);
  const change = (next: Partial<Reply>) => {
    setReply((current) => ({ ...current, ...next }));
    setSaved(false);
    setError("");
  };
  const editOption = (key: string, patch: Partial<Reply["options"][string]>) =>
    change({
      options: { ...reply.options, [key]: { ...reply.options[key], ...patch } },
    });
  const updatePartner = (patch: Partial<Reply["partner"]>) =>
    change({ partner: { ...partner, ...patch } });
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled || busy.current || !complete) return;
    if (
      payload.plusOne?.attending &&
      (!payload.plusOne.firstName || !payload.plusOne.lastName)
    ) {
      setError("Completează prenumele și numele însoțitorului.");
      return;
    }
    if ((payload.message?.length ?? 0) > 2000) {
      setError(
        "Scurtează mesajul și detaliile la cel mult 2.000 de caractere în total.",
      );
      return;
    }
    if (
      payload.members.some(
        (m) =>
          m.allergies &&
          (m.allergies.length > 20 || m.allergies.some((v) => v.length > 120)),
      )
    ) {
      setError(
        "Poți indica până la 20 de alergii, cu cel mult 120 de caractere fiecare.",
      );
      return;
    }
    if (
      payload.members.some((m) =>
        m.accommodationRequests?.some(
          (r) =>
            !r.eventId ||
            (r.arrivalDate &&
              r.departureDate &&
              r.departureDate <= r.arrivalDate),
        ),
      )
    ) {
      setError(
        "Alege un eveniment confirmat și o dată de plecare după sosire.",
      );
      return;
    }
    busy.current = true;
    setSaving(true);
    setError("");
    try {
      if (onSave) await onSave(payload);
      setSummary([
        ...members.map((m, index) => {
          const submitted = payload.members[index];
          const menu = menus(m.isChild).find(
            (item) => item.id === submitted.menuId,
          );
          const answers = questions.map((q) => {
            const status = answer(m.id, q.id);
            const label =
              status === "CONFIRMED"
                ? "participă"
                : status === "DECLINED"
                  ? "nu participă"
                  : "încă nu știe";
            return separate && questions.length > 1
              ? (q.title || "Eveniment") + " – " + label
              : label;
          });
          return [
            memberName(m),
            answers.join(", "),
            menu?.name,
            submitted.needsTransport && "transport",
            submitted.needsAccommodation && "cazare",
            (submitted.allergies?.length ?? 0) > 0 &&
              attending(m.id) &&
              "alergii indicate",
            submitted.accessibilityNotes && "acces actualizat",
          ]
            .filter(Boolean)
            .join(" · ");
        }),
        ...(payload.plusOne?.attending
          ? [
              `${payload.plusOne.firstName} ${payload.plusOne.lastName} · însoțitor`,
            ]
          : []),
      ]);
      setSaved(true);
      onComplete?.();
      if (!preview) {
        const options = { ...reply.options };
        for (const m of members)
          if (!attending(m.id))
            options[m.id] = {
              ...options[m.id],
              menu: "",
              access: "",
              transport: false,
              stay: false,
            };
        setReply({
          ...reply,
          options,
          partner: { ...partner, attending: !!payload.plusOne?.attending },
          details: accepted.length ? reply.details : {},
        });
      }
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Nu am putut salva răspunsul. Încearcă din nou.",
      );
    } finally {
      busy.current = false;
      setSaving(false);
    }
  }
  const menuPicker = (
    label: string,
    value: string,
    set: (v: string) => void,
    child = false,
  ) => {
    const choices = menus(child);
    return choices.length > 0 ? (
      <Picker label={label} value={value} onChange={(e) => set(e.target.value)}>
        <option value="">Fără preferință</option>
        {choices.map((m) => (
          <option key={m.id} value={m.id}>
            {m.name || "Meniu"}
          </option>
        ))}
      </Picker>
    ) : null;
  };
  return (
    <div
      className={styles.frame}
      data-reply={id ?? "default"}
      data-kind={occasion}
      data-layout={program}
      data-window={venue}
      style={
        {
          "--paper": paper,
          "--writing": ink,
          "--action": accent,
          "--title": titleColor,
          "--on-action": actionInk,
          "--heading":
            design?.headingFont === "sans"
              ? "var(--font-inter), sans-serif"
              : "var(--font-fraunces), Georgia, serif",
          "--curve":
            design?.radius === "none"
              ? "0px"
              : design?.radius === "round"
                ? "23px"
                : "10px",
          "--image": isScene(id)
            ? sceneImage(id, 0)
            : id === "nocturne"
              ? 'url("/invitation-art/nocturne-glass.webp")'
              : "none",
          "--focus": focus + "%",
          "--hue": sceneHue(hero?.sceneHue) + "deg",
        } as React.CSSProperties
      }
    >
      <form
        id={preview ? "preview-rsvp" : "confirmare-rsvp"}
        onSubmit={submit}
        className={styles.sheet}
        aria-label="Confirmare RSVP"
        aria-busy={saving}
      >
        <div className={styles.top}>
          <span>
            {caption}
            {preview && (
              <small className={styles.preview}>
                Răspunsurile nu se trimit.
              </small>
            )}
          </span>
          {onClose ? (
            <Button
              variant="ghost"
              type="button"
              className={styles.close}
              aria-label="Închide formularul"
              onClick={onClose}
            >
              <X aria-hidden size={21} />
            </Button>
          ) : back ? (
            <a href={back}>Înapoi la invitație</a>
          ) : null}
        </div>
        <header className={styles.header}>
          <div className={styles.heading}>
            {(isScene(id) || id === "nocturne") && (
              <div aria-hidden className={styles.picture} />
            )}
            <div>
              <p>{name || theme.label}</p>
              <h2>{theme.title}</h2>
            </div>
          </div>
          {theme.body && enabled && displayPrompt && (
            <p className={styles.note}>{theme.body}</p>
          )}
          {date && enabled && <p className={styles.date}>Până pe {date}</p>}
        </header>
        <div className={styles.ornament}>
          <Engraving motif={motif} interior={family} />
        </div>
        {!enabled ? (
          <p className={styles.notice}>
            {config.attendanceEnabled === false
              ? "Organizatorii nu solicită o confirmare RSVP pentru această invitație."
              : "Nu există confirmări de completat pentru această invitație."}
          </p>
        ) : (
          <>
            <div className={styles.progress}>
              <span>{preview ? theme.label : data.household.name}</span>
              <strong>
                {!data.allowEdits
                  ? "Închis"
                  : saved && complete
                    ? preview
                      ? "Simulat"
                      : "Salvat"
                    : count + " din " + total}
              </strong>
              <progress
                aria-label="Răspunsuri completate"
                value={count}
                max={total}
              />
            </div>
            {!data.allowEdits && (
              <p className={styles.notice}>
                {data.closedMessage || "Formularul nu mai acceptă modificări."}
              </p>
            )}
            {!separate && data.events.length > 1 && (
              <p className={styles.note}>
                Răspunsul fiecărei persoane se aplică întregului program.
              </p>
            )}
            <fieldset disabled={disabled} className={styles.body}>
              {members.map((m) => {
                const opt = reply.options[m.id];
                const room = opt.room;
                const changeRoom = (patch: Partial<typeof room>) =>
                  editOption(m.id, { room: { ...room, ...patch } });
                return (
                  <fieldset key={m.id} className={styles.person}>
                    <legend className={preview ? styles.hidden : undefined}>
                      {memberName(m)}
                    </legend>
                    {questions.map((q) => {
                      const value = answer(m.id, q.id);
                      const label = separate
                        ? q.title || "Participare"
                        : "Participare";
                      return (
                        <Picker
                          key={q.id}
                          data-answer=""
                          label={label}
                          aria-label={
                            preview ? "Răspuns pentru " + label : label
                          }
                          value={
                            preview && value === "CONFIRMED"
                              ? "yes"
                              : preview && value === "DECLINED"
                                ? "no"
                                : value || ""
                          }
                          onChange={(e) => {
                            const x = e.target.value;
                            change(
                              setAnswer(
                                data,
                                reply,
                                m.id,
                                q.id,
                                x === "yes"
                                  ? "CONFIRMED"
                                  : x === "no"
                                    ? "DECLINED"
                                    : x,
                              ),
                            );
                          }}
                        >
                          <option value="">Alege răspunsul</option>
                          <option value={preview ? "yes" : "CONFIRMED"}>
                            {m.isChild ? "Participă" : "Particip"}
                          </option>
                          <option value={preview ? "no" : "DECLINED"}>
                            {m.isChild ? "Nu participă" : "Nu particip"}
                          </option>
                          <option value="UNSURE">Încă nu știu</option>
                        </Picker>
                      );
                    })}
                    {questions.length > 1 &&
                      !questions.every(
                        (q) => answer(m.id, q.id) === "CONFIRMED",
                      ) &&
                      !disabled && (
                        <Button
                          className={styles.all}
                          type="button"
                          variant="ghost"
                          onClick={() =>
                            change(
                              questions.reduce(
                                (r, q) =>
                                  setAnswer(data, r, m.id, q.id, "CONFIRMED"),
                                reply,
                              ),
                            )
                          }
                        >
                          {m.isChild
                            ? "Participă la toate"
                            : "Particip la toate"}
                        </Button>
                      )}
                    {attending(m.id) && (
                      <>
                        {menuPicker(
                          "Meniu",
                          opt.menu,
                          (menu) => editOption(m.id, { menu }),
                          m.isChild,
                        )}
                        {config.allergyCollection !== false && (
                          <label className={styles.label}>
                            Alergii
                            <Textarea
                              rows={2}
                              value={opt.allergies}
                              placeholder="Separă prin virgulă"
                              onChange={(e) =>
                                editOption(m.id, { allergies: e.target.value })
                              }
                            />
                          </label>
                        )}
                        {access && config.accessibilityCollection !== false && (
                          <Picker
                            label="Ai nevoie de acces fără trepte?"
                            value={opt.access}
                            onChange={(e) =>
                              editOption(m.id, { access: e.target.value })
                            }
                          >
                            <option value="">Fără modificări</option>
                            <option value="Am nevoie de acces fără trepte.">
                              Da
                            </option>
                            <option value="Nu am nevoie de acces fără trepte.">
                              Nu
                            </option>
                          </Picker>
                        )}
                        {config.transportQuestion !== false && (
                          <Checkbox
                            label="Am nevoie de transport"
                            checked={opt.transport}
                            onCheckedChange={(transport) =>
                              editOption(m.id, { transport })
                            }
                          />
                        )}
                        {config.accommodationQuestion !== false && (
                          <Checkbox
                            label="Am nevoie de cazare"
                            checked={opt.stay}
                            onCheckedChange={(stay) =>
                              editOption(m.id, { stay })
                            }
                          />
                        )}
                        {config.accommodationQuestion !== false && opt.stay && (
                          <>
                            <Picker
                              label="Eveniment"
                              value={stayEvent(reply, m.id, events)}
                              onChange={(e) =>
                                changeRoom({ eventId: e.target.value })
                              }
                            >
                              {events
                                .filter(
                                  (q) =>
                                    reply.answers[m.id + ":" + q.id] ===
                                    "CONFIRMED",
                                )
                                .map((q) => (
                                  <option key={q.id} value={q.id}>
                                    {q.title || "Eveniment"}
                                  </option>
                                ))}
                            </Picker>
                            <Picker
                              label="Tipul ajutorului"
                              value={room.bookingMode}
                              onChange={(e) =>
                                changeRoom({
                                  bookingMode:
                                    e.target.value === "recommendations_only"
                                      ? "recommendations_only"
                                      : "organizer_managed",
                                })
                              }
                            >
                              <option value="organizer_managed">
                                Cameră prin organizator
                              </option>
                              <option value="recommendations_only">
                                Doar recomandări
                              </option>
                            </Picker>
                            <label className={styles.label}>
                              Sosire
                              <Input
                                type="date"
                                value={room.arrivalDate}
                                onChange={(e) =>
                                  changeRoom({ arrivalDate: e.target.value })
                                }
                              />
                            </label>
                            <label className={styles.label}>
                              Plecare
                              <Input
                                type="date"
                                value={room.departureDate}
                                onChange={(e) =>
                                  changeRoom({ departureDate: e.target.value })
                                }
                              />
                            </label>
                            <label className={styles.label}>
                              Buget maxim/noapte ({data.currency})
                              <Input
                                type="number"
                                step="0.01"
                                min="0"
                                inputMode="decimal"
                                value={room.budget}
                                onChange={(e) =>
                                  changeRoom({ budget: e.target.value })
                                }
                              />
                            </label>
                            <label className={styles.label}>
                              Preferințe cameră
                              <Input
                                maxLength={500}
                                value={room.roomPreference}
                                onChange={(e) =>
                                  changeRoom({ roomPreference: e.target.value })
                                }
                              />
                            </label>
                          </>
                        )}
                      </>
                    )}
                  </fieldset>
                );
              })}
              {companionAllowed && (
                <fieldset className={styles.person}>
                  <legend>Însoțitorul tău</legend>
                  <Checkbox
                    label="Vin cu un însoțitor"
                    checked={partner.attending}
                    onCheckedChange={(attending) =>
                      updatePartner({ attending })
                    }
                  />
                  {partner.attending && (
                    <>
                      <p className={styles.note}>
                        Însoțitorul urmează programul persoanei care îl invită.
                      </p>
                      <label className={styles.label}>
                        Prenume
                        <Input
                          required
                          maxLength={100}
                          aria-label="Prenumele însoțitorului"
                          value={partner.firstName}
                          onChange={(e) =>
                            updatePartner({ firstName: e.target.value })
                          }
                        />
                      </label>
                      <label className={styles.label}>
                        Nume
                        <Input
                          required
                          maxLength={100}
                          aria-label="Numele însoțitorului"
                          value={partner.lastName}
                          onChange={(e) =>
                            updatePartner({ lastName: e.target.value })
                          }
                        />
                      </label>
                      {menuPicker(
                        "Meniul însoțitorului",
                        partner.menu,
                        (menu) => updatePartner({ menu }),
                      )}
                    </>
                  )}
                </fieldset>
              )}
              {config.guestMessage !== false && (
                <fieldset className={styles.person}>
                  <legend>Mesaj pentru organizatori</legend>
                  {accepted.length > 0 && fields.length > 0 && (
                    <>
                      <p className={styles.note}>
                        Detaliile opționale se adaugă la mesaj.
                      </p>
                      <div className={styles.details}>
                        {fields.map((f) => {
                          const value = reply.details[f.label] ?? "";
                          const write = (v: string) =>
                            change({
                              details: { ...reply.details, [f.label]: v },
                            });
                          return f.options ? (
                            <Picker
                              data-detail=""
                              key={f.label}
                              label={f.label}
                              value={value}
                              onChange={(e) => write(e.target.value)}
                            >
                              <option value="">Alege dacă dorești</option>
                              {f.options.map((x) => (
                                <option key={x}>{x}</option>
                              ))}
                            </Picker>
                          ) : (
                            <label
                              key={f.label}
                              className={styles.label}
                              data-short={
                                (f.type === "number" && f.label.length <= 16) ||
                                undefined
                              }
                            >
                              {f.label}
                              <Input
                                data-detail=""
                                type={f.type ?? "text"}
                                value={value}
                                maxLength={150}
                                min={f.type === "number" ? 0 : undefined}
                                max={f.type === "number" ? 99999 : undefined}
                                inputMode={
                                  f.type === "number" ? "numeric" : undefined
                                }
                                onChange={(e) => write(e.target.value)}
                              />
                            </label>
                          );
                        })}
                      </div>
                    </>
                  )}
                  <Textarea
                    aria-label="Mesaj pentru organizatori"
                    rows={3}
                    maxLength={2000}
                    placeholder="Mesaj opțional"
                    value={reply.message}
                    onChange={(e) => change({ message: e.target.value })}
                  />
                </fieldset>
              )}
            </fieldset>
            {error && (
              <p className={styles.notice} role="alert">
                {error}
              </p>
            )}
            {locked && (
              <p className={styles.notice} role="alert">
                Salvarea a reușit. Reîncarcă pagina înainte de o nouă
                modificare.
              </p>
            )}
            {saved && summary.length > 0 && (
              <div role="status" className={styles.notice}>
                <strong>
                  <Check size={18} aria-hidden />
                  {preview
                    ? "Simulare finalizată. Niciun răspuns nu a fost trimis."
                    : "Răspuns salvat"}
                </strong>
                {summary.map((line, i) => (
                  <p key={i}>{line}</p>
                ))}
                {back && <a href={back}>Revino la invitație</a>}
              </div>
            )}
            {(!saved || !summary.length) && (
              <Button
                type="submit"
                className={styles.submit}
                disabled={disabled || !complete}
              >
                {saving
                  ? "Se salvează…"
                  : preview
                    ? "Simulează confirmarea"
                    : "Salvează RSVP"}
              </Button>
            )}
            {onClose && saved && (
              <Button type="button" className={styles.submit} onClick={onClose}>
                Înapoi la invitație
              </Button>
            )}
          </>
        )}
      </form>
    </div>
  );
}

export function ReplyPreview({
  snapshot,
  onComplete,
  onClose,
}: {
  snapshot: InvitationEditorSnapshot;
  onClose?: () => void;
  onComplete?: () => void;
}) {
  return (
    <ReplySheet
      key={snapshot.design.template}
      data={previewResource(snapshot)}
      onComplete={onComplete}
      snapshot={snapshot}
      onClose={onClose}
    />
  );
}

export function ReplyDialog({
  snapshot,
  onClose,
}: {
  snapshot: InvitationEditorSnapshot;
  onClose: () => void;
}) {
  const ref = React.useRef<HTMLDialogElement>(null);
  React.useEffect(() => {
    const dialog = ref.current!;
    const previousOverflow = document.body.style.overflow;
    dialog.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      dialog.close();
      document.body.style.overflow = previousOverflow;
    };
  }, []);
  return (
    <dialog
      ref={ref}
      className={styles.dialog}
      aria-label="Previzualizare RSVP"
      onCancel={onClose}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <ReplyPreview snapshot={snapshot} onClose={onClose} />
    </dialog>
  );
}
