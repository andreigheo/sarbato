import { expect, test, type Page, type TestInfo } from "@playwright/test";
import { source as axeSource } from "axe-core";

const sectionIds = [
  "produs",
  "capabilitati",
  "solutii",
  "planificare",
  "invitatii",
  "furnizori",
  "ziua-evenimentului",
  "abonamente",
  "intrebari",
  "despre",
] as const;

function collectBrowserErrors(page: Page) {
  const errors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  page.on("pageerror", (error) => errors.push(error.message));
  return errors;
}

async function dismissCookieBanner(page: Page) {
  const button = page.getByRole("button", { name: "Doar esențiale" });
  if (await button.isVisible().catch(() => false)) await button.click();
}

async function expectNoHorizontalOverflow(page: Page) {
  const widths = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  expect(widths.scrollWidth).toBe(widths.clientWidth);
}

async function capture(page: Page, testInfo: TestInfo, name: string) {
  await page.evaluate(() => window.scrollTo(0, 0));
  const path = testInfo.outputPath(`${name}.png`);
  await page.screenshot({ path, fullPage: true, animations: "disabled" });
  await testInfo.attach(name, { path, contentType: "image/png" });
}

async function expectNoAxeViolations(page: Page) {
  await page.addScriptTag({ content: axeSource });
  const violations = await page.evaluate(async () => {
    const axe = (
      window as unknown as {
        axe: {
          run: (
            root: Document,
            options: { runOnly: { type: "tag"; values: string[] } },
          ) => Promise<{
            violations: Array<{
              id: string;
              impact: string | null;
              nodes: Array<{ target: string[] }>;
            }>;
          }>;
        };
      }
    ).axe;
    const result = await axe.run(document, {
      runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"],
      },
    });
    return result.violations.map((violation) => ({
      id: violation.id,
      impact: violation.impact,
      targets: violation.nodes.flatMap((node) => node.target),
    }));
  });
  expect(violations, JSON.stringify(violations, null, 2)).toEqual([]);
}

async function expectSoundHeadingStructure(page: Page) {
  const levels = await page
    .locator("h1, h2, h3, h4, h5, h6")
    .evaluateAll((headings) =>
      headings.map((heading) => Number(heading.tagName.slice(1))),
    );
  expect(levels.filter((level) => level === 1)).toHaveLength(1);
  for (let index = 1; index < levels.length; index += 1) {
    expect(levels[index] <= levels[index - 1] + 1).toBe(true);
  }
}

test("landing desktop — Product-first control room V1", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  const browserErrors = collectBrowserErrors(page);

  await page.goto("/");
  await expect(page).toHaveTitle(
    "Sarbato: tot evenimentul, într-un singur fir",
  );
  await expect(
    page.getByRole("heading", {
      level: 1,
      name: "Tot evenimentul, într-un singur fir.",
    }),
  ).toBeVisible();
  await expect(
    page.locator('[data-concept="product-first-control-room-v1"]'),
  ).toBeVisible();
  await expect(page.locator(".marketing-light")).toHaveCSS(
    "color-scheme",
    "light",
  );

  for (const id of sectionIds) {
    await expect(
      page.locator(`#${id}`),
      `Secțiunea #${id} trebuie să existe`,
    ).toHaveCount(1);
  }

  const mainText = await page.locator("main#continut").evaluate((main) => {
    const clone = main.cloneNode(true) as HTMLElement;
    clone
      .querySelectorAll("[data-demo-content]")
      .forEach((node) => node.remove());
    return clone.innerText;
  });
  expect(mainText).not.toMatch(/WeddingOS|\bbeta\b|acces timpuriu/i);
  expect(mainText).not.toMatch(
    /\b(?:Ana|Mihai|Maria|Andrei|Elena|Ionescu|Popescu)\b/i,
  );
  await expect(page.getByTestId("showcase-label")).toHaveText(
    "Previzualizare produs",
  );

  await expect(
    page.getByRole("link", { name: "Începe organizarea" }).first(),
  ).toHaveAttribute("href", "/create-account");
  await expect(
    page.getByRole("link", { name: "Vezi produsul" }).first(),
  ).toHaveAttribute("href", "#produs");
  await expect(
    page.getByRole("link", { name: "Autentificare" }).first(),
  ).toHaveAttribute("href", "/sign-in");

  const unresolved = await page
    .getByRole("banner")
    .locator('a[href^="/#"]')
    .evaluateAll((links) =>
      links
        .map((link) => link.getAttribute("href")?.slice(1))
        .filter((href): href is string => Boolean(href))
        .filter((href) => document.querySelector(href) === null),
    );
  expect(unresolved).toEqual([]);

  await expect(page.locator("#planificare")).toContainText(
    "Planul activităților",
  );
  await expect(page.locator("#invitatii")).toContainText(
    "Vezi cine a confirmat.",
  );
  await expect(page.locator("#furnizori")).toContainText(
    "De la ofertă la buget.",
  );
  await expect(page.locator("#ziua-evenimentului")).toContainText(
    "Programul serii",
  );
  await expect(page.getByRole("contentinfo")).toHaveCount(1);

  await dismissCookieBanner(page);
  const pricing = page.locator("#abonamente");
  await expect(pricing.getByText("27 €", { exact: true })).toBeVisible();
  await expect(pricing.getByText("59 €", { exact: true })).toBeVisible();
  await expect(pricing).toContainText("10 credite de mesagerie pentru test");
  await expect(pricing).toContainText("50 de credite de mesagerie pe lună");
  await expect(pricing).toContainText("100 de credite de mesagerie pe lună");
  await expectNoHorizontalOverflow(page);
  await expectSoundHeadingStructure(page);
  await expectNoAxeViolations(page);
  await capture(page, testInfo, "landing-control-room-desktop");
  expect(browserErrors).toEqual([]);
});

test("landing mobil — meniu, ordine și adaptare", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  const browserErrors = collectBrowserErrors(page);

  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Tot evenimentul, într-un singur fir.",
  );

  await page.keyboard.press("Tab");
  const skipLink = page.getByRole("link", { name: "Sari la conținut" });
  await expect(skipLink).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("main#continut")).toBeFocused();

  await dismissCookieBanner(page);
  await page.getByRole("button", { name: "Deschide meniul" }).click();
  const mobileNav = page.getByRole("navigation", { name: "Navigație mobilă" });
  await expect(mobileNav).toBeVisible();
  await mobileNav.getByRole("link", { name: "Produs" }).click();
  await expect(mobileNav).toBeHidden();
  await expect(page).toHaveURL(/#produs$/);

  for (const id of sectionIds)
    await expect(page.locator(`#${id}`)).toHaveCount(1);
  await expectNoHorizontalOverflow(page);
  await expectSoundHeadingStructure(page);
  await expectNoAxeViolations(page);

  const faq = page.getByTestId("faq-section");
  await expect(faq.getByRole("heading", { level: 2 })).toBeVisible();
  await expect(faq.locator("details:visible")).toHaveCount(7);
  await expect(page.locator("#produs")).not.toContainText("128 din 240");

  const stageFlow = page.locator('[aria-label="Firul etapelor evenimentului"]');
  await expect(stageFlow.locator("[data-stage-index]")).toHaveCount(7);
  const stageBounds = await stageFlow
    .locator("[data-stage-index]")
    .evaluateAll((stages) =>
      stages.map((stage) => {
        const rect = stage.getBoundingClientRect();
        return { left: rect.left, right: rect.right };
      }),
    );
  expect(
    stageBounds.every(({ left, right }) => left >= 0 && right <= 390),
  ).toBe(true);

  for (const sectionId of ["planificare", "invitatii"] as const) {
    const region = page.locator(`#${sectionId}`).getByRole("region");
    const widths = await region.evaluate((element) => ({
      client: element.clientWidth,
      scroll: element.scrollWidth,
    }));
    expect(widths.scroll).toBe(widths.client);
  }

  await expect(page.locator("#furnizori dd")).toHaveCount(3);
  await capture(page, testInfo, "landing-control-room-mobile");
  expect(browserErrors).toEqual([]);
});

test("footer — grupează toate destinațiile reale ale landingului", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1214, height: 900 });
  await page.goto("/");
  await dismissCookieBanner(page);

  const footer = page.getByRole("contentinfo");
  await expect(footer).toBeVisible();
  await expect(
    footer.getByRole("heading", {
      level: 2,
      name: "Tot evenimentul rămâne legat, până la ultimul detaliu.",
    }),
  ).toBeVisible();

  const hrefs = await footer
    .locator("a")
    .evaluateAll((links) => links.map((link) => link.getAttribute("href")));

  expect(hrefs).toEqual(
    expect.arrayContaining([
      "/",
      "/#produs",
      "/#solutii",
      "/#planificare",
      "/#invitatii",
      "/#furnizori",
      "/#ziua-evenimentului",
      "/#abonamente",
      "/#intrebari",
      "/#despre",
      "/plan",
      "/invitations",
      "/budget",
      "/marketplace",
      "/create-account",
      "/sign-in",
      "/confidentialitate",
      "/termeni",
      "/rambursari",
      "/cookies",
      "#continut",
    ]),
  );
  expect(hrefs).not.toContain("#flux");
  expect(hrefs).not.toContain("#abonamente");

  await footer.getByRole("link", { name: "Produs", exact: true }).click();
  await expect(page).toHaveURL(/\/#produs$/);
  await expect(page.locator("#produs")).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test("întrebări și răspunsuri — clarifică produsul și funcționează din tastatură", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1214, height: 900 });
  await page.goto("/");
  await dismissCookieBanner(page);

  const section = page.getByTestId("faq-section");
  const items = section.locator("details");

  await expect(section).toBeVisible();
  await expect(
    section.getByRole("heading", {
      level: 2,
      name: "Întrebări firești. Răspunsuri clare.",
    }),
  ).toBeVisible();
  await expect(items).toHaveCount(7);
  await expect(items.first()).toHaveAttribute("open", "");
  await expect(items.nth(1)).not.toHaveAttribute("open", "");

  const secondQuestion = items.nth(1).locator("summary");
  await expect(secondQuestion).toContainText("Trebuie să instalez ceva?");
  await secondQuestion.focus();
  await expect(secondQuestion).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(items.nth(1)).toHaveAttribute("open", "");
  await expect(items.nth(1)).toContainText(
    "Sarbato funcționează direct în browser",
  );

  await expectNoHorizontalOverflow(page);
});

test("abonamente — păstrează prețurile și limitele comerciale actuale", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1214, height: 900 });
  await page.goto("/");
  await dismissCookieBanner(page);

  const section = page.getByTestId("pricing-section");
  const plans = section.locator("article");

  await expect(section).toBeVisible();
  await expect(
    section.getByRole("heading", {
      level: 2,
      name: "Începi gratuit. Alegi mai mult când ai nevoie.",
    }),
  ).toBeVisible();
  await expect(plans).toHaveCount(3);
  await expect(plans.nth(0)).toContainText("Gratuit");
  await expect(plans.nth(0)).toContainText("0 €");
  await expect(plans.nth(0)).toContainText(
    "Până la 50 de invitați și 2 colaboratori",
  );
  await expect(plans.nth(1)).toContainText("Plus");
  await expect(plans.nth(1).getByText("27 €", { exact: true })).toBeVisible();
  await expect(plans.nth(1)).toContainText(
    "Până la 200 de invitați și 5 colaboratori",
  );
  await expect(plans.nth(1)).toHaveAttribute("data-featured", "true");
  await expect(plans.nth(2)).toContainText("Pro");
  await expect(plans.nth(2).getByText("59 €", { exact: true })).toBeVisible();
  await expect(plans.nth(2)).toContainText(
    "Până la 500 de invitați și 15 colaboratori",
  );
  await expect(section.getByRole("link", { name: /Începe/ })).toHaveCount(3);
  for (const link of await section
    .getByRole("link", { name: /Începe/ })
    .all()) {
    await expect(link).toHaveAttribute("href", "/create-account");
  }
  await expect(section).toContainText(
    "Paddle procesează abonamentul și pachetele de credite Sarbato",
  );
  await expect(section).toContainText(
    "Creezi evenimentul, apoi alegi sau schimbi planul din setările contului.",
  );
  await expectNoHorizontalOverflow(page);

  for (const width of [940, 941, 1024, 1214]) {
    await page.setViewportSize({ width, height: 900 });
    const navBox = await page
      .getByRole("navigation", { name: "Navigație principală" })
      .boundingBox();
    const authBox = await page
      .getByRole("banner")
      .getByRole("link", { name: "Autentificare" })
      .boundingBox();
    expect(navBox).not.toBeNull();
    expect(authBox).not.toBeNull();
    expect(navBox!.x + navBox!.width).toBeLessThanOrEqual(authBox!.x);
  }

  await page.setViewportSize({ width: 390, height: 844 });
  const rows = await plans.evaluateAll((elements) =>
    elements.map((element) => Math.round(element.getBoundingClientRect().y)),
  );
  expect(rows[1]).toBeGreaterThan(rows[0]);
  expect(rows[2]).toBeGreaterThan(rows[1]);
  for (const plan of await plans.all()) {
    await expect(plan).toBeVisible();
    await expect(plan.getByRole("link", { name: /Începe/ })).toBeVisible();
  }
  await expect(section).toContainText(
    "Paddle procesează abonamentul și pachetele de credite Sarbato",
  );
  await expect(
    section.getByRole("link", { name: "Vezi întrebările frecvente" }),
  ).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test("landing reference 864 — geometria hero rămâne fidelă conceptului", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 864, height: 900 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await dismissCookieBanner(page);

  const heading = await page.getByRole("heading", { level: 1 }).boundingBox();
  const controlRoom = await page.locator("#produs").boundingBox();
  const primary = await page
    .getByRole("link", { name: "Începe organizarea" })
    .nth(1)
    .boundingBox();
  const secondary = await page
    .getByRole("link", { name: "Vezi produsul" })
    .first()
    .boundingBox();

  expect(heading).not.toBeNull();
  expect(controlRoom).not.toBeNull();
  expect(primary).not.toBeNull();
  expect(secondary).not.toBeNull();

  expect(heading!.x).toBeGreaterThanOrEqual(23);
  expect(heading!.x).toBeLessThanOrEqual(25);
  expect(heading!.y).toBeGreaterThanOrEqual(176);
  expect(heading!.y).toBeLessThanOrEqual(179);
  expect(heading!.height).toBeGreaterThanOrEqual(82);
  expect(heading!.height).toBeLessThanOrEqual(86);

  expect(controlRoom!.x).toBeGreaterThanOrEqual(334);
  expect(controlRoom!.x).toBeLessThanOrEqual(337);
  expect(controlRoom!.y).toBeGreaterThanOrEqual(77);
  expect(controlRoom!.y).toBeLessThanOrEqual(79);
  expect(controlRoom!.width).toBeGreaterThanOrEqual(511);
  expect(controlRoom!.width).toBeLessThanOrEqual(514);
  expect(controlRoom!.height).toBeGreaterThanOrEqual(393);
  expect(controlRoom!.height).toBeLessThanOrEqual(402);

  expect(Math.abs(primary!.y - secondary!.y)).toBeLessThan(1);
  await expectNoHorizontalOverflow(page);
  await capture(page, testInfo, "landing-control-room-reference-864");
});

test("Semnătura Sarbato — reproduce cele trei promisiuni aprobate", async ({
  page,
}) => {
  await page.setViewportSize({ width: 864, height: 900 });
  await page.goto("/");
  await dismissCookieBanner(page);

  const strip = page.getByTestId("assurance-strip");
  const items = page.getByTestId("assurance-item");

  await expect(strip).toBeVisible();
  await expect(
    strip.getByRole("heading", { name: "Începe în ritmul tău." }),
  ).toBeVisible();
  await expect(items).toHaveCount(3);
  await expect(items).toHaveText([
    "Îl încerci fără presiune.Plan gratuit, fără card.",
    "Știi de la început.Costul este clar înainte de plată.",
    "Rămâi pentru că îți place.Poți anula oricând.",
  ]);
  await expect(strip.getByRole("link")).toHaveCount(0);
  await expect(page.getByTestId("service-marquee")).toBeVisible();

  const marqueeFollowsStrip = await strip.evaluate(
    (element) =>
      element.nextElementSibling?.getAttribute("data-testid") ===
      "service-marquee",
  );
  expect(marqueeFollowsStrip).toBe(true);

  const rows = await items.evaluateAll((elements) =>
    elements.map((element) => Math.round(element.getBoundingClientRect().y)),
  );
  expect(new Set(rows).size).toBe(1);
  await expectNoHorizontalOverflow(page);
});

test("Hero-ul trece din dashboard în invitația Sarbato fără salt de layout", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");

  const showcase = page.getByTestId("product-showcase");
  await expect(showcase).toHaveAttribute("data-showcase-view", "dashboard");
  const before = await showcase.boundingBox();

  await expect(showcase).toHaveAttribute("data-showcase-view", "invitation", {
    timeout: 5_000,
  });
  await expect(
    showcase.getByRole("heading", { name: "The Assembly" }),
  ).toBeVisible();
  await expect(showcase.locator("[data-hero-thread-charge]")).toBeHidden();
  const completeInvitation = showcase.getByTestId("hero-complete-invitation");
  await expect(completeInvitation).toContainText("Programul serii");
  await expect(completeInvitation).toContainText("Mara, vii și tu?");

  // The consent banner mounts after hydration, sometimes after page.goto in WebKit.
  await dismissCookieBanner(page);
  const screen = showcase.getByTestId("hero-invitation-screen");
  const captureInvitation = async (step: string) => {
    await screen.screenshot({
      path: testInfo.outputPath(`invitation-${step}.png`),
    });
  };
  await captureInvitation("cover");
  const invitationDocument = completeInvitation.locator(
    "[data-invitation-renderer]",
  );
  const invitationScroll = await invitationDocument.evaluate((element) => ({
    clientHeight: element.clientHeight,
    scrollHeight: element.scrollHeight,
  }));
  expect(invitationScroll.scrollHeight).toBeGreaterThan(
    invitationScroll.clientHeight,
  );

  await completeInvitation
    .getByRole("button", { name: /Programul serii/i })
    .click();
  const program = completeInvitation.locator("[data-program]");
  await expect(program).toBeFocused();
  await expect(program.getByRole("listitem")).toHaveCount(4);
  await expect(program.getByRole("heading")).toBeInViewport();
  await captureInvitation("program");
  await completeInvitation
    .getByRole("button", { name: /Răspunde invitației/i })
    .press("Enter");
  await expect(
    completeInvitation.getByRole("button", { name: "Da, vin" }),
  ).toBeInViewport();
  await expect(
    completeInvitation.getByRole("heading", {
      name: "Mara, vii și tu?",
    }),
  ).toBeVisible();
  await captureInvitation("reply");
  await completeInvitation.getByRole("button", { name: "Da, vin" }).click();
  await expect(
    completeInvitation.getByRole("heading", { name: "Te așteptăm, Mara!" }),
  ).toBeInViewport();
  await captureInvitation("thanks");
  const after = await showcase.boundingBox();

  expect(before).not.toBeNull();
  expect(after).not.toBeNull();
  expect(after!.width).toBeCloseTo(before!.width, 1);
  expect(after!.height).toBeCloseTo(before!.height, 1);
  await expectNoHorizontalOverflow(page);
});

test("Dashboardul se transformă în telefon, iar invitația lasă controlul userului", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");
  await dismissCookieBanner(page);

  const showcase = page.getByTestId("product-showcase");
  await expect(showcase).toHaveAttribute("data-showcase-view", "dashboard");
  const before = await showcase.boundingBox();

  await expect(showcase).toHaveAttribute("data-showcase-view", "morphing", {
    timeout: 5_000,
  });
  const embeddedReveal = showcase.locator('[data-reveal-variant="embedded"]');
  await expect(embeddedReveal).toHaveAttribute("data-reveal-state", "closed");
  const heroThread = page.getByTestId("hero-thread");
  await expect(heroThread).toHaveAttribute("data-charging", "false");
  await expect(showcase).toHaveAttribute("data-showcase-view", "invitation", {
    timeout: 3_000,
  });

  const phone = showcase.getByTestId("hero-invitation-phone");
  await expect(phone).toBeVisible();
  await expect(phone.locator(":scope > span")).toHaveCount(1);
  const phoneScreen = showcase.getByTestId("hero-invitation-screen");
  await expect(phoneScreen).toBeVisible();
  await expect(embeddedReveal).toHaveCSS("overflow", "hidden");
  await expect(embeddedReveal).toHaveAttribute("data-reveal-state", "opening", {
    timeout: 2_000,
  });
  const envelopeFlap = embeddedReveal.locator("[data-reveal-envelope-flap]");
  const lining = embeddedReveal.locator("[data-reveal-envelope-flap-back]");
  const invitationLayer = showcase.locator("[data-reveal-invitation]");
  await expect(invitationLayer).toHaveAttribute("inert", "");
  // Both sides rotate around the same fold. The invitation itself must
  // emerge from inside the pocket before it expands to the phone width.
  await expect(envelopeFlap).toHaveCSS("transform-origin", /px 0px/);
  await expect(lining).toHaveCSS("transform-origin", /px 0px/);
  await expect
    .poll(
      () =>
        invitationLayer.evaluate((card) => {
          const rect = card.getBoundingClientRect();
          const screen = card.parentElement!.getBoundingClientRect();
          return (
            getComputedStyle(card).opacity === "1" &&
            rect.width < screen.width * 0.9 &&
            rect.y > screen.y
          );
        }),
      { intervals: [60], timeout: 2700 },
    )
    .toBe(true);
  await expect(embeddedReveal).toHaveAttribute("data-reveal-state", "opening");
  const screenCenter = await phoneScreen.evaluate((element) => {
    const bounds = element.getBoundingClientRect();
    return bounds.x + bounds.width / 2;
  });
  const invitationCenter = await invitationLayer.evaluate((element) => {
    const bounds = element.getBoundingClientRect();
    return bounds.x + bounds.width / 2;
  });
  expect(invitationCenter).toBeCloseTo(screenCenter, 1);
  await expect(showcase.locator("[data-hero-thread-charge]")).toBeVisible();
  await expect(heroThread).toHaveAttribute("data-charging", "true");
  const chargePath = heroThread.locator("svg").nth(1).locator("path");
  const initialChargePath = await chargePath.getAttribute("d");
  const settledPhoneBox = await phone.boundingBox();
  await page.waitForTimeout(850);
  const phoneBox = await phone.boundingBox();
  const after = await showcase.boundingBox();

  expect(before).not.toBeNull();
  expect(after).not.toBeNull();
  expect(settledPhoneBox).not.toBeNull();
  expect(phoneBox).not.toBeNull();
  expect(phoneBox!.width).toBeCloseTo(settledPhoneBox!.width, 1);
  expect(phoneBox!.height).toBeCloseTo(settledPhoneBox!.height, 1);
  expect(await chargePath.getAttribute("d")).toBe(initialChargePath);
  expect(after!.width).toBeCloseTo(before!.width, 1);
  expect(after!.height).toBeCloseTo(before!.height, 1);
  expect(phoneBox!.width).toBeLessThan(after!.width * 0.55);
  expect(phoneBox!.height).toBeGreaterThan(after!.height * 0.85);
  expect(phoneBox!.x + phoneBox!.width / 2).toBeCloseTo(
    after!.x + after!.width / 2,
    1,
  );

  await page.waitForTimeout(750);
  await expect
    .poll(() =>
      chargePath.evaluate((element) =>
        Number.parseFloat(getComputedStyle(element).strokeDashoffset),
      ),
    )
    .toBeCloseTo(0, 1);

  const chargeEndBox = await heroThread.locator("circle").boundingBox();
  const chargePortBox = await showcase
    .locator("[data-hero-thread-charge]")
    .boundingBox();
  expect(chargeEndBox).not.toBeNull();
  expect(chargePortBox).not.toBeNull();
  expect(chargeEndBox!.x + chargeEndBox!.width / 2).toBeCloseTo(
    chargePortBox!.x + chargePortBox!.width / 2,
    1,
  );
  expect(chargeEndBox!.y + chargeEndBox!.height / 2).toBeCloseTo(
    chargePortBox!.y + chargePortBox!.height / 2,
    1,
  );

  const completeInvitation = showcase.getByTestId("hero-complete-invitation");
  await expect(completeInvitation).toHaveAttribute(
    "data-auto-scroll",
    "running",
    {
      timeout: 7_000,
    },
  );
  await expect(invitationLayer).toHaveCSS("transform", "none");
  await expect(invitationLayer).not.toHaveAttribute("inert", "");
  await expect(envelopeFlap).toHaveCount(0);
  const invitationDocument = showcase.locator("[data-invitation-renderer]");
  const scrollBefore = await invitationDocument.evaluate(
    (element) => element.scrollTop,
  );
  await page.waitForTimeout(400);
  const scrollAfter = await invitationDocument.evaluate(
    (element) => element.scrollTop,
  );
  expect(scrollAfter).toBeGreaterThan(scrollBefore);

  await invitationDocument.dispatchEvent("pointerdown");
  await expect(completeInvitation).toHaveAttribute(
    "data-auto-scroll",
    "stopped",
  );
  await expect(showcase).toHaveAttribute("data-auto-cycle", "paused");

  await invitationDocument.evaluate((element) => {
    element.scrollTop = element.scrollHeight;
  });
  await expect(
    showcase.getByRole("heading", {
      name: "Mara, vii și tu?",
    }),
  ).toBeVisible();
  const confirm = showcase.getByRole("button", {
    name: "Da, vin",
  });
  await confirm.click();
  await expect(showcase.getByRole("status")).toContainText(
    "Te așteptăm, Mara!",
  );
  await expect(completeInvitation).not.toContainText("Bilet de acces");
  await expect(
    completeInvitation.getByText(/Răspunsul nu se trimite/),
  ).toBeInViewport();
  await showcase.getByRole("button", { name: "Schimbă răspunsul" }).click();
  await expect(showcase.getByRole("status")).toContainText("Mara, vii și tu?");
  await expect(confirm).toBeEnabled();
  await expectNoHorizontalOverflow(page);
});

test("Hero-ul reia la infinit dashboardul după prezentarea completă a invitației", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/");
  await dismissCookieBanner(page);

  const showcase = page.getByTestId("product-showcase");
  const heroThread = page.getByTestId("hero-thread");

  await expect(showcase).toHaveAttribute("data-auto-cycle", "running");
  await expect(showcase).toHaveAttribute("data-showcase-view", "dashboard");
  await expect(showcase).toHaveAttribute("data-showcase-view", "invitation", {
    timeout: 6_000,
  });

  const completeInvitation = showcase.getByTestId("hero-complete-invitation");
  const program = completeInvitation.locator("[data-program]");
  await expect
    .poll(
      () =>
        program.evaluate((el) => {
          const parent = el.parentElement!;
          return Math.abs(el.offsetTop - parent.scrollTop);
        }),
      { timeout: 12000 },
    )
    .toBeLessThan(2);
  await page.waitForTimeout(600);
  expect(
    await program.evaluate((el) =>
      Math.abs(el.offsetTop - el.parentElement!.scrollTop),
    ),
  ).toBeLessThan(2);
  await expect(completeInvitation).toHaveAttribute(
    "data-auto-scroll",
    "complete",
    { timeout: 20_000 },
  );
  const fadeObservation = await heroThread.evaluate(
    (element) =>
      new Promise<{
        startDashOffset: number;
        endDashOffset: number;
        startOpacity: number;
        endOpacity: number;
      }>((resolve) => {
        const path = element.querySelectorAll("svg")[1]?.querySelector("path");
        const charge = element.querySelectorAll("svg")[1];
        if (!path || !charge)
          throw new Error("Firul din hero nu este disponibil.");

        const observeFade = () => {
          if (element.dataset.charging !== "fading") return;
          observer.disconnect();
          const startDashOffset = Number.parseFloat(
            getComputedStyle(path).strokeDashoffset,
          );
          const startOpacity = Number.parseFloat(
            getComputedStyle(charge).opacity,
          );
          window.setTimeout(() => {
            resolve({
              startDashOffset,
              endDashOffset: Number.parseFloat(
                getComputedStyle(path).strokeDashoffset,
              ),
              startOpacity,
              endOpacity: Number.parseFloat(getComputedStyle(charge).opacity),
            });
          }, 120);
        };

        const observer = new MutationObserver(observeFade);
        observer.observe(element, {
          attributes: true,
          attributeFilter: ["data-charging"],
        });
        observeFade();
      }),
  );
  expect(fadeObservation.endDashOffset).toBeCloseTo(
    fadeObservation.startDashOffset,
    3,
  );
  expect(fadeObservation.endOpacity).toBeLessThan(fadeObservation.startOpacity);
  await expect(showcase).toHaveAttribute("data-showcase-view", "returning", {
    timeout: 4_000,
  });
  const returnMotion = await showcase.evaluate((element) => {
    const [dashboard, invitation] = Array.from(
      element.children,
    ) as HTMLElement[];
    const dashboardStyle = getComputedStyle(dashboard!);
    const phone = invitation!.querySelector<HTMLElement>(
      '[data-testid="hero-invitation-phone"]',
    );
    const phoneStyle = getComputedStyle(phone!);
    return {
      dashboardAnimation: dashboardStyle.animationName,
      dashboardDuration: dashboardStyle.animationDuration,
      phoneAnimation: phoneStyle.animationName,
      phoneDuration: phoneStyle.animationDuration,
    };
  });
  expect(returnMotion.dashboardAnimation).toContain("hero-dashboard-return");
  expect(returnMotion.dashboardDuration).toBe("0.52s");
  expect(returnMotion.phoneAnimation).toContain("hero-phone-return");
  expect(returnMotion.phoneDuration).toBe("0.3s");

  await expect(showcase).toHaveAttribute("data-showcase-view", "dashboard", {
    timeout: 2_000,
  });
  await expect(showcase.getByTestId("hero-invitation-phone")).toHaveCount(0);
  await expect(heroThread).toHaveAttribute("data-charging", "false");

  await expect(showcase).toHaveAttribute("data-showcase-view", "morphing", {
    timeout: 5_000,
  });
  await expect(showcase).toHaveAttribute("data-auto-cycle", "running");
  await expectNoHorizontalOverflow(page);
});

test("intro soluții — deschide clar cele patru zone ale produsului", async ({
  page,
}) => {
  await page.setViewportSize({ width: 864, height: 1000 });
  await page.goto("/");
  await dismissCookieBanner(page);

  const solutions = page.locator("#solutii");
  const heading = solutions.getByRole("heading", {
    level: 2,
    name: "De la plan la ziua evenimentului, fără rupturi.",
  });

  await expect(heading).toBeVisible();
  await expect(solutions).toContainText(
    "Sarbato aduce planul, invitațiile, furnizorii, bugetul și coordonarea din ziua evenimentului într-un singur sistem.",
  );

  const order = await solutions.evaluate((element) => ({
    introFirst:
      element.querySelector("header")?.nextElementSibling?.id === "planificare",
    marqueeBefore:
      element.previousElementSibling?.getAttribute("data-testid") ===
      "service-marquee",
  }));

  expect(order).toEqual({ introFirst: true, marqueeBefore: true });
  await expectNoHorizontalOverflow(page);
});

test("banda de servicii — rulează continuu și se închide fără gol", async ({
  page,
}) => {
  await page.setViewportSize({ width: 864, height: 900 });
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/");
  await dismissCookieBanner(page);

  const marquee = page.getByTestId("service-marquee");
  const track = page.getByTestId("service-marquee-track");
  const groups = marquee.locator("[data-marquee-group]");

  await expect(marquee).toBeVisible();
  await expect(groups).toHaveCount(2);
  await expect(groups.nth(0)).toContainText("Planificare");
  await expect(groups.nth(0)).toContainText("Coordonare în timp real");
  await expect(groups.nth(1)).toHaveAttribute("aria-hidden", "true");

  const motion = await track.evaluate((element) => {
    const style = getComputedStyle(element);
    const animation = element.getAnimations()[0];
    return {
      duration: style.animationDuration,
      iterationCount: style.animationIterationCount,
      timingFunction: style.animationTimingFunction,
      playState: style.animationPlayState,
      iterations: animation?.effect?.getComputedTiming().iterations,
    };
  });

  expect(motion.duration).toBe("30s");
  expect(motion.iterationCount).toBe("infinite");
  expect(motion.timingFunction).toBe("linear");
  expect(motion.playState).toBe("running");
  expect(motion.iterations).toBe(Infinity);

  const seam = await groups.evaluateAll((elements) => {
    const first = elements[0].getBoundingClientRect();
    const second = elements[1].getBoundingClientRect();
    return {
      widthDelta: Math.abs(first.width - second.width),
      edgeDelta: Math.abs(first.right - second.left),
    };
  });

  expect(seam.widthDelta).toBeLessThan(0.5);
  expect(seam.edgeDelta).toBeLessThan(0.5);
  await expectNoHorizontalOverflow(page);
});

test("planificarea — lista și calendarul păstrează sarcinile și termenele", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/#planificare");
  await dismissCookieBanner(page);
  const panel = page.locator("#planificare").getByRole("region");
  const calendar = panel.getByRole("button", { name: "Calendar" });
  const list = panel.getByRole("button", { name: "Listă" });

  for (const width of [864, 390, 320, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    if (width === 864) {
      const box = await panel.boundingBox();
      expect(box!.x).toBeCloseTo(272, 0);
      expect(box!.width).toBeCloseTo(552, 0);
    }
    await expect(list).toHaveAttribute("aria-pressed", "true");
    const rows = panel.locator("tbody tr");
    await expect(rows).toHaveCount(4);
    await expect(rows.first()).toContainText("Trimite invitațiile");
    await expect(rows.first()).toContainText("1 octombrie");
    await expect(rows.first().getByText("Comunicare")).toBeVisible();
    await expect(rows.first().getByText("Finalizată")).toBeVisible();
    await calendar.press("Enter");
    await expect(calendar).toHaveAttribute("aria-pressed", "true");
    const dates = panel.getByRole("listitem");
    await expect(dates).toHaveCount(4);
    await expect(dates.first()).toContainText("Trimite invitațiile");
    await expect(dates.first()).toContainText("Comunicare");
    await expect(dates.first().locator("time")).toHaveText("1Octombrie");
    await expectNoHorizontalOverflow(page);
    await list.click();
    await expect(rows.first()).toBeVisible();
    await expectNoHorizontalOverflow(page);
  }
});

for (const width of [390, 1280]) {
  test(`invitația demonstrativă — confirmare, listă și revenire la ${width}px`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize({ width, height: width === 390 ? 705 : 900 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/#invitatii");
    await dismissCookieBanner(page);
    const guests = page.locator("#invitatii");
    const mara = guests.getByRole("row").filter({ hasText: "Mara" });
    const hero = page.locator("#produs");
    const result = hero.getByRole("link", { name: "Vezi răspunsul în listă" });
    const mutations: string[] = [];
    page.on("request", (r) => {
      if (r.method() !== "GET" && r.url().includes("/api/"))
        mutations.push(r.url());
    });
    await expect(mara).toContainText("În așteptare");
    await guests
      .getByRole("link", { name: "Încearcă invitația Marei" })
      .click();
    await expect(page).toHaveURL(/#produs$/);
    await expect(hero).toHaveAttribute("data-auto-cycle", "paused");
    await expect(result).toHaveCount(0);
    await hero.getByRole("button", { name: "Programul serii" }).click();
    await hero.getByRole("button", { name: "Răspunde invitației" }).click();
    await hero.getByRole("button", { name: "Da, vin" }).click();
    await expect(result).toBeInViewport();
    await expect(hero.getByRole("status")).toContainText("Te așteptăm, Mara!");
    await expect(mara).toContainText("A confirmat");
    await expect(hero).not.toContainText("Plan de mese");
    await expect(hero.getByText(/Răspunsul nu se trimite/)).toBeInViewport();
    await expect(
      hero.getByRole("button", { name: "Schimbă răspunsul" }),
    ).toBeInViewport();
    await page.screenshot({ path: testInfo.outputPath("hero-confirmare.png") });
    await result.click();
    await expect(page).toHaveURL(/#invitatii$/);
    await expect(mara).toBeInViewport();
    await expect(guests.locator("tbody tr:visible")).toHaveCount(
      width === 390 ? 1 : 4,
    );
    await page.screenshot({
      path: testInfo.outputPath("lista-confirmare.png"),
    });
    await page.setViewportSize({
      width: width === 390 ? 1280 : 390,
      height: 900,
    });
    await guests.getByRole("link", { name: "Înapoi la invitație" }).click();
    const reset = hero.getByRole("button", { name: "Schimbă răspunsul" });
    await expect(reset).toBeInViewport();
    await reset.click();
    await expect(mara).toContainText("În așteptare");
    await expect(result).toHaveCount(0);
    await expectNoHorizontalOverflow(page);
    expect(mutations).toEqual([]);
  });
}

test("panoul de produs deschide invitația în pagină și trimite la exemple", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");
  await dismissCookieBanner(page);
  const dashboard = page.locator("#produs");
  expect(
    await dashboard
      .locator("[data-metric-key] a")
      .evaluateAll((links) => links.map((link) => link.getAttribute("href"))),
  ).toEqual(["#invitatii", "#furnizori", "#planificare", "#furnizori"]);
  await dashboard.getByRole("link", { name: "Vezi invitația" }).click();
  await expect(page).toHaveURL(/#produs$/);
  await expect(dashboard).toHaveAttribute("data-showcase-view", "invitation");
  await expect(
    dashboard.getByRole("heading", { name: "The Assembly" }),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Vezi produsul", exact: true })
    .first()
    .click();
  await expect(dashboard).toHaveAttribute("data-showcase-view", "dashboard");
  await expect(
    dashboard.getByRole("link", { name: "Vezi invitația" }),
  ).toBeVisible();
  await expect(page.locator("#solutii a[href='/create-account']")).toHaveCount(
    0,
  );
});

test("furnizori — oferta și bugetul se schimbă împreună, plata rămâne directă", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/#furnizori");
  await dismissCookieBanner(page);
  const section = page.locator("#furnizori");
  await expect(section).not.toContainText("RON");
  for (const width of [320, 390, 640, 641, 768, 864, 1440]) {
    const mobile = width <= 640;
    await page.setViewportSize({ width, height: 900 });
    await expect(
      section.getByText(
        mobile
          ? /Plătești direct furnizorului/
          : /plata o faci direct către furnizor/,
      ),
    ).toBeVisible();
    const status = section.locator("dd");
    await expect(status.nth(0)).toHaveText("Acceptată");
    await expect(status.nth(1)).toHaveText("Confirmată");
    await expect(
      status.nth(2).getByText(mobile ? "Adăugat" : "Asociat", { exact: true }),
    ).toBeVisible();
    await expect(
      section.getByText(mobile ? "Sumă rezervată" : "Sumă angajată"),
    ).toBeVisible();
    await section
      .getByRole("button", {
        name: mobile ? "Vezi oferta inițială" : "Înainte de acceptare",
      })
      .click();
    await expect(status.nth(0)).toHaveText("În analiză");
    await expect(status.nth(1)).toHaveText("Neconfirmată");
    await expect(
      status
        .nth(2)
        .getByText(mobile ? "În așteptare" : "Neasociat", { exact: true }),
    ).toBeVisible();
    await expect(
      section.getByText(mobile ? "Nimic rezervat" : "Fără angajament"),
    ).toBeVisible();
    await section
      .getByRole("button", {
        name: mobile ? "Vezi oferta acceptată" : "După acceptare",
      })
      .click();
    for (const panel of await page
      .locator("#solutii [data-demo-content]")
      .all()) {
      expect(
        await panel.evaluate((el) => el.scrollWidth - el.clientWidth),
      ).toBe(0);
    }
    await expectNoHorizontalOverflow(page);
  }
});

test("furnizori pe mobil — bugetul se extinde și urmărește oferta selectată", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#furnizori");
  await dismissCookieBanner(page);
  const section = page.locator("#furnizori");
  const button = (name: string) =>
    section.getByRole("button", { name, exact: true });
  const rows = section.getByRole("listitem");
  const selected = section.locator('li[data-selected="true"]');
  await expect(rows).toHaveCount(1);
  await expect(selected).toContainText("Foto-video");
  await expect(button("Vezi toate")).toHaveAttribute("aria-expanded", "false");
  await button("Vezi toate").press("Enter");
  await expect(button("Restrânge")).toHaveAttribute("aria-expanded", "true");
  await expect(rows).toHaveCount(4);
  await button("Furnizorul următor").click();
  await expect(selected).toContainText("Tehnic");
  await expect(selected.getByText("Nimic rezervat")).toBeVisible();
  await button("Vezi oferta acceptată").click();
  await expect(selected.getByText("Sumă rezervată")).toBeVisible();
  await button("Restrânge").click();
  await expect(rows).toHaveCount(1);
  await expect(rows).toContainText("Tehnic");
  await button("Furnizorul anterior").click();
  await expect(rows).toContainText("Foto-video");
  await expect(selected.getByText("Sumă rezervată")).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 940 });
  await expect(button("Vezi toate")).toBeHidden();
  await expect(rows).toHaveCount(4);
  await expect(section.getByRole("columnheader")).toHaveCount(3);
  await expect(
    rows.filter({ hasText: "Tehnic" }).getByText("Rezervat"),
  ).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test("furnizori — alegerea și starea fiecărei oferte se păstrează la schimbarea ecranului", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 940 });
  await page.goto("/#furnizori");
  await dismissCookieBanner(page);
  const section = page.locator("#furnizori");
  const budgetLine = section.locator('li[data-selected="true"]');
  const filter = section.getByRole("combobox", { name: "Categorie furnizori" });
  await filter.selectOption({ label: "Lumini" });
  await expect(section.getByRole("columnheader")).toHaveCount(1);
  await expect(budgetLine).toContainText("Lumini");
  await filter.selectOption({ label: "Toate" });
  await expect(section.getByRole("columnheader")).toHaveCount(3);
  const sound = section.getByRole("button", { name: /SoundPro/ });
  await sound.click();
  await expect(sound).toHaveAttribute("aria-pressed", "true");
  await expect(budgetLine).toContainText("Tehnic");
  await expect(budgetLine).toContainText("Planificat");
  await section.getByRole("button", { name: "După acceptare" }).click();
  await expect(budgetLine).toContainText("Rezervat");
  await page.setViewportSize({ width: 390, height: 844 });
  const advance = section.getByRole("button", { name: "Furnizorul următor" });
  await advance.click();
  await expect(section.getByText("LightArt", { exact: true })).toBeVisible();
  await expect(budgetLine).toContainText("Lumini");
  await expect(budgetLine.getByText("Nimic rezervat")).toBeVisible();
  await advance.click();
  await expect(budgetLine).toContainText("Foto-video");
  await expect(budgetLine.getByText("Sumă rezervată")).toBeVisible();
  await section.getByRole("button", { name: "Furnizorul anterior" }).click();
  await expect(budgetLine).toContainText("Lumini");
  await section.getByRole("button", { name: "Furnizorul anterior" }).click();
  await expect(budgetLine).toContainText("Tehnic");
  await expect(budgetLine.getByText("Sumă rezervată")).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test("ultimele două capitole — inversează produsul și narațiunea doar pe ecrane late", async ({
  page,
}) => {
  await page.setViewportSize({ width: 864, height: 1000 });
  await page.goto("/");
  await dismissCookieBanner(page);

  for (const id of ["furnizori", "ziua-evenimentului"]) {
    const section = page.locator(`#${id}`);
    await expect(section).toHaveAttribute("data-story-layout", "reverse");

    const desktopOrder = await section.evaluate((element) => {
      const copy = element.querySelector<HTMLElement>("[data-story-copy]")!;
      const surface = element.querySelector<HTMLElement>(
        '[class*="storySurface"]',
      )!;
      const copyRect = copy.getBoundingClientRect();
      const surfaceRect = surface.getBoundingClientRect();
      return {
        sourceCopyFirst: element.firstElementChild === copy,
        surfaceBeforeCopy: surfaceRect.right < copyRect.left,
      };
    });

    expect(desktopOrder).toEqual({
      sourceCopyFirst: true,
      surfaceBeforeCopy: true,
    });
  }

  await page.setViewportSize({ width: 390, height: 844 });

  for (const id of ["furnizori", "ziua-evenimentului"]) {
    const mobileOrder = await page.locator(`#${id}`).evaluate((element) => {
      const copy = element.querySelector<HTMLElement>("[data-story-copy]")!;
      const surface = element.querySelector<HTMLElement>(
        '[class*="storySurface"]',
      )!;
      const copyRect = copy.getBoundingClientRect();
      const surfaceRect = surface.getBoundingClientRect();
      return copyRect.bottom <= surfaceRect.top;
    });
    expect(mobileOrder).toBe(true);
  }

  await expectNoHorizontalOverflow(page);
});

test("ziua evenimentului — parcurge și reia momentele din invitație", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/#ziua-evenimentului");
  await dismissCookieBanner(page);
  const section = page.locator("#ziua-evenimentului");
  const schedule = section.locator("ol");
  const current = schedule.locator('[aria-current="step"]');
  const upcoming = schedule.locator('[aria-current="step"] + li');
  const next = section.getByRole("button", { name: "Vezi următorul moment" });
  for (const width of [1440, 864, 390, 320]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(schedule.locator("time")).toHaveText([
      "18:00",
      "19:00",
      "20:30",
      "22:00",
    ]);
    for (const [i, title] of ["Bun venit", "Conversații", "Cină"].entries()) {
      if (i) await next.click();
      await expect(current).toContainText(title);
      await expect(current).toContainText("Acum");
      await expect(upcoming).toContainText("Urmează");
      await expect(upcoming).toContainText(
        ["Conversații", "Cină", "Concert live"][i],
      );
    }
    await section.getByRole("button", { name: "Reia programul" }).click();
    await expect(current).toContainText("Bun venit");
    for (const [name, member] of [
      [/^Echipă/, "Vlad M."],
      [/^Furnizori/, "City Events"],
    ] as const) {
      const toggle = section.getByRole("button", { name });
      await toggle.click();
      await expect(toggle).toHaveAttribute("aria-expanded", "true");
      await expect(section.getByText(member)).toBeVisible();
      await expectNoHorizontalOverflow(page);
      await toggle.click();
      await expect(section.getByText(member)).toBeHidden();
    }
    await expectNoHorizontalOverflow(page);
  }
});

test("firul CTA final — unește bordura bannerului cu primul buton", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });

  for (const width of [821, 864, 940, 941, 1024, 1214, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await dismissCookieBanner(page);

    const cta = page.locator("#despre");
    const primary = cta.getByRole("link", { name: "Începe organizarea" });
    const thread = cta.locator('[class*="finalThread"]');
    const node = thread.locator("i");

    await expect(thread, `firul final @ ${width}px`).toBeVisible();
    await expect(thread.locator("path")).toHaveCount(1);

    const ctaBox = await cta.boundingBox();
    const primaryBox = await primary.boundingBox();
    const threadBox = await thread.boundingBox();
    const nodeBox = await node.boundingBox();
    expect(ctaBox).not.toBeNull();
    expect(primaryBox).not.toBeNull();
    expect(threadBox).not.toBeNull();
    expect(nodeBox).not.toBeNull();

    const nodeCenterX = nodeBox!.x + nodeBox!.width / 2;
    const nodeCenterY = nodeBox!.y + nodeBox!.height / 2;
    const buttonCenterY = primaryBox!.y + primaryBox!.height / 2;
    const threadBottom = threadBox!.y + threadBox!.height;
    const ctaBottom = ctaBox!.y + ctaBox!.height;

    expect(Math.abs(nodeCenterX - (primaryBox!.x + 1))).toBeLessThan(0.6);
    expect(Math.abs(nodeCenterY - buttonCenterY)).toBeLessThan(0.6);
    expect(Math.abs(threadBottom - ctaBottom)).toBeLessThan(0.6);
    expect(nodeBox!.width).toBeGreaterThanOrEqual(8);
    expect(nodeBox!.width).toBeLessThanOrEqual(9);
    expect(Math.abs(nodeBox!.width - nodeBox!.height)).toBeLessThan(0.1);
    expect(threadBox!.width).toBeGreaterThanOrEqual(99);
    expect(threadBox!.width).toBeLessThanOrEqual(121);
    await expectNoHorizontalOverflow(page);
  }

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator("#despre [class*='finalThread']")).toBeHidden();
  await expectNoHorizontalOverflow(page);
});

test("control room — păstrează proporția corpului din concept pe toate lățimile split", async ({
  page,
}) => {
  const referenceRatio = 351 / 512;

  for (const width of [821, 864, 940, 941, 1024, 1180, 1437, 1600]) {
    await page.setViewportSize({ width, height: 1000 });
    await page.goto("/");

    const body = await page
      .locator('#produs [class*="controlBody"]')
      .boundingBox();

    expect(body, `control body @ ${width}px`).not.toBeNull();
    expect(
      Math.abs(body!.height / body!.width - referenceRatio),
      `aspect ratio @ ${width}px`,
    ).toBeLessThan(0.008);
    await expectNoHorizontalOverflow(page);
  }
});

test("bara control room — păstrează densitatea compactă din concept", async ({
  page,
}) => {
  for (const width of [821, 864, 1024, 1437, 1600]) {
    await page.setViewportSize({ width, height: 1000 });
    await page.goto("/");

    const rail = await page
      .getByRole("navigation", { name: "Module produs prezentate" })
      .boundingBox();
    const controlBody = await page
      .locator('#produs [class*="controlBody"]')
      .boundingBox();
    const activeModule = await page
      .getByRole("navigation", { name: "Module produs prezentate" })
      .locator("span")
      .first()
      .boundingBox();

    expect(rail, `rail @ ${width}px`).not.toBeNull();
    expect(controlBody, `control body @ ${width}px`).not.toBeNull();
    expect(activeModule, `active module @ ${width}px`).not.toBeNull();
    expect(rail!.width).toBeGreaterThanOrEqual(28);
    expect(rail!.width).toBeLessThanOrEqual(29);
    expect(rail!.x - controlBody!.x).toBeGreaterThanOrEqual(6);
    expect(rail!.x - controlBody!.x).toBeLessThanOrEqual(7);
    expect(rail!.y - controlBody!.y).toBeGreaterThanOrEqual(8);
    expect(rail!.y - controlBody!.y).toBeLessThanOrEqual(9);
    expect(activeModule!.width).toBeGreaterThanOrEqual(28);
    expect(activeModule!.width).toBeLessThanOrEqual(29);
    await expectNoHorizontalOverflow(page);
  }
});

test("firul evenimentului — păstrează ordinea și culorile conceptului", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1329, height: 1000 });
  await page.goto("/");

  const flow = page.locator(
    '#produs [aria-label="Firul etapelor evenimentului"]',
  );
  const stages = flow.locator('[class*="flowStage"]');
  const nodes = stages.locator('[class*="flowNode"]');

  await expect(stages).toHaveText([
    "Plan",
    "Invitații",
    "RSVP",
    "Logistică",
    "Furnizori",
    "Buget",
    "Ziua evenimentului",
  ]);

  const colors = await nodes.evaluateAll((elements) =>
    elements.map((element) => {
      const style = getComputedStyle(element);
      return { border: style.borderColor, icon: style.color };
    }),
  );
  expect(colors).toEqual([
    { border: "rgb(66, 19, 67)", icon: "rgb(66, 19, 67)" },
    { border: "rgb(66, 19, 67)", icon: "rgb(66, 19, 67)" },
    { border: "rgb(66, 19, 67)", icon: "rgb(66, 19, 67)" },
    { border: "rgb(231, 173, 34)", icon: "rgb(231, 173, 34)" },
    { border: "rgb(91, 157, 118)", icon: "rgb(91, 157, 118)" },
    { border: "rgb(91, 157, 118)", icon: "rgb(91, 157, 118)" },
    { border: "rgb(91, 157, 118)", icon: "rgb(91, 157, 118)" },
  ]);

  const lineBackground = await flow
    .locator('[class*="flowLine"]')
    .evaluate((element) => getComputedStyle(element).backgroundImage);
  expect(lineBackground).toContain("rgb(66, 19, 67)");
  expect(lineBackground).toContain("rgb(91, 157, 118)");
  expect(lineBackground).not.toContain("rgb(231, 173, 34)");
});

test("liniile capitolelor — formează cele două trasee continue din concept", async ({
  page,
}) => {
  for (const width of [864, 1329]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");

    const layer = page.getByTestId("story-thread-layer");
    await expect(layer, `thread layer @ ${width}px`).toBeVisible();
    await expect(layer.locator("path")).toHaveCount(2);

    const geometry = await page.evaluate(() => {
      const stack = document.querySelector<HTMLElement>("#solutii")!;
      const stackRect = stack.getBoundingClientRect();
      const nodes = Array.from(
        stack.querySelectorAll<HTMLElement>("[data-story-node]"),
      ).map((node) => {
        const rect = node.getBoundingClientRect();
        return {
          x: rect.left + rect.width / 2 - stackRect.left,
          y: rect.top + rect.height / 2 - stackRect.top,
        };
      });
      const paths = Array.from(
        stack.querySelectorAll<SVGPathElement>(
          '[data-testid="story-thread-layer"] path',
        ),
      ).map((path) => {
        const d = path.getAttribute("d") ?? "";
        const start = d.match(/^M ([\d.-]+) ([\d.-]+)/);
        const terminal = d.match(/([\d.-]+) ([\d.-]+)$/);
        return {
          start: start ? { x: Number(start[1]), y: Number(start[2]) } : null,
          terminal: terminal
            ? { x: Number(terminal[1]), y: Number(terminal[2]) }
            : null,
          cornerDepth: Number(path.dataset.cornerDepth),
          mirrored: path.dataset.mirrored,
          stroke: getComputedStyle(path).stroke,
          length: path.getTotalLength(),
        };
      });
      const gradients = Array.from(
        stack.querySelectorAll<SVGLinearGradientElement>(
          '[data-testid="story-thread-layer"] linearGradient',
        ),
      ).map((gradient) =>
        Array.from(gradient.querySelectorAll("stop")).map(
          (stop) => getComputedStyle(stop).stopColor,
        ),
      );
      const surfaces = Array.from(
        stack.querySelectorAll<HTMLElement>("[class*='storySurface']"),
      ).map((surface) => {
        const rect = surface.getBoundingClientRect();
        return { x: rect.x, width: rect.width };
      });

      return { nodes, paths, gradients, surfaces };
    });

    expect(geometry.gradients).toEqual([
      [
        "rgb(66, 19, 67)",
        "rgb(66, 19, 67)",
        "rgb(91, 157, 118)",
        "rgb(91, 157, 118)",
      ],
      [
        "rgb(231, 173, 34)",
        "rgb(231, 173, 34)",
        "rgb(91, 157, 118)",
        "rgb(91, 157, 118)",
      ],
    ]);
    expect(geometry.paths.map((path) => path.mirrored)).toEqual([
      "false",
      "true",
    ]);
    geometry.paths.forEach((path, index) => {
      const firstNode = geometry.nodes[index * 2];
      const secondNode = geometry.nodes[index * 2 + 1];
      expect(path.start).not.toBeNull();
      expect(path.terminal).not.toBeNull();
      expect(Math.abs(path.start!.x - firstNode.x)).toBeLessThan(0.6);
      expect(Math.abs(path.start!.y - firstNode.y)).toBeLessThan(0.6);
      expect(Math.abs(path.terminal!.x - secondNode.x)).toBeLessThan(0.6);
      expect(Math.abs(path.terminal!.y - secondNode.y)).toBeLessThan(0.6);
      expect(path.stroke).toContain("url");
      expect(path.cornerDepth).toBeGreaterThanOrEqual(6);
      expect(path.cornerDepth).toBeLessThanOrEqual(8);
      expect(path.length).toBeGreaterThan(800);
    });

    if (width === 864) {
      expect(geometry.surfaces[0].x).toBeGreaterThanOrEqual(271);
      expect(geometry.surfaces[0].x).toBeLessThanOrEqual(273);
    }
    await expectNoHorizontalOverflow(page);
  }
});

test("cardurile de status din hero — urmează ordinea, iconografia și paleta conceptului", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1329, height: 1000 });
  await page.goto("/");

  const cards = page.locator("#produs [data-metric-key]");
  await expect(cards).toHaveCount(4);
  await expect(cards.locator("h3")).toHaveText([
    "RSVP",
    "Buget",
    "Activități",
    "Furnizori",
  ]);
  await expect(cards.locator("p")).toHaveText([
    "Răspunsuri primite",
    "Cheltuit până acum",
    "De făcut astăzi",
    "Confirmări în așteptare",
  ]);
  await expect(cards.locator("a")).toHaveText([
    "Vezi detalii",
    "Vezi bugetul",
    "Vezi lista",
    "Vezi furnizorii",
  ]);
  await expect(cards.locator("strong")).toHaveText(["—", "—", "—", "—"]);
  await expect(cards.first().locator("xpath=..")).toHaveAttribute(
    "data-metric-source",
    "preview",
  );

  const geometry = await cards.evaluateAll((elements) =>
    elements.map((element) => {
      const card = element.getBoundingClientRect();
      const title = element.querySelector("h3")!.getBoundingClientRect();
      const icon = element.querySelector("div > span")!;
      const bar = element.querySelector<HTMLElement>(
        "[class*='metricBar'] > i",
      )!;
      const track = bar.parentElement!;
      return {
        width: card.width,
        height: card.height,
        titleHeight: title.height,
        iconColor: getComputedStyle(icon).color,
        barColor: getComputedStyle(bar).backgroundColor,
        barRatio:
          bar.getBoundingClientRect().width /
          track.getBoundingClientRect().width,
      };
    }),
  );

  expect(
    Math.max(...geometry.map(({ width }) => width)) -
      Math.min(...geometry.map(({ width }) => width)),
  ).toBeLessThan(1);
  expect(
    Math.max(...geometry.map(({ height }) => height)) -
      Math.min(...geometry.map(({ height }) => height)),
  ).toBeLessThan(1);
  expect(
    Math.max(...geometry.map(({ titleHeight }) => titleHeight)) -
      Math.min(...geometry.map(({ titleHeight }) => titleHeight)),
  ).toBeLessThan(1);
  expect(geometry.map(({ iconColor }) => iconColor)).toEqual([
    "rgb(91, 157, 118)",
    "rgb(36, 28, 36)",
    "rgb(239, 107, 88)",
    "rgb(36, 28, 36)",
  ]);
  expect(geometry.map(({ barColor }) => barColor)).toEqual([
    "rgb(91, 157, 118)",
    "rgb(91, 157, 118)",
    "rgb(239, 107, 88)",
    "rgb(91, 157, 118)",
  ]);
  expect(geometry.map(({ barRatio }) => Number(barRatio.toFixed(2)))).toEqual([
    0.62, 0.68, 0.52, 0.52,
  ]);
  await expectNoHorizontalOverflow(page);
});

test("firul hero — rămâne ancorat între CTA și control room la toate lățimile split", async ({
  page,
}) => {
  for (const width of [821, 864, 940, 941, 1024, 1180, 1181, 1440, 1600]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await expect(page.getByTestId("hero-thread")).toHaveAttribute(
      "data-ready",
      "true",
    );

    const anchors = await page.evaluate(() => {
      const hero = document.querySelector<HTMLElement>(
        '[data-concept="product-first-control-room-v1"] > section:first-child',
      );
      const primary = hero?.querySelector<HTMLAnchorElement>(
        'a[href="/create-account"]',
      );
      const secondary = primary?.nextElementSibling;
      const thread = hero?.querySelector<HTMLElement>(
        '[data-testid="hero-thread"]',
      );
      const curve = thread?.querySelector<SVGSVGElement>(
        'svg[viewBox="0 0 260 82"]',
      );
      const dot = thread?.querySelector<HTMLElement>("span");
      const copy = hero?.querySelector<HTMLElement>("[data-hero-thread-start]")
        ?.parentElement?.parentElement;
      const control = document.querySelector<HTMLElement>("#produs");

      if (
        !primary ||
        !(secondary instanceof HTMLElement) ||
        !thread ||
        !curve ||
        !dot ||
        !copy ||
        !control
      ) {
        return null;
      }
      const primaryRect = primary.getBoundingClientRect();
      const secondaryRect = secondary.getBoundingClientRect();
      const threadRect = thread.getBoundingClientRect();
      const dotRect = dot.getBoundingClientRect();
      const controlRect = control.getBoundingClientRect();

      return {
        startDelta: threadRect.x - (primaryRect.x + primaryRect.width / 2),
        startYDelta: threadRect.y - primaryRect.bottom,
        endDelta: dotRect.x + dotRect.width / 2 - controlRect.x,
        dotRoundness: Math.abs(dotRect.width - dotRect.height),
        buttonRowDelta: secondaryRect.y - primaryRect.y,
        layers: {
          curve: Number(getComputedStyle(curve).zIndex),
          control: Number(getComputedStyle(control).zIndex),
          copy: Number(getComputedStyle(copy).zIndex),
          dot: Number(getComputedStyle(dot).zIndex),
        },
        dotColors: {
          outer: getComputedStyle(dot).borderColor,
          inner: getComputedStyle(dot, "::before").borderColor,
          center: getComputedStyle(dot, "::before").backgroundColor,
          innerWidth: getComputedStyle(dot, "::before").borderWidth,
        },
      };
    });

    expect(anchors).not.toBeNull();
    expect(Math.abs(anchors!.startDelta), `start @ ${width}px`).toBeLessThan(1);
    expect(Math.abs(anchors!.startYDelta), `start y @ ${width}px`).toBeLessThan(
      1,
    );
    expect(Math.abs(anchors!.endDelta), `end @ ${width}px`).toBeLessThan(1);
    expect(anchors!.dotRoundness, `dot @ ${width}px`).toBeLessThan(0.2);
    expect(
      Math.abs(anchors!.buttonRowDelta),
      `buttons @ ${width}px`,
    ).toBeLessThan(1);
    expect(anchors!.layers, `layers @ ${width}px`).toEqual({
      curve: 0,
      control: 1,
      copy: 2,
      dot: 3,
    });
    expect(anchors!.dotColors, `dot colors @ ${width}px`).toEqual({
      outer: "rgba(239, 107, 88, 0.35)",
      inner: "rgb(239, 107, 88)",
      center: "rgb(255, 254, 253)",
      innerWidth: "2px",
    });
    await expectNoHorizontalOverflow(page);
  }

  await expect(
    page.locator('[data-testid="hero-thread"] svg').first().locator("path"),
  ).toHaveAttribute("d", "M0 0 C0 56 14 70 53 70 C124 70 202 14 260 14");

  await page.setViewportSize({ width: 820, height: 900 });
  await page.goto("/");
  await expect(
    page.locator(
      '[data-concept="product-first-control-room-v1"] > section:first-child [data-testid="hero-thread"]',
    ),
  ).toBeHidden();
});

for (const viewport of [
  { name: "320", width: 320, height: 720 },
  { name: "tablet-768", width: 768, height: 1024 },
  { name: "laptop-1024", width: 1024, height: 768 },
] as const) {
  test(`landing ${viewport.name} — fără overflow`, async ({ page }) => {
    await page.setViewportSize(viewport);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectNoHorizontalOverflow(page);
  });
}

test("tranziția mobil-tabletă — nu lasă coloane fantomă sau salturi de lățime", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });

  const samples: Array<{ viewport: number; panelWidth: number }> = [];
  for (const width of [639, 640, 641, 660, 700, 740, 780, 800, 820]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await dismissCookieBanner(page);

    const geometry = await page.locator("#produs").evaluate((controlRoom) => {
      const body = controlRoom.querySelector<HTMLElement>(
        '[class*="controlBody"]',
      );
      const content = controlRoom.querySelector<HTMLElement>(
        '[class*="controlContent"]',
      );
      const nextStep = controlRoom.querySelector<HTMLElement>(
        '[class*="mobileNextStep"]',
      );
      if (!body || !content || !nextStep) return null;

      const panelRect = controlRoom.getBoundingClientRect();
      const bodyRect = body.getBoundingClientRect();
      const contentRect = content.getBoundingClientRect();
      const nextRect = nextStep.getBoundingClientRect();
      return {
        panelWidth: panelRect.width,
        bodyWidth: bodyRect.width,
        contentWidth: contentRect.width,
        contentOffset: contentRect.x - bodyRect.x,
        nextWidth: nextRect.width,
      };
    });

    expect(geometry, `geometrie @ ${width}px`).not.toBeNull();
    expect(
      Math.abs(geometry!.contentOffset),
      `aliniere conținut @ ${width}px`,
    ).toBeLessThan(1);
    expect(
      geometry!.contentWidth / geometry!.bodyWidth,
      `corp complet @ ${width}px`,
    ).toBeGreaterThan(0.99);
    expect(
      geometry!.nextWidth / geometry!.contentWidth,
      `card următorul pas @ ${width}px`,
    ).toBeGreaterThan(0.9);

    samples.push({ viewport: width, panelWidth: geometry!.panelWidth });
    await expectNoHorizontalOverflow(page);
  }

  for (let index = 1; index < samples.length; index += 1) {
    expect(
      samples[index].panelWidth,
      `lățimea trebuie să crească fluid @ ${samples[index].viewport}px`,
    ).toBeGreaterThanOrEqual(samples[index - 1].panelWidth - 0.5);
  }

  const before = samples.find(({ viewport }) => viewport === 640)!;
  const after = samples.find(({ viewport }) => viewport === 641)!;
  expect(Math.abs(after.panelWidth - before.panelWidth)).toBeLessThan(2);
});

for (const width of [360, 1280]) {
  test(`navigația publică revine la secțiunile de pe home inclusiv de pe paginile juridice la ${width}px`, async ({
    page,
  }) => {
    const errors = collectBrowserErrors(page);
    await page.setViewportSize({ width, height: 850 });
    for (const route of [
      "/termeni",
      "/terms",
      "/confidentialitate",
      "/privacy",
      "/rambursari",
      "/cookies",
      "/checkout",
    ]) {
      // Let Next finish the current page's prefetches before a hard
      // navigation. WebKit reports interrupted fetches as page errors.
      const response = await page.goto(route, { waitUntil: "networkidle" });
      expect([200, 304], route).toContain(response?.status());
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await dismissCookieBanner(page);
      await expectNoHorizontalOverflow(page);
      if (width === 360) {
        await page.getByRole("button", { name: "Deschide meniul" }).click();
      }
      const nav = page.getByRole("navigation", {
        name: width === 360 ? "Navigație mobilă" : "Navigație principală",
      });
      const links = nav.locator("a[href*='#']");
      await expect(links).toHaveCount(5);
      expect(
        await links.evaluateAll((items) =>
          items.map((item) => item.getAttribute("href")),
        ),
      ).toEqual([
        "/#produs",
        "/#solutii",
        "/#abonamente",
        "/#intrebari",
        "/#despre",
      ]);
      if (route === "/checkout") {
        await nav.getByRole("link", { name: "Prețuri" }).click();
        await expect(page).toHaveURL(/\/#abonamente$/);
        await expect(page.locator("#abonamente")).toBeInViewport();
        await page.waitForLoadState("networkidle");
      } else if (width === 360) {
        await page.keyboard.press("Escape");
        await expect(nav).toBeHidden();
      }
    }
    expect(errors).toEqual([]);
  });
}

test("hero — firul pornește vizibil, iar animația nu mută focusul și se oprește în afara ecranului", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");
  await dismissCookieBanner(page);
  const cta = page.locator("[data-hero-thread-start]");
  await cta.focus();
  const showcase = page.getByTestId("product-showcase");
  const thread = page.getByTestId("hero-thread");
  const sample = await thread.evaluate(
    (element) =>
      new Promise<{ opacity: number; elapsed: number }>((resolve, reject) => {
        const timeout = window.setTimeout(
          () => reject(new Error("Firul nu s-a conectat")),
          8000,
        );
        const svg = element.querySelectorAll("svg")[1];
        const path = svg.querySelector("path")!;
        const observer = new MutationObserver(() => {
          if (element.dataset.charging !== "true") return;
          observer.disconnect();
          const start = performance.now();
          const opacity = Number(getComputedStyle(svg).opacity);
          const frame = () => {
            if (parseFloat(path.style.strokeDashoffset) > 0)
              requestAnimationFrame(frame);
            else {
              window.clearTimeout(timeout);
              resolve({ opacity, elapsed: performance.now() - start });
            }
          };
          requestAnimationFrame(frame);
        });
        observer.observe(element, {
          attributes: true,
          attributeFilter: ["data-charging"],
        });
      }),
  );
  expect(sample.opacity).toBe(1);
  expect(sample.elapsed).toBeLessThan(700);
  await testInfo.attach("thread-timing", {
    body: JSON.stringify(sample),
    contentType: "application/json",
  });
  const invitation = page.getByTestId("hero-complete-invitation");
  await expect(invitation).toHaveAttribute("data-auto-scroll", "running");
  await expect(cta).toBeFocused();
  await expect(showcase).toHaveAttribute("data-auto-cycle", "running");
  await expect
    .poll(() =>
      invitation
        .locator("img")
        .first()
        .evaluate((image: HTMLImageElement) => image.naturalWidth),
    )
    .toBeGreaterThan(0);
  await page.screenshot({ path: testInfo.outputPath("hero-phone.png") });
  await page.locator("#abonamente").scrollIntoViewIfNeeded();
  await expect(showcase).toHaveAttribute("data-auto-cycle", "paused");
  await expect(invitation).toHaveCount(0);
  await showcase.scrollIntoViewIfNeeded();
  await expect(showcase).toHaveAttribute("data-auto-cycle", "running");
  await expect(showcase).toHaveAttribute("data-showcase-view", "dashboard");
});

test("meniul mobil eliberează pagina la rotire și restabilește focusul la Escape", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Deschide meniul" });
  const drawer = page.getByRole("dialog");
  await trigger.click();
  await expect(drawer).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(drawer).toBeHidden();
  await expect(trigger).toBeFocused({ timeout: 2000 });
  await trigger.click();
  await expect(drawer).toBeVisible();
  await page.setViewportSize({ width: 844, height: 390 });
  await expect(drawer).toBeHidden({ timeout: 2000 });
  await expect(page.locator("body")).not.toHaveCSS("overflow", "hidden");
  await expect(
    page.getByRole("navigation", { name: "Navigație principală" }),
  ).toBeVisible();
});

test("paginile de acces public se încadrează pe telefon și desktop", async ({
  page,
}) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  for (const width of [320, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    for (const route of [
      "/sign-in",
      "/create-account",
      "/forgot-password",
      "/reset-password",
      "/magic-link",
      "/verify-email",
      "/invitation",
      "/vendor-invitation",
      "/beta-invitation",
      "/expired-link",
      "/session-expired",
      "/access-denied",
    ]) {
      await test.step(route + " @ " + width, async () => {
        // Let Next finish the current page's prefetches before a hard
        // navigation. WebKit reports interrupted fetches as page errors.
        const response = await page.goto(route, { waitUntil: "networkidle" });
        // The production proxy intentionally hides the private beta route.
        if (route === "/beta-invitation") {
          expect(response?.status()).toBe(404);
          return;
        }
        expect([200, 304], route).toContain(response?.status());
        await expect(page.getByRole("main")).toBeVisible();
        await page.evaluate(() => document.fonts.ready.then(() => undefined));
        const overflow = await page.evaluate(
          () =>
            document.documentElement.scrollWidth -
            document.documentElement.clientWidth,
        );
        expect.soft(overflow, route + " @ " + width).toBe(0);
      });
    }
  }
  expect(pageErrors).toEqual([]);
});
