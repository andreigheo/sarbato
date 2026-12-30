import { expect, test, type Page } from "@playwright/test";

// Each demo starts in a fresh context. Let Playwright distribute these cases
// across CI shards without splitting stateful suites in other files.
test.describe.configure({ mode: "parallel" });

const editor = "/invitations/editor?demo=1";

async function openBook(page: Page) {
  await page.goto(editor);
  await page.getByRole("button", { name: "Alege stilul", exact: true }).click();
  await page.getByRole("button", { name: /^Până la lună/ }).click();
  await expect(
    page
      .getByTestId("invitation-canvas-scroll")
      .getByText("Luca", { exact: true }),
  ).toBeVisible();
}

test("Câmpurile fiecărei secțiuni modifică invitația și previzualizarea", async ({
  page,
}) => {
  await page.setViewportSize({ width: 971, height: 993 });
  await openBook(page);
  const canvas = page.getByTestId("invitation-canvas-scroll");
  const rail = page.getByRole("complementary", {
    name: "Structura invitației",
  });
  const inspector = page.getByRole("complementary", {
    name: "Inspectorul invitației",
  });
  const fields = [
    ["Copertă", "Numele sau titlul principal", "Alexandra Maria"],
    ["Povestea noastră", "Poveste", "Când ne-am cunoscut"],
    ["Numărătoare inversă", "Titlu", "Mai sunt câteva zile"],
    ["Program", "Moment", "Ceremonia de la amiază"],
    ["Locații", "Adresă", "Strada Florilor 20"],
    ["Confirmare RSVP", "Text buton", "Voi participa"],
    ["Ținută recomandată", "Stil vestimentar", "Albastru deschis"],
    ["Întrebări frecvente", "Întrebare", "Când se fac fotografiile?"],
    ["Galerie", "Introducere", "Amintirile zilei"],
    ["Transport", "Orar și traseu", "La 16:00 în centru"],
    ["Cazare", "Cazare", "Hotelul familiei"],
    ["Contact", "Persoană de contact", "Simona"],
    ["Cadouri", "Mesaj", "Un gând bun"],
    ["Secțiune liberă", "Conținut", "Mulțumiri"],
    ["Imagine + text", "Text", "Parcul nostru"],
    ["Imagine artistică", "Legendă opțională", "Grădina în mai"],
    ["Video", "Subtitrare sau context", "Filmul evenimentului"],
    ["Separator", "Mesaj scurt", "Pe curând"],
  ];
  for (const [section, field, value] of fields) {
    await test.step(section, async () => {
      const row = rail.getByRole("button", { name: section, exact: true });
      if (!(await row.count())) {
        await rail
          .getByRole("button", { name: "Adaugă secțiune", exact: true })
          .click();
        await rail
          .getByRole("button", {
            name: "Adaugă secțiunea " + section,
            exact: true,
          })
          .click();
      } else {
        await row.click();
      }
      await inspector
        .getByRole("textbox", { name: field, exact: true })
        .first()
        .fill(value);
      await expect(
        canvas.getByText(value, { exact: true }).first(),
      ).toBeVisible();
    });
  }
  await page
    .getByRole("button", { name: "Deschide previzualizarea mare" })
    .click();
  const preview = page.getByRole("dialog");
  for (const [, , value] of fields)
    await expect(
      preview.getByText(value, { exact: true }).first(),
    ).toBeVisible();
  await preview.getByRole("button", { name: "Voi participa" }).click();
  await expect(
    preview.getByRole("combobox", { name: /Ceremonia de la amiază/ }),
  ).toBeVisible();
});

test("Mărimea textului pornește de la valoarea randată și crește la plus", async ({
  page,
}) => {
  await openBook(page);
  const name = page.getByRole("button", {
    name: "Mută sau editează numele sau titlul principal",
  });
  await name.click();
  const fontSize = () =>
    name.evaluate((node) => parseFloat(getComputedStyle(node).fontSize));
  const size = await fontSize();
  await expect(
    page.getByRole("spinbutton", { name: "Mărimea textului, valoare exactă" }),
  ).toHaveValue(String(Math.round(size)));
  await page.getByRole("button", { name: "Mărește Mărimea textului" }).click();
  await expect.poll(fontSize).toBeGreaterThan(size);
  await page
    .getByRole("button", { name: "Anulează ultima modificare" })
    .click();
  await expect.poll(fontSize).toBeCloseTo(size);
});

test("Pe mobil un singur gest deschide textul și câmpul rămâne accesibil", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 680 });
  await openBook(page);
  const canvas = page.getByTestId("invitation-canvas-scroll");
  await expect(
    page.getByRole("radio", { name: "Previzualizare mobilă" }),
  ).toHaveAttribute("aria-checked", "true");
  await expect(
    page.getByRole("button", { name: /^Încadrează automat/ }),
  ).toBeInViewport({ ratio: 0.99 });
  await canvas.getByText("Luca", { exact: true }).click();
  await page
    .getByRole("textbox", { name: "Numele sau titlul principal" })
    .fill("Maria Elena");
  await expect(canvas.getByText("Maria Elena")).toBeInViewport();
  await page.getByRole("button", { name: "Închide ajustările" }).click();
  await page.getByRole("button", { name: "Secțiuni", exact: true }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Program", exact: true })
    .click();
  await expect(
    page.getByRole("textbox", { name: "Moment", exact: true }).first(),
  ).toBeVisible();
});

test("Deschiderea personalizată ajunge în simularea RSVP și fotografia rămâne după anulare", async ({
  page,
}) => {
  await openBook(page);
  const inspector = page.getByRole("complementary", {
    name: "Inspectorul invitației",
  });
  await page
    .getByRole("button", { name: "Adaugă secțiune", exact: true })
    .click();
  await page.getByRole("button", { name: "Adaugă secțiunea Galerie" }).click();
  await inspector
    .locator('input[type="file"][multiple]')
    .setInputFiles("public/invitation-art/luna-preview.webp");
  await inspector
    .getByRole("textbox", { name: "Legenda imaginii 1" })
    .fill("Amintiri în familie");
  await inspector.getByRole("button", { name: "Șterge imaginea 1" }).click();
  await expect(inspector.getByText(/^Galeria este goală/)).toBeVisible();
  await page
    .getByRole("button", { name: "Anulează ultima modificare" })
    .click();
  await expect(
    page.getByRole("img", { name: "Amintiri în familie" }),
  ).toBeVisible();
  await inspector
    .getByRole("button", { name: "Alege cum se deschide invitația" })
    .click();
  await inspector
    .getByRole("textbox", { name: "Îndemn la deschidere" })
    .fill("Citește povestea");
  await page
    .getByRole("button", { name: "Vezi animația de deschidere a invitației" })
    .click();
  const reveal = page.getByRole("dialog", {
    name: "Cum se deschide invitația",
  });
  await reveal.getByRole("button", { name: "Citește povestea" }).click();
  await reveal
    .getByRole("button", { name: "Confirmă prezența" })
    .first()
    .click();
  const preview = page.getByRole("dialog", {
    name: "Experiența publică a invitatului",
  });
  const confirm = preview.getByRole("button", {
    name: "Simulează confirmarea",
  });
  await expect(confirm).toBeDisabled();
  for (const select of await preview.getByRole("combobox").all())
    await select.selectOption("yes");
  await confirm.click();
  await expect(preview.getByRole("status")).toContainText(
    "Niciun răspuns nu a fost trimis",
  );
});

test("Caută un model fără diacritice și păstrează numele între stiluri", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 940 });
  await page.goto(editor);
  const styles = page.getByRole("button", {
    name: "Alege stilul",
    exact: true,
  });
  const modal = page.getByRole("dialog", { name: "Alege stilul invitației" });
  const query = modal.getByRole("searchbox");
  await styles.click();
  await query.fill("inexistent");
  await modal.getByRole("button", { name: "Arată toate modelele" }).click();
  await query.fill("nunta bujor");
  await modal.getByRole("button", { name: /^Fir de bujor/ }).click();
  const canvas = page.getByTestId("invitation-canvas-scroll");
  const names = canvas.locator('[data-invitation-content-key="names"]');
  await names.dblclick();
  await names.fill("Irina & Radu");
  await names.press("Enter");
  await styles.click();
  await expect(query).toHaveValue("");
  await query.fill("obloane");
  await modal.getByRole("button", { name: /^Limoni di Amalfi/ }).click();
  await expect(canvas.locator('[data-template="amalfi"] h1')).toContainText(
    /Irina\s*&\s*Radu/,
  );
  await expect(canvas.getByText("Sub lămâi")).toBeVisible();
});

test("Modelele cu plic și primele colecții păstrează toate secțiunile pe pânză", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 940 });
  await page.goto(editor);
  const canvas = page.getByTestId("invitation-canvas-scroll");
  const modal = page.getByRole("dialog", { name: "Alege stilul invitației" });
  for (const [id, model] of [
    ["garden", "Grădină de seară"],
    ["classic", "Clasic cald"],
    ["editorial", "Editorial"],
    ["minimal", "Minimal contemporan"],
    ["nocturne", "Nocturne"],
    ["herbar", "Herbar de seară"],
    ["prisma", "Prismă"],
    ["luna", "Până la lună"],
    ["confetti", "Cireașa de pe tort"],
    ["orbita", "Orbită"],
    ["timp", "Timp în doi"],
    ["vinil", "Fața B"],
    ["solar", "Solar"],
    ["catifea", "Cortina de aur"],
    ["zbor", "Zbor de hârtie"],
    ["amalfi", "Limoni di Amalfi"],
    ["perla", "Sidef"],
    ["bujor", "Fir de bujor"],
    ["vie", "Jurăminte în vie"],
    ["padure", "Poiana cu licurici"],
    ["cosmos", "Misiunea cosmică"],
    ["ceai", "Ceai cu fluturi"],
    ["cinema", "Prima proiecție"],
    ["disco", "La miezul nopții"],
    ["atelier", "Hârtie și culoare"],
  ]) {
    await page
      .getByRole("button", { name: "Alege stilul", exact: true })
      .click();
    await modal.getByRole("searchbox").fill(model);
    // Classic cards prefix the title with a monogram. Other cards can also
    // mention the search term in their description or favorite button.
    await modal
      .getByRole("button", {
        name: new RegExp(
          "^(?:(?:Cinematic )?A & M )?" + model + "(?: |$)",
          "i",
        ),
      })
      .click();
    const paper = canvas.locator(`[data-template="${id}"]`);
    await expect(paper.locator("[data-invitation-section]")).toHaveCount(8);
    await expect(paper.locator("h1")).toBeVisible();
    if (id === "garden") {
      await expect(paper.locator('[data-invitation-section="hero"]')).toHaveCSS(
        "background-image",
        "none",
      );
    }
    await expect(
      paper.locator('[data-invitation-section="faq"]'),
    ).toBeVisible();
  }
});

test("Aplică pe rând invitațiile ilustrate în editor", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 940 });
  await page.goto(editor);
  const canvas = page.getByTestId("invitation-canvas-scroll");
  const modal = page.getByRole("dialog", { name: "Alege stilul invitației" });
  for (const [id, model, title] of [
    ["vitraliu", "Catedrala de lumină", "Ines"],
    ["evantai", "Evantai de Kyoto", "Maia"],
    ["polara", "Sub auroră", "Alma"],
    ["instant", "La minut", "Cora"],
    ["carusel", "Prima rotire", "Emil"],
    ["insula", "Comoara ascunsă", "Mira"],
    ["sprint", "Grila de start", "Apex Team"],
    ["bal", "Palazzo", "Balul de pe canal"],
    ["cina", "Masa secretă", "Cinci gusturi"],
    ["fluture", "Metamorfoză", "Aripi albastre"],
    ["expres", "Expresul de seară", "Daria"],
    ["nuferi", "Lacul cu nuferi", "Ilinca"],
    ["riad", "Felinarul din Marrakech", "Soraya"],
    ["balena", "Un strop de mare", "Noe"],
    ["jurasic", "Micul Jurasic", "Teo"],
    ["arcade", "Nivelul următor", "Dani"],
    ["gambit", "Gambit", "Strategie"],
    ["parfum", "Esență de rubin", "Rouge"],
    ["jazz", "Jazz pe acoperiș", "Jazz sus"],
    ["stup", "Dulce zumzet", "Bebe pe drum"],
    ["far", "În raza farului", "Mara"],
    ["corset", "Dantelă de Paris", "Eva"],
    ["kintsugi", "Kintsugi", "Lia"],
    ["barza", "Poșta berzei", "Sofia"],
    ["magie", "Abracadabra", "Ema, 7 ani"],
    ["gol", "Sub reflectoare", "Cupa Junior"],
    ["plan", "Orașul de mâine", "Formă"],
    ["brunch", "Inimi de cafea", "Brunch"],
    ["dovleac", "Conacul de hârtie", "Bal la conac"],
    ["paun", "Pene de smarald", "Arta de a dărui"],
    ["domeniu", "Porțile domeniului", "Alice"],
    ["cala", "Cale de hârtie", "Mara"],
    ["voal", "Voal de film", "Eva"],
    ["livada", "Sub măslini", "Clara"],
    ["cununi", "Sfintele cununi", "Ana"],
    ["inger", "Aripi de fildeș", "Elena"],
    ["cristelnita", "Apa botezului", "Andrei"],
    ["jubileu", "Nunta de aur", "Maria"],
    ["premii", "Gala de excelență", "Excelență"],
    ["recital", "Recital de binefacere", "În duet"],
    ["decou", "Salonul de smarald", "Diana"],
    ["maramures", "Zestrea din Maramureș", "Ileana"],
    ["lavanda", "Ora lavandei", "Irina"],
    ["ploaie", "Sub aceeași umbrelă", "Ada"],
    ["safir", "Seara de logodnă", "Eliza"],
    ["casmir", "Primii papucei", "Matei"],
    ["portelan", "Cuib de porțelan", "Sofia"],
    ["lauri", "Coroana de lauri", "Promoția 2027"],
    ["vernissage", "Forma luminii", "Contur"],
    ["forum", "Orașe vii", "Orașe vii"],
    ["majorat", "Cireașa de la miezul nopții", "Daria"],
    ["argint", "Argint pe lac", "Mara"],
    ["catalog", "Din nou în bănci", "Clasa"],
    ["lampioane", "Poiana cu lampioane", "Folk în poiană"],
    ["eclipsa", "Dincolo de eclipsă", "Cer deschis"],
  ]) {
    await page
      .getByRole("button", { name: "Alege stilul", exact: true })
      .click();
    await modal.getByRole("searchbox").fill(model);
    await modal.getByRole("button", { name: new RegExp("^" + model) }).click();
    const paper = canvas.locator(`[data-template="${id}"]`);
    await expect(paper.locator("h1")).toContainText(title, {
      ignoreCase: true,
    });
    await expect(paper.locator("[data-invitation-section]")).toHaveCount(8);
    await expect(paper.locator('[data-chapter="reply"]')).toBeVisible();
  }
});

for (const [id, model, action, title] of [
  ["carusel", "Prima rotire", "Pornește caruselul", "Emil"],
  ["bal", "Palazzo", "Ridică masca", "Balul de pe canal"],
  ["riad", "Felinarul din Marrakech", "Aprinde felinarul", "Soraya"],
  ["gambit", "Gambit", "Mută calul", "Strategie"],
  ["origami", "O mie de cocori", "Desfă hârtia", "Ioana"],
  ["zmeu", "Zmeul cu fundițe", "Ridică zmeul", "Luca, 1 an"],
  ["santorini", "Dincolo de poarta albastră", "Deschide poarta", "Iris"],
  ["linogravura", "Pe creasta muntelui", "Urcă pe creastă", "Poteca Nord"],
  ["tipar", "Păsări de tuș", "Întoarce pagina", "A cincea fereastră"],
  ["circuit", "Nucleu", "Pornește circuitul", "Build Lab"],
  ["lotus", "Dimineața lotusului", "Deschide lotusul", "Răgaz"],
  ["carnaval", "Sub cupola de catifea", "Ridică cortina", "O seară în aer"],
  ["role", "Disco pe role", "Dă o tură", "Ana, 30"],
  ["vulpe", "Puiul din luminiș", "Trezește pădurea", "Ilinca"],
  ["cheie", "Cheia de acasă", "Întoarce cheia", "La noi acasă"],
  ["busola", "Nordul de mâine", "Caută nordul", "Drum bun, Mircea!"],
  ["martisor", "Firul de martie", "Desfă fundița", "Alb și roșu"],
  ["turta", "Stele de scorțișoară", "Gustă din stea", "Crăciun la cuptor"],
  ["labute", "Prieteni cu lăbuțe", "Urmărește lăbuțele", "Ham și Miau"],
  ["regata", "Vânt din larg", "Ridică velele", "Cupa de vară"],
  ["moda", "Pe bie", "Taie pe bie", "Pliseu"],
  ["abis", "Lumină în abis", "Coboară în adânc", "Sub 1.000 m"],
  ["ramen", "Aleea cu ramen", "Prinde tăițeii", "Ramen Fest"],
  ["karaoke", "Microfonul roz", "Aprinde reflectoarele", "Dăm tonul"],
  ["cabana", "Deasupra brazilor", "Urcă în gondolă", "Nora"],
  ["rodie", "Grădina cu rodii", "Deschide rodia", "Leila"],
  ["miel", "Somn pe semilună", "Leagănă luna", "Toma"],
  ["santier", "Micul constructor", "Ridică primul cub", "Doru, 4 ani"],
  ["balet", "Pe vârfuri", "Dezleagă panglicile", "Arabesque"],
  [
    "radacini",
    "Sub nucul bunicilor",
    "Întoarce-te în livadă",
    "Familia Mureșan",
  ],
  ["nasi", "Două lumânări", "Aprinde lumânările", "Elena"],
  ["piscina", "Flamingo la apă", "Dă drumul colacului", "Aqua Club"],
  ["pedale", "În pluton", "Pune roata în mișcare", "Turul colinelor"],
  ["lut", "Pământ ars", "Învârte roata", "Forma Lutului"],
  ["mot", "Prima șuviță", "Deschide panglica", "Matei"],
  ["sakura", "Sub umbrela roșie", "Deschide umbrela", "Hanami"],
  ["carte", "Scara de cerneală", "Întoarce coperta", "Etajul lunii"],
  ["stejar", "Dintr-o ghindă", "Fă să crească stejarul", "Plantăm împreună"],
  ["aur", "Cincizeci de toamne", "Desparte medalioanele", "Elisa"],
  ["robot", "Start în laborator", "Pornește robotul", "RoboLiga"],
  ["struguri", "Rodul viei", "Culege ciorchinele", "Ziua mustului"],
  ["tango", "Ocho", "Intră în dans", "Noche roja"],
  ["stea", "Steaua din fereastră", "Du steaua acasă", "Bine ai venit, Lia"],
  ["miere", "Cutia cu bunătăți", "Ridică capacul", "O felie de bine"],
  ["delta", "Jurăminte pe apă", "Pornește pe canal", "Mara"],
  ["gemeni", "Două boabe de mazăre", "Deschide păstaia", "Bucurie la dublu"],
  ["gradinita", "Ghiozdanul cu soare", "Ridică fermoarul", "Grupa Soarelui"],
  ["pian", "Între două note", "Apasă clapele", "Nocturne"],
  ["detectiv", "Dosarul de la miezul nopții", "Urmărește amprenta", "Cazul 27"],
  ["tenis", "Minge de meci", "Servește mingea", "Cupa de vară"],
  ["western", "Rodeo în roz", "Ridică pălăria", "Gașca Ilincăi"],
  ["tabara", "Focul de seară", "Aprinde felinarul", "Micii exploratori"],
  ["zmeie", "Vânt de joacă", "Dă drumul zmeului", "Cerul în culori"],
  ["brutar", "Prima pâine", "Rupe pâinea", "Miez"],
  ["paste", "Oul încondeiat", "Ciocnește oul", "Paște în familie"],
  ["patine", "Urme pe gheață", "Alunecă pe gheață", "Seara pe patine"],
  ["laborator", "Reacția în lanț", "Pornește reacția", "Laborator deschis"],
  ["hipic", "Potcoava de aur", "Întoarce potcoava", "Cupa manejului"],
  ["florarie", "Buchetul de la colț", "Desfă buchetul", "Casa Bujorilor"],
  ["bowling", "Dintr-o aruncare", "Dă lovitura", "Cupa colegilor"],
  ["submarin", "Micul submarin", "Deschide hubloul", "Luca, 6 ani"],
  ["caseta", "Derulează la ’97", "Derulează caseta", "Daria, 30"],
  ["rulota", "Drum bun", "Pornește la drum", "Ioana"],
  ["cacao", "Inima de cacao", "Desfă tableta", "Atelier de praline"],
  ["cristal15", "Lumina de cristal", "Privește prin cristal", "Alina"],
  ["timbre", "Poșta de pe coastă", "Ridică timbrul", "Dora"],
  ["safari", "Safari pe roți", "Trage girafa de sfoară", "Bun venit, Eric"],
  ["opera", "Loja de catifea", "Privește prin binoclu", "La premieră"],
  ["baschet", "Trei la trei", "Aruncă la coș", "Coșuri pentru școală"],
  ["inghetata", "Cireașa de pe cornet", "Alege prima cupă", "Dolce Mica"],
  ["domino", "Piesă cu piesă", "Răstoarnă prima piesă", "Seara de jocuri"],
  ["scoala", "Primul clopoțel", "Sună clopoțelul", "Clasa pregătitoare"],
  [
    "angrenaj",
    "Mecanismul celor 20 de ani",
    "Pune roata în mișcare",
    "Două decenii",
  ],
  ["lumini", "Grădina meduzelor", "Aprinde felinarul", "Noaptea de lumină"],
  ["rubin40", "Medalionul de rubin", "Deschide medalionul", "Doina"],
  ["pinata", "Steaua cu surprize", "Scutură piñata", "Mia, 7 ani"],
  ["cafea", "Prima ceașcă", "Descoperă cafeneaua", "Pragul"],
  ["pescuit", "Pluta de pe lac", "Urmărește pluta", "Cupa Lacului"],
  ["ferma", "Dincolo de hambar", "Deschide hambarul", "Ferma din livadă"],
  ["capsula", "Sub cupola lui Saturn", "Treci prin inele", "Cerul de aproape"],
  ["pictura", "Apă și pigment", "Întinde culoarea", "Pe mal, în culori"],
  ["motocicleta", "Crom și serpentine", "Aprinde farul", "Moto Retro"],
  ["sushi", "Rulou cu rulou", "Rulează primul maki", "Sushi în doi"],
  ["croaziera", "La cârma serii", "Învârte timona", "Andrei, 60"],
  ["altita", "Ia de botez", "Urmărește cusătura", "Ilinca"],
  ["leagan", "Leagăn de dor", "Leagănă încet", "Tudor"],
  ["busuioc", "Fir de busuioc", "Urmărește lumina", "Maria"],
  ["zestre", "Lada cu trandafiri", "Ridică capacul", "Sânziana"],
  ["ulcior", "Albastru de Corund", "Învârte rozeta", "Luca"],
  ["randunica", "Cuib la streașină", "Urmărește zborul", "Daria"],
  ["hora", "Hora mirilor", "Pornește hora", "Anca"],
  ["spice", "Grâu și maci", "Desparte spicele", "Iulia"],
  ["suvita", "Fir roșu la moț", "Taie panglica", "Rareș, 1 an"],
  ["cununa", "Cunună și botoșei", "Treci prin cunună", "Ana"],
  ["colac", "Colacul mirilor", "Treci prin împletitură", "Lia"],
  ["brancovenesc", "Pridvorul de la lac", "Deschide porțile", "Teodora"],
  ["naframa", "Năframa din Mărginime", "Desfă năframa", "Oana"],
  ["lautari", "Vals pe Calea Victoriei", "Trage arcușul", "Clara"],
  ["dunare", "Lotca de la apus", "Dă drumul lotcii", "Irina"],
  ["ursitoare", "Cele trei ursitoare", "Aprinde steaua", "Ileana"],
  ["calut", "Căluțul din șură", "Dă avânt căluțului", "Andrei"],
  ["sanziene", "Coroană de sânziene", "Deschide coronița", "Ana"],
  ["saniuta", "Săniuța din Carpați", "Lasă fulgul să cadă", "Vlad"],
  ["scalda", "Petale pentru prima scaldă", "Presară petalele", "Sofia"],
  ["plosca", "Plosca de nuntă", "Înclină plosca", "Anuța"],
  ["targu", "Poarta de pe Jiu", "Urmează soarele", "Ana"],
  ["cetate", "Ceasul din cetate", "Potrivește ceasul", "Irina"],
  ["batic", "Oglinda miresei", "Privește în oglindă", "Mara"],
  ["salcam", "Sub salcâmii în floare", "Dă florile la o parte", "Eliza"],
  ["trusou", "Trusoul de in", "Ridică darul nașilor", "Ioan"],
  ["ciocarlie", "Ciocârlia de pe sticlă", "Dă aripi ciocârliei", "Iris"],
  ["iedut", "Ieduțul din poiană", "Deschide portița", "Matei"],
  ["cerb", "Pui de cerb", "Deschide luminișul", "Filip"],
  ["cirese", "Cireșe la urechi", "Leagănă cireșele", "Eva"],
  ["scoarta", "Pomul vieții", "Desfă țesătura", "Lina"],
  ["peles", "Albumul de la Peleș", "Deschide albumul", "Vera"],
  ["faleza", "Pe faleza din Constanța", "Deschide fereastra", "Mira"],
  ["verighete", "Cutia de catifea", "Ridică capacul cutiei", "Sofia"],
  ["oas", "Cununa din Oaș", "Învârte rozeta", "Ancuța"],
  ["pelican", "Cuibul din Deltă", "Deschide nufărul", "Luca"],
  ["scutec", "Pânza de mir", "Desfă pânza", "Ilinca"],
  ["mosor", "Păpușa cu fir roșu", "Derulează mosorul", "Măriuca"],
  ["strugurel", "Ariciul din podgorie", "Ridică frunzele", "Matei"],
  ["clopotel", "Clopoțel de Maramureș", "Leagănă clopoțelul", "Ștefan"],
  ["moara", "Vânt de seară", "Pornește moara", "Irina"],
  ["liliac", "Aleea cu liliac", "Dezleagă funda", "Mara"],
  ["cazanele", "Soare peste Cazane", "Coboară soarele", "Dora"],
  ["brosa", "Argint de Biertan", "Deschide broșa", "Ada"],
  ["salina", "Fațete de lumină", "Aprinde cristalul", "Ina"],
  ["ursulet", "Miere pentru Matei", "Cheamă albinuțele", "Matei"],
  ["marama", "Stele pe maramă", "Ridică marama", "Teodora"],
  ["morarita", "Rățușca de la moară", "Fă valuri", "Ilinca"],
  ["opinci", "Opincuțe de Alba", "Desfă nojițele", "Tudor"],
  ["licurici", "Felinare de licurici", "Eliberează licuricii", "Iris"],
  ["cucuteni", "Spirale de Cucuteni", "Învârte strachina", "Oana"],
  ["oradea", "Aripi peste Oradea", "Deschide aripile", "Clara"],
  ["bumbac", "Flori pe gherghef", "Ridică ghergheful", "Vera"],
  ["mocanita", "Bilet pe Valea Vaserului", "Dă semnalul de plecare", "Ileana"],
  ["magnolia", "Magnolii la asfințit", "Deschide bobocul", "Eva"],
  ["mioara", "Mieluț de lână", "Leagănă mieluțul", "Radu"],
  ["velier", "Pânze la Sulina", "Ridică pânzele", "Luca"],
  ["ghiocei", "Primul ghiocel", "Scutură bruma", "Daria"],
  ["veverita", "Aluna din Șchei", "Dă aluna de-a dura", "Sonia"],
  ["porumbel", "Ramură de măslin", "Dă drumul porumbelului", "David"],
  ["frivolite", "Dantelă cu suveică", "Desfă firul", "Anca"],
  ["ateneu", "Sub cupola Ateneului", "Aprinde candelabrul", "Sofia"],
  ["salcie", "Salcia de la Snagov", "Dă ramurile la o parte", "Daria"],
  ["cobza", "Joc de cobză", "Ciupește coardele", "Măriuca"],
  ["iris", "Iriși în albastru", "Expune floarea la lumină", "Lia"],
  ["iepuras", "Iepurașul cu fragi", "Saltă în poiană", "Ema"],
  ["casuta", "Căsuța cu uși albastre", "Deschide ușițele", "Ionuț"],
  ["candela", "Lumina din candelă", "Aprinde candela", "Andrei"],
  ["buburuza", "Buburuza din margarete", "Deschide aripioarele", "Ilinca"],
  ["norisor", "Nori peste Bucegi", "Leagănă stelele", "Toma"],
  ["cartepostala", "Cu drag din Sighișoara", "Întoarce ilustrata", "Ana"],
  ["potcoava", "Trăsura de la conac", "Ridică potcoava", "Alina"],
  ["nalba", "Obloane cu nalbe", "Deschide obloanele", "Mira"],
  ["vinoteca", "Un toast în Dealu Mare", "Ciocnește paharul", "Irina"],
  ["roata", "Soare de aramă", "Învârte soarele", "Eva"],
  ["vulpisor", "Vulpișorul din livadă", "Pornește prin livadă", "Luca"],
  ["broscuta", "Broscuța cu coroniță", "Fă broscuța să sară", "Ilinca"],
  ["lacramioare", "Pași printre lăcrămioare", "Desfă fundițele", "David"],
  ["mure", "Somn în coșul cu mure", "Descoperă poienița", "Sonia"],
  ["steluta", "Steaua din Bucovina", "Aprinde steaua", "Matei"],
  ["inima", "Inimă săsească", "Deschide dulapul", "Clara"],
  ["gramofon", "Vals în Piața Unirii", "Pornește gramofonul", "Daria"],
  ["ascensor", "Ultimul etaj", "Urcă pe terasă", "Ada"],
  ["hortensii", "Hortensii de cerneală", "Lasă lumina să intre", "Emilia"],
  ["telecabina", "Sus la Bâlea", "Urcă la lac", "Ioana"],
  ["cocosel", "Cocoșelul de Horezu", "Rotește farfuria", "Toma"],
  ["lebada", "Lebăda din Cișmigiu", "Urmează lebăda", "Natalia"],
  ["motan", "Motanul cu ghem roșu", "Dă drumul ghemului", "Petru"],
  ["titirez", "Titirezul din Brașov", "Învârte titirezul", "Andrei"],
  ["aerostat", "Cu balonul peste Bucovina", "Ridică balonul", "Sofia"],
  ["tramvai", "Tramvaiul din Iași", "Pornește tramvaiul", "Oana"],
  ["clop", "Clop cu rozmarin", "Ridică clopul", "Ancuța"],
  ["vioara", "Vioara din Reghin", "Dă semnul de început", "Mara"],
  ["rasarit", "Soare în Bărăgan", "Întoarce floarea spre soare", "Lia"],
  ["floaredecolt", "Floare-de-colț", "Descoperă creasta", "Eva"],
  ["ratusca", "Rățușca din Deltă", "Pornește pe canal", "Luca"],
  ["papadie", "Puf de păpădie", "Suflă în păpădie", "Sânziana"],
  ["delfin", "Delfinul de la Cazino", "Urmărește delfinul", "Tudor"],
  ["melc", "Melcul cu margaretă", "Urmează melcul", "Mia"],
  ["puisor", "Puiul din oul încondeiat", "Ridică coaja", "Ilinca"],
  ["berlina", "Dacia de nuntă", "Pornește spre Bran", "Mira"],
  ["lalele", "Simfonia lalelelor", "Desfă buchetul", "Anca"],
  ["orologiu", "Ora albastră", "Întoarce ceasul", "Ina"],
  ["paunita", "Pana de Năsăud", "Deschide pana", "Ilinca"],
  ["glob", "Glob cu verighete", "Scutură globul", "Alina"],
  ["bufnita", "Bufnița din stejar", "Trezește bufnița", "Sofia"],
  ["vidra", "Vidra cu nufăr", "Plutește cu vidra", "Matei"],
  ["nucuta", "Bărcuța din nucă", "Dă drumul bărcuței", "David"],
  ["magarus", "Măgărușul de porțelan", "Pornește prin sat", "Luca"],
  ["morisca", "Morișca de pe plajă", "Învârte morișca", "Maya"],
  ["corvin", "Podul de la Corvini", "Deschide porțile", "Lia"],
  ["gutui", "Două gutui", "Culege gutuile", "Irina"],
  ["scoica", "Scoică la răsărit", "Urmează valul", "Diana"],
  ["tandem", "Doi pe bicicletă", "Pornește tandemul", "Eva"],
  ["salba", "Salba de galbeni", "Leagănă salba", "Elena"],
  ["bursuc", "Bursucul cu fular", "Pornește pe cărare", "Luca"],
  ["libelula", "Libelula de sticlă", "Deschide aripile", "Iris"],
  ["avionas", "Avionul cu aripi roșii", "Ridică avionul", "Victor"],
  ["albinuta", "Albinuța croșetată", "Pornește în zbor", "Mia"],
  ["testoasa", "Țestoasa de pe Dunăre", "Urmărește țestoasa", "Daria"],
  ["teatru", "Loja de la Iași", "Ridică cortina", "Ana"],
  ["mesteacan", "Inimă de mesteacăn", "Deschide luminișul", "Dora"],
  ["razboi", "Firul din război", "Trece suveica", "Ileana"],
  ["telefon", "Alo, București?", "Formează numărul", "Vera"],
  ["cicoare", "Cicoare din Apuseni", "Atinge cicoarea", "Ioana"],
  ["castor", "Castorul de pe Olt", "Urmează castorul", "Rareș"],
  ["lingurita", "Lingurița de argint", "Dezleagă fundița", "Andrei"],
  ["leut", "Leuțul cu papion", "Ridică micuța coroană", "Leon"],
  ["balerina", "Botoșei de balet", "Desfă panglicile", "Sofia"],
  ["zmeurel", "Zmeurică din Bucovina", "Desfă spiralele", "Ilinca"],
  ["baric", "Trei recolte în baric", "Deschide crama", "Trei recolte"],
  ["spumant", "Perlaj de vară", "Lasă bulele să urce", "Primul brut"],
  ["orb", "Etichete ascunse", "Dă jos banderola", "Vin în orb"],
  ["cas", "Roata de la stână", "Taie o felie", "Din lapte de oaie"],
  ["ulei", "Aur de măslin", "Înclină carafa", "Trei livezi"],
  ["clopot", "Sub clopotul de alamă", "Ridică clopotul", "Salon 9"],
  ["bistro", "Prima masă la colț", "Deschide bistroul", "La colț"],
  ["pizza", "Prima pizza din cuptor", "Rotește pizza", "Forno 48"],
  ["terasaverde", "Deasupra grădinii", "Dă frunzele la o parte", "Etajul 7"],
  ["prajitorie", "Prima șarjă de cafea", "Învârte râșnița", "Bob cu bob"],
  ["maia", "Pâine de sâmbătă", "Crestează pâinea", "Mâini în aluat"],
  ["trufe", "Cutia cu praline", "Desfă cutia", "Șase praline"],
  ["bere", "Patru robinete", "Ciocnește halba", "Hamei de Iași"],
  ["mixolog", "Citrice după apus", "Agită shakerul", "Barul Zero"],
  ["pescarie", "Borș pe ponton", "Urmează peștele", "La cherhana"],
  ["jar", "Bucătărie pe jar", "Aprinde jarul", "Foc deschis"],
  ["toamna", "Coșul de la târg", "Deschide târgul", "Piața de toamnă"],
  ["gelato", "Cornețul cu trei cupe", "Prinde cupele", "Cupa Mică"],
  [
    "ciuperci",
    "Din pădure în farfurie",
    "Răsfoiește ierbarul",
    "Masa cu hribi",
  ],
  ["ospat", "O masă pentru oraș", "Pune masa", "Masa lungă"],
  ["capsuni", "Căpșuni la caserolă", "Culege căpșuna", "Cules în familie"],
  ["tractor", "Tractorul roșu", "Pornește tractorul", "Ziua câmpului"],
  [
    "prisaca",
    "Picătura din prisacă",
    "Lasă mierea să curgă",
    "O zi în prisacă",
  ],
  ["dalii", "Dalii la găleată", "Deschide dalia", "Grădina de dalii"],
  ["teasc", "Mere la teasc", "Rostogolește mărul", "La teasc"],
  [
    "ghiozdan",
    "Un ghiozdan pentru școală",
    "Ridică ghiozdanul",
    "Primul ghiozdan",
  ],
  [
    "puiet",
    "Pădurea de sâmbătă",
    "Lasă stejarul să crească",
    "O mie de stejari",
  ],
  ["culoar", "Lungimi pentru o cauză", "Intră pe culoar", "Înotăm pentru ei"],
  ["maluri", "Egreta de pe Someș", "Dă-i drumul în zbor", "Maluri curate"],
  ["bibliobuz", "Biblioteca pe roți", "Pornește bibliobuzul", "Cărți în drum"],
  ["adunare", "La masa membrilor", "Ia loc la masă", "Adunarea anuală"],
  [
    "binoclu",
    "La numărat de păsări",
    "Privește prin binoclu",
    "Aripi pe Dunăre",
  ],
  ["olarit", "Spirala de Horezu", "Învârte farfuria", "La roata olarului"],
  ["fatada", "Ferestre de patrimoniu", "Deschide obloanele", "Casa cu logie"],
  ["scara", "Banca dintre blocuri", "Fă loc în curte", "Curtea noastră"],
  ["reparatii", "Atelierul de reparat", "Rotește cheia", "Mai ține o tură"],
  ["seminte", "Plicul cu semințe", "Suflă în păpădie", "Semințe de acasă"],
  [
    "proiector",
    "Filmul de pe pajiște",
    "Pornește proiectorul",
    "Cinema sub tei",
  ],
  ["troc", "Haina cu alt drum", "Dă haina mai departe", "Schimb de haine"],
  ["vecini", "Strada la masă", "Desfă legătura", "La noi pe stradă"],
  ["pulsar", "Inimă de sticlă", "Pornește pulsul", "Ritm cardiac"],
  ["traduceri", "La două căști", "Pune căștile", "Dintr-o limbă în alta"],
  ["solartech", "Acoperișuri solare", "Prinde lumina", "Case cu soare"],
  ["emisie", "Microfon deschis", "Deschide microfonul", "Vocea ta în direct"],
  ["croi", "Foarfeca de aur", "Taie pe contur", "Tipar pe măsură"],
  ["picatura", "Sticlă de mentă", "Lasă picătura să cadă", "Zâmbet deschis"],
  ["barbier", "Dungi de frizerie", "Pornește spirala", "La brici"],
  ["gantera", "Fontă și neon", "Ridică greutatea", "Prima serie"],
  ["macheta", "Macheta casei", "Ridică acoperișul", "Casa cu lumină"],
  ["volan", "Viraj pe roșu", "Ia virajul", "Garajul clasic"],
  ["clopotelmic", "Clopoțelul de iarnă", "Sună clopoțelul", "Iarna din cutie"],
  ["boboci", "Globul bobocilor", "Pornește globul", "Primul nostru bal"],
  ["meserii", "Casca portocalie", "Pune casca", "Meserii pe viu"],
  ["creta", "Pe tabla verde", "Trage linia", "Clasa pregătitoare"],
  ["condei", "Pana de concurs", "Scrie cu pana", "Cuvinte premiate"],
  [
    "onomastica",
    "Lăcrămioare de Florii",
    "Leagănă florile",
    "De ziua Florinei",
  ],
  ["surpriza", "Balonul cu secret", "Ridică balonul", "Fetiță sau băiat?"],
  ["patruzeci", "Citrice la apus", "Desparte feliile", "Mara face 40"],
  ["cincizeci", "Soarele jubiliar", "Aprinde razele", "Andrei la 50"],
  ["album", "Fotografie la nuc", "Fă fotografia", "Ana la 80 de ani"],
  [
    "crampoane",
    "Crampoane de duminică",
    "Dă lovitura de start",
    "Cupa cartierelor",
  ],
  ["handbal", "De la nouă metri", "Aruncă la poartă", "Cupa de handbal"],
  ["volei", "Nisip și fileu", "Servește peste fileu", "Volei la apus"],
  ["paleta", "Mingea de celuloid", "Trimite mingea", "La masa de joc"],
  ["padel", "Racheta perforată", "Lansează mingea", "Primul meci"],
  ["biliard", "Bila de final", "Sparge triunghiul", "Seară la biliard"],
  ["tinta", "Centru dublu", "Țintește centrul", "Liga de darts"],
  ["kimono", "Centura neagră", "Strânge centura", "Pe tatami"],
  ["manusa", "Colțul roșu", "Ridică mănușa", "Gala de box"],
  ["carabina", "Priza roșie", "Deschide carabiniera", "Prima priză"],
  ["schi", "Urme în zăpadă", "Privește prin ochelari", "Cupa de schi"],
  ["caiac", "Linia apei", "Pornește pe apă", "Dimineață în caiac"],
  ["busolaverde", "Nord magnetic", "Găsește nordul", "Harta din pădure"],
  ["lanterna", "Lumină de cort", "Aprinde felinarul", "O noapte afară"],
  ["maraton", "Medalia orașului", "Ridică medalia", "Zece kilometri"],
  ["ritmica", "Pirueta perlată", "Pornește pirueta", "Panglici în aer"],
  ["sahrapid", "Ceasul de șah", "Pornește ceasul", "Zece minute"],
  ["golf", "Pe gazon", "Trimite mingea", "Nouă cupe"],
  ["velodrom", "Pe velodrom", "Învârte roata", "Tur după tur"],
  ["arcasi", "Cercul de aur", "Descoperă ținta", "La țintă"],
  ["receptie", "Clopoțelul recepției", "Sună la recepție", "Prima cheie"],
  ["cabanaalba", "Cheia din brad", "Rotește cheia", "La cabană"],
  ["sauna", "Piatră caldă", "Așază pietrele", "Răgaz"],
  ["unghii", "Lac de cireșe", "Deschide sticluța", "Prima culoare"],
  ["cosmetica", "Cuarț roz", "Rulează cristalul", "Atelierul de ten"],
  ["lentile", "Rame de chihlimbar", "Privește prin lentile", "La probă"],
  ["veterinar", "Urma de catifea", "Lasă o urmă", "Prieteni cu blană"],
  ["lesa", "Medalion cu lăbuță", "Rotește medalionul", "Blănițe curate"],
  ["croitorie", "Fir de zmeură", "Desfă firul", "Printre stofe"],
  ["cercei", "Safir în montură", "Aprinde safirul", "Aur și piatră"],
  ["piele", "Piele și alamă", "Ridică geanta", "Cusute de mână"],
  ["mobila", "Lemn curbat", "Trage scaunul", "Casa de scaune"],
  ["plante", "Frunză despicată", "Dă frunza la o parte", "Jungla urbană"],
  ["viniluri", "Bandă portocalie", "Derulează caseta", "Pe ambele fețe"],
  ["atelierfoto", "Diafragmă", "Deschide obiectivul", "În studio"],
  ["incarcare", "Priza verde", "Conectează mufa", "La încărcare"],
  ["spalatorie", "Spumă albastră", "Sparge bula", "La prima spumă"],
  ["pensiune", "Coșul din tindă", "Deschide coșul", "Prânz la pensiune"],
  ["locjoaca", "Cortul în dungi", "Intră în cort", "Ora de joacă"],
  ["depozit", "Pachetul turcoaz", "Desfă coletul", "Prima comandă"],
  ["aplaud", "Masca de fildeș", "Dă masca jos", "Două scaune"],
  ["marioneta", "Sforile lui Toma", "Ridică marioneta", "Toma în pădure"],
  ["improv", "Zarul de scenă", "Aruncă zarul", "Fără scenariu"],
  ["comedie", "Microfon de club", "Aprinde reflectorul", "Râdem joi"],
  ["cor", "Diapazon de argint", "Dă tonul", "Voci la unison"],
  ["fanfarista", "Alămuri în parc", "Pornește fanfara", "Fanfara de duminică"],
  ["orgabiserica", "Tuburi de aur", "Deschide registrele", "Seară de orgă"],
  ["violoncel", "Lemn de rezonanță", "Treci arcușul", "Patru arcușuri"],
  ["taraf", "Burduf de catifea", "Desfă acordeonul", "Joc în șură"],
  ["rock", "Amplificator", "Dă volumul mai tare", "Seară în hală"],
  ["casti", "Frecvență urbană", "Învârte platanul", "Deasupra orașului"],
  ["poezie", "Panglica de tuș", "Bate primul vers", "Poezie la microfon"],
  ["benzi", "Bula de dialog", "Deschide bula", "Eroi de hârtie"],
  ["librarie", "Raftul magic", "Răsfoiește cartea", "Prima poveste"],
  ["hartie", "Cotor de pânză", "Apasă ștanța", "Caietul cusut"],
  ["expo", "Spațiu alb", "Desfă pliantul", "Între planuri"],
  ["negativ", "Cadru analog", "Developează cadrul", "Orașul pe film"],
  ["muzeu", "Capitel nocturn", "Aprinde fațada", "Muzeul după apus"],
  ["lutars", "Lampa romană", "Descoperă opaițul", "Sub primul strat"],
  ["banda", "Clacheta de mare", "Bate clacheta", "După generic"],
  [
    "binecuvantare",
    "Ursuleț cu stea",
    "Aprinde steluța",
    "Bine ai venit, Luca",
  ],
  [
    "amintirea",
    "În lumina candelei",
    "Aprinde lumânarea",
    "În amintirea Mariei",
  ],
  ["reculegere", "Aripa de fildeș", "Deschide invitația", "Pomenirea lui Ion"],
  ["mir", "Crini albi", "Deschide crinii", "Prima Împărtășanie"],
  [
    "confirmare",
    "Vitraliul porumbelului",
    "Luminează vitraliul",
    "Mirul lui Matei",
  ],
  ["hram", "Glas de clopot", "Trage clopotul", "Hramul satului"],
  ["sfintire", "Busuioc în prag", "Ridică busuiocul", "Casa noastră"],
  ["craciun", "Globul de Ajun", "Leagănă globul", "Ajun la noi"],
  ["nicolae", "Ghetuța cu portocale", "Scutură ghetuța", "Moș Nicolae"],
  ["valentin", "Inimă pliată", "Desfă inima", "Cină în doi"],
  ["optmartie", "Trei lalele", "Oferă lalelele", "De ziua noastră"],
  ["copilarie", "Palme colorate", "Lasă amprenta", "Curtea copiilor"],
  ["bunic", "Ochelarii bunicului", "Privește prin rame", "Cu bunicii"],
  ["verisori", "Noduri de vară", "Desfă brățara", "Toți verii"],
  ["rasfat", "Pijamale de satin", "Ridică masca", "Noapte între fete"],
  ["burlaci", "Papionul mirelui", "Dezleagă papionul", "Echipa lui Vlad"],
  ["padrini", "Două cești", "Ridică ceașca", "Vreți să ne fiți nași?"],
  ["tatic", "Primii teniși", "Fă primul pas", "Tata în devenire"],
  ["admitere", "Toca de boboc", "Aruncă toca", "Am intrat!"],
  ["intoarcere", "Valiza cu dor", "Deschide valiza", "Bine ai revenit!"],
  ["ecuson", "Ecusonul galben", "Ridică ecusonul", "Joburi pe viu"],
  ["rezident", "Sigiliu de medic", "Rupe sigiliul", "Promoția de medici"],
  ["doctorat", "Pergamentul verde", "Dezleagă panglica", "Teza de doctorat"],
  ["stiinta", "Reacții în turcoaz", "Agită eprubeta", "Laborator deschis"],
  ["startup", "Racheta coral", "Lansează racheta", "Idei în trei minute"],
  ["afaceri", "Clepsidra de alamă", "Întoarce clepsidra", "Cafea de afaceri"],
  ["coaching", "Treapta albastră", "Urcă treptele", "Primul an de lider"],
  ["tastatura", "Tasta de cristal", "Apasă tasta", "Cod în culori"],
  ["produs", "Unde concentrice", "Pornește difuzorul", "Sunet în premieră"],
  [
    "podcastlive",
    "Două fotolii",
    "Pune căștile roșii",
    "Înregistrăm cu public",
  ],
  ["presa", "Stiloul de presă", "Scoate capacul", "Întrebări deschise"],
  ["fabrici", "Roata de cupru", "Pune roata în mișcare", "În fabrică"],
  ["sediu", "Turnul de sticlă", "Ridică turnul", "Biroul cel nou"],
  ["retragere", "Barca de hârtie", "Dă drumul bărcii", "Echipa la lac"],
  ["voluntari", "Insigna verde", "Prinde insigna", "Dăm culoare"],
  ["mentor", "Farul mentorilor", "Aprinde farul", "Perechi de idei"],
  ["sindicat", "Portavocea", "Deschide dezbaterea", "Adunarea delegaților"],
  ["urbanism", "Macheta orașului", "Desfă planul", "Piața noastră"],
  ["bilant", "Cifre în cerc", "Unește sectoarele", "Anul în cifre"],
  [
    "licitatie",
    "Ciocan de licitație",
    "Închide licitația",
    "Artă pentru școli",
  ],
  ["gogosi", "Glazura roz", "Rotește gogoașa", "Gogoși cu Iris"],
  ["dinoatelier", "Oul de dinozaur", "Sparge coaja", "Expediția lui Rareș"],
  ["constructii", "Basculanta galbenă", "Pornește camionul", "Matei face 4"],
  ["pirat", "Cufărul căpitanului", "Deschide cufărul", "Comoara lui Radu"],
  ["unicorn", "Coamă de curcubeu", "Aprinde cornul", "Sofia la 6 ani"],
  ["sirena", "Scoică de sidef", "Deschide scoica", "Marea Ilincăi"],
  ["spatiu", "Viziera cosmică", "Ridică viziera", "Orbită la 10 ani"],
  ["basme", "Coroană de poveste", "Ridică tiara", "Regatul Anei"],
  ["gaming", "Start în pixeli", "Apasă start", "Tudor la 13"],
  ["masina", "Tur de pistă", "Pornește kartul", "Alex face 14"],
  ["magnet", "Magnetul curios", "Apropie magnetul", "Mira e savantă"],
  ["portelanrece", "Mărgele de zahăr", "Înșiră mărgelele", "Brățări cu Daria"],
  ["cort", "Cortul patrulei", "Deschide cortul", "Gata de drum"],
  ["cerc", "Ulcior de târg", "Învârte ulciorul", "Meșteri în piață"],
  ["moriscaapa", "Roata de apă", "Pornește roata", "Ziua morii"],
  ["gospodari", "Lingura cu cocoș", "Amestecă în ceaun", "La ceaun"],
  ["bostan", "Bostan de toamnă", "Rostogolește bostanul", "Labirintul de paie"],
  [
    "steag",
    "Tricolor în cetate",
    "Flutură tricolorul",
    "Împreună de 1 Decembrie",
  ],
  ["colind", "Steaua din pridvor", "Ridică steaua", "Pornim cu steaua"],
  ["masti", "Capra cu panglici", "Joacă panglicile", "Jocul măștilor"],
  ["intrebare", "Pe ponton", "Aprinde diamantul", "Doar noi doi"],
  ["promisiuni", "Încă o dată, da", "Unește lebedele", "Mara și Cezar"],
  ["bratara", "Flori la încheietură", "Dezleagă funda", "Fetele mele"],
  ["butoni", "Butoni de smarald", "Rotește butonii", "Echipa lui Vlad"],
  ["masaindoi", "Opt scaune", "Suflă în flacără", "Eva și Petru"],
  ["veste", "Pași cât o palmă", "Leagănă botoșeii", "Vom fi trei"],
  [
    "nasibotez",
    "Lumina din cristelniță",
    "Aprinde lumânarea",
    "Pentru nașii mei",
  ],
  ["doistele", "Doi ursuleți pe lună", "Leagănă luna", "Teo și Mia"],
  ["turtita", "Turtița cu fundă", "Împarte turta", "Ilinca"],
  ["bunvenit", "Curcubeu în livadă", "Ridică inelele", "Bun venit, Luca"],
  ["casetofon", "Caseta mov", "Apasă pe play", "Iris face 16"],
  ["douazeci", "Stea de crom", "Eliberează steaua", "Radu la 20"],
  ["saptezeci", "Șaptezeci de veri", "Întoarce floarea", "Maria la 70"],
  ["nouazeci", "Radioul bunicului", "Caută frecvența", "Ion la 90"],
  ["secret", "Ssst, vine Ana!", "Deschide cutia", "Secretul nostru"],
  ["hartiean", "Inimă de hârtie", "Desfă inima", "Ana și Dan"],
  ["lemnan", "Cinci cercuri", "Numără cercurile", "Ioana și Emil"],
  ["deceniu", "Cutia cu scrisori", "Ridică capacul", "Dora și Luca"],
  ["portelan20", "Ceai în doi", "Înclină ceașca", "Dana și Mircea"],
  ["diamant60", "Șaizeci de sclipiri", "Prinde raza", "Elena și Victor"],
  ["optclase", "Ultimul caiet", "Trimite avionul", "Clasa a VIII-a C"],
  ["banchet", "Globul promoției", "Pornește globul", "Promoția 2027"],
  ["alumni", "Sub arcade", "Trage clopotul", "Din nou colegi"],
  ["firma", "După program", "Lansează confeti", "Seara echipei"],
  ["mossecret", "Șoseta cu daruri", "Scutură șoseta", "Moșul din birou"],
  ["primazi", "Biroul tău", "Deschide kitul", "Prima zi"],
  ["onlineconf", "Meridiane digitale", "Conectează globul", "Idei în rețea"],
  ["punti", "Două țărmuri", "Împletește panglicile", "Ana și João"],
  ["iftar", "Felinarul serii", "Aprinde felinarul", "Masa de Iftar"],
  ["mitzvah", "Vitralii de safir", "Deschide vitraliul", "Sara"],
  ["catalog", "Din nou în bănci", "Deschide catalogul", "Clasa a XII-a B"],
  ["eclipsa", "Dincolo de eclipsă", "Urmărește eclipsa", "Cer deschis"],
  ["jazz", "Jazz pe acoperiș", "Dă tonul", "Jazz sus"],
  ["barza", "Poșta berzei", "Descoperă vestea", "Sofia"],
  ["inger", "Aripi de fildeș", "Deschide aripile", "Elena"],
  ["vernissage", "Forma luminii", "Dezvelește lucrarea", "Contur"],
]) {
  test(`Coperta pentru ${model} rămâne întreagă la deschidere și la reluare`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 940 });
    await page.goto(editor);
    await page
      .getByRole("button", { name: "Alege stilul", exact: true })
      .click();
    const picker = page.getByRole("dialog", {
      name: "Alege stilul invitației",
    });
    const searches: Record<string, string> = {
      intrebare: "cerere Snagov",
      promisiuni: "reinnoire juraminte",
      nasibotez: "cerere nasi de botez",
      doistele: "gemeni botez",
      casetofon: "16ani",
      saptezeci: "70 de ani",
      secret: "petrecere surpriza",
      hartiean: "1 an de casatorie",
      diamant60: "nunta de diamant",
      optclase: "banchet clasa 8",
      onlineconf: "conferinta online",
      punti: "nunta portugheza",
      mitzvah: "bar mitzvah",
      altita: "botez traditional opinci",
      baric: "degustare vinuri verticala",
      clopot: "deschidere restaurant fine dining",
      cas: "ferma oi",
      toamna: "asociatie producatori targ",
      ospat: "ong strangere fonduri",
      schi: "slalom familie",
      unghii: "manichiura bacau",
      marioneta: "teatru papusi",
      amintirea: "comemorare brasov",
      startup: "concurs startupuri",
      pirat: "petrecere pirati",
      pulsar: "congres cardiologie",
      emisie: "webinar podcast",
      picatura: "inaugurare cabinet dentar",
      barbier: "deschidere frizerie",
      macheta: "agentie imobiliara",
      boboci: "bal boboci",
      creta: "sedinta parinti",
      onomastica: "zi de nume",
      surpriza: "gender reveal",
      album: "aniversare 80",
      capsuni: "ferma capsuni copii",
      tractor: "cooperativa utilaje",
      puiet: "ong plantare",
      maluri: "voluntariat ecologizare",
      adunare: "asociatie adunare generala",
      scara: "asociatie proprietari",
      reparatii: "comunitate reparatii",
      seminte: "schimb seminte",
      proiector: "cinema cartier",
    };
    await picker.getByRole("searchbox").fill(searches[id] ?? model);
    await picker.getByRole("button", { name: new RegExp("^" + model) }).click();
    await page
      .getByRole("button", { name: "Vezi animația de deschidere a invitației" })
      .click();
    const preview = page.getByRole("dialog", {
      name: "Cum se deschide invitația",
    });
    const poster = preview.locator(`[data-model="${id}"]`);
    const expectFullPoster = async () => {
      await expect(poster).toBeVisible();
      const cover = await poster.evaluate((element) => {
        const style = getComputedStyle(element, "::before");
        return [style.backgroundImage, style.clipPath, style.animationName];
      });
      expect(cover).toEqual([
        expect.stringContaining(`${id}-0.webp`),
        "none",
        "none",
      ]);
    };
    await expectFullPoster();
    const hasContour = [
      "crampoane",
      "handbal",
      "volei",
      "paleta",
      "padel",
      "biliard",
      "manusa",
      "carabina",
      "caiac",
      "busolaverde",
      "maraton",
      "ritmica",
      "sahrapid",
      "golf",
      "velodrom",
      "receptie",
      "cabanaalba",
      "sauna",
      "cosmetica",
      "veterinar",
      "lesa",
      "croitorie",
      "piele",
      "mobila",
      "plante",
      "incarcare",
      "spalatorie",
      "aplaud",
      "marioneta",
      "improv",
      "cor",
      "fanfarista",
      "violoncel",
      "rock",
      "casti",
      "poezie",
      "hartie",
      "reculegere",
      "hram",
      "sfintire",
      "craciun",
      "nicolae",
      "optmartie",
      "copilarie",
      "rasfat",
      "padrini",
      "tatic",
      "admitere",
      "ecuson",
      "stiinta",
      "startup",
      "afaceri",
      "coaching",
      "tastatura",
      "produs",
      "podcastlive",
      "fabrici",
      "sediu",
      "retragere",
      "voluntari",
      "sindicat",
      "licitatie",
      "gogosi",
      "constructii",
      "sirena",
      "basme",
      "gaming",
      "masina",
      "magnet",
      "portelanrece",
      "cerc",
      "gospodari",
      "bostan",
      "steag",
      "colind",
      "masti",
    ].includes(id);
    if (
      hasContour ||
      [
        "carusel",
        "bal",
        "riad",
        "gambit",
        "croaziera",
        "marama",
        "magnolia",
        "velier",
        "porumbel",
        "veverita",
        "frivolite",
        "iepuras",
        "buburuza",
        "cartepostala",
        "potcoava",
        "vinoteca",
        "roata",
        "vulpisor",
        "broscuta",
        "lacramioare",
        "gramofon",
        "telecabina",
        "lebada",
        "titirez",
        "aerostat",
        "tramvai",
        "clop",
        "vioara",
        "rasarit",
        "floaredecolt",
        "ratusca",
        "delfin",
        "melc",
        "puisor",
        "berlina",
        "lalele",
        "orologiu",
        "glob",
        "bufnita",
        "vidra",
        "nucuta",
        "magarus",
        "morisca",
        "corvin",
        "gutui",
        "scoica",
        "salba",
        "bursuc",
        "libelula",
        "avionas",
        "albinuta",
        "testoasa",
        "razboi",
        "castor",
        "lingurita",
        "leut",
        "balerina",
        "zmeurel",
        "baric",
        "orb",
        "cas",
        "ulei",
        "clopot",
        "terasaverde",
        "prajitorie",
        "bere",
        "mixolog",
        "pescarie",
        "gelato",
        "capsuni",
        "prisaca",
        "ghiozdan",
        "teasc",
        "maluri",
        "puiet",
        "bibliobuz",
        "reparatii",
        "fatada",
        "vecini",
        "seminte",
        "troc",
        "scara",
        "pulsar",
        "traduceri",
        "emisie",
        "croi",
        "picatura",
        "gantera",
        "macheta",
        "clopotelmic",
        "meserii",
        "creta",
        "condei",
        "surpriza",
        "volan",
      ].includes(id)
    ) {
      const cutout = poster.locator("i").first();
      await expect(cutout).toHaveCSS("visibility", "hidden");
      await expect(cutout).not.toHaveCSS("display", "none");
      await expect(cutout).toHaveCSS(
        "mask-image",
        new RegExp(id + "-.*\\.svg"),
      );
    }
    await preview.getByRole("button", { name: action }).click();
    await expect(poster).toBeHidden();
    await expect(
      preview.getByRole("heading", { level: 1, name: title }),
    ).toBeVisible();
    await preview.getByRole("button", { name: "Redă din nou" }).click();
    await expectFullPoster();
    await preview.getByRole("button", { name: /Sari peste/ }).click();
    await expect(preview.locator("[data-invitation-section]")).toHaveCount(8);
    await preview.locator('[data-invitation-section="rsvp"] button').click();
    const form = page.getByRole("dialog", {
      name: "Experiența publică a invitatului",
    });
    const confirm = form.getByRole("button", { name: "Simulează confirmarea" });
    await expect(confirm).toBeDisabled();
    for (const select of await form.getByRole("combobox").all())
      await select.selectOption("yes");
    await confirm.click();
    await expect(form.getByRole("status")).toContainText(
      "Niciun răspuns nu a fost trimis",
    );
  });
}

test("Textul apare pe pagina finală după retragerea copertei ilustrate", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto(editor);
  await page.getByRole("button", { name: "Alege stilul", exact: true }).click();
  const picker = page.getByRole("dialog", { name: "Alege stilul invitației" });
  await picker.getByRole("searchbox").fill("Zmeul cu fundițe");
  await picker.getByRole("button", { name: /^Zmeul cu fundițe/ }).click();
  await page
    .getByRole("button", { name: "Vezi animația de deschidere a invitației" })
    .click();
  const preview = page.getByRole("dialog", {
    name: "Cum se deschide invitația",
  });
  await preview.getByRole("button", { name: "Ridică zmeul" }).click();
  const frames = await preview
    .locator('[data-reveal-state="opening"]')
    .evaluate((root) => {
      const cover = root.querySelector("[data-reveal-style]")!;
      const title = root.querySelector("h1")!.parentElement!;
      const duration = parseFloat(
        getComputedStyle(root).getPropertyValue("--reveal-duration"),
      );
      const animations = root.getAnimations({ subtree: true });
      const frames = [0.65, 0.9].map((progress) => {
        for (const animation of animations) {
          animation.pause();
          animation.currentTime = duration * progress;
        }
        return {
          cover: Number(getComputedStyle(cover).opacity),
          title: Number(getComputedStyle(title).opacity),
          top: title.getBoundingClientRect().top,
        };
      });
      for (const animation of animations) animation.play();
      return frames;
    });
  expect(frames[0].cover).toBeGreaterThan(0);
  expect(frames[0].title).toBe(0);
  expect(frames[1].cover).toBe(0);
  expect(frames[1].title).toBeGreaterThan(0.75);
  expect(frames[1].top).toBeCloseTo(frames[0].top, 0);
  await expect(
    preview.getByRole("heading", { name: "Luca, 1 an" }),
  ).toBeVisible();
});

for (const [mode, label] of [
  ["model", "Animația modelului"],
  ["matched", "Plic asortat"],
  ["panels", "Două panouri"],
  ["direct", "Direct în invitație"],
]) {
  test(`Modul de deschidere ales în editor • ${label}`, async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await openBook(page);
    const inspector = page.getByRole("complementary", {
      name: "Inspectorul invitației",
    });
    await inspector
      .getByRole("button", { name: "Alege cum se deschide invitația" })
      .click();
    const choice = inspector.getByRole("button", {
      name: new RegExp("^" + label),
    });
    await choice.click();
    await expect(choice).toHaveAttribute("aria-pressed", "true");
    if (mode === "matched") {
      await inspector.getByRole("button", { name: /^Botanic/ }).click();
    }
    await inspector.getByRole("button", { name: "Vezi deschiderea" }).click();
    const preview = page.getByRole("dialog", {
      name: "Cum se deschide invitația",
    });
    const overlay = preview.locator("[data-opening-mode]");
    if (mode !== "direct") {
      await expect(overlay).toHaveAttribute("data-opening-mode", mode);
      if (mode === "matched")
        await expect(
          overlay.locator('[data-seal-style="botanical"]'),
        ).toBeVisible();
      await overlay.getByRole("button").first().click();
    }
    await expect(overlay).toHaveCount(0);
    await preview.locator('[data-invitation-section="rsvp"] button').click();
    await expect(
      page.getByRole("dialog", { name: "Experiența publică a invitatului" }),
    ).toBeVisible();
  });
}

test("Modul de deschidere ales pe telefon păstrează plicul și monograma după schimbarea modelului", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await openBook(page);
  const tools = page.getByRole("navigation", {
    name: "Instrumente rapide pentru invitație",
  });
  await tools.getByRole("button", { name: "Plic" }).click();
  const panel = page.getByRole("region", {
    name: "Ajustări pentru elementul selectat",
  });
  await panel
    .getByRole("button", { name: "Extinde panoul de ajustări" })
    .click();
  const choice = panel.getByRole("button", { name: /^Plic asortat/ });
  await choice.click();
  const stock = panel.getByLabel("Textură", { exact: true });
  const envelope = panel.locator("[data-reveal-envelope]");
  await stock.selectOption("smooth");
  await expect(envelope).toHaveAttribute("data-material", "smooth");
  await stock.selectOption("brocade");
  await expect(envelope).toHaveAttribute("data-material", "brocade");
  await panel
    .getByRole("textbox", { name: "Monogramă", exact: true })
    .fill("ÎM");
  await panel.getByRole("button", { name: "Închide ajustările" }).click();
  await page.getByRole("button", { name: "Alege stilul", exact: true }).click();
  const picker = page.getByRole("dialog", { name: "Alege stilul invitației" });
  await picker.getByRole("searchbox").fill("Limoni di Amalfi");
  await picker.getByRole("button", { name: /^Limoni di Amalfi/ }).click();
  await tools.getByRole("button", { name: "Plic" }).click();
  await expect(choice).toHaveAttribute("aria-pressed", "true");
  await panel.getByRole("button", { name: "Vezi deschiderea" }).click();
  const preview = page.getByRole("dialog", {
    name: "Cum se deschide invitația",
  });
  const packet = preview.locator("[data-reveal-envelope]");
  await expect(packet).toContainText("ÎM");
  await expect(packet).toHaveAttribute("data-material", "brocade");
  await expect(packet).toHaveAttribute("style", /amalfi-0.webp/);
  const overlay = preview.locator("[data-opening-mode]");
  expect(
    await overlay.evaluate((el) => el.scrollWidth - el.clientWidth),
  ).toBeLessThanOrEqual(1);
  await packet.click();
  await expect(overlay).toHaveCount(0);
  await preview.getByRole("button", { name: "Redă din nou" }).click();
  await expect(packet).toContainText("ÎM");
});

test("Filtrează invitațiile pe telefon după eveniment, subcategorie, stil și culoare", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.goto(editor);
  await page.getByRole("button", { name: "Alege stilul", exact: true }).click();
  const picker = page.getByRole("dialog", { name: "Alege stilul invitației" });
  await picker.getByLabel("Tipul evenimentului").selectOption("baptism");
  await picker.getByRole("button", { name: "Filtre", exact: true }).click();
  await picker.getByLabel("Subcategorie", { exact: true }).selectOption("cer");
  await picker.getByLabel("Stil", { exact: true }).selectOption("poveste");
  await picker.getByRole("button", { name: "Turcoaz", exact: true }).click();
  await picker.getByRole("button", { name: /Vezi rezultatele/ }).click();
  await picker.getByRole("searchbox").fill("pana la luna");
  await expect(picker.getByRole("status")).toHaveText("1 din 500 de modele");
  await picker.getByRole("button", { name: "Elimină Turcoaz" }).click();
  await picker.getByRole("button", { name: "Resetează" }).click();
  await expect(picker.getByRole("status")).toHaveText("500 din 500 de modele");
  await picker.getByRole("searchbox").fill("pana la luna");
  await picker.getByRole("button", { name: /^Până la lună/ }).click();
  await expect(picker).toBeHidden();
});

test("Compară două favorite pe telefon și aplică doar la confirmare", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto(editor);
  const open = page.getByRole("button", { name: "Alege stilul", exact: true });
  await open.click();
  const picker = page.getByRole("dialog", { name: "Alege stilul invitației" });
  const button = (name: string) =>
    picker.getByRole("button", { name, exact: true });
  for (const name of ["Până la lună", "Limoni di Amalfi"]) {
    await picker.getByRole("searchbox").fill(name);
    await button("Adaugă la favorite · " + name).click();
    await button("Compară · " + name).click();
  }
  await page.reload();
  await open.click();
  await button("Favorite (2)").click();
  await expect(picker.getByRole("status")).toHaveText("2 din 500 de modele");
  await button("Compară (2)").click();
  const comparison = page.getByRole("dialog", { name: "Compară modelele" });
  await comparison.getByRole("button", { name: "Plicuri" }).click();
  await expect(comparison.locator("[data-reveal-envelope]")).toHaveCount(2);
  await comparison.getByRole("button", { name: "Redă ambele" }).click();
  await expect(comparison.locator('[data-reveal-state="open"]')).toHaveCount(
    2,
    { timeout: 8000 },
  );
  await page.keyboard.press("Escape");
  await expect(button("Favorite (2)")).toHaveAttribute("aria-pressed", "true");
  await expect(
    picker.getByRole("button", { name: /^Până la lună/ }),
  ).toHaveAttribute("aria-pressed", "false");
  await button("Compară (2)").click();
  await comparison.getByRole("button", { name: "Plicuri" }).click();
  await comparison
    .getByRole("button", { name: "Aplică · Până la lună" })
    .click();
  await expect(
    page
      .getByTestId("invitation-canvas-scroll")
      .getByText("Luca", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("navigation", { name: "Instrumente rapide pentru invitație" })
    .getByRole("button", { name: "Plic" })
    .click();
  await expect(
    page.getByRole("button", { name: /^Plic asortat/ }),
  ).toHaveAttribute("aria-pressed", "true");
});
