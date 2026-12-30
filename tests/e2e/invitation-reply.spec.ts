import { test, expect } from "@playwright/test";

// These tests exercise the real page against a local, isolated recipient.
// They must never change a guest's attendance in a running workspace.
test.use({ viewport: { width: 320, height: 568 }, hasTouch: true });
const url = "/guest/rsvp?token=simulare-locală-fără-destinatar-real";
const invitation = {
  settings: { template: "schi" },
  document: {
    sections: [
      {
        type: "hero",
        id: "hero",
        visible: true,
        content: { names: "Cupa de iarnă" },
      },
      {
        type: "rsvp",
        id: "reply",
        visible: true,
        content: {
          title: "Te înscrii la slalom?",
          body: "Indică grupa de vârstă și clubul din care faci parte.",
        },
      },
    ],
  },
};
function resource() {
  return {
    currency: "RON",
    household: {
      name: "Familia din test",
      id: "group",
      members: [
        { id: "one", displayName: "Andrei Pop", plusOneAllowed: true },
        { id: "two", displayName: "Mara Pop", isChild: true },
      ],
    },
    events: [
      { id: "a", title: "Prima manșă" },
      { id: "b", title: "A doua manșă" },
      { id: "c", title: "Premiere", rsvpEnabled: false },
    ],
    menus: [
      { id: "main", name: "Adulți", audience: "adult" },
      { id: "small", name: "Copii", audience: "child" },
    ],
    rsvpConfig: {
      attendanceEnabled: true,
      perEventAttendance: true,
      plusOneQuestion: true,
      guestMessage: true,
      accommodationQuestion: false,
      transportQuestion: true,
      menuSelection: true,
      allergyCollection: true,
    },
    deadline: null,
    allowEdits: true,
    closedMessage: "Termenul a trecut.",
    rsvp: { version: 3 },
  };
}
test("Formularul invitatului folosește modelul publicat și păstrează răspunsurile familiei", async ({
  page,
}) => {
  const model = resource();
  let sent = 0;
  let requestBody;
  await page.route("**/guest/invitation?*", (r) =>
    r.fulfill({ json: { invitation } }),
  );
  await page.route("**/guest/rsvp/bootstrap?*", (r) =>
    r.fulfill({ json: model }),
  );
  await page.route("**/guest/rsvp", async (r) => {
    expect(r.request().method()).toBe("PUT");
    sent++;
    requestBody = r.request().postDataJSON();
    model.rsvp = {
      ...model.rsvp,
      ...{
        submissionId: "test",
        version: 4,
        message: requestBody.message,
        responses: [
          { guestId: "one", eventId: "a", attendance: "confirmed" },
          { guestId: "one", eventId: "b", attendance: "confirmed" },
          { guestId: "two", eventId: "a", attendance: "declined" },
          { guestId: "two", eventId: "b", attendance: "unsure" },
        ],
      },
    };
    await r.fulfill({ json: { version: 4 } });
  });
  await page.goto(url);
  const form = page.locator('[data-reply="schi"]');
  await expect(form).toBeVisible();
  await expect(form.locator("[data-answer]")).toHaveCount(4);
  const submit = form.getByRole("button", { name: "Salvează RSVP" });
  await expect(submit).toBeDisabled();
  await form.getByRole("button", { name: "Particip la toate" }).first().tap();
  await form.locator("[data-answer]").nth(2).selectOption("DECLINED");
  await form.locator("[data-answer]").nth(3).selectOption("UNSURE");
  await expect(form.getByLabel("Am nevoie de cazare")).toHaveCount(0);
  await expect(
    form.getByRole("combobox", { name: "Meniu", exact: true }),
  ).toHaveCount(1);
  await form
    .getByRole("combobox", { name: "Meniu", exact: true })
    .selectOption("main");
  await form.getByLabel("Alergii").fill("lapte, soia");
  await form.getByRole("checkbox", { name: "Am nevoie de transport" }).tap();
  await form.getByRole("checkbox", { name: "Vin cu un însoțitor" }).tap();
  await form.getByLabel("Prenumele însoțitorului", { exact: true }).fill("Ana");
  await form.getByLabel("Numele însoțitorului", { exact: true }).fill("Pop");
  await form.getByLabel("Grupa de vârstă").fill("Seniori");
  await form.getByLabel("Clubul sportiv").fill("Clubul Nord");
  await form
    .getByRole("textbox", { name: "Mesaj pentru organizatori" })
    .fill("Mulțumesc!");
  await submit.tap();
  await expect(form.getByRole("status")).toContainText("Răspuns salvat");
  expect(sent).toBe(1);
  expect(requestBody).toMatchObject({
    version: 3,
    message:
      "Mulțumesc!\n• Grupa de vârstă — Seniori\n• Clubul sportiv — Clubul Nord",
    plusOne: { attending: true, firstName: "Ana", lastName: "Pop" },
    members: [
      {
        guestId: "one",
        events: [
          { eventId: "a", attendance: "CONFIRMED" },
          { eventId: "b", attendance: "CONFIRMED" },
        ],
        needsTransport: true,
        menuId: "main",
        allergies: ["lapte", "soia"],
      },
      {
        guestId: "two",
        events: [
          { eventId: "a", attendance: "DECLINED" },
          { eventId: "b", attendance: "UNSURE" },
        ],
        needsTransport: false,
      },
    ],
  });
  await page.reload();
  await expect(form.getByLabel("Clubul sportiv")).toHaveValue("Clubul Nord");
  await expect(
    form.getByRole("textbox", { name: "Mesaj pentru organizatori" }),
  ).toHaveValue("Mulțumesc!");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
});

test("Formularul închis rămâne lizibil chiar dacă tema nu poate fi încărcată", async ({
  page,
}) => {
  const model = resource();
  model.allowEdits = false;
  model.rsvpConfig.guestMessage = false;
  model.rsvpConfig.perEventAttendance = false;
  await page.route("**/guest/invitation?*", (r) => r.abort());
  await page.route("**/guest/rsvp/bootstrap?*", (r) =>
    r.fulfill({ json: model }),
  );
  await page.goto(url);
  const form = page.locator("#confirmare-rsvp");
  await expect(form.getByText("Termenul a trecut.")).toBeVisible();
  await expect(form.getByLabel("Participare", { exact: true })).toHaveCount(2);
  await expect(form.locator("textarea")).toHaveCount(0);
  await expect(
    form.getByRole("button", { name: "Salvează RSVP" }),
  ).toBeDisabled();
});

test("Formularul invitatului păstrează răspunsul după o eroare și blochează retrimiterea dacă reîmprospătarea eșuează", async ({
  page,
}) => {
  const model = resource();
  model.rsvpConfig.perEventAttendance = false;
  model.rsvpConfig.guestMessage = false;
  let loads = 0;
  let saves = 0;
  await page.route("**/guest/invitation?*", (route) =>
    route.fulfill({ json: { invitation } }),
  );
  await page.route("**/guest/rsvp/bootstrap?*", (route) =>
    ++loads === 1 ? route.fulfill({ json: model }) : route.abort(),
  );
  await page.route("**/guest/rsvp", async (route) => {
    const body = route.request().postDataJSON();
    expect(body).not.toHaveProperty("message");
    expect(
      body.members[0].events.map(
        (item: { attendance: string }) => item.attendance,
      ),
    ).toEqual(["DECLINED", "DECLINED"]);
    expect(
      body.members[1].events.map(
        (item: { attendance: string }) => item.attendance,
      ),
    ).toEqual(["UNSURE", "UNSURE"]);
    if (++saves === 1) return route.abort();
    await route.fulfill({ json: { version: 4 } });
  });
  await page.goto(url);
  const form = page.locator("#confirmare-rsvp");
  const answers = form.getByLabel("Participare", { exact: true });
  await answers.first().selectOption("DECLINED");
  await answers.last().selectOption("UNSURE");
  await expect(form.locator("textarea")).toHaveCount(0);
  const save = form.getByRole("button", { name: "Salvează RSVP" });
  await save.tap();
  await expect(form.getByRole("alert")).toBeVisible();
  await expect(answers.first()).toHaveValue("DECLINED");
  await save.tap();
  await expect(form.getByRole("alert")).toContainText("Reîncarcă pagina");
  await expect(answers.last()).toBeDisabled();
  expect(saves).toBe(2);
});

test("Cazarea rămâne legată de evenimentul confirmat și păstrează bugetul în bani", async ({
  page,
}) => {
  const data = resource();
  data.rsvpConfig.accommodationQuestion = true;
  data.household.members = data.household.members.slice(0, 1);
  let request;
  await page.route("**/guest/invitation?*", (route) =>
    route.fulfill({ json: { invitation } }),
  );
  await page.route("**/guest/rsvp/bootstrap?*", (route) =>
    route.fulfill({ json: data }),
  );
  await page.route("**/guest/rsvp", async (route) => {
    request = route.request().postDataJSON().members[0];
    await route.fulfill({ json: { version: 4 } });
  });
  await page.goto(url);
  const form = page.locator("#confirmare-rsvp");
  await form.getByRole("button", { name: "Particip la toate" }).tap();
  await form.getByRole("checkbox", { name: "Am nevoie de cazare" }).tap();
  await form
    .getByRole("combobox", { name: "Eveniment", exact: true })
    .selectOption("b");
  await form
    .getByRole("combobox", { name: "Tipul ajutorului" })
    .selectOption("recommendations_only");
  await form.getByLabel("Sosire").fill("2027-02-01");
  await form.getByLabel("Plecare").fill("2027-02-01");
  await form.getByLabel("Buget maxim/noapte").fill("240.50");
  await form.getByLabel("Preferințe cameră").fill("Etajul 1");
  const save = form.getByRole("button", { name: "Salvează RSVP" });
  await save.tap();
  await expect(form.getByRole("alert")).toContainText("plecare");
  expect(request).toBeUndefined();
  await form.getByLabel("Plecare").fill("2027-02-03");
  await save.tap();
  await expect(form.getByRole("status")).toContainText("Răspuns salvat");
  expect(request).toMatchObject({
    needsAccommodation: true,
    accommodationRequests: [
      {
        eventId: "b",
        arrivalDate: "2027-02-01",
        departureDate: "2027-02-03",
        roomPreference: "Etajul 1",
        bookingMode: "recommendations_only",
        budgetMaxMinor: 24050,
        currency: "RON",
      },
    ],
  });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
});
