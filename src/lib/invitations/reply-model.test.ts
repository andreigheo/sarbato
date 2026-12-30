import { expect, it } from "vitest";
import {
  applyInvitationTemplate,
  applyScene,
  createInitialSnapshot,
  invitationTemplates,
  serializeSnapshot,
  snapshotFromPersisted,
} from "./editor-model";
import { replyCatalog } from "./reply-catalog";
import {
  availableQuestions,
  composeReply,
  initialReply,
  previewResource,
  replyStatus,
  replyRules,
  replyTheme,
  setAnswer,
} from "./reply-model";

it("matches every published template, keeps its details editable and respects declines", () => {
  expect(Object.keys(replyCatalog).sort()).toEqual(
    invitationTemplates.map((x) => x.id).sort(),
  );
  for (const { id, design } of invitationTemplates) {
    const original = applyInvitationTemplate(createInitialSnapshot(), design);
    const stored = serializeSnapshot(original);
    const snapshot = snapshotFromPersisted(
      stored.document.sections,
      stored.settings,
    );
    const theme = replyTheme(snapshot);
    const { fields } = theme;
    expect(theme.id, id).toBe(id);
    expect(fields, id).toHaveLength(replyCatalog[id].length - 1);
    const data = previewResource(snapshot);
    let reply = initialReply(data, fields);
    const state = replyStatus(data, reply);
    expect(state.enabled, id).toBe(true);
    expect(state.complete, id).toBe(false);
    for (const q of state.questions)
      reply = setAnswer(data, reply, "guest", q.id, "CONFIRMED");
    expect(replyStatus(data, reply).complete, id).toBe(true);
    reply.message = "Mulțumesc!\nPe curând.";
    for (const f of fields)
      reply.details[f.label] =
        f.options?.[0] ??
        (f.type === "number"
          ? "3"
          : f.type === "email"
            ? "test@example.org"
            : "Detaliu");
    const payload = composeReply(data, reply, fields);
    const read = initialReply(
      { ...data, rsvp: { message: payload.message } },
      fields,
    );
    expect(read.message, id).toBe(reply.message);
    expect(read.details, id).toEqual(reply.details);
    for (const q of state.questions)
      reply = setAnswer(data, reply, "guest", q.id, "DECLINED");
    expect(composeReply(data, reply, fields).message, id).toEqual(
      reply.message,
    );
  }
});

it("respects a single answer across events, privacy settings and active guests", () => {
  const snapshot = applyScene(createInitialSnapshot(), "schi");
  const data = previewResource(snapshot);
  data.household.members = [
    { id: "g", plusOneAllowed: true },
    { id: "friend", isPlusOne: true },
  ];
  data.events = [
    { id: "first" },
    { id: "second" },
    { id: "off", rsvpEnabled: false },
  ];
  data.rsvpConfig = {
    perEventAttendance: false,
    menuSelection: false,
    allergyCollection: false,
    plusOneQuestion: false,
    transportQuestion: false,
    accommodationQuestion: false,
    guestMessage: false,
  };
  data.rsvp = {
    responses: [
      { guestId: "g", eventId: "first", attendance: "confirmed" },
      { guestId: "g", eventId: "second", attendance: "declined" },
    ],
  };
  const fields = replyTheme(snapshot).fields;
  let reply = initialReply(data, fields);
  expect(replyStatus(data, reply).complete).toBe(false);
  reply = setAnswer(data, reply, "g", "first", "UNSURE");
  reply.message = "Netrimis";
  reply.options.g.allergies = "Netrimis";
  expect(composeReply(data, reply, fields)).toEqual({
    members: [
      {
        guestId: "g",
        events: [
          { eventId: "first", attendance: "UNSURE" },
          { eventId: "second", attendance: "UNSURE" },
        ],
      },
    ],
  });
  data.rsvpConfig.attendanceEnabled = false;
  expect(replyStatus(data, reply).complete).toBe(false);
});
it("does not inject default questions over a host's own text", () => {
  const draft = applyScene(createInitialSnapshot(), "bistro");
  expect(replyTheme(draft).fields[0].options).toEqual(["12:00", "14:00"]);
  draft.sections[5].content.body = "Am schimbat programul.";
  expect(replyTheme(draft).fields).toEqual([]);
  const data = previewResource(draft);
  data.rsvp.message = "Text liber\n• Alt detaliu — 5";
  expect(initialReply(data, []).message).toBe(data.rsvp.message);
});
it("keeps menu, transport, companion and allergy fields out of the free text", () => {
  const snapshot = applyScene(createInitialSnapshot(), "doistele");
  const data = previewResource(snapshot);
  data.rsvpConfig.transportQuestion = true;
  data.menus = [
    { id: "adult", audience: "adult" },
    { id: "all", audience: "all" },
    { id: "child", audience: "child" },
  ];
  let reply = initialReply(data, []);
  const state = replyStatus(data, reply);
  expect(state.menus(true).map((m) => m.id)).toEqual(["all", "child"]);
  expect(state.menus().map((m) => m.id)).toEqual(["adult", "all"]);
  for (const event of state.events)
    reply = setAnswer(data, reply, "guest", event.id, "CONFIRMED");
  reply.partner = {
    firstName: " Ana ",
    lastName: " Pop ",
    menu: "adult",
    attending: true,
  };
  reply.options.guest = {
    ...reply.options.guest,
    access: "",
    allergies: "lapte, ouă",
    transport: true,
    menu: "all",
    stay: false,
  };
  const result = composeReply(data, reply, []);
  expect(result.message).toBe("");
  expect(result.plusOne).toEqual({
    attending: true,
    firstName: "Ana",
    lastName: "Pop",
    menuId: "adult",
  });
  expect(result.members[0]).toMatchObject({
    allergies: ["lapte", "ouă"],
    needsTransport: true,
    menuId: "all",
  });
});

it("removes a companion and private logistics when the inviting guest declines", () => {
  const snapshot = applyScene(createInitialSnapshot(), "doistele");
  const data = previewResource(snapshot);
  const fields = replyTheme(snapshot).fields;
  expect(
    availableQuestions(fields, { childrenConfirmation: false }).map(
      (f) => f.label,
    ),
  ).toEqual(["Adulți"]);
  expect(availableQuestions(fields, { guestMessage: false })).toEqual([]);
  let reply = initialReply(data, fields);
  reply.partner.attending = true;
  reply.options.guest.access = "Am nevoie de acces fără trepte.";
  for (const event of replyStatus(data, reply).events)
    reply = setAnswer(data, reply, "guest", event.id, "CONFIRMED");
  expect(composeReply(data, reply, fields).members[0].accessibilityNotes).toBe(
    reply.options.guest.access,
  );
  data.rsvpConfig.accessibilityCollection = false;
  expect(composeReply(data, reply, fields).members[0]).not.toHaveProperty(
    "accessibilityNotes",
  );
  data.rsvpConfig.accessibilityCollection = true;
  for (const event of replyStatus(data, reply).events)
    reply = setAnswer(data, reply, "guest", event.id, "DECLINED");
  const payload = composeReply(data, reply, fields);
  expect(payload.plusOne).toEqual({ attending: false });
  expect(payload.members[0]).not.toHaveProperty("accessibilityNotes");
});

it("keeps equipment and professional labels independent of example lodging and catering", () => {
  for (const id of ["mobila", "presa", "ecuson", "afaceri"] as const) {
    const data = previewResource(applyScene(createInitialSnapshot(), id));
    expect(data.rsvpConfig.accommodationQuestion, id).toBe(false);
    expect(data.menus, id).toEqual([]);
  }
  expect(
    previewResource(applyScene(createInitialSnapshot(), "polara")).rsvpConfig,
  ).toMatchObject({ accommodationQuestion: true, transportQuestion: true });
});

it("keeps the production accommodation request tied to a confirmed event", () => {
  const data = previewResource(applyScene(createInitialSnapshot(), "polara"));
  const [first, second] = replyRules(data).events;
  const request = {
    requested: true,
    guestId: "guest",
    eventId: second.id,
    bookingMode: "recommendations_only",
    arrivalDate: "2027-01-05",
    departureDate: "2027-01-07",
    budgetMaxMinor: 22550,
    roomPreference: "Liniște",
    currency: "RON",
  };
  data.rsvp.accommodationRequests = [request];
  data.household.members[0].needsAccommodation = true;
  let reply = initialReply(data, []);
  for (const e of [first, second])
    reply = setAnswer(data, reply, "guest", e.id, "CONFIRMED");
  const requests = () =>
    composeReply(data, reply, []).members[0].accommodationRequests;
  const { guestId, ...saved } = request;
  expect(requests()).toEqual([saved]);
  reply = setAnswer(data, reply, guestId, second.id, "DECLINED");
  expect(requests()).toEqual([{ ...saved, eventId: first.id }]);
  reply = setAnswer(data, reply, guestId, first.id, "DECLINED");
  expect(requests()).toEqual([]);
  data.rsvpConfig.accommodationQuestion = false;
  expect(requests()).toBeUndefined();
});
