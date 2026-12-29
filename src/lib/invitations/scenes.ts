import { collection, collectionCopy } from "./collection";

export const scenes = {
  herbar: {
    event: "wedding",
    name: "Herbar de seară",
    description: "Nuntă · Plic de catifea și sigiliu de ceară",
    action: "Atinge sigiliul",
    names: "Ana & Vlad",
    eyebrow: "Ne căsătorim",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#4A1014",
    background: "#210609",
    surface: "#F9ECD9",
    text: "#420F13",
    foil: "#976225",
  },
  prisma: {
    event: "corporate",
    name: "Prismă",
    description: "Corporate · Ecuson din sticlă și lumină",
    action: "Ridică ecusonul",
    names: "NORD Summit 2027",
    eyebrow: "București",
    button: "Confirmă participarea",
    agenda: "Vezi agenda",
    accent: "#0737FF",
    background: "#070810",
    surface: "#10121C",
    text: "#FFFFFF",
    foil: "#8AAAFF",
  },
  luna: {
    event: "baptism",
    name: "Până la lună",
    description: "Botez · Carte ilustrată cu balon și iepuraș",
    action: "Deschide cartea",
    names: "Luca",
    eyebrow: "Botezul lui",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#103D42",
    background: "#AFCDCF",
    surface: "#FFF2E2",
    text: "#103D42",
    foil: "#AB6B26",
  },
  confetti: {
    event: "birthday",
    name: "Cireașa de pe tort",
    description: "Zi de naștere · Cadou cu fundă de satin",
    action: "Desfă cadoul",
    names: "Mara, 30",
    eyebrow: "E ziua mea",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#92112C",
    background: "#F9BAC6",
    surface: "#FFF0F1",
    text: "#6A0A22",
    foil: "#B21B39",
  },
  orbita: {
    event: "conference",
    name: "Orbită",
    description: "Conferință · Sculptură cinetică",
    action: "Pune în mișcare",
    names: "FORMA 27",
    eyebrow: "Design și tehnologie",
    button: "Confirmă participarea",
    agenda: "Vezi agenda",
    accent: "#B32B00",
    background: "#D7D2CE",
    surface: "#F6F4F2",
    text: "#201E1E",
    foil: "#B32B00",
  },
  timp: {
    event: "anniversary",
    name: "Timp în doi",
    description: "Aniversare · Ceas cu medalion astral",
    action: "Deschide ceasul",
    names: "Elena & Dan",
    eyebrow: "25 de ani împreună",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#F6CE87",
    background: "#080E1D",
    surface: "#101828",
    text: "#FFF0CF",
    foil: "#EAC07E",
  },
  vinil: {
    event: "private_party",
    name: "Fața B",
    description: "Petrecere privată · Vinil și glob disco",
    action: "Învârte discul",
    names: "Disco Club",
    eyebrow: "Doar între prieteni",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#FF87CF",
    background: "#26051D",
    surface: "#310D2A",
    text: "#FFE3F5",
    foil: "#FFA2D5",
  },
  solar: {
    event: "festival",
    name: "Solar",
    description: "Festival · Răsărit peste munți",
    action: "Ridică soarele",
    names: "Solstițiu",
    eyebrow: "Festival în aer liber",
    button: "Confirmă participarea",
    agenda: "Vezi programul",
    accent: "#1B1E59",
    background: "#F3963D",
    surface: "#FFE394",
    text: "#13194C",
    foil: "#C34017",
  },
  catifea: {
    event: "fundraiser",
    name: "Cortina de aur",
    description: "Gală caritabilă · Cortină și candelabru",
    action: "Ridică cortina",
    names: "Gala Luminii",
    eyebrow: "Seară caritabilă",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#F5D297",
    background: "#021811",
    surface: "#09271D",
    text: "#FFF0CF",
    foil: "#D9B775",
  },
  zbor: {
    event: "other",
    name: "Zbor de hârtie",
    description: "Absolvire și alte ocazii · Avion de hârtie",
    action: "Lansează avionul",
    names: "Promoția 2027",
    eyebrow: "Pe drumul nostru",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#155580",
    background: "#9CDAF4",
    surface: "#FFF9EE",
    text: "#0E405E",
    foil: "#205B87",
  },
  ...collection,
} as const;

export type Scene = keyof typeof scenes;
export function isScene(id: unknown): id is Scene {
  return typeof id === "string" && Object.hasOwn(scenes, id);
}
export function sceneImage(id: Scene, frame: 0 | 1 | 2 | 3 | "preview") {
  return `url("/invitation-art/${id}-${frame}.webp")`;
}

export function sceneHue(value: unknown) {
  return typeof value === "number" && Number.isFinite(value)
    ? Math.max(-180, Math.min(180, value))
    : 0;
}

// These are only applied to untouched examples. Actual event details stay in the document.
export const sceneCopy = {
  ...collectionCopy,
  prisma: {
    dress_code: {
      colors: ["#19253D", "#374F7C", "#94A4BF", "#E5EBF6", "#292B33"],
      title: "Business casual",
      body: "Alege o ținută lejeră pentru discuțiile de la mese și întâlnirile din pauze.",
    },
    faq: {
      items: [
        {
          question: "Când ridic ecusonul?",
          answer:
            "Te așteptăm la înregistrare înainte de deschiderea conferinței.",
        },
      ],
    },
    rsvp: {
      title: "Ne vedem la conferință?",
      body: "Spune-ne dacă participi, ca să îți pregătim ecusonul.",
    },
    story: {
      title: "Despre întâlnire",
      body: "Cum transformăm o idee într-un proiect pe care oamenii îl folosesc? Ne întâlnim cu echipe care au parcurs deja acest drum.",
      quote: "Adu o întrebare pentru discuția de la final.",
    },
    countdown: { title: "Până la deschidere" },
    schedule: {
      title: "Agenda zilei",
      items: [
        {
          time: "09:00",
          title: "Înregistrare",
          detail: "Cafea de bun venit și preluarea ecusonului",
        },
        {
          time: "10:00",
          title: "Deschiderea conferinței",
          detail: "Scena principală",
        },
        {
          time: "11:30",
          title: "Mese rotunde",
          detail: "Discuții cu invitații",
        },
      ],
    },
    locations: {
      items: [
        { name: "Conferința", address: "Hala Laminor, București", url: "" },
      ],
    },
  },
  luna: {
    dress_code: {
      colors: ["#ADC9CC", "#D6E1CC", "#FFF0D7", "#F6C8A6", "#E8BCC4"],
      title: "Nuanțe pastel",
      body: "Ne-ar plăcea să purtăm culori deschise în fotografia de familie.",
    },
    faq: {
      items: [
        {
          question: "Când facem fotografiile?",
          answer: "Imediat după botez, în curtea bisericii, înainte de prânz.",
        },
      ],
    },
    rsvp: {
      title: "Veniți la botez?",
      body: "Spuneți-ne cine vine la ceremonie și cine rămâne la prânzul în familie.",
    },
    locations: {
      items: [
        {
          name: "Biserica Sf. Nicolae",
          address: "Biserica Sf. Nicolae, Brașov",
          url: "",
        },
        {
          name: "Prânz în familie",
          address: "Conacul Ambient, Cristian",
          url: "",
        },
      ],
    },
    story: {
      title: "Primul capitol",
      body: "În familia noastră a început o poveste nouă. Ne-ar bucura să-i avem alături pe cei dragi la botez.",
      quote: "Abia așteptăm să ne revedem!",
    },
    countdown: { title: "Până în ziua botezului" },
    schedule: {
      items: [
        { time: "12:00", title: "Botezul", detail: "Biserica Sf. Nicolae" },
        { time: "13:00", title: "Fotografii", detail: "În curtea bisericii" },
        { time: "14:00", title: "Prânz în familie", detail: "Conacul Ambient" },
      ],
    },
  },
  herbar: {},
  confetti: {
    dress_code: {
      colors: ["#8E0924", "#D92640", "#F47787", "#FBB7C1", "#FCEADF"],
      title: "Un strop de roșu",
      body: "O fundă, un ruj sau o pereche de șosete în culoarea cireșelor sunt de ajuns.",
    },
    faq: {
      items: [
        {
          question: "Ce să aduc?",
          answer: "O amintire de povestit când ne strângem în jurul tortului.",
        },
      ],
    },
    rsvp: {
      title: "Suflăm împreună în lumânări?",
      body: "Dă-mi de veste dacă vii, ca să știu câte felii de tort să pregătesc.",
    },
    story: {
      title: "O seară cu cireșe",
      body: "Am ales tortul. Voi aduceți poveștile pe care le vom spune și la următoarea aniversare.",
      quote: "",
    },
    countdown: { title: "Până sting lumânările" },
    schedule: {
      title: "Program",
      items: [
        { time: "18:00", title: "Bun venit", detail: "" },
        { time: "19:00", title: "Cină cu prietenii", detail: "" },
        { time: "21:00", title: "Tortul și dansul", detail: "" },
      ],
    },
    locations: { items: [{ name: "Terasa Roz", address: "", url: "" }] },
  },
  orbita: {
    dress_code: {
      colors: ["#222222", "#766D63", "#D5D2CF", "#F6F4F2", "#C14616"],
      title: "Ținută de atelier",
      body: "Alege ceva comod pentru o zi între sala de conferințe și mesele de lucru.",
    },
    faq: {
      items: [
        {
          question: "Ce îmi trebuie la atelier?",
          answer: "Adu un carnet de schițe și ceva de scris.",
        },
      ],
    },
    rsvp: {
      title: "Participi la conferință?",
      body: "Confirmă participarea ca să putem organiza grupele de lucru.",
    },
    story: {
      title: "Ce urmează în design?",
      body: "O zi de discuții cu oamenii care proiectează orașe, obiecte și experiențe digitale.",
      quote: "",
    },
    countdown: { title: "Până la prima prezentare" },
    schedule: {
      title: "Agenda zilei",
      items: [
        { time: "09:00", title: "Acreditări", detail: "" },
        { time: "10:00", title: "Scena principală", detail: "" },
        { time: "14:00", title: "Ateliere și discuții", detail: "" },
      ],
    },
    locations: {
      items: [{ name: "Pavilionul Central", address: "", url: "" }],
    },
  },
  timp: {
    dress_code: {
      colors: ["#0D142A", "#454C63", "#A7B1C3", "#E0E4E8", "#D4AD71"],
      title: "Ținută de seară",
      body: "Un detaliu argintiu ar fi un omagiu frumos celor 25 de ani împreună.",
    },
    faq: {
      items: [
        {
          question: "Pot aduce fotografii de atunci?",
          answer:
            "Da, ne-ar face plăcere să le răsfoim împreună înainte de cină.",
        },
      ],
    },
    rsvp: {
      title: "Ne revedem la aniversare?",
      body: "Spuneți-ne dacă vă putem păstra un loc la masa noastră.",
    },
    story: {
      title: "Un sfert de secol",
      body: "Ne amintim prima zi ca și cum ar fi fost ieri. Vrem să refacem împreună una dintre fotografiile de atunci.",
      quote: "",
    },
    countdown: { title: "Până ne revedem" },
    schedule: {
      title: "Program",
      items: [
        { time: "17:00", title: "Primirea invitaților", detail: "" },
        { time: "18:00", title: "Fotografii și amintiri", detail: "" },
        { time: "19:30", title: "Cina aniversară", detail: "" },
      ],
    },
    locations: { items: [{ name: "Casa cu Tei", address: "", url: "" }] },
  },
  vinil: {
    dress_code: {
      colors: ["#281124", "#8A22C9", "#FF2881", "#FFA2D5", "#D7D0F4"],
      title: "Disco",
      body: "Paiete, culori tari și pantofi în care poți dansa toată noaptea.",
    },
    faq: {
      items: [
        {
          question: "Pot alege o piesă?",
          answer:
            "Da. Adu un disc și spune-ne ce piesă vrei să ascultăm în ultima oră.",
        },
      ],
    },
    rsvp: {
      title: "Te vedem pe ring?",
      body: "Dă-ne de veste dacă vii la petrecere.",
    },
    story: {
      title: "O noapte pe vinil",
      body: "Vino cu un disc preferat. Ultima oră de la pupitru e a prietenilor.",
      quote: "",
    },
    countdown: { title: "Până pornim muzica" },
    schedule: {
      title: "Program",
      items: [
        { time: "20:00", title: "Cocktail de bun venit", detail: "" },
        { time: "21:00", title: "Set pe vinil", detail: "" },
        { time: "23:00", title: "Alegerile prietenilor", detail: "" },
      ],
    },
    locations: { items: [{ name: "Clubul Violet", address: "", url: "" }] },
  },
  solar: {
    dress_code: {
      colors: ["#1B1E59", "#445B96", "#F9D365", "#FC892F", "#DB4523"],
      title: "Pentru o zi în aer liber",
      body: "Ia încălțăminte pentru iarbă și ceva călduros pentru concertele de după apus.",
    },
    faq: {
      items: [
        {
          question: "Cum îmi planific ziua?",
          answer:
            "Vino de la deschiderea porților dacă vrei să prinzi și atelierele de după-amiază.",
        },
      ],
    },
    rsvp: {
      title: "Vii la festival?",
      body: "Confirmă participarea ca să pregătim locurile pentru ateliere.",
    },
    story: {
      title: "În poiana dintre munți",
      body: "Ne întâlnim la liziera pădurii pentru muzică live, ateliere și un apus văzut de pe deal.",
      quote: "",
    },
    countdown: { title: "Până se deschid porțile" },
    schedule: {
      title: "Program",
      items: [
        { time: "14:00", title: "Deschiderea porților", detail: "" },
        { time: "16:00", title: "Ateliere în poiană", detail: "" },
        { time: "20:00", title: "Concerte pe scena mare", detail: "" },
      ],
    },
    locations: { items: [{ name: "Poiana Soarelui", address: "", url: "" }] },
  },
  catifea: {
    dress_code: {
      colors: ["#0C231A", "#17543C", "#B79051", "#F5D297", "#151514"],
      title: "Ținută de gală",
      body: "Costum sau rochie de seară, cu un accent auriu dacă îți place.",
    },
    faq: {
      items: [
        {
          question: "Când are loc licitația?",
          answer: "După recital, în a doua parte a serii.",
        },
      ],
    },
    rsvp: {
      title: "Ne vei fi alături la gală?",
      body: "Confirmă prezența pentru a ne ajuta să pregătim sala.",
    },
    story: {
      title: "Pentru bibliotecile din sate",
      body: "În această seară, artiștii invitați aduc pe scenă poveștile care le-au deschis apetitul pentru lectură.",
      quote: "",
    },
    countdown: { title: "Până se ridică cortina" },
    schedule: {
      title: "Program",
      items: [
        { time: "18:00", title: "Primirea invitaților", detail: "" },
        { time: "19:00", title: "Recital de gală", detail: "" },
        { time: "20:00", title: "Licitația caritabilă", detail: "" },
      ],
    },
    locations: { items: [{ name: "Teatrul Regal", address: "", url: "" }] },
  },
  zbor: {
    dress_code: {
      colors: ["#0A3E5A", "#407FA2", "#ABD3E3", "#F8E1A3", "#FFF9EE"],
      title: "Pentru fotografia de grup",
      body: "Alege o ținută festivă în care să te simți în largul tău la ceremonie.",
    },
    faq: {
      items: [
        {
          question: "Unde ne strângem înainte de ceremonie?",
          answer: "Ne întâlnim în curte și intrăm împreună în aulă.",
        },
      ],
    },
    rsvp: {
      title: "Vii la absolvire?",
      body: "Spune-ne dacă te putem include în fotografia de grup.",
    },
    story: {
      title: "Un nou început",
      body: "Înainte să plecăm pe drumuri diferite, ne adunăm pentru o ultimă fotografie de grup.",
      quote: "",
    },
    countdown: { title: "Până la întâlnire" },
    schedule: {
      title: "Program",
      items: [
        { time: "11:00", title: "Întâlnirea în curte", detail: "" },
        { time: "12:00", title: "Ceremonia", detail: "" },
        { time: "13:30", title: "Fotografia de grup", detail: "" },
      ],
    },
    locations: { items: [{ name: "Aula Mare", address: "", url: "" }] },
  },
} as const;

export const sceneIds = Object.keys(scenes) as Scene[];

export function hasSeparateBackdrop(id: Scene) {
  return id === "herbar" || id === "prisma" || id === "luna";
}
