import { journeys, journeyCopy } from "./journeys";
import { examples } from "./programme";

export const editions = {
  vitraliu: {
    event: "wedding",
    name: "Catedrala de lumină",
    description: "Nuntă · Vitraliu și porumbei albi",
    action: "Lasă lumina să intre",
    names: "Ines & Raul",
    eyebrow: "Ziua în care spunem da",
    button: "Confirmă prezența",
    agenda: "Programul zilei",
    accent: "#075D63",
    background: "#052D33",
    surface: "#FFF9E8",
    text: "#153C41",
    foil: "#A1782A",
  },
  evantai: {
    event: "wedding",
    name: "Evantai de Kyoto",
    description: "Nuntă · Mătase, cocori și flori de prun",
    action: "Deschide evantaiul",
    names: "Maia & Victor",
    eyebrow: "Două destine",
    button: "Voi fi acolo",
    agenda: "Programul serii",
    accent: "#992124",
    background: "#2A0A0B",
    surface: "#FCF1DC",
    text: "#33191A",
    foil: "#AE812E",
  },
  polara: {
    event: "wedding",
    name: "Sub auroră",
    description: "Nuntă de iarnă · Glob de zăpadă și lumini nordice",
    action: "Trezește aurora",
    names: "Alma & Leon",
    eyebrow: "Nunta noastră",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#9EE8DB",
    background: "#060F22",
    surface: "#0D1D35",
    text: "#EEF9FF",
    foil: "#ADD6EE",
  },
  instant: {
    event: "wedding",
    name: "La minut",
    description: "Nuntă retro · Aparat foto instant și amintiri pe film",
    action: "Fă o fotografie",
    names: "Cora & Alex",
    eyebrow: "Împreună în fiecare cadru",
    button: "Vin la nuntă",
    agenda: "Ziua pe film",
    accent: "#145650",
    background: "#0E3737",
    surface: "#FDF4DF",
    text: "#222E29",
    foil: "#B54A30",
  },
  carusel: {
    event: "birthday",
    name: "Prima rotire",
    description: "Prima aniversare · Carusel muzical în miniatură",
    action: "Pornește caruselul",
    names: "Emil, 1 an",
    eyebrow: "E prima mea aniversare",
    button: "Venim și noi",
    agenda: "Vezi programul",
    accent: "#8F2534",
    background: "#ADCEE6",
    surface: "#FFF6DE",
    text: "#293D57",
    foil: "#A66920",
  },
  insula: {
    event: "birthday",
    name: "Comoara ascunsă",
    description: "Zi de naștere pentru copii · Busolă și insulă cu pirați",
    action: "Urmează busola",
    names: "Mira, 9 ani",
    eyebrow: "Echipajul se adună",
    button: "Mă înscriu în echipaj",
    agenda: "Traseul aventurii",
    accent: "#125A5B",
    background: "#D5B487",
    surface: "#FFF0CD",
    text: "#342518",
    foil: "#A84220",
  },
  sprint: {
    event: "corporate",
    name: "Grila de start",
    description: "Eveniment corporate · Cască de pilot și cursă pe circuit",
    action: "Dă startul",
    names: "Apex Team",
    eyebrow: "O zi pe circuit",
    button: "Înscrie-mă",
    agenda: "Vezi sesiunile",
    accent: "#DFFF31",
    background: "#101114",
    surface: "#191A1E",
    text: "#F9FAF6",
    foil: "#DFFF31",
  },
  bal: {
    event: "private_party",
    name: "Palazzo",
    description: "Bal mascat · Mască venețiană pe catifea",
    action: "Ridică masca",
    names: "Balul de pe canal",
    eyebrow: "O noapte la Veneția",
    button: "Vin la bal",
    agenda: "Ritmul serii",
    accent: "#F8D38D",
    background: "#220C2E",
    surface: "#261130",
    text: "#FFF0DD",
    foil: "#D9B56F",
  },
  cina: {
    event: "private_party",
    name: "Masa secretă",
    description: "Cină privată · Meniu de degustare sub clopot de cupru",
    action: "Ridică clopotul",
    names: "Cinci gusturi",
    eyebrow: "Cină la masa bucătarului",
    button: "Confirmă locul",
    agenda: "Vezi meniul",
    accent: "#244939",
    background: "#102620",
    surface: "#FCF4E3",
    text: "#203B30",
    foil: "#9E5635",
  },
  fluture: {
    event: "fundraiser",
    name: "Metamorfoză",
    description: "Gală caritabilă · Fluture albastru ieșind din crisalidă",
    action: "Desfă aripile",
    names: "Aripi albastre",
    eyebrow: "Seară pentru natură",
    button: "Confirmă participarea",
    agenda: "Vezi programul",
    accent: "#184789",
    background: "#230E28",
    surface: "#EEF6FA",
    text: "#132E51",
    foil: "#4176AB",
  },
  ...journeys,
} as const;

export type Edition = keyof typeof editions;
export function isEdition(id: string): id is Edition {
  return Object.hasOwn(editions, id);
}

export const editionCopy = {
  ...journeyCopy,
  vitraliu: examples({
    story: [
      "Culoarea unei zile",
      "Prima dată am intrat aici să ne adăpostim de ploaie. Când a ieșit soarele, vitraliile au umplut podeaua cu pete de culoare. Am ales să ne întoarcem cu voi.",
      "Alegeți-vă un loc aproape de ferestre.",
    ],
    countdown: "Până la cununie",
    schedule: [
      ["15:00", "Cununia", "În capela cu vitralii"],
      ["16:30", "Fotografii", "Sub arcadele din curte"],
      ["18:00", "Cina și primul dans", "În salonul de cristal"],
    ],
    places: [
      ["Capela cu vitralii", "Piața Muzeului, Cluj-Napoca"],
      ["Salonul de cristal", "Strada Cetății, Cluj-Napoca"],
    ],
    rsvp: [
      "Ne veți fi alături?",
      "Spuneți-ne câte locuri să pregătim și dacă veniți la ambele momente ale zilei.",
    ],
    dress: [
      "Culori de vitraliu",
      "O ținută de sărbătoare în tonuri de smarald, petrol sau albastru.",
      ["#133A42", "#136F68", "#174679", "#AB8043", "#DFB187"],
    ],
    questions: [
      [
        "Putem face fotografii în capelă?",
        "În timpul cununiei lăsăm fotografiile în grija fotografului. După ceremonie ne întoarcem împreună la vitralii.",
      ],
      [
        "Se merge pe jos până la salon?",
        "Salonul se află la zece minute de capelă. Avem și un microbuz la ieșirea din curte.",
      ],
    ],
  }),
  evantai: examples({
    story: [
      "Un cocor pentru fiecare",
      "În seara logodnei am împăturit din hârtie primul nostru cocor. De atunci am mai făcut câte unul pentru fiecare om pe care îl vrem aproape la nuntă.",
      "Pe al tău îl găsești la masă.",
    ],
    countdown: "Până ne întâlnim în grădină",
    schedule: [
      ["16:30", "Primirea invitaților", "Ceai rece și flori de prun"],
      ["17:00", "Jurăminte", "În pavilionul de lemn"],
      ["19:00", "Cină în grădină", "La lumina felinarelor"],
    ],
    places: [["Pavilionul de lemn", "Grădina de pe lac, Snagov"]],
    rsvp: [
      "Vei fi cu noi?",
      "Scrie-ne câți veniți și dacă preferați un meniu fără carne.",
    ],
    dress: [
      "Mătase și flori",
      "Ținute vaporoase pentru o seară în grădină. Păstrăm roșul intens pentru mireasă.",
      ["#35191E", "#B6804C", "#E5B29E", "#A58593", "#69817A"],
    ],
    questions: [
      [
        "Ce facem cu pasărea de pe masă?",
        "Ia-o acasă. Pe o aripă vei găsi un mesaj scris pentru tine.",
      ],
      [
        "Unde putem lăsa cadourile?",
        "Avem o măsuță pentru plicuri și urări la intrarea în pavilion.",
      ],
    ],
  }),
  polara: examples({
    story: [
      "O cabană pentru noi toți",
      "Prima noastră excursie împreună a fost aici. Ne-a prins ninsoarea și am rămas încă o zi. De data asta am închiriat toată cabana.",
      "Lângă șemineu e loc pentru fiecare.",
    ],
    countdown: "Până se aprind luminile",
    schedule: [
      ["15:30", "Bun venit", "Ciocolată caldă lângă foc"],
      ["16:00", "Ceremonia", "Pe terasa acoperită"],
      ["18:30", "Masa de nuntă", "În sala mare a cabanei"],
    ],
    places: [["Cabana Nord", "Poiana Brașov, Brașov"]],
    rsvp: [
      "Rămâneți peste noapte?",
      "Confirmați prezența și spuneți-ne dacă aveți nevoie de o cameră sau de un loc în microbuz.",
    ],
    dress: [
      "Eleganță de iarnă",
      "Luați un palton pentru ceremonie și o pereche de pantofi de schimb pentru dans.",
      ["#142338", "#3A6279", "#96C5CB", "#A1DBBF", "#D5DCEB"],
    ],
    questions: [
      [
        "Cum ajungem de la gară?",
        "Microbuzul nostru pleacă din fața gării Brașov la 14:30.",
      ],
      [
        "Când putem prelua camerele?",
        "Cheile vă așteaptă la recepție începând cu ora 14:00.",
      ],
    ],
  }),
  instant: examples({
    story: [
      "Povestea din album",
      "Avem un sertar plin cu fotografii de la drum, din gară, din bucătării mici și de la mese lungi. Vrem să-l umplem și cu chipurile voastre.",
      "În ziua nunții, aparatul trece din mână în mână.",
    ],
    countdown: "Până la fotografia de grup",
    schedule: [
      ["16:00", "Fotografia de grup", "Pe treptele primăriei"],
      ["16:30", "Cununia civilă", "Sala oglinzilor"],
      ["18:00", "Picnic și dans", "În livada de meri"],
    ],
    places: [
      ["Primăria", "Piața Mare, Sibiu"],
      ["Livada de meri", "Cisnădioara, Sibiu"],
    ],
    rsvp: [
      "Intri în cadru?",
      "Spune-ne câți veniți și dacă vă luăm cu noi spre livadă.",
    ],
    dress: [
      "Retro de vară",
      "Rochii cu buline, cămăși de in sau o pereche de ochelari colorați.",
      ["#25645D", "#59A8A3", "#D69D37", "#DF623E", "#832F37"],
    ],
    questions: [
      [
        "Trebuie să aducem aparatul nostru?",
        "Nu, aparatele și rezervele de film vă așteaptă în livadă.",
      ],
      [
        "Unde lăsăm fotografiile?",
        "Lipiți o copie în albumul de pe masa cu mere și păstrați-o pe cealaltă.",
      ],
    ],
  }),
  carusel: examples({
    story: [
      "Primul tur",
      "Acum un an încă învățam să-l ținem în brațe. Astăzi abia mai ținem pasul cu el. Hai să suflăm împreună în prima lumânare!",
      "O după-amiază scurtă, între două somnuri.",
    ],
    countdown: "Până la petrecere",
    schedule: [
      ["14:00", "Joacă în curte", "Baloane de săpun și muzică"],
      ["15:00", "Prima lumânare", "Tort de fructe"],
      ["16:00", "Fotografii de familie", "Lângă căluții de lemn"],
    ],
    places: [["Grădina cu căluți", "Strada Parcului, Oradea"]],
    rsvp: [
      "Faceți un tur cu noi?",
      "Scrieți-ne câți adulți și copii vin și câte scaune înalte să pregătim.",
    ],
    dress: [
      "În culori de jucărie",
      "Haine comode pentru joacă și un detaliu în nuanța preferată a copilului.",
      ["#769BB8", "#A3C5DA", "#BE4548", "#E4AE58", "#F2DEBE"],
    ],
    questions: [
      [
        "Avem un loc liniștit pentru somn?",
        "Da, în camera de lângă bibliotecă sunt pătuțuri și fotolii pentru părinți.",
      ],
    ],
  }),
  insula: examples({
    scheduleTitle: "Harta expediției",
    story: [
      "Jurnalul căpitanului",
      "O sticlă cu un mesaj a ajuns la mal. În ea era o hartă cu un singur semn roșu. Ne trebuie o echipă de exploratori ca să aflăm ce se ascunde acolo.",
      "Parola de intrare este „Căluț de mare”.",
    ],
    countdown: "Până ridicăm ancora",
    schedule: [
      ["11:00", "Formăm echipajele", "Primim hărțile și bandanele"],
      ["11:30", "Vânătoarea de comori", "Trei indicii prin grădină"],
      ["13:00", "Prada piraților", "Deschidem cufărul și tăiem tortul"],
    ],
    places: [["Debarcaderul piraților", "Grădina de pe faleză, Constanța"]],
    rsvp: [
      "Cine urcă la bord?",
      "Lasă-ne numele micilor exploratori și spune-ne dacă trebuie să ținem cont de alergii alimentare.",
    ],
    dress: [
      "Echipament de aventură",
      "Adidași și șapcă pentru grădină. Noi aducem bandanele.",
      ["#13576B", "#45B3BC", "#DCAE5A", "#C05232", "#6F4433"],
    ],
    questions: [
      [
        "Unde se desfășoară jocul?",
        "Toate probele sunt în grădina închisă, sub îndrumarea animatorilor.",
      ],
      ["Când îi luăm pe copii?", "La 13:30, de la poarta cu steagul roșu."],
    ],
  }),
  sprint: examples({
    scheduleTitle: "Sesiuni pe circuit",
    story: [
      "Echipa din spatele volanului",
      "Schimbăm masa de ședințe cu boxele circuitului. Pe rând, fiecare va fi pilot, observator și strateg pentru colegii săi.",
      "Trofeul îl câștigă echipa cu cele mai constante tururi.",
    ],
    countdown: "Până la întâlnirea pe circuit",
    schedule: [
      ["09:00", "Ridicarea ecusoanelor", "Recepție și cafea"],
      ["09:30", "Instructaj", "Cu echipa circuitului"],
      ["10:30", "Sesiuni pe echipe", "Tururi cronometrate"],
      ["13:00", "Podium", "Premiere și prânz"],
    ],
    places: [
      ["Paddock, poarta principală", "Circuitul de la Adâncata, Ialomița"],
    ],
    rsvp: [
      "Te trecem pe grilă?",
      "Scrie-ne dacă vrei să participi la tururi sau preferi să fii în echipa de strategie.",
    ],
    dress: [
      "Ținută sport",
      "Pantaloni lungi și pantofi sport. Echipamentul pentru circuit se ridică la recepție.",
      ["#151518", "#43474E", "#B2BAAB", "#DEFA40", "#FAFAF9"],
    ],
    questions: [
      [
        "Pot să particip fără să conduc?",
        "Da. Fiecare echipă are nevoie de colegi la cronometraj și strategie.",
      ],
      [
        "Există transport de la birou?",
        "Autocarul pleacă la 07:30 din parcarea sediului. Menționează în răspuns dacă vrei un loc.",
      ],
    ],
  }),
  bal: examples({
    story: [
      "Un secret până la miezul nopții",
      "Pentru o seară, lăsăm numele la intrare. Primești un personaj, un indiciu și o întrebare la care numai un alt invitat știe să răspundă.",
      "Când orologiul bate de douăsprezece ori, cad măștile.",
    ],
    countdown: "Până la primul vals",
    schedule: [
      ["20:00", "Valsul de deschidere", "În sala oglinzilor"],
      ["21:00", "Jocul identităților", "Pe terasa de deasupra apei"],
      ["00:00", "Demascarea", "Fotografia de la miezul nopții"],
    ],
    places: [["Palatul de pe lac", "Strada Debarcaderului, Mogoșoaia"]],
    rsvp: [
      "Vii la bal?",
      "Anunță-ne dacă vii cu cineva și câte măști să punem deoparte.",
    ],
    dress: [
      "Catifea și aur",
      "Alege o ținută de seară și o mască în tonuri de bijuterie.",
      ["#170D29", "#632354", "#174F64", "#9D793B", "#DFC776"],
    ],
    questions: [
      [
        "De unde iau o mască?",
        "Poți veni cu masca ta sau alege una dintre cele de la garderobă.",
      ],
      [
        "Cum îmi aflu personajul?",
        "La intrare te așteaptă un plic cu rolul și primul indiciu.",
      ],
    ],
  }),
  cina: examples({
    scheduleTitle: "Meniul de degustare",
    story: [
      "O masă, cinci farfurii",
      "Am ales cinci ingrediente din piața de dimineață și am construit câte un preparat în jurul fiecăruia. Vă invităm în bucătărie să vedeți cum prind gust.",
      "Meniul se servește în același timp pentru toți oaspeții.",
    ],
    countdown: "Până la primul fel",
    schedule: [
      ["19:00", "Grădina", "Morcov copt și cimbru"],
      ["19:30", "Pădurea", "Supă limpede de hribi"],
      ["20:00", "Lacul", "Păstrăv și fenicul"],
      ["20:30", "Livada", "Brânză maturată și smochine"],
      ["21:00", "Dulcele", "Pară cu caramel sărat"],
    ],
    places: [["Masa bucătarului", "Piața Mică, Sibiu"]],
    rsvp: [
      "Îți păstrăm un loc?",
      "Spune-ne ce restricții alimentare sau alergii ai, ca să discutăm din timp meniul.",
    ],
    dress: [
      "O seară la masă",
      "Ținută relaxată, în tonuri calde de toamnă.",
      ["#194C39", "#6E8558", "#C67B48", "#DFBDA5", "#622931"],
    ],
    questions: [
      [
        "Există meniu vegetarian?",
        "Da. Menționează preferința în răspuns ca să pregătim varianta cu legume.",
      ],
      [
        "Când se deschid ușile?",
        "Vă primim de la 18:30 cu o băutură de bun venit.",
      ],
    ],
  }),
  fluture: examples({
    story: [
      "O pajiște în mijlocul orașului",
      "În locul unei peluze goale vrem să creștem o grădină pentru fluturi. La gală vei cunoaște botaniștii care au desenat-o și vei putea alege o plantă pentru primul strat.",
      "La plecare, fiecare invitat primește un plic cu semințe.",
    ],
    countdown: "Până la deschiderea serei",
    schedule: [
      ["18:00", "Turul serei", "Cu ghidul grădinii"],
      ["19:00", "Proiectul pajiștii", "Întâlnire cu botaniștii"],
      ["20:00", "Licitația de ilustrații", "Lucrări inspirate de fluturi"],
    ],
    places: [["Sera mare", "Grădina de pe deal, Iași"]],
    rsvp: [
      "Ne întâlnim în seră?",
      "Confirmă câte persoane vin și dacă dorești să participi la turul ghidat.",
    ],
    dress: [
      "Albastru de aripă",
      "Un accesoriu albastru și încălțări comode pentru turul pe aleile serei.",
      ["#1B2556", "#004E9D", "#409AF2", "#87C6DB", "#B19CBE"],
    ],
    questions: [
      [
        "Participarea la licitație e obligatorie?",
        "Nu. Poți veni la tur și la prezentare fără să licitezi.",
      ],
      [
        "Cum mă înscriu ca voluntar?",
        "Lasă-ne un mesaj la confirmare sau vino la masa voluntarilor din seră.",
      ],
    ],
  }),
} satisfies Record<Edition, ReturnType<typeof examples>>;
