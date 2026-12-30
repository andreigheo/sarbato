import type {
  GuestRsvpBootstrapResource,
  GuestRsvpRequest,
} from "@weddingos/contracts";
import {
  array,
  interiorSample,
  text,
  type InvitationEditorSnapshot,
} from "./editor-model";
import { replyCatalog, type Occasion, type ReplyField } from "./reply-catalog";

type Attendance =
  GuestRsvpRequest["members"][number]["events"][number]["attendance"];
export type ReplyPayload = Pick<
  GuestRsvpRequest,
  "members" | "plusOne" | "message"
>;
export type ReplyResource = Pick<
  GuestRsvpBootstrapResource,
  | "currency"
  | "household"
  | "events"
  | "rsvp"
  | "menus"
  | "allowEdits"
  | "closedMessage"
  | "deadline"
> & { rsvpConfig: Partial<GuestRsvpBootstrapResource["rsvpConfig"]> };
export type Member = {
  id: string;
  firstName?: string;
  lastName?: string;
  displayName?: string;
  isChild?: boolean;
  isPlusOne?: boolean;
  plusOneAllowed?: boolean;
  needsTransport?: boolean;
  needsAccommodation?: boolean;
  allergies?: string[];
};
type Moment = { id: string; title?: string; rsvpEnabled?: boolean };
type Menu = { id: string; name?: string; audience?: string };

// Example attendance questions only. Published events always come from the recipient.
const occasions: Record<Occasion, [label: string, ...moments: string[]]> = {
  wedding: ["Nuntă", "Cununie", "Petrecere"],
  baptism: ["Botez", "Slujbă", "Masa în familie"],
  vows: ["Întâlnire", "Participare"],
  baby: ["În familie", "Întâlnirea în familie"],
  anniversary: ["Aniversare", "Masa aniversară"],
  birthday: ["Aniversare", "Petrecere"],
  kids: ["Petrecere", "Participare la petrecere"],
  cause: ["Împreună", "Participare"],
  craft: ["Atelier", "Loc la atelier"],
  festival: ["Festival", "Participare"],
  forum: ["Înscriere", "Participare"],
  grad: ["Întâlnire", "Participare"],
  office: ["În echipă", "Întâlnirea echipei"],
  online: ["Conferință online", "Participare online"],
  picnic: ["În aer liber", "Participare"],
  remembrance: ["Comemorare", "Participare"],
  rite: ["Ceremonie", "Participare"],
  sport: ["Înscriere", "Participare"],
  stage: ["Rezervare", "Participare"],
  table: ["La masă", "Participare"],
  trip: ["Călătorie", "Participare"],
  visit: ["Vizită", "Participare"],
  work: ["Înscriere", "Participare"],
};
export function replyTheme(snapshot?: InvitationEditorSnapshot) {
  const id = snapshot?.design.template;
  const get = (type: string) =>
    snapshot?.sections.find((s) => s.visible && s.type === type)?.content;
  const hero = get("hero"),
    response = get("rsvp");
  const [occasion, ...options] = id ? replyCatalog[id] : ["vows" as const];
  const [label, ...moments] = occasions[occasion];
  const body = text(response?.body);
  // Changing the text in the editor also retires questions tied to the sample.
  const copy = id && interiorSample(id);
  const fields: ReplyField[] =
    copy && body && body === copy.rsvp?.body ? options : [];
  return {
    id,
    occasion,
    label,
    moments,
    hero,
    body,
    fields,
    title: text(response?.title) || "Confirmare RSVP",
    deadline: text(response?.deadline),
  };
}

export function availableQuestions(
  fields: ReplyField[],
  config: ReplyResource["rsvpConfig"],
) {
  if (config.guestMessage === false) return [];
  return fields.filter(
    (f) =>
      (!f.requires || config[f.requires] !== false) &&
      (config.menuSelection !== false || !f.label.startsWith("Porții")),
  );
}

// These are example options for the gallery and editor. Keep them independent
// of prose (e.g. "cameră video" is not a request for accommodation).
type Template = InvitationEditorSnapshot["design"]["template"];
const previewTransfer = new Set<Template>([
  "lemnan",
  "firma",
  "cabanaalba",
  "bunic",
  "retragere",
  "album",
  "puiet",
  "baric",
  "mesteacan",
  "berlina",
  "paunita",
  "rasarit",
  "hortensii",
  "telecabina",
  "potcoava",
  "vinoteca",
  "frivolite",
  "licurici",
  "oas",
  "strugurel",
  "cerb",
  "brancovenesc",
  "dunare",
  "sanziene",
  "saniuta",
  "hora",
  "delta",
  "stejar",
  "santorini",
  "lavanda",
  "domeniu",
  "livada",
  "cununi",
  "jubileu",
  "far",
  "riad",
  "polara",
  "amalfi",
  "perla",
]);
const previewStay = new Set<Template>([
  "burlaci",
  "teatru",
  "razboi",
  "cicoare",
  "zmeurel",
  "glob",
  "clop",
  "floaredecolt",
  "puisor",
  "motan",
  "aerostat",
  "cartepostala",
  "mure",
  "casuta",
  "brosa",
  "opinci",
  "cetate",
  "clopotel",
  "ciocarlie",
  "cerb",
  "naframa",
  "dunare",
  "leagan",
  "zestre",
  "timbre",
  "delta",
  "western",
  "cabana",
  "maramures",
  "radacini",
  "polara",
  "vie",
  "peles",
]);

const previewPrograms: Partial<Record<Template, string[]>> = {
  cununa: ["Botez", "Cununie", "Petrecere"],
  cafea: ["Degustare", "Brunch"],
  turta: ["Atelier", "Cină"],
  catalog: ["Întâlnirea la liceu", "Prânz"],
  ploaie: ["Cununie", "Cină la bistro"],
  mitzvah: ["Ceremonie", "Prânz"],
};

export function previewResource(
  snapshot: InvitationEditorSnapshot,
): ReplyResource {
  const { occasion, moments, body } = replyTheme(snapshot);
  const id = snapshot.design.template;
  const meal =
    [
      "wedding",
      "baptism",
      "anniversary",
      "table",
      "rite",
      "birthday",
      "office",
      "kids",
      "picnic",
    ].includes(occasion) ||
    ["masaindoi", "pensiune", "puiet", "safir"].includes(id);
  const transport = previewTransfer.has(id);
  const stay = previewStay.has(id);
  const menuNames =
    id === "onomastica"
      ? ["Meniu de post", "Meniu cu pește"]
      : [
          "Meniu clasic",
          /de post/i.test(body)
            ? "Meniu de post"
            : /vegan/i.test(body)
              ? "Meniu vegan"
              : /fără pește/i.test(body)
                ? "Meniu fără pește"
                : "Meniu vegetarian",
        ];
  const schedule = array(
    snapshot.sections.find((s) => s.visible && s.type === "schedule")?.content
      .items,
  );
  const labels =
    moments.length === 1
      ? moments
      : schedule
          .map((i) => text(i.title))
          .filter((t) =>
            /cunun|ceremoni|slujb|botez|petrecere|cin[aă]|prânz|masa\b|\bmasă\b/i.test(
              t,
            ),
          )
          .slice(0, 3);
  const seats = previewPrograms[id] ?? (labels.length > 1 ? labels : moments);
  return {
    currency: "RON",
    household: {
      id: "example",
      name: "Exemplu",
      members: [
        { id: "guest", displayName: "Răspunsul tău", plusOneAllowed: meal },
      ],
    },
    events: seats.map((title, i) => ({ id: String(i), title })),
    menus: meal
      ? [
          { id: "standard", name: menuNames[0] },
          { id: "vegetarian", name: menuNames[1] },
        ]
      : [],
    rsvp: {},
    deadline: null,
    allowEdits: true,
    closedMessage: "",
    rsvpConfig: {
      menuSelection: meal,
      allergyCollection: meal,
      transportQuestion: transport,
      accommodationQuestion: stay,
      plusOneQuestion: meal,
      guestMessage: true,
      perEventAttendance: true,
    },
  };
}

export function replyRules(data: ReplyResource) {
  const members = (data.household.members as Member[]).filter(
    (m) => !m.isPlusOne,
  );
  const events = (data.events as Moment[]).filter(
    (e) => e.rsvpEnabled !== false,
  );
  const config = data.rsvpConfig;
  const separate = config.perEventAttendance !== false;
  const questions = separate ? events : events.slice(0, 1);
  const enabled =
    config.attendanceEnabled !== false &&
    members.length > 0 &&
    questions.length > 0;
  const plusOne =
    config.plusOneQuestion !== false && members.some((m) => m.plusOneAllowed);
  function menus(child = false) {
    if (config.menuSelection === false) return [];
    return (data.menus as Menu[]).filter((m) =>
      child
        ? ["child", "all"].includes(m.audience?.toLowerCase() ?? "")
        : m.audience?.toLowerCase() !== "child",
    );
  }
  return {
    members,
    events,
    questions,
    config,
    separate,
    enabled,
    plusOne,
    menus,
  };
}
export function memberName(m: Member) {
  return (
    m.displayName ||
    [m.firstName, m.lastName].filter(Boolean).join(" ") ||
    "Invitat"
  );
}
export function initialReply(data: ReplyResource, fields: ReplyField[]) {
  const answers: Record<string, Attendance> = {};
  for (const r of array(data.rsvp.responses)) {
    const a = text(r.attendance).toUpperCase();
    if (a === "CONFIRMED" || a === "UNSURE" || a === "DECLINED")
      answers[String(r.guestId) + ":" + String(r.eventId)] = a;
  }
  const people = data.household.members as Member[];
  const partner = people.find((m) => m.isPlusOne);
  const selections = array(data.rsvp.selections);
  const lodging = array(data.rsvp.accommodationRequests);
  function room(id: string) {
    const saved = lodging.find(
      (r) => r.guestId === id && r.requested !== false,
    );
    return {
      eventId: text(saved?.eventId),
      arrivalDate: text(saved?.arrivalDate),
      departureDate: text(saved?.departureDate),
      roomPreference: text(saved?.roomPreference),
      bookingMode:
        saved?.bookingMode === "recommendations_only"
          ? ("recommendations_only" as const)
          : ("organizer_managed" as const),
      budget:
        typeof saved?.budgetMaxMinor === "number"
          ? String(saved.budgetMaxMinor / 100)
          : "",
    };
  }
  const options = Object.fromEntries(
    people.map((m) => [
      m.id,
      {
        menu: text(selections.find((s) => s.guestId === m.id)?.menuId),
        transport: !!m.needsTransport,
        stay: !!m.needsAccommodation,
        room: room(m.id),
        allergies: (m.allergies ?? []).join(", "),
        access: "",
      },
    ]),
  );
  const details: Record<string, string> = {};
  let message = text(data.rsvp.message);
  // Only separate an intact, labelled suffix produced by this form. Never
  // strip unknown questions or a guest's ordinary free-form message.
  const parts = message.split("\n");
  for (const f of [...fields].reverse()) {
    const line = parts.at(-1) ?? "",
      prefix = "• " + f.label + " — ";
    if (!line.startsWith(prefix)) continue;
    const value = line.slice(prefix.length);
    if (
      !value ||
      value.length > 150 ||
      (f.options && !f.options.includes(value))
    )
      continue;
    details[f.label] = value;
    parts.pop();
  }
  if (Object.keys(details).length) message = parts.join("\n");
  return {
    answers,
    options,
    message,
    details,
    partner: {
      attending: !!partner,
      firstName: partner?.firstName ?? "",
      lastName: partner?.lastName ?? "",
      menu: partner ? options[partner.id].menu : "",
    },
  };
}
export type Reply = ReturnType<typeof initialReply>;
export function replyStatus(data: ReplyResource, reply: Reply) {
  const rules = replyRules(data);
  const { members, events, separate, questions } = rules;
  const value = (id: string, event: string) => reply.answers[id + ":" + event];
  const attending = (id: string) =>
    events.some((e) => value(id, e.id) === "CONFIRMED");
  const answer = (id: string, event: string) => {
    const current = value(id, event);
    return separate || events.every((e) => value(id, e.id) === current)
      ? current
      : "";
  };
  const total = members.length * questions.length;
  const count = members.reduce(
    (n, m) => n + questions.filter((e) => !!answer(m.id, e.id)).length,
    0,
  );
  const accepted = members.filter((m) => attending(m.id));
  const primary = members.find((m) => m.plusOneAllowed);
  return {
    ...rules,
    companionAllowed: rules.plusOne && !!primary && attending(primary.id),
    answer,
    attending,
    accepted,
    total,
    count,
    complete: rules.enabled && total === count,
  };
}
export function setAnswer(
  data: ReplyResource,
  reply: Reply,
  id: string,
  event: string,
  choice: string,
): Reply {
  const { events, separate } = replyRules(data);
  const answers = { ...reply.answers };
  for (const item of events) {
    if (separate && item.id !== event) continue;
    const key = id + ":" + item.id;
    if (choice === "CONFIRMED" || choice === "DECLINED" || choice === "UNSURE")
      answers[key] = choice;
    else delete answers[key];
  }
  return { ...reply, answers };
}
export function stayEvent(reply: Reply, id: string, events: Moment[]) {
  const saved = reply.options[id].room.eventId;
  const confirmed = events.filter(
    (e) => reply.answers[id + ":" + e.id] === "CONFIRMED",
  );
  return confirmed.find((e) => e.id === saved)?.id ?? confirmed[0]?.id ?? "";
}
export function composeReply(
  data: ReplyResource,
  reply: Reply,
  fields: ReplyField[],
): ReplyPayload {
  const {
    config,
    members,
    events,
    attending,
    accepted,
    plusOne,
    companionAllowed,
  } = replyStatus(data, reply);
  const partner = reply.partner;
  const additions = accepted.length
    ? fields.flatMap((f) => {
        const value = reply.details[f.label]?.trim();
        return value ? ["• " + f.label + " — " + value] : [];
      })
    : [];
  const message = [reply.message, ...additions].filter(Boolean).join("\n");
  return {
    members: members.map(({ id }) => {
      const item = reply.options[id],
        yes = attending(id);
      return {
        guestId: id,
        events: events.map((e) => ({
          eventId: e.id,
          attendance: reply.answers[id + ":" + e.id],
        })),
        ...(config.menuSelection !== false && yes && item.menu
          ? { menuId: item.menu }
          : {}),
        ...(config.allergyCollection !== false
          ? {
              allergies: item.allergies
                .split(",")
                .map((a) => a.trim())
                .filter(Boolean),
            }
          : {}),
        ...(config.accessibilityCollection !== false &&
        yes &&
        item.access.trim()
          ? { accessibilityNotes: item.access.trim() }
          : {}),
        ...(config.transportQuestion !== false
          ? { needsTransport: yes && item.transport }
          : {}),
        ...(config.accommodationQuestion !== false
          ? {
              needsAccommodation: yes && item.stay,
              accommodationRequests:
                yes && item.stay
                  ? [
                      {
                        eventId: stayEvent(reply, id, events),
                        requested: true,
                        arrivalDate: item.room.arrivalDate || null,
                        departureDate: item.room.departureDate || null,
                        roomPreference: item.room.roomPreference.trim() || null,
                        bookingMode: item.room.bookingMode,
                        budgetMaxMinor: item.room.budget
                          ? Math.round(Number(item.room.budget) * 100)
                          : null,
                        currency: data.currency,
                      },
                    ]
                  : [],
            }
          : {}),
      };
    }),
    ...(plusOne
      ? {
          plusOne:
            companionAllowed && partner.attending
              ? {
                  attending: true,
                  firstName: partner.firstName.trim(),
                  lastName: partner.lastName.trim(),
                  ...(config.menuSelection !== false && partner.menu
                    ? { menuId: partner.menu }
                    : {}),
                }
              : { attending: false },
        }
      : {}),
    ...(config.guestMessage !== false ? { message } : {}),
  };
}
