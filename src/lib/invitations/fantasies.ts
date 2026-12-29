import { examples } from "./programme";

export const fantasies = {
  far: {
    event: "wedding",
    name: "În raza farului",
    description: "Nuntă la malul mării · Far, stânci și velier",
    action: "Aprinde farul",
    names: "Mara & Paul",
    eyebrow: "Cununie la țărm",
    button: "Vin la nuntă",
    agenda: "O zi în port",
    accent: "#174E73",
    background: "#081C30",
    surface: "#F7F3E7",
    text: "#102E46",
    foil: "#AE6436",
  },
  corset: {
    event: "wedding",
    name: "Dantelă de Paris",
    description: "Nuntă pariziană · Corset din dantelă și fundă de satin",
    action: "Desfă panglica",
    names: "Eva & Marc",
    eyebrow: "O nuntă la Paris",
    button: "Voi fi acolo",
    agenda: "Programul nunții",
    accent: "#893E53",
    background: "#D2AAA3",
    surface: "#FFF5F0",
    text: "#522937",
    foil: "#A36457",
  },
  kintsugi: {
    event: "anniversary",
    name: "Kintsugi",
    description: "Aniversarea căsătoriei · Porțelan reparat cu aur",
    action: "Urmărește firul de aur",
    names: "Lia & Mihai",
    eyebrow: "25 de ani împreună",
    button: "Sărbătorim împreună",
    agenda: "Momentele serii",
    accent: "#E7C479",
    background: "#080F18",
    surface: "#101B2A",
    text: "#F6ECD7",
    foil: "#E5B86B",
  },
  barza: {
    event: "baptism",
    name: "Poșta berzei",
    description: "Botez · Barză, cuibușor și curcubeu în acuarelă",
    action: "Descoperă vestea",
    names: "Sofia",
    eyebrow: "Vă invităm la botez",
    button: "Venim cu drag",
    agenda: "Vezi programul",
    accent: "#246058",
    background: "#C8E0D4",
    surface: "#FFF9E8",
    text: "#214B45",
    foil: "#BD6042",
  },
  magie: {
    event: "birthday",
    name: "Abracadabra",
    description: "Aniversare pentru copii · Iepuraș, joben și baghetă magică",
    action: "Spune abracadabra",
    names: "Ema, 7 ani",
    eyebrow: "Spectacol aniversar",
    button: "Vin la spectacol",
    agenda: "Numerele de magie",
    accent: "#FFD980",
    background: "#170730",
    surface: "#260F45",
    text: "#FFF5E2",
    foil: "#FAC355",
  },
  gol: {
    event: "other",
    name: "Sub reflectoare",
    description: "Turneu de fotbal pentru copii · Stadion și minge în plasă",
    action: "Șutează la poartă",
    names: "Cupa Junior",
    eyebrow: "Finala de fotbal",
    button: "Vin la meci",
    agenda: "Vezi meciurile",
    accent: "#CBFF5E",
    background: "#031F18",
    surface: "#092E14",
    text: "#F4FFF7",
    foil: "#B2EC73",
  },
  plan: {
    event: "conference",
    name: "Orașul de mâine",
    description: "Conferință de arhitectură · Plan și machetă din hârtie",
    action: "Ridică orașul",
    names: "Formă",
    eyebrow: "Forum de arhitectură",
    button: "Rezervă un loc",
    agenda: "Vezi sesiunile",
    accent: "#133A97",
    background: "#031D61",
    surface: "#F3F1EF",
    text: "#122B61",
    foil: "#1B51A5",
  },
  brunch: {
    event: "private_party",
    name: "Inimi de cafea",
    description: "Brunch în grădină · Cappuccino, carouri roz și căpșuni",
    action: "Ia o gură de cafea",
    names: "Brunch",
    eyebrow: "Duminică în grădină",
    button: "Păstrează-mi locul",
    agenda: "Ce avem în meniu",
    accent: "#96372F",
    background: "#CF8A74",
    surface: "#FFF6E0",
    text: "#50261F",
    foil: "#B74238",
  },
  dovleac: {
    event: "private_party",
    name: "Conacul de hârtie",
    description: "Halloween · Dovleac, lilieci și conac decupat",
    action: "Trezește conacul",
    names: "Bal la conac",
    eyebrow: "Noaptea de Halloween",
    button: "Intru în poveste",
    agenda: "Planul nopții",
    accent: "#FFAC44",
    background: "#080E21",
    surface: "#0D1631",
    text: "#FFF3DA",
    foil: "#F39B47",
  },
  paun: {
    event: "fundraiser",
    name: "Pene de smarald",
    description: "Gală caritabilă · Păun, email și filigran de aur",
    action: "Desfă evantaiul de pene",
    names: "Arta de a dărui",
    eyebrow: "Gală pentru burse de artă",
    button: "Rezervă un loc",
    agenda: "Programul galei",
    accent: "#F9DB92",
    background: "#042421",
    surface: "#06362F",
    text: "#FFF3D9",
    foil: "#D9BE75",
  },
} as const;
type Fantasy = keyof typeof fantasies;
export function isFantasy(id: string): id is Fantasy {
  return Object.hasOwn(fantasies, id);
}

export const fantasyCopy = {
  far: examples({
    story: [
      "O lumină pe faleză",
      "Într-o seară cu ceață am urmat lumina farului până la capătul digului. Am ratat ultima barcă și am prins primul răsărit împreună.",
      "Pe dig am spus da. La mal vrem să vă avem pe toți.",
    ],
    countdown: "Până la întâlnirea pe dig",
    scheduleTitle: "Din port pe faleză",
    schedule: [
      ["16:00", "Întâlnire la far", "Limonadă și pălării de paie"],
      ["16:30", "Cununia", "Pe ponton, lângă velier"],
      ["18:00", "Cina la mal", "Terasa de pe faleză"],
      ["20:00", "Primul dans", "Sub ghirlandele din curte"],
    ],
    places: [
      ["Farul vechi", "Portul turistic, Mangalia"],
      ["Casa de pe faleză", "Faleza Mangalia, Constanța"],
    ],
    rsvp: [
      "Vă vedem la mal?",
      "Spuneți-ne câți veniți la ceremonie și dacă aveți nevoie de transport până la terasă.",
    ],
    dress: [
      "In și albastru marin",
      "Alegeți ținute lejere și pantofi comozi pentru ponton. Seara, briza cere un șal.",
      ["#133A56", "#346583", "#76A2AF", "#D0AF7B", "#E0D4BD"],
    ],
    questions: [
      [
        "Unde ne vedem dacă bate vântul?",
        "Mutăm ceremonia pe veranda acoperită a restaurantului.",
      ],
      [
        "Se poate merge pe jos până la cină?",
        "Da, facem o plimbare de zece minute de-a lungul falezei.",
      ],
    ],
  }),
  corset: examples({
    story: [
      "Un fir de mătase",
      "În tivul rochiei e cusută o bucățică din voalul bunicii. Tot ea ne-a desenat pe o hartă drumul dintre primărie și grădina în care vom dansa.",
      "Vă așteptăm la capătul străduței cu trandafiri.",
    ],
    countdown: "Până la cununia civilă",
    scheduleTitle: "De la primărie la bal",
    schedule: [
      ["15:00", "Cununia civilă", "Sala de ceremonii"],
      [
        "16:00",
        "Plimbare în doi, trei sau mai mulți",
        "Fotografii pe străduțele din cartier",
      ],
      ["18:00", "Aperitiv", "În grădina interioară"],
      ["19:30", "Cină și vals", "În salonul oglinzilor"],
    ],
    places: [
      ["Primăria arondismentului 5", "Place du Panthéon, Paris"],
      ["Salonul cu trandafiri", "Rue des Écoles, Paris"],
    ],
    rsvp: [
      "Veniți la Paris?",
      "Scrieți-ne data sosirii și dacă vreți să stați la același hotel cu familia.",
    ],
    dress: [
      "Eleganță de seară",
      "Mătase, catifea și tonuri de trandafir. Lăsăm albul pentru mireasă.",
      ["#602138", "#903E53", "#CD8E93", "#E4C0B4", "#AB8C6D"],
    ],
    questions: [
      ["Ce oră apare pe invitație?", "Toate orele sunt cele locale din Paris."],
      [
        "Unde lăsăm bagajele?",
        "Le puteți lăsa la recepția salonului înainte de ceremonie.",
      ],
    ],
  }),
  kintsugi: examples({
    story: [
      "Vasul albastru",
      "Primul lucru cumpărat pentru casa noastră a fost un bol albastru. A trecut cu bine prin trei mutări. La a patra s-a spart, iar noi am învățat să-l reparăm cu aur.",
      "În seara aniversării, bolul se întoarce în mijlocul mesei.",
    ],
    countdown: "Până la aniversare",
    scheduleTitle: "Un sfert de veac",
    schedule: [
      ["17:00", "Ceai de bun venit", "În curtea atelierului"],
      ["17:45", "Jurăminte după 25 de ani", "Sub arțarul din grădină"],
      ["18:30", "Fotografii din albume", "Proiecție cu povești de familie"],
      ["19:00", "Cină aniversară", "La masa lungă din atelier"],
    ],
    places: [["Atelierul de ceramică", "Strada Turnului, Sibiu"]],
    rsvp: [
      "Punem un loc în plus?",
      "Confirmați câți veniți și spuneți-ne dacă aduceți o fotografie pentru proiecție.",
    ],
    dress: [
      "Indigo și aur",
      "Un accesoriu auriu sau o haină în tonuri de cerneală va lega fotografiile serii.",
      ["#15213A", "#2F4668", "#6B7F8F", "#B69051", "#F0D396"],
    ],
    questions: [
      [
        "Ce fotografie alegem?",
        "Una în care suntem împreună. Adu-o în original și o scanăm pe loc.",
      ],
      [
        "Ce vă doriți cadou?",
        "O amintire scrisă de mână pentru albumul pe care îl începem în seara aceasta.",
      ],
    ],
  }),
  barza: examples({
    story: [
      "O veste de pus în ramă",
      "În dimineața în care am venit acasă cu fetița noastră, am găsit în cutia poștală o scrisoare de la bunici. Așa a început colecția ei de povești.",
      "Vom păstra pentru ea și urările din ziua botezului.",
    ],
    countdown: "Până în ziua botezului",
    scheduleTitle: "Mica noastră sărbătoare",
    schedule: [
      ["11:30", "Slujba de botez", "La biserica din parc"],
      ["12:30", "Fotografii cu nașii", "Pe treptele bisericii"],
      ["13:30", "Prânz în familie", "În grădina de lângă râu"],
      ["15:30", "Tortul", "Lângă cutia cu scrisori"],
    ],
    places: [
      ["Biserica din parc", "Parcul Central, Cluj-Napoca"],
      ["Grădina de pe Someș", "Splaiul Independenței, Cluj-Napoca"],
    ],
    rsvp: [
      "Câți veniți la prânz?",
      "Ne ajută să știm câte scaune înalte și câte porții pentru copii să pregătim.",
    ],
    dress: [
      "Culori de acuarelă",
      "Verde mentă, piersică și galben pal pentru o după-amiază în grădină.",
      ["#437971", "#A6D3BE", "#F7CC86", "#F4B498", "#B6664F"],
    ],
    questions: [
      [
        "Este loc pentru cărucioare?",
        "Da, accesul dinspre râu are rampă, iar pe verandă am lăsat un loc pentru ele.",
      ],
      [
        "Unde lăsăm urările?",
        "Lângă tort veți găsi o cutie poștală, cartonașe și creioane.",
      ],
    ],
  }),
  magie: examples({
    story: [
      "Cine se ascunde în joben?",
      "Am repetat toată săptămâna un truc cu o panglică roșie. Ieri, în loc de panglică, din joben au ieșit două urechi.",
      "Am nevoie de ajutoare care știu să păstreze un secret.",
    ],
    countdown: "Până începe spectacolul",
    scheduleTitle: "Pe scena cea mică",
    schedule: [
      ["14:00", "Școala de magie", "Fiecare își face propria baghetă"],
      ["14:45", "Marele număr", "Surpriza din joben"],
      ["15:30", "Trucuri în perechi", "Învățăm un truc cu cărți"],
      ["16:00", "Tortul cu stele", "Lumânări și fotografii"],
    ],
    places: [["Teatrul de buzunar", "Strada Michael Weiss, Brașov"]],
    rsvp: [
      "Îți păstrăm un loc în față?",
      "Spune-ne numele copiilor, câți adulți rămân și dacă există alergii alimentare.",
    ],
    dress: [
      "Steluțe și paiete",
      "O fundă colorată, o pelerină sau un detaliu strălucitor e de ajuns.",
      ["#321954", "#794299", "#EC475A", "#FFBF48", "#EFDFA7"],
    ],
    questions: [
      [
        "Avem nevoie de recuzită?",
        "Nu, pregătim noi toate materialele pentru atelier.",
      ],
      [
        "Când se încheie petrecerea?",
        "La 16:30, după ce fiecare copil își primește diploma de magician.",
      ],
    ],
  }),
  gol: examples({
    story: [
      "Cupa își caută echipa",
      "În martie alergam printre jaloane pe un teren încă ud. Acum avem patru echipe, o tribună întreagă de părinți și o cupă care își caută locul.",
      "Aplaudăm fiecare echipă, indiferent de scor.",
    ],
    countdown: "Până la deschiderea porților",
    scheduleTitle: "Programul turneului",
    schedule: [
      ["09:00", "Acces pe stadion", "Antrenorii preiau echipele la intrare"],
      ["09:30", "Semifinalele", "Pe terenurile 1 și 2"],
      ["10:45", "Finala mică", "Terenul central"],
      ["11:30", "Finala mare", "Terenul central"],
      ["12:30", "Festivitatea de premiere", "Pe gazon, la mijlocul terenului"],
    ],
    places: [["Baza sportivă", "Aleea Stadionului, Oradea"]],
    rsvp: [
      "Cine vine în tribună?",
      "Menționează echipa pe care o susții și câte locuri rezervăm în tribună.",
    ],
    dress: [
      "În culorile echipei",
      "Tricouri, fulare și șepci. Jucătorii își primesc echipamentul la vestiar.",
      ["#083D30", "#1A7B44", "#B7E947", "#F1F4D6", "#2553B9"],
    ],
    questions: [
      [
        "Unde se întâlnesc jucătorii?",
        "La intrarea laterală, unde îi așteaptă antrenorii la ora 09:00.",
      ],
      [
        "Se poate intra în timpul meciurilor?",
        "Da, accesul în tribună rămâne deschis până la premiere.",
      ],
    ],
  }),
  plan: examples({
    story: [
      "Un cartier la scară",
      "Am plecat de la o întrebare simplă. Ce ai schimba dacă ai putea muta o clădire de pe strada ta? Timp de o zi, arhitecți și locuitori lucrează pe aceeași machetă.",
      "Adu o fotografie cu locul în care ai începe.",
    ],
    countdown: "Până la deschiderea forumului",
    scheduleTitle: "Agenda forumului",
    schedule: [
      ["09:30", "Înregistrare", "Cafea în foaier"],
      ["10:00", "Orașul la pas", "Dialog cu arhitecții invitați"],
      ["11:30", "Atelier de machete", "Grupuri de lucru pe cartiere"],
      ["14:00", "Turul propunerilor", "Prezentări și întrebări"],
      ["16:00", "Expoziție deschisă", "În curtea facultății"],
    ],
    places: [["Aula de arhitectură", "Strada Academiei, București"]],
    rsvp: [
      "Lucrezi cu noi la machetă?",
      "Spune-ne ce cartier te interesează și dacă participi și la atelier.",
    ],
    dress: [
      "Pentru o zi de lucru",
      "Haine comode pentru atelier și încălțăminte potrivită pentru turul expoziției.",
      ["#0B2467", "#1857AC", "#669CD4", "#E0FF55", "#ECF4FF"],
    ],
    questions: [
      [
        "Pot veni fără experiență în arhitectură?",
        "Da. Fiecare grup are un arhitect care explică lucrul la scară.",
      ],
      [
        "Ce materiale aduc?",
        "Doar o fotografie, pe telefon sau pe hârtie. Vei găsi toate materialele pe masa de lucru.",
      ],
    ],
  }),
  brunch: examples({
    story: [
      "O masă fără grabă",
      "Anul trecut am pus două mese pe iarbă și am stat la cafea până seara. Anul acesta am mai împrumutat una de la vecini.",
      "Vino cu poftă de povești. De croissante ne ocupăm noi.",
    ],
    countdown: "Până la prima cafea",
    scheduleTitle: "Din bucătărie",
    schedule: [
      ["10:00", "Cafeaua casei", "Cappuccino sau cafea la filtru"],
      ["10:30", "Coșul cu bunătăți", "Croissante calde, unt și dulceață"],
      ["11:30", "Tigaia mare", "Ouă cu verdețuri și pâine prăjită"],
      ["12:30", "Desert la umbră", "Tartă cu cremă și căpșuni"],
    ],
    places: [["Curtea cafenelei", "Strada Polonă, București"]],
    rsvp: [
      "Ce îți punem în ceașcă?",
      "Confirmă câți veniți și scrie-ne dacă preferi lapte vegetal sau cafea fără cofeină.",
    ],
    dress: [
      "Duminică în carouri",
      "Poartă ce îți place. Noi am scos fețele de masă cu pătrățele roz.",
      ["#91372C", "#DC7357", "#F3C1AE", "#F5D385", "#789165"],
    ],
    questions: [
      [
        "Pot veni mai târziu?",
        "Sigur. Ținem cafeaua caldă, dar spune-ne să punem un croissant deoparte.",
      ],
      [
        "Avem și opțiuni vegane?",
        "Da, menționează preferința în răspuns ca să pregătim un platou separat.",
      ],
    ],
  }),
  dovleac: examples({
    story: [
      "Cheia de la mansardă",
      "În fiecare octombrie apare o cheie pe treptele conacului. Anul acesta, lângă ea am găsit o hartă cu patru camere și un mesaj ascuns sub ceară.",
      "Vino costumat. Nici gazdele nu își vor spune numele până la miezul nopții.",
    ],
    countdown: "Până se deschid porțile",
    scheduleTitle: "După lăsarea întunericului",
    schedule: [
      ["19:00", "Intrarea în conac", "Ridică primul indiciu de la poartă"],
      ["20:00", "Cele patru camere", "Joc de mister în echipe"],
      ["21:30", "Parada costumelor", "Votăm în sala de bal"],
      ["23:45", "Ultimul indiciu", "Deschidem împreună mansarda"],
    ],
    places: [["Conacul de pe deal", "Strada Castelului, Brașov"]],
    rsvp: [
      "Pe cine trecem pe listă?",
      "Spune-ne câți veniți și alege un nume de echipă pentru jocul de mister.",
    ],
    dress: [
      "Costume de poveste",
      "Alege un personaj inventat și un accesoriu care poate ascunde un indiciu.",
      ["#10182B", "#66326C", "#A04420", "#EF7C2C", "#F1BB4B"],
    ],
    questions: [
      [
        "Pot veni fără costum?",
        "Da, la garderobă găsești pelerine și pălării de împrumut.",
      ],
      [
        "Pot sări peste joc?",
        "Sigur. În biblioteca de la parter servim cidru cald pe tot parcursul serii.",
      ],
    ],
  }),
  paun: examples({
    story: [
      "Primul șevalet",
      "O cutie cu pensule, câteva pânze și un loc la atelier pot fi începutul unei cariere. În seara galei, tinerii artiști își prezintă lucrările alături de mentorii lor.",
      "Fiecare lucrare adjudecată susține bursele de studiu.",
    ],
    countdown: "Până la vernisaj",
    scheduleTitle: "Seara în galerie",
    schedule: [
      ["18:00", "Vernisaj", "Tur ghidat de artiști"],
      ["19:00", "Întâlnire cu mentorii", "Prezentarea burselor"],
      ["19:30", "Licitație de artă", "În salonul de smarald"],
      ["20:30", "Cină de gală", "Recital de harpă și cină"],
    ],
    places: [["Palatul artelor", "Piața Unirii, Timișoara"]],
    rsvp: [
      "Veți fi alături de noi?",
      "Confirmați numărul de locuri la cină și dacă doriți un catalog al lucrărilor.",
    ],
    dress: [
      "Smarald și safir",
      "Ținută de gală, cu un detaliu inspirat de culorile penelor de păun.",
      ["#033D30", "#007F74", "#153682", "#BD9B53", "#F6DE99"],
    ],
    questions: [
      [
        "Participarea la licitație este obligatorie?",
        "Nu. Puteți vizita expoziția și rămâne la cină fără să licitați.",
      ],
      [
        "Cum obțin un număr de licitație?",
        "La recepția galei veți găsi masa de înscrieri și catalogul lucrărilor.",
      ],
    ],
  }),
} satisfies Record<Fantasy, ReturnType<typeof examples>>;
