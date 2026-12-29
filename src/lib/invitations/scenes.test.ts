import { eventTypeSchema } from "@weddingos/contracts";
import { existsSync } from "node:fs";
import { expect, it } from "vitest";
import {
  contrastRatio,
  invitationExperienceFromResource,
} from "@/components/invitations/invitation-experience";
import {
  applyScene,
  updateInvitationSection,
  createInitialSnapshot,
  serializeSnapshot,
  snapshotFromPersisted,
} from "./editor-model";
import { scenes, sceneIds } from "./scenes";

it("distinguishes scene names even when users omit diacritics", () => {
  const names = sceneIds.map((id) =>
    scenes[id].name.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim(),
  );
  expect(new Set(names).size).toBe(names.length);
});

it("keeps body text readable before the paper illustration loads", () => {
  for (const id of sceneIds) {
    const { text, surface } = scenes[id];
    expect(contrastRatio(text, surface), id).toBeGreaterThanOrEqual(4.5);
  }
});

it.each(sceneIds)("round-trips the %s scene and guest cover", (id) => {
  const draft = applyScene(createInitialSnapshot(), id);
  const saved = serializeSnapshot(draft);
  const loaded = snapshotFromPersisted(saved.document.sections, saved.settings);
  expect(loaded.design.template).toBe(id);
  expect(loaded.sections[0].content.names).toBe(scenes[id].names);
  expect(invitationExperienceFromResource(saved, "Familia Pop")).toMatchObject({
    enabled: true,
    scene: id,
    headline: scenes[id].names,
    recipientLabel: "Pentru Familia Pop",
    openLabel: scenes[id].action,
  });
  loaded.experience.style = "split_panels";
  expect(
    invitationExperienceFromResource(serializeSnapshot(loaded)).scene,
  ).toBeUndefined();
});

it("preserves personal copy, uploaded photos, visibility and program across scenes", () => {
  const draft = createInitialSnapshot();
  const hero = draft.sections[0];
  Object.assign(hero.content, {
    names: "Elena",
    date: "25 mai",
    hour: "12:15",
    mediaId: "photo",
    title: "Te așteptăm",
    openLabel: "Vezi surpriza",
  });
  const schedule = draft.sections.find((s) => s.type === "schedule")!;
  schedule.content.items = [{ time: "12:15", title: "Primirea invitaților" }];
  const changed = applyScene(applyScene(draft, "herbar"), "luna");
  expect(changed.sections[0].content).toMatchObject({
    names: "Elena",
    date: "25 mai",
    hour: "12:15",
    mediaId: "photo",
    title: "Te așteptăm",
    openLabel: "Vezi surpriza",
  });
  expect(changed.sections.find((s) => s.type === "schedule")).toEqual(schedule);
  expect(
    changed.sections.find((s) => s.type === "countdown")?.content.title,
  ).toBe("Până în ziua botezului");
  changed.sections[0].visible = false;
  expect(
    invitationExperienceFromResource(serializeSnapshot(changed)).headline,
  ).toBe("");
});

it("covers every supported event type with local artwork", () => {
  expect(new Set(sceneIds.map((id) => scenes[id].event))).toEqual(
    new Set(eventTypeSchema.options),
  );
  for (const id of sceneIds)
    for (const n of [0, 1, 2, "preview"])
      expect(existsSync(`public/invitation-art/${id}-${n}.webp`)).toBe(true);
});

it("keeps a custom palette and the opening settings when the current template is picked again", () => {
  const draft = applyScene(createInitialSnapshot(), "timp");
  draft.design.accent = "#342165";
  draft.experience.enabled = false;
  expect(applyScene(draft, "timp")).toEqual(draft);
});

it("adapts untouched examples after storage without touching edited rows or their order", () => {
  const draft = applyScene(createInitialSnapshot(), "prisma");
  expect(draft.sections[0].content.venue).toBe("Hala Laminor, București");
  const schedule = draft.sections.find((s) => s.type === "schedule")!;
  schedule.content.items = (
    schedule.content.items as Record<string, unknown>[]
  ).map(({ time, title, detail }) => ({ detail, title, time }));
  const faq = draft.sections.find((s) => s.type === "faq")!;
  faq.content.items = [{ question: "Cum ajung?", answer: "Cu trenul." }];
  const next = applyScene(draft, "solar");
  expect(
    next.sections.find((s) => s.type === "schedule")?.content.items,
  ).toMatchObject([
    { title: "Deschiderea porților" },
    { title: "Ateliere în poiană" },
    { title: "Concerte pe scena mare" },
  ]);
  expect(next.sections.find((s) => s.type === "faq")).toEqual(faq);
  expect(
    next.sections.find((s) => s.type === "dress_code")?.content.title,
  ).toBe("Pentru o zi în aer liber");
});

it.each(sceneIds.filter((id) => id !== "herbar"))(
  "adapts the wedding examples for %s",
  (id) => {
    const draft = applyScene(createInitialSnapshot(), id);
    const copy = JSON.stringify(draft.sections);
    for (const sample of [
      "Garden formal",
      "Ne căsătorim",
      "Ne-am cunoscut",
      "Până spunem",
      "parcarea locației este gratuită",
    ])
      expect(copy).not.toContain(sample);
  },
);

it("remembers a deliberately retyped sample after saving and switching scenes", () => {
  const draft = applyScene(createInitialSnapshot(), "luna");
  for (const names of ["Luc", scenes.luna.names]) {
    const hero = draft.sections[0];
    draft.sections[0] = updateInvitationSection(hero, { content: { ...hero.content, names } });
  }
  draft.experience.enabled = false;
  draft.experience.durationMs = 1800;
  const saved = serializeSnapshot(draft);
  const loaded = snapshotFromPersisted(saved.document.sections, saved.settings);
  const changed = applyScene(loaded, "confetti");
  expect(changed.sections[0].content.names).toBe(scenes.luna.names);
  expect(changed.sections[0].content.eyebrow).toBe(scenes.confetti.eyebrow);
  expect(changed.experience).toMatchObject({ enabled: false, durationMs: 1800 });
});

it("uses the scene palette for mail without carrying example initials or overwriting custom settings", () => {
  const draft = applyScene(createInitialSnapshot(), "herbar");
  expect(serializeSnapshot(draft).settings.experience).toMatchObject({
    monogram: null,
    panelColor: scenes.herbar.background,
    accentColor: scenes.herbar.foil,
  });
  const overrides = { monogram: "Noi", panelColor: "#215331", accentColor: "#BEEEEE" };
  Object.assign(draft.experience, overrides);
  expect(applyScene(draft, "luna").experience).toMatchObject(overrides);
});

it("adapts sample dress colours without changing a host's palette", () => {
  const draft = applyScene(createInitialSnapshot(), "confetti");
  const dress = draft.sections.findIndex((s) => s.type === "dress_code");
  expect(draft.sections[dress].content.colors).toContain("#D92640");

  const pastel = applyScene(draft, "luna");
  const section = pastel.sections[dress];
  expect(section.content.colors).toContain("#ADC9CC");
  const colors = ["#771441", "#CCDDFF"];
  pastel.sections[dress] = updateInvitationSection(section, {
    content: { ...section.content, colors },
  });

  const saved = serializeSnapshot(pastel);
  const loaded = snapshotFromPersisted(saved.document.sections, saved.settings);
  expect(applyScene(loaded, "timp").sections[dress].content.colors).toEqual(colors);
});

it("keeps the New Year's Eve cover and timer in sync only for untouched samples", () => {
  const example = applyScene(createInitialSnapshot(), "disco");
  expect(example.sections[0].content.date).toBe("31 decembrie 2027");
  expect(example.sections[2].content.date).toBe("2027-12-31T20:00");
  const workshop = applyScene(example, "atelier");
  expect(workshop.sections[0].content.date).toBe("12 septembrie 2027");
  expect(workshop.sections[2].content.date).toBe("2027-09-12T10:00");

  for (const section of [0, 2]) {
    const site = createInitialSnapshot();
    site.sections[section].content.personalFields = ["date"];
    const draft = applyScene(site, "disco");
    expect(draft.sections[0].content.date).toBe(site.sections[0].content.date);
    expect(draft.sections[2].content.date).toBe(site.sections[2].content.date);
  }
});

it("keeps the winter date and first session together without resetting host edits", () => {
  const winter = applyScene(createInitialSnapshot(), "polara");
  expect(winter.sections[0].content.date).toBe("18 decembrie 2027");
  expect(winter.sections[2].content.date).toBe("2027-12-18T15:30");
  const dinner = applyScene(winter, "cina");
  expect(dinner.sections[2].content.date).toBe("2027-09-12T19:00");
  const menu = dinner.sections[3];
  expect(menu.content.title).toBe("Meniul de degustare");
  expect(menu.content.items).toHaveLength(5);
  dinner.sections[3] = updateInvitationSection(menu, {
    content: { ...menu.content, title: "Meniul nostru" },
  });
  dinner.sections[0].content.date = "8 ianuarie 2028";
  dinner.sections[2].content.date = "2028-01-08T17:00";
  const changed = applyScene(dinner, "polara");
  expect(changed.sections[0].content.date).toBe("8 ianuarie 2028");
  expect(changed.sections[2].content.date).toBe("2028-01-08T17:00");
  expect(changed.sections[3].content.title).toBe("Meniul nostru");
});

it("retimes the Halloween example without replacing a personal date", () => {
  const party = applyScene(createInitialSnapshot(), "dovleac");
  expect(party.sections[0].content.date).toBe("31 octombrie 2027");
  expect(party.sections[2].content.date).toBe("2027-10-31T19:00");
  expect(party.sections[5].content.deadline).toBe("24 octombrie 2027");
  const wedding = applyScene(party, "far");
  expect(wedding.sections[5].content.deadline).toBe("12 august 2027");
  wedding.sections[5] = updateInvitationSection(wedding.sections[5], {
    content: { ...wedding.sections[5].content, deadline: "9 august 2027" },
  });
  expect(applyScene(wedding, "brunch").sections[5].content.deadline).toBe("9 august 2027");
  expect(wedding.sections[2].content.date).toBe("2027-09-12T16:00");
  wedding.sections[0].content.date = "28 octombrie 2028";
  wedding.sections[2].content.date = "2028-10-28T17:00";
  const custom = applyScene(wedding, "dovleac");
  expect(custom.sections[0].content.date).toBe("28 octombrie 2028");
  expect(custom.sections[2].content.date).toBe("2028-10-28T17:00");
});

it("keeps a couple's custom names, programme and RSVP deadline when changing stationery", () => {
  const civil = applyScene(createInitialSnapshot(), "voal");
  expect(civil.sections[2].content.date).toBe("2027-09-12T11:00");
  const saved = serializeSnapshot(civil);
  const draft = snapshotFromPersisted(saved.document.sections, saved.settings);
  for (const [index, fields] of [
    [0, { names: "Maria & Constantin" }],
    [3, { title: "Duminică la primărie" }],
    [5, { deadline: "9 august 2027" }],
  ] as const) {
    const section = draft.sections[index];
    draft.sections[index] = updateInvitationSection(section, {
      content: { ...section.content, ...fields },
    });
  }
  const changed = applyScene(draft, "domeniu");
  expect(changed.sections[0].content.names).toBe("Maria & Constantin");
  expect(changed.sections[2].content.date).toBe("2027-09-12T16:00");
  expect(changed.sections[3].content.title).toBe("Duminică la primărie");
  expect(changed.sections[5].content.deadline).toBe("9 august 2027");
});

it("matches seasonal and weekday dates to each programme, keeping the host's deadline", () => {
  const civil = applyScene(createInitialSnapshot(), "ploaie");
  expect(civil.sections[2].content.date).toBe("2027-09-11T11:15");
  const lavender = applyScene(civil, "lavanda");
  expect(lavender.sections[0].content.date).toBe("3 iulie 2027");
  expect(lavender.sections[5].content.deadline).toBe("3 iunie 2027");
  const saved = serializeSnapshot(lavender);
  const graduation = applyScene(snapshotFromPersisted(saved.document.sections, saved.settings), "lauri");
  expect(graduation.sections[2].content.date).toBe("2027-06-25T09:00");
  graduation.sections[5].content.deadline = "1 iunie 2027";
  const forum = applyScene(graduation, "forum");
  expect(forum.sections[5].content.deadline).toBe("1 iunie 2027");
  expect(forum.sections[2].content.date).toBe("2027-09-23T08:30");
});

it("updates the sample date, first session and reply deadline together across the new invitations", () => {
  let draft = createInitialSnapshot();
  for (const [id, date, start, deadline] of [
    ["origami", "22 mai 2027", "2027-05-22T16:00", "22 aprilie 2027"],
    ["zmeu", "6 iunie 2027", "2027-06-06T10:30", "23 mai 2027"],
    ["santorini", "4 septembrie 2027", "2027-09-04T16:30", "1 iulie 2027"],
    ["linogravura", "18 septembrie 2027", "2027-09-18T08:00", "4 septembrie 2027"],
    ["tipar", "26 martie 2027", "2027-03-26T18:00", "19 martie 2027"],
    ["circuit", "17 aprilie 2027", "2027-04-17T09:00", "7 aprilie 2027"],
    ["lotus", "16 mai 2027", "2027-05-16T09:30", "2 mai 2027"],
    ["carnaval", "13 noiembrie 2027", "2027-11-13T18:00", "30 octombrie 2027"],
    ["role", "21 august 2027", "2027-08-21T18:00", "7 august 2027"],
    ["vulpe", "4 iulie 2027", "2027-07-04T11:30", "13 iunie 2027"],
    ["cheie", "8 mai 2027", "2027-05-08T17:00", "1 mai 2027"],
    ["busola", "30 iunie 2027", "2027-06-30T13:00", "15 iunie 2027"],
    ["martisor", "27 februarie 2027", "2027-02-27T10:00", "20 februarie 2027"],
    ["turta", "16 decembrie 2027", "2027-12-16T17:30", "2 decembrie 2027"],
    ["labute", "23 mai 2027", "2027-05-23T10:00", "16 mai 2027"],
    ["regata", "10 iulie 2027", "2027-07-10T08:30", "26 iunie 2027"],
    ["moda", "10 septembrie 2027", "2027-09-10T18:30", "27 august 2027"],
    ["abis", "15 octombrie 2027", "2027-10-15T09:00", "1 octombrie 2027"],
    ["ramen", "28 august 2027", "2027-08-28T16:00", "21 august 2027"],
    ["karaoke", "6 noiembrie 2027", "2027-11-06T19:00", "30 octombrie 2027"],
    ["cabana", "20 februarie 2027", "2027-02-20T14:00", "15 ianuarie 2027"],
    ["rodie", "4 septembrie 2027", "2027-09-04T17:30", "4 august 2027"],
    ["miel", "30 mai 2027", "2027-05-30T11:00", "9 mai 2027"],
    ["santier", "5 iunie 2027", "2027-06-05T10:00", "29 mai 2027"],
    ["balet", "18 iunie 2027", "2027-06-18T17:30", "4 iunie 2027"],
    ["radacini", "15 august 2027", "2027-08-15T11:00", "1 august 2027"],
    ["nasi", "24 aprilie 2027", "2027-04-24T18:00", "17 aprilie 2027"],
    ["piscina", "24 iulie 2027", "2027-07-24T14:00", "17 iulie 2027"],
    ["pedale", "26 iunie 2027", "2027-06-26T08:00", "19 iunie 2027"],
    ["lut", "2 octombrie 2027", "2027-10-02T10:00", "25 septembrie 2027"],
    ["mot", "22 mai 2027", "2027-05-22T15:00", "10 mai 2027"],
    ["sakura", "17 aprilie 2027", "2027-04-17T10:00", "10 aprilie 2027"],
    ["carte", "14 octombrie 2027", "2027-10-14T18:00", "7 octombrie 2027"],
    ["stejar", "20 martie 2027", "2027-03-20T08:30", "13 martie 2027"],
    ["aur", "11 septembrie 2027", "2027-09-11T16:00", "15 august 2027"],
    ["robot", "12 iunie 2027", "2027-06-12T10:00", "5 iunie 2027"],
    ["struguri", "25 septembrie 2027", "2027-09-25T09:00", "18 septembrie 2027"],
    ["tango", "6 noiembrie 2027", "2027-11-06T19:00", "30 octombrie 2027"],
    ["stea", "11 decembrie 2027", "2027-12-11T16:00", "1 decembrie 2027"],
    ["miere", "15 mai 2027", "2027-05-15T10:00", "8 mai 2027"],
    ["delta", "19 iunie 2027", "2027-06-19T14:00", "10 mai 2027"],
    ["gemeni", "21 martie 2027", "2027-03-21T14:00", "7 martie 2027"],
    ["gradinita", "17 iunie 2027", "2027-06-17T16:30", "10 iunie 2027"],
    ["pian", "18 noiembrie 2027", "2027-11-18T18:30", "11 noiembrie 2027"],
    ["detectiv", "28 octombrie 2027", "2027-10-28T18:00", "18 octombrie 2027"],
    ["tenis", "10 iulie 2027", "2027-07-10T08:30", "1 iulie 2027"],
    ["western", "29 mai 2027", "2027-05-29T15:00", "1 mai 2027"],
    ["tabara", "7 august 2027", "2027-08-07T14:00", "15 iulie 2027"],
    ["zmeie", "8 mai 2027", "2027-05-08T10:00", "30 aprilie 2027"],
    ["brutar", "10 aprilie 2027", "2027-04-10T08:00", "3 aprilie 2027"],
    ["paste", "2 mai 2027", "2027-05-02T12:00", "20 aprilie 2027"],
    ["patine", "30 ianuarie 2027", "2027-01-30T17:00", "20 ianuarie 2027"],
    ["laborator", "13 martie 2027", "2027-03-13T10:00", "5 martie 2027"],
    ["hipic", "18 septembrie 2027", "2027-09-18T09:30", "8 septembrie 2027"],
    ["florarie", "22 mai 2027", "2027-05-22T10:00", "15 mai 2027"],
    ["bowling", "15 aprilie 2027", "2027-04-15T18:00", "8 aprilie 2027"],
    ["submarin", "5 iunie 2027", "2027-06-05T15:00", "27 mai 2027"],
    ["caseta", "21 august 2027", "2027-08-21T19:00", "7 august 2027"],
    ["rulota", "25 iunie 2027", "2027-06-25T17:00", "15 iunie 2027"],
    ["cacao", "13 februarie 2027", "2027-02-13T16:00", "6 februarie 2027"],
    ["cristal15", "12 iunie 2027", "2027-06-12T17:00", "15 mai 2027"],
    ["timbre", "4 septembrie 2027", "2027-09-04T15:00", "1 martie 2027"],
    ["safari", "16 mai 2027", "2027-05-16T15:00", "9 mai 2027"],
    ["opera", "1 octombrie 2027", "2027-10-01T18:00", "15 septembrie 2027"],
    ["baschet", "26 iunie 2027", "2027-06-26T09:00", "12 iunie 2027"],
    ["inghetata", "22 mai 2027", "2027-05-22T11:00", "15 mai 2027"],
    ["domino", "20 februarie 2027", "2027-02-20T18:00", "14 februarie 2027"],
    ["scoala", "6 septembrie 2027", "2027-09-06T09:00", "30 august 2027"],
    ["angrenaj", "15 octombrie 2027", "2027-10-15T16:00", "1 octombrie 2027"],
    ["lumini", "28 august 2027", "2027-08-28T19:30", "20 august 2027"],
    ["rubin40", "17 iulie 2027", "2027-07-17T17:00", "15 iunie 2027"],
    ["pinata", "5 iunie 2027", "2027-06-05T15:00", "27 mai 2027"],
    ["cafea", "17 aprilie 2027", "2027-04-17T08:30", "10 aprilie 2027"],
    ["pescuit", "12 iunie 2027", "2027-06-12T06:00", "31 mai 2027"],
    ["ferma", "30 mai 2027", "2027-05-30T10:00", "20 mai 2027"],
    ["capsula", "9 octombrie 2027", "2027-10-09T17:30", "1 octombrie 2027"],
    ["pictura", "29 mai 2027", "2027-05-29T09:00", "22 mai 2027"],
    ["motocicleta", "15 mai 2027", "2027-05-15T09:00", "5 mai 2027"],
    ["sushi", "14 februarie 2027", "2027-02-14T17:00", "6 februarie 2027"],
    ["croaziera", "21 august 2027", "2027-08-21T17:30", "1 august 2027"],
    ["altita", "22 mai 2027", "2027-05-22T12:00", "8 mai 2027"],
    ["leagan", "5 iunie 2027", "2027-06-05T11:30", "20 mai 2027"],
    ["busuioc", "10 iulie 2027", "2027-07-10T10:45", "26 iunie 2027"],
    ["zestre", "21 august 2027", "2027-08-21T13:00", "1 august 2027"],
    ["ulcior", "29 mai 2027", "2027-05-29T12:30", "15 mai 2027"],
    ["randunica", "10 aprilie 2027", "2027-04-10T11:00", "27 martie 2027"],
    ["hora", "11 septembrie 2027", "2027-09-11T15:00", "10 august 2027"],
    ["spice", "17 iulie 2027", "2027-07-17T16:00", "17 iunie 2027"],
    ["suvita", "4 septembrie 2027", "2027-09-04T15:00", "21 august 2027"],
    ["cununa", "18 septembrie 2027", "2027-09-18T14:00", "18 august 2027"],
    ["colac", "10 iulie 2027", "2027-07-10T14:00", "10 iunie 2027"],
    ["brancovenesc", "4 septembrie 2027", "2027-09-04T15:30", "4 august 2027"],
    ["naframa", "18 septembrie 2027", "2027-09-18T14:30", "18 august 2027"],
    ["lautari", "2 octombrie 2027", "2027-10-02T16:00", "2 septembrie 2027"],
    ["dunare", "12 iunie 2027", "2027-06-12T12:00", "12 mai 2027"],
    ["ursitoare", "9 octombrie 2027", "2027-10-09T13:00", "25 septembrie 2027"],
    ["calut", "22 mai 2027", "2027-05-22T11:00", "8 mai 2027"],
    ["sanziene", "26 iunie 2027", "2027-06-26T12:00", "12 iunie 2027"],
    ["saniuta", "16 ianuarie 2027", "2027-01-16T11:30", "5 ianuarie 2027"],
    ["scalda", "29 mai 2027", "2027-05-29T12:00", "15 mai 2027"],
    ["plosca", "17 iulie 2027", "2027-07-17T13:30", "17 iunie 2027"],
    ["targu", "22 mai 2027", "2027-05-22T11:30", "8 mai 2027"],
    ["cetate", "11 septembrie 2027", "2027-09-11T14:30", "11 august 2027"],
    ["batic", "2 octombrie 2027", "2027-10-02T11:00", "2 septembrie 2027"],
    ["salcam", "29 mai 2027", "2027-05-29T16:00", "1 mai 2027"],
    ["trusou", "15 mai 2027", "2027-05-15T11:00", "30 aprilie 2027"],
    ["ciocarlie", "19 iunie 2027", "2027-06-19T12:00", "5 iunie 2027"],
    ["iedut", "24 iulie 2027", "2027-07-24T11:00", "10 iulie 2027"],
    ["cerb", "16 octombrie 2027", "2027-10-16T13:00", "2 octombrie 2027"],
    ["cirese", "12 iunie 2027", "2027-06-12T10:30", "29 mai 2027"],
    ["scoarta", "4 septembrie 2027", "2027-09-04T15:00", "4 august 2027"],
    ["peles", "13 februarie 2027", "2027-02-13T13:00", "10 ianuarie 2027"],
    ["faleza", "5 iunie 2027", "2027-06-05T11:00", "15 mai 2027"],
    ["verighete", "29 mai 2027", "2027-05-29T16:00", "29 aprilie 2027"],
    ["oas", "21 august 2027", "2027-08-21T10:00", "21 iulie 2027"],
    ["pelican", "10 iulie 2027", "2027-07-10T11:00", "20 iunie 2027"],
    ["scutec", "12 iunie 2027", "2027-06-12T12:00", "29 mai 2027"],
    ["mosor", "18 septembrie 2027", "2027-09-18T11:30", "4 septembrie 2027"],
    ["strugurel", "2 octombrie 2027", "2027-10-02T12:30", "18 septembrie 2027"],
    ["clopotel", "30 ianuarie 2027", "2027-01-30T11:00", "15 ianuarie 2027"],
    ["moara", "5 iunie 2027", "2027-06-05T15:00", "5 mai 2027"],
    ["liliac", "15 mai 2027", "2027-05-15T13:30", "25 aprilie 2027"],
    ["cazanele", "28 august 2027", "2027-08-28T14:00", "28 iulie 2027"],
    ["brosa", "11 septembrie 2027", "2027-09-11T15:30", "11 august 2027"],
    ["salina", "17 iulie 2027", "2027-07-17T16:00", "17 iunie 2027"],
    ["ursulet", "12 iunie 2027", "2027-06-12T11:00", "29 mai 2027"],
    ["marama", "22 mai 2027", "2027-05-22T12:00", "8 mai 2027"],
    ["morarita", "10 iulie 2027", "2027-07-10T11:30", "26 iunie 2027"],
    ["opinci", "18 septembrie 2027", "2027-09-18T12:30", "4 septembrie 2027"],
    ["licurici", "24 iulie 2027", "2027-07-24T15:00", "10 iulie 2027"],
    ["cucuteni", "4 septembrie 2027", "2027-09-04T15:00", "4 august 2027"],
    ["oradea", "22 mai 2027", "2027-05-22T14:30", "1 mai 2027"],
    ["bumbac", "5 iunie 2027", "2027-06-05T15:30", "5 mai 2027"],
    ["mocanita", "2 octombrie 2027", "2027-10-02T12:00", "2 septembrie 2027"],
    ["magnolia", "10 aprilie 2027", "2027-04-10T16:00", "10 martie 2027"],
    ["mioara", "15 mai 2027", "2027-05-15T11:00", "1 mai 2027"],
    ["velier", "17 iulie 2027", "2027-07-17T11:30", "17 iunie 2027"],
    ["ghiocei", "6 martie 2027", "2027-03-06T10:30", "20 februarie 2027"],
    ["veverita", "9 octombrie 2027", "2027-10-09T12:00", "25 septembrie 2027"],
    ["porumbel", "21 august 2027", "2027-08-21T11:00", "7 august 2027"],
    ["frivolite", "11 septembrie 2027", "2027-09-11T15:00", "11 august 2027"],
    ["ateneu", "6 noiembrie 2027", "2027-11-06T15:30", "6 octombrie 2027"],
    ["salcie", "5 iunie 2027", "2027-06-05T16:00", "5 mai 2027"],
    ["cobza", "28 august 2027", "2027-08-28T12:00", "28 iulie 2027"],
    ["iris", "29 mai 2027", "2027-05-29T13:00", "9 mai 2027"],
    ["iepuras", "12 iunie 2027", "2027-06-12T11:00", "29 mai 2027"],
    ["casuta", "18 septembrie 2027", "2027-09-18T12:00", "4 septembrie 2027"],
    ["candela", "13 februarie 2027", "2027-02-13T11:30", "30 ianuarie 2027"],
    ["buburuza", "10 iulie 2027", "2027-07-10T10:30", "26 iunie 2027"],
    ["norisor", "30 ianuarie 2027", "2027-01-30T12:30", "15 ianuarie 2027"],
    ["cartepostala", "22 mai 2027", "2027-05-22T14:00", "22 aprilie 2027"],
    ["potcoava", "11 septembrie 2027", "2027-09-11T15:00", "11 august 2027"],
    ["nalba", "24 iulie 2027", "2027-07-24T13:30", "24 iunie 2027"],
    ["vinoteca", "2 octombrie 2027", "2027-10-02T15:30", "2 septembrie 2027"],
    ["roata", "12 iunie 2027", "2027-06-12T14:00", "22 mai 2027"],
    ["vulpisor", "18 septembrie 2027", "2027-09-18T11:00", "4 septembrie 2027"],
    ["broscuta", "15 mai 2027", "2027-05-15T12:00", "1 mai 2027"],
    ["lacramioare", "29 mai 2027", "2027-05-29T11:30", "15 mai 2027"],
    ["mure", "21 august 2027", "2027-08-21T12:30", "7 august 2027"],
    ["steluta", "16 ianuarie 2027", "2027-01-16T11:00", "3 ianuarie 2027"],
    ["inima", "29 mai 2027", "2027-05-29T14:30", "29 aprilie 2027"],
    ["gramofon", "11 septembrie 2027", "2027-09-11T16:00", "11 august 2027"],
    ["ascensor", "9 octombrie 2027", "2027-10-09T16:00", "9 septembrie 2027"],
    ["hortensii", "17 iulie 2027", "2027-07-17T15:00", "17 iunie 2027"],
    ["telecabina", "4 septembrie 2027", "2027-09-04T11:00", "4 august 2027"],
    ["cocosel", "10 iulie 2027", "2027-07-10T11:00", "26 iunie 2027"],
    ["lebada", "5 iunie 2027", "2027-06-05T12:00", "22 mai 2027"],
    ["motan", "25 septembrie 2027", "2027-09-25T11:30", "11 septembrie 2027"],
    ["titirez", "16 octombrie 2027", "2027-10-16T12:00", "2 octombrie 2027"],
    ["aerostat", "28 august 2027", "2027-08-28T10:30", "14 august 2027"],
    ["tramvai", "22 mai 2027", "2027-05-22T14:00", "22 aprilie 2027"],
    ["clop", "21 august 2027", "2027-08-21T13:00", "21 iulie 2027"],
    ["vioara", "2 octombrie 2027", "2027-10-02T15:30", "2 septembrie 2027"],
    ["rasarit", "24 iulie 2027", "2027-07-24T16:00", "24 iunie 2027"],
    ["floaredecolt", "18 septembrie 2027", "2027-09-18T12:00", "18 august 2027"],
    ["ratusca", "5 iunie 2027", "2027-06-05T09:30", "15 mai 2027"],
    ["papadie", "29 mai 2027", "2027-05-29T11:00", "15 mai 2027"],
    ["delfin", "3 iulie 2027", "2027-07-03T12:00", "19 iunie 2027"],
    ["melc", "11 septembrie 2027", "2027-09-11T11:30", "28 august 2027"],
    ["puisor", "15 mai 2027", "2027-05-15T10:30", "1 mai 2027"],
    ["berlina", "11 septembrie 2027", "2027-09-11T14:00", "11 august 2027"],
    ["lalele", "24 aprilie 2027", "2027-04-24T12:00", "24 martie 2027"],
    ["orologiu", "16 octombrie 2027", "2027-10-16T15:00", "16 septembrie 2027"],
    ["paunita", "17 iulie 2027", "2027-07-17T12:30", "17 iunie 2027"],
    ["glob", "22 ianuarie 2028", "2028-01-22T14:30", "15 decembrie 2027"],
    ["bufnita", "9 octombrie 2027", "2027-10-09T12:00", "25 septembrie 2027"],
    ["vidra", "12 iunie 2027", "2027-06-12T11:00", "29 mai 2027"],
    ["nucuta", "28 august 2027", "2027-08-28T11:30", "14 august 2027"],
    ["magarus", "10 iulie 2027", "2027-07-10T11:00", "26 iunie 2027"],
    ["morisca", "26 iunie 2027", "2027-06-26T12:00", "12 iunie 2027"],
    ["corvin", "22 mai 2027", "2027-05-22T13:00", "22 aprilie 2027"],
    ["gutui", "9 octombrie 2027", "2027-10-09T14:00", "9 septembrie 2027"],
    ["scoica", "19 iunie 2027", "2027-06-19T08:30", "19 mai 2027"],
    ["tandem", "29 mai 2027", "2027-05-29T12:00", "29 aprilie 2027"],
    ["salba", "18 septembrie 2027", "2027-09-18T12:30", "18 august 2027"],
    ["bursuc", "16 octombrie 2027", "2027-10-16T11:00", "2 octombrie 2027"],
    ["libelula", "15 mai 2027", "2027-05-15T12:00", "1 mai 2027"],
    ["avionas", "10 iulie 2027", "2027-07-10T11:30", "26 iunie 2027"],
    ["albinuta", "29 mai 2027", "2027-05-29T12:00", "15 mai 2027"],
    ["testoasa", "4 septembrie 2027", "2027-09-04T11:00", "21 august 2027"],
    ["teatru", "2 octombrie 2027", "2027-10-02T15:00", "2 septembrie 2027"],
    ["mesteacan", "5 iunie 2027", "2027-06-05T11:00", "5 mai 2027"],
    ["razboi", "25 septembrie 2027", "2027-09-25T13:00", "25 august 2027"],
    ["telefon", "3 iulie 2027", "2027-07-03T14:00", "3 iunie 2027"],
    ["cicoare", "24 iulie 2027", "2027-07-24T14:00", "24 iunie 2027"],
    ["castor", "11 septembrie 2027", "2027-09-11T11:00", "28 august 2027"],
    ["lingurita", "22 mai 2027", "2027-05-22T10:45", "8 mai 2027"],
    ["leut", "21 august 2027", "2027-08-21T12:00", "7 august 2027"],
    ["balerina", "26 iunie 2027", "2027-06-26T12:30", "12 iunie 2027"],
    ["zmeurel", "17 iulie 2027", "2027-07-17T11:00", "3 iulie 2027"],
    ["baric", "6 noiembrie 2027", "2027-11-06T17:30", "30 octombrie 2027"],
    ["spumant", "18 iunie 2027", "2027-06-18T18:30", "11 iunie 2027"],
    ["orb", "19 martie 2027", "2027-03-19T18:45", "15 martie 2027"],
    ["cas", "21 august 2027", "2027-08-21T10:00", "14 august 2027"],
    ["ulei", "15 mai 2027", "2027-05-15T15:00", "10 mai 2027"],
    ["clopot", "14 octombrie 2027", "2027-10-14T18:30", "5 octombrie 2027"],
    ["bistro", "17 aprilie 2027", "2027-04-17T10:00", "13 aprilie 2027"],
    ["pizza", "28 mai 2027", "2027-05-28T17:00", "25 mai 2027"],
    ["terasaverde", "3 iunie 2027", "2027-06-03T18:00", "30 mai 2027"],
    ["prajitorie", "6 martie 2027", "2027-03-06T09:30", "2 martie 2027"],
    ["maia", "20 februarie 2027", "2027-02-20T09:00", "13 februarie 2027"],
    ["trufe", "13 februarie 2027", "2027-02-13T16:00", "7 februarie 2027"],
    ["bere", "10 septembrie 2027", "2027-09-10T17:30", "3 septembrie 2027"],
    ["mixolog", "16 iulie 2027", "2027-07-16T18:30", "10 iulie 2027"],
    ["pescarie", "26 iunie 2027", "2027-06-26T11:00", "18 iunie 2027"],
    ["jar", "6 august 2027", "2027-08-06T18:00", "30 iulie 2027"],
    ["toamna", "2 octombrie 2027", "2027-10-02T09:00", "28 septembrie 2027"],
    ["gelato", "22 mai 2027", "2027-05-22T11:00", "18 mai 2027"],
    ["ciuperci", "25 septembrie 2027", "2027-09-25T12:00", "18 septembrie 2027"],
    ["ospat", "12 iunie 2027", "2027-06-12T17:30", "5 iunie 2027"],
    ["capsuni", "5 iunie 2027", "2027-06-05T08:30", "2 iunie 2027"],
    ["tractor", "8 iulie 2027", "2027-07-08T08:00", "1 iulie 2027"],
    ["prisaca", "22 mai 2027", "2027-05-22T10:00", "17 mai 2027"],
    ["dalii", "4 septembrie 2027", "2027-09-04T16:30", "29 august 2027"],
    ["teasc", "9 octombrie 2027", "2027-10-09T10:00", "4 octombrie 2027"],
    ["ghiozdan", "28 august 2027", "2027-08-28T09:00", "23 august 2027"],
    ["puiet", "27 martie 2027", "2027-03-27T08:00", "20 martie 2027"],
    ["culoar", "24 aprilie 2027", "2027-04-24T09:00", "12 aprilie 2027"],
    ["maluri", "17 aprilie 2027", "2027-04-17T09:00", "13 aprilie 2027"],
    ["bibliobuz", "11 septembrie 2027", "2027-09-11T10:00", "8 septembrie 2027"],
    ["adunare", "18 martie 2027", "2027-03-18T17:30", "11 martie 2027"],
    ["binoclu", "15 mai 2027", "2027-05-15T06:30", "10 mai 2027"],
    ["olarit", "17 iulie 2027", "2027-07-17T10:00", "10 iulie 2027"],
    ["fatada", "12 iunie 2027", "2027-06-12T10:00", "6 iunie 2027"],
    ["scara", "20 mai 2027", "2027-05-20T18:00", "17 mai 2027"],
    ["reparatii", "27 februarie 2027", "2027-02-27T10:00", "23 februarie 2027"],
    ["seminte", "13 martie 2027", "2027-03-13T10:00", "9 martie 2027"],
    ["proiector", "24 iulie 2027", "2027-07-24T20:00", "20 iulie 2027"],
    ["troc", "10 aprilie 2027", "2027-04-10T14:00", "6 aprilie 2027"],
    ["vecini", "21 august 2027", "2027-08-21T16:00", "16 august 2027"],
    ["pulsar", "14 mai 2027", "2027-05-14T08:30", "5 mai 2027"],
    ["traduceri", "17 septembrie 2027", "2027-09-17T09:00", "10 septembrie 2027"],
    ["solartech", "11 iunie 2027", "2027-06-11T09:00", "4 iunie 2027"],
    ["emisie", "18 februarie 2027", "2027-02-18T18:15", "15 februarie 2027"],
    ["croi", "10 aprilie 2027", "2027-04-10T10:00", "3 aprilie 2027"],
    ["picatura", "20 martie 2027", "2027-03-20T10:00", "16 martie 2027"],
    ["barbier", "17 aprilie 2027", "2027-04-17T11:00", "13 aprilie 2027"],
    ["gantera", "23 ianuarie 2027", "2027-01-23T09:00", "20 ianuarie 2027"],
    ["macheta", "22 mai 2027", "2027-05-22T09:30", "19 mai 2027"],
    ["volan", "10 iulie 2027", "2027-07-10T10:30", "3 iulie 2027"],
    ["clopotelmic", "17 decembrie 2027", "2027-12-17T16:00", "10 decembrie 2027"],
    ["boboci", "22 octombrie 2027", "2027-10-22T17:30", "15 octombrie 2027"],
    ["meserii", "7 mai 2027", "2027-05-07T09:00", "30 aprilie 2027"],
    ["creta", "9 septembrie 2027", "2027-09-09T17:00", "6 septembrie 2027"],
    ["condei", "29 mai 2027", "2027-05-29T10:00", "23 mai 2027"],
    ["onomastica", "25 aprilie 2027", "2027-04-25T12:00", "18 aprilie 2027"],
    ["surpriza", "5 iunie 2027", "2027-06-05T15:00", "29 mai 2027"],
    ["patruzeci", "24 iulie 2027", "2027-07-24T18:30", "17 iulie 2027"],
    ["cincizeci", "6 noiembrie 2027", "2027-11-06T18:00", "22 octombrie 2027"],
    ["album", "14 august 2027", "2027-08-14T11:30", "5 august 2027"],
    ["crampoane", "13 iunie 2027", "2027-06-13T09:00", "8 iunie 2027"],
    ["handbal", "17 aprilie 2027", "2027-04-17T10:00", "11 aprilie 2027"],
    ["volei", "14 august 2027", "2027-08-14T16:30", "7 august 2027"],
    ["paleta", "20 februarie 2027", "2027-02-20T15:00", "12 februarie 2027"],
    ["padel", "17 iulie 2027", "2027-07-17T09:30", "8 iulie 2027"],
    ["biliard", "20 martie 2027", "2027-03-20T18:30", "15 martie 2027"],
    ["tinta", "13 noiembrie 2027", "2027-11-13T18:00", "7 noiembrie 2027"],
    ["kimono", "22 mai 2027", "2027-05-22T09:00", "15 mai 2027"],
    ["manusa", "16 octombrie 2027", "2027-10-16T17:30", "8 octombrie 2027"],
    ["carabina", "11 septembrie 2027", "2027-09-11T10:00", "2 septembrie 2027"],
    ["schi", "13 februarie 2027", "2027-02-13T08:30", "8 februarie 2027"],
    ["caiac", "10 iulie 2027", "2027-07-10T07:30", "4 iulie 2027"],
    ["busolaverde", "19 iunie 2027", "2027-06-19T09:00", "12 iunie 2027"],
    ["lanterna", "14 august 2027", "2027-08-14T16:00", "6 august 2027"],
    ["maraton", "22 mai 2027", "2027-05-22T07:30", "13 mai 2027"],
    ["ritmica", "20 martie 2027", "2027-03-20T16:30", "15 martie 2027"],
    ["sahrapid", "9 octombrie 2027", "2027-10-09T09:30", "3 octombrie 2027"],
    ["golf", "18 septembrie 2027", "2027-09-18T09:00", "11 septembrie 2027"],
    ["velodrom", "10 aprilie 2027", "2027-04-10T15:00", "2 aprilie 2027"],
    ["arcasi", "19 iunie 2027", "2027-06-19T09:30", "10 iunie 2027"],
    ["receptie", "13 februarie 2027", "2027-02-13T16:00", "8 februarie 2027"],
    ["cabanaalba", "24 iulie 2027", "2027-07-24T11:00", "18 iulie 2027"],
    ["sauna", "13 martie 2027", "2027-03-13T10:00", "6 martie 2027"],
    ["unghii", "27 noiembrie 2027", "2027-11-27T14:00", "19 noiembrie 2027"],
    ["cosmetica", "15 mai 2027", "2027-05-15T17:30", "6 mai 2027"],
    ["lentile", "9 octombrie 2027", "2027-10-09T11:00", "4 octombrie 2027"],
    ["veterinar", "18 septembrie 2027", "2027-09-18T10:00", "12 septembrie 2027"],
    ["lesa", "13 februarie 2027", "2027-02-13T10:00", "6 februarie 2027"],
    ["croitorie", "24 iulie 2027", "2027-07-24T10:00", "16 iulie 2027"],
    ["cercei", "12 iunie 2027", "2027-06-12T18:00", "3 iunie 2027"],
    ["piele", "21 august 2027", "2027-08-21T16:00", "16 august 2027"],
    ["mobila", "15 mai 2027", "2027-05-15T11:00", "9 mai 2027"],
    ["plante", "13 martie 2027", "2027-03-13T10:00", "6 martie 2027"],
    ["viniluri", "16 octombrie 2027", "2027-10-16T16:00", "8 octombrie 2027"],
    ["atelierfoto", "11 septembrie 2027", "2027-09-11T15:00", "2 septembrie 2027"],
    ["incarcare", "24 aprilie 2027", "2027-04-24T10:00", "19 aprilie 2027"],
    ["spalatorie", "12 iunie 2027", "2027-06-12T09:00", "6 iunie 2027"],
    ["pensiune", "26 iunie 2027", "2027-06-26T11:00", "19 iunie 2027"],
    ["locjoaca", "17 aprilie 2027", "2027-04-17T10:00", "9 aprilie 2027"],
    ["depozit", "28 august 2027", "2027-08-28T17:00", "19 august 2027"],
    ["aplaud", "20 noiembrie 2027", "2027-11-20T18:30", "15 noiembrie 2027"],
    ["marioneta", "8 mai 2027", "2027-05-08T10:00", "2 mai 2027"],
    ["improv", "23 octombrie 2027", "2027-10-23T19:00", "16 octombrie 2027"],
    ["comedie", "20 mai 2027", "2027-05-20T19:30", "12 mai 2027"],
    ["cor", "20 februarie 2027", "2027-02-20T18:00", "11 februarie 2027"],
    ["fanfarista", "13 iunie 2027", "2027-06-13T10:30", "8 iunie 2027"],
    ["orgabiserica", "26 iunie 2027", "2027-06-26T17:30", "20 iunie 2027"],
    ["violoncel", "14 august 2027", "2027-08-14T17:00", "7 august 2027"],
    ["taraf", "8 mai 2027", "2027-05-08T18:00", "30 aprilie 2027"],
    ["rock", "20 martie 2027", "2027-03-20T19:00", "11 martie 2027"],
    ["casti", "9 octombrie 2027", "2027-10-09T19:30", "4 octombrie 2027"],
    ["poezie", "18 septembrie 2027", "2027-09-18T18:00", "12 septembrie 2027"],
    ["benzi", "17 aprilie 2027", "2027-04-17T10:00", "10 aprilie 2027"],
    ["librarie", "26 iunie 2027", "2027-06-26T10:00", "18 iunie 2027"],
    ["hartie", "19 iunie 2027", "2027-06-19T10:00", "10 iunie 2027"],
    ["expo", "24 aprilie 2027", "2027-04-24T18:00", "19 aprilie 2027"],
    ["negativ", "21 august 2027", "2027-08-21T17:00", "15 august 2027"],
    ["muzeu", "15 mai 2027", "2027-05-15T19:00", "8 mai 2027"],
    ["lutars", "17 iulie 2027", "2027-07-17T09:00", "9 iulie 2027"],
    ["banda", "13 martie 2027", "2027-03-13T18:30", "4 martie 2027"],
    ["binecuvantare", "25 septembrie 2027", "2027-09-25T11:00", "20 septembrie 2027"],
    ["amintirea", "13 februarie 2027", "2027-02-13T17:00", "7 februarie 2027"],
    ["reculegere", "24 iulie 2027", "2027-07-24T09:30", "17 iulie 2027"],
    ["mir", "19 iunie 2027", "2027-06-19T09:30", "11 iunie 2027"],
    ["confirmare", "7 august 2027", "2027-08-07T15:30", "29 iulie 2027"],
    ["hram", "15 august 2027", "2027-08-15T09:00", "10 august 2027"],
    ["sfintire", "13 martie 2027", "2027-03-13T11:00", "7 martie 2027"],
    ["craciun", "24 decembrie 2027", "2027-12-24T17:00", "17 decembrie 2027"],
    ["nicolae", "5 decembrie 2027", "2027-12-05T16:30", "27 noiembrie 2027"],
    ["valentin", "24 februarie 2027", "2027-02-24T18:30", "15 februarie 2027"],
    ["optmartie", "8 martie 2027", "2027-03-08T12:30", "3 martie 2027"],
    ["copilarie", "1 iunie 2027", "2027-06-01T10:00", "26 mai 2027"],
    ["bunic", "2 octombrie 2027", "2027-10-02T15:00", "25 septembrie 2027"],
    ["verisori", "14 august 2027", "2027-08-14T11:00", "6 august 2027"],
    ["rasfat", "20 februarie 2027", "2027-02-20T18:00", "11 februarie 2027"],
    ["burlaci", "10 iulie 2027", "2027-07-10T16:00", "5 iulie 2027"],
    ["padrini", "20 martie 2027", "2027-03-20T16:00", "14 martie 2027"],
    ["tatic", "13 noiembrie 2027", "2027-11-13T17:00", "6 noiembrie 2027"],
    ["admitere", "31 iulie 2027", "2027-07-31T18:00", "23 iulie 2027"],
    ["intoarcere", "16 octombrie 2027", "2027-10-16T16:30", "7 octombrie 2027"],
    ["ecuson", "10 iunie 2027", "2027-06-10T09:30", "5 iunie 2027"],
    ["rezident", "26 iunie 2027", "2027-06-26T09:00", "20 iunie 2027"],
    ["doctorat", "13 mai 2027", "2027-05-13T10:00", "6 mai 2027"],
    ["stiinta", "24 septembrie 2027", "2027-09-24T17:00", "16 septembrie 2027"],
    ["startup", "14 octombrie 2027", "2027-10-14T16:00", "5 octombrie 2027"],
    ["afaceri", "23 septembrie 2027", "2027-09-23T08:00", "18 septembrie 2027"],
    ["coaching", "15 aprilie 2027", "2027-04-15T09:30", "9 aprilie 2027"],
    ["tastatura", "24 iunie 2027", "2027-06-24T10:00", "17 iunie 2027"],
    ["produs", "17 iunie 2027", "2027-06-17T17:30", "9 iunie 2027"],
    ["podcastlive", "8 aprilie 2027", "2027-04-08T18:30", "30 martie 2027"],
    ["presa", "19 august 2027", "2027-08-19T10:30", "14 august 2027"],
    ["fabrici", "11 februarie 2027", "2027-02-11T09:00", "5 februarie 2027"],
    ["sediu", "22 iulie 2027", "2027-07-22T16:00", "15 iulie 2027"],
    ["retragere", "18 martie 2027", "2027-03-18T09:30", "10 martie 2027"],
    ["voluntari", "25 noiembrie 2027", "2027-11-25T09:00", "16 noiembrie 2027"],
    ["mentor", "20 mai 2027", "2027-05-20T16:00", "15 mai 2027"],
    ["sindicat", "7 octombrie 2027", "2027-10-07T08:30", "1 octombrie 2027"],
    ["urbanism", "16 septembrie 2027", "2027-09-16T17:00", "9 septembrie 2027"],
    ["bilant", "11 februarie 2027", "2027-02-11T09:30", "3 februarie 2027"],
    ["licitatie", "24 iulie 2027", "2027-07-24T17:00", "15 iulie 2027"],
    ["gogosi", "13 martie 2027", "2027-03-13T15:00", "8 martie 2027"],
    ["dinoatelier", "23 octombrie 2027", "2027-10-23T11:00", "17 octombrie 2027"],
    ["constructii", "18 septembrie 2027", "2027-09-18T10:00", "11 septembrie 2027"],
    ["pirat", "24 aprilie 2027", "2027-04-24T15:00", "16 aprilie 2027"],
    ["unicorn", "19 iunie 2027", "2027-06-19T14:00", "10 iunie 2027"],
    ["sirena", "12 iunie 2027", "2027-06-12T16:00", "7 iunie 2027"],
    ["spatiu", "17 aprilie 2027", "2027-04-17T15:00", "11 aprilie 2027"],
    ["basme", "14 august 2027", "2027-08-14T11:00", "7 august 2027"],
    ["gaming", "20 februarie 2027", "2027-02-20T16:00", "12 februarie 2027"],
    ["masina", "17 iulie 2027", "2027-07-17T14:00", "8 iulie 2027"],
    ["magnet", "27 martie 2027", "2027-03-27T10:30", "22 martie 2027"],
    ["portelanrece", "20 noiembrie 2027", "2027-11-20T15:00", "14 noiembrie 2027"],
    ["cort", "8 mai 2027", "2027-05-08T09:00", "1 mai 2027"],
    ["cerc", "16 octombrie 2027", "2027-10-16T09:00", "8 octombrie 2027"],
    ["moriscaapa", "11 septembrie 2027", "2027-09-11T09:30", "2 septembrie 2027"],
    ["gospodari", "20 februarie 2027", "2027-02-20T08:30", "15 februarie 2027"],
    ["bostan", "16 octombrie 2027", "2027-10-16T10:00", "10 octombrie 2027"],
    ["steag", "1 decembrie 2027", "2027-12-01T09:00", "24 noiembrie 2027"],
    ["colind", "24 decembrie 2027", "2027-12-24T16:00", "16 decembrie 2027"],
    ["masti", "30 decembrie 2027", "2027-12-30T10:00", "21 decembrie 2027"],
    ["majorat", "19 iunie 2027", "2027-06-19T19:00", "5 iunie 2027"],
    ["argint", "28 august 2027", "2027-08-28T17:30", "1 august 2027"],
    ["catalog", "12 iunie 2027", "2027-06-12T11:00", "22 mai 2027"],
    ["lampioane", "17 iulie 2027", "2027-07-17T16:00", "10 iulie 2027"],
    ["eclipsa", "9 octombrie 2027", "2027-10-09T15:30", "1 octombrie 2027"],
  ] as const) {
    draft = applyScene(draft, id);
    expect(draft.sections[0].content.date).toBe(date);
    expect(draft.sections[2].content.date).toBe(start);
    expect(draft.sections[5].content.deadline).toBe(deadline);
  }
});
