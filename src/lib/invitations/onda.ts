import { examples } from "./programme";
export const onda = {
  rubin40: {
    event: "anniversary",
    name: "Medalionul de rubin",
    description: "Nuntă de rubin · Bijuterie de epocă pe mătase vișinie",
    action: "Deschide medalionul",
    names: "Doina & Mircea",
    eyebrow: "40 de ani împreună",
    button: "Sărbătorim împreună",
    agenda: "Seara noastră",
    accent: "#F4CE89",
    background: "#530819",
    surface: "#420C1B",
    text: "#FFF2DD",
    foil: "#F2CD93",
  },
  pinata: {
    event: "birthday",
    name: "Steaua cu surprize",
    description:
      "Aniversare cu piñata · Franjuri mexicani din hârtie de mătase",
    action: "Scutură piñata",
    names: "Mia, 7 ani",
    eyebrow: "Fiestă în grădină",
    button: "Vin la fiestă",
    agenda: "Jocurile zilei",
    accent: "#83315A",
    background: "#136284",
    surface: "#FFF1BC",
    text: "#362338",
    foil: "#195063",
  },
  cafea: {
    event: "corporate",
    name: "Prima ceașcă",
    description:
      "Inaugurare de cafenea · Fotografie editorială în lumină de fereastră",
    action: "Descoperă cafeneaua",
    names: "Pragul",
    eyebrow: "Deschidem cafeneaua",
    button: "Vin la cafea",
    agenda: "Dimineața deschiderii",
    accent: "#214333",
    background: "#302116",
    surface: "#F2E6CF",
    text: "#31281C",
    foil: "#733C1C",
  },
  pescuit: {
    event: "other",
    name: "Pluta de pe lac",
    description:
      "Concurs de pescuit cu eliberare · Litografie de atlas naturalist",
    action: "Urmărește pluta",
    names: "Cupa Lacului",
    eyebrow: "Pescuit în perechi",
    button: "Înscriu echipa",
    agenda: "Orele concursului",
    accent: "#153F55",
    background: "#183C49",
    surface: "#DFECEC",
    text: "#1E3742",
    foil: "#84361F",
  },
  ferma: {
    event: "other",
    name: "Dincolo de hambar",
    description:
      "Ziua porților deschise la fermă · Linogravură și guașă pentru copii",
    action: "Deschide hambarul",
    names: "Ferma din livadă",
    eyebrow: "O zi în familie",
    button: "Vin la fermă",
    agenda: "Prin gospodărie",
    accent: "#852720",
    background: "#773427",
    surface: "#FFF1CF",
    text: "#382817",
    foil: "#38522A",
  },
  capsula: {
    event: "other",
    name: "Sub cupola lui Saturn",
    description:
      "Inaugurare de planetariu · Aerograf retrofuturist și orbite de cupru",
    action: "Treci prin inele",
    names: "Cerul de aproape",
    eyebrow: "Deschiderea planetariului",
    button: "Rezerv sub cupolă",
    agenda: "Prima proiecție",
    accent: "#FFC18C",
    background: "#211535",
    surface: "#1F1033",
    text: "#FFF2E5",
    foil: "#FFC18C",
  },
  pictura: {
    event: "other",
    name: "Apă și pigment",
    description:
      "Atelier de acuarelă în aer liber · Culori umede pe hârtie de bumbac",
    action: "Întinde culoarea",
    names: "Pe mal, în culori",
    eyebrow: "Atelier de acuarelă",
    button: "Îmi rezerv un șevalet",
    agenda: "Pictăm împreună",
    accent: "#283E81",
    background: "#344583",
    surface: "#FFF9EF",
    text: "#263045",
    foil: "#8F3654",
  },
  motocicleta: {
    event: "private_party",
    name: "Crom și serpentine",
    description:
      "Întâlnire de motociclete clasice · Fotografie pe film alb-negru",
    action: "Aprinde farul",
    names: "Moto Retro",
    eyebrow: "Întâlnirea de primăvară",
    button: "Vin la întâlnire",
    agenda: "Traseul zilei",
    accent: "#F6F4ED",
    background: "#121212",
    surface: "#161616",
    text: "#F6F5ED",
    foil: "#E0E0DC",
  },
  sushi: {
    event: "other",
    name: "Rulou cu rulou",
    description: "Curs de sushi · Ilustrație izometrică pe fond de lac roșu",
    action: "Rulează primul maki",
    names: "Sushi în doi",
    eyebrow: "Atelier pentru perechi",
    button: "Rezerv pentru doi",
    agenda: "Pașii atelierului",
    accent: "#8E1B12",
    background: "#92160C",
    surface: "#FFF4DC",
    text: "#291D1B",
    foil: "#1D5448",
  },
  croaziera: {
    event: "birthday",
    name: "La cârma serii",
    description:
      "Aniversare de 60 de ani pe vapor · Afiș de croazieră Art Deco",
    action: "Învârte timona",
    names: "Andrei, 60",
    eyebrow: "Aniversare pe Dunăre",
    button: "Vin la bord",
    agenda: "Itinerarul serii",
    accent: "#F7D08A",
    background: "#0B223B",
    surface: "#091D34",
    text: "#FFF1D6",
    foil: "#F7D08A",
  },
} as const;
export type Onda = keyof typeof onda;
export function isOnda(id: string): id is Onda {
  return Object.hasOwn(onda, id);
}
export const ondaDates = {
  rubin40: {
    date: "17 iulie 2027",
    iso: "2027-07-17",
    deadline: "15 iunie 2027",
  },
  pinata: { date: "5 iunie 2027", iso: "2027-06-05", deadline: "27 mai 2027" },
  cafea: {
    date: "17 aprilie 2027",
    iso: "2027-04-17",
    deadline: "10 aprilie 2027",
  },
  pescuit: {
    date: "12 iunie 2027",
    iso: "2027-06-12",
    deadline: "31 mai 2027",
  },
  ferma: { date: "30 mai 2027", iso: "2027-05-30", deadline: "20 mai 2027" },
  capsula: {
    date: "9 octombrie 2027",
    iso: "2027-10-09",
    deadline: "1 octombrie 2027",
  },
  pictura: { date: "29 mai 2027", iso: "2027-05-29", deadline: "22 mai 2027" },
  motocicleta: {
    date: "15 mai 2027",
    iso: "2027-05-15",
    deadline: "5 mai 2027",
  },
  sushi: {
    date: "14 februarie 2027",
    iso: "2027-02-14",
    deadline: "6 februarie 2027",
  },
  croaziera: {
    date: "21 august 2027",
    iso: "2027-08-21",
    deadline: "1 august 2027",
  },
} satisfies Record<Onda, { date: string; iso: string; deadline: string }>;
export const ondaCopy = {
  rubin40: examples({
    story: [
      "Un trandafir din 1987",
      "În albumul de nuntă, lângă fotografia de la cununie, se află încă un trandafir presat. Anul acesta, nepoții au numărat paginile și au hotărât că mai este loc de o petrecere.",
      "Veniți să umplem ultima pagină cu o fotografie de familie.",
    ],
    countdown: "Până la fotografia de familie",
    scheduleTitle: "De la prima fotografie la ultimul dans",
    schedule: [
      ["17:00", "Primirea oaspeților", "În grădina de trandafiri"],
      ["17:45", "Patru decenii în imagini", "Proiecție pe terasă"],
      ["18:30", "Masa în familie", "În salonul mic"],
      ["21:00", "Valsul nostru", "Alături de nepoți"],
    ],
    places: [["Vila cu trandafiri", "Strada Liliacului 40, Brașov"]],
    rsvp: [
      "Cine va fi în fotografie?",
      "Spuneți-ne câte locuri să pregătim și dacă veniți cu cei mici.",
    ],
    dress: [
      "Un strop de rubiniu",
      "Un detaliu vișiniu, de la batistă până la o floare prinsă în păr.",
      ["#731931", "#AE3547", "#C3995E", "#FDE8CD"],
    ],
    questions: [
      [
        "Putem aduce o fotografie veche?",
        "Da, pe verso vă rugăm să scrieți anul și locul în care a fost făcută.",
      ],
      [
        "Unde putem opri mașina?",
        "Intrarea în parcare este pe aleea din spatele vilei.",
      ],
    ],
  }),
  pinata: examples({
    story: [
      "O rază pentru fiecare an",
      "Mia a ales șapte culori pentru steaua de la petrecere. Noi am umplut-o cu surprize, dar numai ea știe care panglică deschide fundul cutiei.",
      "Fiecare invitat primește o panglică. Tragem cu toții deodată!",
    ],
    countdown: "Până cad confetiurile",
    scheduleTitle: "Șapte culori și un tort",
    schedule: [
      ["15:00", "Atelier de ghirlande", "La masa din grădină"],
      ["15:45", "Parada pălăriilor", "Pe aleea colorată"],
      ["16:30", "Deschidem piñata", "Sub nuc"],
      ["17:00", "Tortul curcubeu", "Pe terasă"],
    ],
    places: [["Grădina colorată", "Strada Vișinilor 7, Alba Iulia"]],
    rsvp: [
      "Câte panglici pregătim?",
      "Spuneți-ne câți copii vin și ce alergii alimentare trebuie să avem în vedere.",
    ],
    dress: [
      "Cât mai colorat",
      "Un tricou în culoarea preferată și încălțăminte pentru joacă în iarbă.",
      ["#DF226D", "#00A8B6", "#FFB713", "#8CBA30"],
    ],
    questions: [
      [
        "Rămânem și noi, părinții?",
        "Da, am pregătit limonadă și locuri la umbră.",
      ],
      ["Dacă plouă?", "Mutăm jocurile și piñata pe terasa acoperită."],
    ],
  }),
  cafea: examples({
    story: [
      "Locul de la geam",
      "Am pus primul scaun lângă fereastră când încă nu aveam tejghea. De acolo am urmărit cum au sosit espressorul, mesele și, într-un final, sacii de cafea.",
      "Sâmbătă ne-ar plăcea să vedem pe cineva citind ziarul pe scaunul acela.",
    ],
    countdown: "Până pornim râșnița",
    scheduleTitle: "Din boabe în ceașcă",
    schedule: [
      ["08:30", "Deschidem ușa", "Prima cafea pentru vecini"],
      ["09:30", "Două origini", "Degustare la bar"],
      ["10:30", "Desene în lapte", "Demonstrație cu barista"],
      ["11:30", "Brunch", "În curtea din spate"],
    ],
    places: [["Cafeneaua Pragul", "Strada Horea 12, Cluj-Napoca"]],
    rsvp: [
      "Îți ținem un scaun?",
      "Scrie-ne dacă vii la degustare, la brunch sau la ambele.",
    ],
    dress: [
      "O dimineață în oraș",
      "Vino în hainele în care ai sta la povești până după prânz.",
      ["#244637", "#A96B40", "#D4C0A2", "#F6EEDB"],
    ],
    questions: [
      [
        "Aveți și cafea fără cofeină?",
        "Da, prăjitoria ne-a pregătit un lot pentru deschidere.",
      ],
      ["Pot veni cu bicicleta?", "Da, avem un rastel în curte, lângă poartă."],
    ],
  }),
  pescuit: examples({
    story: [
      "Liniștea de la ora șase",
      "În fiecare vară ne întrecem pe același mal. De data aceasta schimbăm regula de punctaj. Contează lungimea celor mai mari trei capturi, iar peștii se întorc în lac.",
      "Păstrăm la final doar fotografiile și poveștile.",
    ],
    countdown: "Până la răsăritul pe lac",
    scheduleTitle: "De la ponton la premiere",
    schedule: [
      ["06:00", "Ridicarea numerelor", "La pontonul mare"],
      ["06:30", "Tragerea la sorți", "Repartizarea standurilor"],
      ["07:00", "Începutul manșei", "Pe malul de est"],
      ["12:00", "Premierea", "La foișor"],
    ],
    places: [["Pontonul mare", "Aleea Lacului 2, Colibița"]],
    rsvp: [
      "Cine îți este partener?",
      "Trimite-ne numele celor doi participanți și un nume pentru echipă.",
    ],
    dress: [
      "Pe malul lacului",
      "O jachetă pentru dimineață, șapcă și încălțăminte potrivită pentru mal.",
      ["#25556B", "#B83B20", "#94AB93", "#DFE5D9"],
    ],
    questions: [
      [
        "Cum se validează o captură?",
        "Arbitrul de sector măsoară peștele și notează lungimea înainte de eliberare.",
      ],
      [
        "Putem veni ca spectatori?",
        "Da, foișorul și terasa de la ponton sunt deschise publicului.",
      ],
    ],
  }),
  ferma: examples({
    story: [
      "Cine a lăsat urmele?",
      "Dimineață am găsit trei feluri de urme în fața hambarului. Unele veneau dinspre coteț, altele duceau la mărul cel mare. Copiii primesc la intrare o hartă ca să le dea de cap.",
      "La ultima oprire ne așteaptă mielul Puf.",
    ],
    countdown: "Până deschidem poarta",
    scheduleTitle: "Pe urmele animalelor",
    schedule: [
      ["10:00", "Harta fermei", "La ușa hambarului"],
      ["10:30", "Turul animalelor", "Cu îngrijitorii fermei"],
      ["11:30", "Plantăm semințe", "În ghivece de luat acasă"],
      ["12:30", "Picnic în livadă", "Lângă mărul cel mare"],
    ],
    places: [["Ferma din livadă", "Strada Livezilor 8, Cristian, Sibiu"]],
    rsvp: [
      "Câte hărți pregătim?",
      "Spuneți-ne câți copii și câți adulți vin la tur și dacă rămâneți la picnic.",
    ],
    dress: [
      "De joacă afară",
      "Ghete sau cizme de cauciuc și haine care pot prinde puțin noroi.",
      ["#AB392A", "#DBA42E", "#80A246", "#FFF1D1"],
    ],
    questions: [
      [
        "Putem aduce mâncare animalelor?",
        "Vă rugăm să lăsați hrănirea în grija îngrijitorilor.",
      ],
      [
        "Ce luăm la picnic?",
        "Aduceți o pătură și gustările preferate. Noi pregătim suc de mere.",
      ],
    ],
  }),
  capsula: examples({
    story: [
      "Un cer care încape în oraș",
      "Timp de un an am văzut pe interiorul cupolei doar lumina lămpilor de lucru. La prima probă, când a apărut Calea Lactee, am uitat să mai aprindem luminile la final.",
      "Păstrăm prima călătorie până la Saturn pentru seara deschiderii.",
    ],
    countdown: "Până la prima orbită",
    scheduleTitle: "De la Pământ la Saturn",
    schedule: [
      ["17:30", "Turul sălii", "Descoperim proiectorul"],
      ["18:00", "Cerul din această seară", "Recunoaștem constelațiile"],
      ["18:30", "Inelele lui Saturn", "Proiecție panoramică"],
      ["19:00", "Întrebări pentru astronom", "În foaier"],
    ],
    places: [["Planetariul din parc", "Aleea Observatorului 8, Galați"]],
    rsvp: [
      "Câte locuri rezervăm?",
      "Spune-ne câți veniți și dacă preferați locuri lângă culoar.",
    ],
    dress: [
      "Sub cerul de seară",
      "Haine comode și un pulover subțire pentru sala de proiecție.",
      ["#34204A", "#BF8BCA", "#FFAE72", "#EDE4F0"],
    ],
    questions: [
      [
        "Cât durează proiecția?",
        "O oră, cu o scurtă pauză între cele două părți.",
      ],
      [
        "Pot face fotografii?",
        "Da, în timpul turului. La proiecție stingem toate ecranele.",
      ],
    ],
  }),
  pictura: examples({
    story: [
      "Ce culoare are apa?",
      "La ora nouă, lacul e albastru. Spre prânz se vede în el tot verdele de pe mal. Vom picta același golf de două ori, pe două foi din același bloc.",
      "Păstrați un colț de hârtie alb pentru sclipirile de pe apă.",
    ],
    countdown: "Până deschidem paleta",
    scheduleTitle: "Două schițe într-o dimineață",
    schedule: [
      ["09:00", "Alegem unghiul", "La ponton"],
      ["09:30", "Prima acuarelă", "Umbrele dimineții"],
      ["11:00", "A doua privire", "Reflexii și lumină"],
      ["12:30", "Galeria de pe mal", "Întindem lucrările la uscat"],
    ],
    places: [["Pontonul de lemn", "Aleea Lacului 5, Snagov"]],
    rsvp: [
      "Îți aducem culori?",
      "Scrie-ne dacă ai propria trusă sau vrei să îți pregătim una.",
    ],
    dress: [
      "De pictat afară",
      "Haine pe care nu te superi dacă rămân câțiva stropi de albastru.",
      ["#3658A7", "#E58EAF", "#CFAD65", "#F9F5ED"],
    ],
    questions: [
      [
        "Pot veni dacă n-am mai pictat?",
        "Da, începem cu o demonstrație de amestecare a culorilor.",
      ],
      [
        "Ce facem dacă plouă?",
        "Pictăm de pe veranda acoperită, cu vedere spre același golf.",
      ],
    ],
  }),
  motocicleta: examples({
    story: [
      "Primul drum după restaurare",
      "Am petrecut iarna căutând o oglindă rotundă și un far ca în fotografia din 1974. Le-am găsit pe amândouă. Acum scoatem motocicletele la prima întâlnire a sezonului.",
      "Aduceți o fotografie de dinaintea restaurării pentru panoul din garaj.",
    ],
    countdown: "Până pornim motoarele",
    scheduleTitle: "Din garaj până la belvedere",
    schedule: [
      ["09:00", "Cafea în garaj", "Prezentarea motocicletelor"],
      ["10:00", "Plecarea", "Spre drumul de munte"],
      ["11:00", "Oprire la belvedere", "Fotografia de grup"],
      ["13:00", "Întoarcerea", "Prânz în curtea garajului"],
    ],
    places: [
      ["Garajul vechi", "Strada Atelierelor 9, Brașov"],
      ["Belvedere", "Drumul Poienii, Brașov"],
    ],
    rsvp: [
      "Cu ce vii?",
      "Dacă aduci o motocicletă, scrie-ne modelul și anul pentru cartonașul de prezentare.",
    ],
    dress: [
      "Pentru drum și garaj",
      "Echipamentul de drum pentru tură și o jachetă pentru masa în curte.",
      ["#141414", "#454545", "#A6A6A6", "#F5F2EA"],
    ],
    questions: [
      [
        "Pot veni doar să văd motocicletele?",
        "Da, garajul este deschis vizitatorilor de la ora 9.",
      ],
      [
        "Unde lăsăm fotografiile?",
        "La intrare, pe masa de lângă panoul cu restaurări.",
      ],
    ],
  }),
  sushi: examples({
    story: [
      "Două locuri la aceeași masă",
      "Unul întinde orezul, celălalt alege umplutura. La al doilea rulou schimbați rolurile. La final, fiecare pereche își prezintă platoul și îi dă un nume.",
      "Vino cu persoana cu care împarți de obicei ultima bucată.",
    ],
    countdown: "Până întindem rogojinile",
    scheduleTitle: "De la orez la platou",
    schedule: [
      ["17:00", "Ceai de bun venit", "La bar"],
      ["17:20", "Demonstrația bucătarului", "La masa centrală"],
      ["18:00", "Lucrăm în perechi", "Maki și nigiri"],
      ["19:00", "Degustarea", "Prezentăm platourile"],
    ],
    places: [["Studioul de gătit", "Strada Grădinarilor 14, București"]],
    rsvp: [
      "Cu cine faci pereche?",
      "Scrie-ne ambele nume și ce alergii sau preferințe alimentare să discutăm înainte de atelier.",
    ],
    dress: [
      "La masa de lucru",
      "Haine comode, cu mâneci ușor de suflecat. Noi pregătim șorțurile.",
      ["#B72B20", "#20201D", "#F9EBCB", "#477A58"],
    ],
    questions: [
      [
        "Există și o variantă vegetariană?",
        "Da, menționează la confirmare dacă preferați un platou cu legume.",
      ],
      [
        "Avem nevoie de ustensile?",
        "Toate materialele pentru atelier sunt la studio.",
      ],
    ],
  }),
  croaziera: examples({
    story: [
      "De data asta, eu vă invit la bord",
      "La zece ani stăteam pe faleză și număram vapoarele. La șaizeci, am închiriat unul pentru o seară. Am cerut să trecem și prin dreptul băncii de unde le priveam.",
      "Mi-ar plăcea să vă am alături când se aprind luminile orașului.",
    ],
    countdown: "Până ridicăm ancora",
    scheduleTitle: "Din port și înapoi",
    schedule: [
      ["17:30", "Îmbarcarea", "La pontonul central"],
      ["18:00", "Plecarea", "Un toast pe punte"],
      ["19:00", "Cina la apus", "În salonul vaporului"],
      ["20:30", "Tortul", "Lângă timonă"],
      ["22:00", "Revenirea în port", "La același ponton"],
    ],
    places: [["Pontonul central", "Faleza Dunării, Brăila"]],
    rsvp: [
      "Pe cine trec pe lista de bord?",
      "Scrie-mi numele tuturor celor care vin și dacă preferați o masă lângă fereastră.",
    ],
    dress: [
      "Bleumarin și auriu",
      "Pantofi cu talpă joasă și un șal sau un sacou pentru seara pe punte.",
      ["#0B263F", "#D2A054", "#E5CDB1", "#FCF7E5"],
    ],
    questions: [
      [
        "Cât de devreme să ajungem?",
        "Vă aștept de la ora 17:30. Vaporul pleacă la ora 18.",
      ],
      [
        "Unde ne întâlnim dacă plouă?",
        "La același ponton. Ne așezăm direct în salonul acoperit.",
      ],
    ],
  }),
} satisfies Record<Onda, ReturnType<typeof examples>>;
