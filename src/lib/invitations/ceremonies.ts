import { salon, salonCopy } from "./salon";
import { examples } from "./programme";

export const ceremonies = {
  domeniu: {
    event: "wedding",
    name: "Porțile domeniului",
    description: "Nuntă la palat · Gravură albastră pe fildeș",
    action: "Deschide porțile",
    names: "Alice & Victor",
    eyebrow: "Avem bucuria să vă invităm la nunta noastră",
    button: "Voi fi acolo",
    agenda: "Programul nunții",
    accent: "#224781",
    background: "#D2D5DD",
    surface: "#F7F3E9",
    text: "#173460",
    foil: "#43659B",
  },
  cala: {
    event: "wedding",
    name: "Cale de hârtie",
    description: "Nuntă minimalistă · Relief alb și foiță de aur",
    action: "Desfă petalele",
    names: "Mara & Luca",
    eyebrow: "Vă invităm la schimbul de jurăminte",
    button: "Vin la nuntă",
    agenda: "O după-amiază împreună",
    accent: "#604836",
    background: "#BFB3A5",
    surface: "#F4EEE6",
    text: "#433629",
    foil: "#937040",
  },
  voal: {
    event: "wedding",
    name: "Voal de film",
    description: "Cununie civilă · Fotografie pe film alb-negru",
    action: "Ridică voalul",
    names: "Eva & David",
    eyebrow: "Cununia noastră civilă",
    button: "Confirm prezența",
    agenda: "Ore și adrese",
    accent: "#F5F2ED",
    background: "#121212",
    surface: "#202020",
    text: "#F4F2EF",
    foil: "#D3CECA",
  },
  livada: {
    event: "wedding",
    name: "Sub măslini",
    description: "Nuntă în Toscana · Acuarelă pe hârtie de bumbac",
    action: "Intră în livadă",
    names: "Clara & Matei",
    eyebrow: "O nuntă în Toscana",
    button: "Vin la cină",
    agenda: "Ziua noastră",
    accent: "#78402A",
    background: "#CBA478",
    surface: "#F9ECD8",
    text: "#493420",
    foil: "#7C642F",
  },
  cununi: {
    event: "wedding",
    name: "Sfintele cununi",
    description: "Cununie religioasă · Aur bizantin și catifea vișinie",
    action: "Deschide invitația",
    names: "Ana & Ștefan",
    eyebrow: "Taina Sfintei Cununii",
    button: "Voi fi alături de voi",
    agenda: "Slujba și masa",
    accent: "#F8D794",
    background: "#20070B",
    surface: "#37090E",
    text: "#FFF2DA",
    foil: "#DEB268",
  },
  inger: {
    event: "baptism",
    name: "Aripi de fildeș",
    description: "Botez · Înger sculptat și lumină caldă",
    action: "Deschide aripile",
    names: "Elena",
    eyebrow: "Vă invităm la botezul fiicei noastre",
    button: "Venim cu drag",
    agenda: "Ziua botezului",
    accent: "#804C3C",
    background: "#D9C4B0",
    surface: "#F5E8D8",
    text: "#59392A",
    foil: "#976137",
  },
  cristelnita: {
    event: "baptism",
    name: "Apa botezului",
    description: "Botez · Cristelniță din argint și acuarelă bleu",
    action: "Atinge apa",
    names: "Andrei",
    eyebrow: "Sfântul Botez",
    button: "Vom fi acolo",
    agenda: "Slujba și prânzul",
    accent: "#225870",
    background: "#98C6CE",
    surface: "#E4F3F8",
    text: "#193F52",
    foil: "#49798A",
  },
  jubileu: {
    event: "anniversary",
    name: "Nunta de aur",
    description: "Aniversarea căsătoriei · Stejar gravat cu aur",
    action: "Deschide albumul",
    names: "Maria & Petru",
    eyebrow: "50 de ani de căsnicie",
    button: "Vin la aniversare",
    agenda: "Masa în familie",
    accent: "#EACE88",
    background: "#071D15",
    surface: "#0F2E23",
    text: "#FBF1D9",
    foil: "#D9B870",
  },
  premii: {
    event: "corporate",
    name: "Gala de excelență",
    description: "Gală de premiere · Cupru și lumină pe albastru petrol",
    action: "Intră în sală",
    names: "Excelență",
    eyebrow: "Gala anuală de premiere",
    button: "Confirm participarea",
    agenda: "Agenda galei",
    accent: "#F0B88F",
    background: "#06131B",
    surface: "#0A212B",
    text: "#F5EFEA",
    foil: "#E9AA7F",
  },
  recital: {
    event: "fundraiser",
    name: "Recital de binefacere",
    description: "Concert caritabil · Violoncel și gravură în sepia",
    action: "Deschide programul",
    names: "În duet",
    eyebrow: "Recital caritabil pentru burse de studiu",
    button: "Rezerv un loc",
    agenda: "Programul serii",
    accent: "#66311F",
    background: "#281615",
    surface: "#F9EBD6",
    text: "#482819",
    foil: "#945629",
  },
  ...salon,
} as const;
export type Ceremony = keyof typeof ceremonies;
export function isCeremony(id: string): id is Ceremony {
  return Object.hasOwn(ceremonies, id);
}

export const ceremonyCopy = {
  ...salonCopy,
  domeniu: examples({
    story: [
      "În grădina palatului",
      "Pe aleea de lângă lac am făcut una dintre primele noastre plimbări. Ne-a prins seara pe aceeași bancă, vorbind despre cum ar arăta o casă plină de prieteni.",
      "În septembrie, deschidem porțile pentru voi.",
    ],
    countdown: "Până la cununie",
    scheduleTitle: "De la grădină la salon",
    schedule: [
      ["16:00", "Primirea oaspeților", "La fântâna din curtea de onoare"],
      ["16:30", "Cununia civilă", "Sub teii din grădină"],
      ["18:00", "Fotografii de familie", "Pe treptele palatului"],
      ["19:00", "Cina și primul dans", "În Salonul Albastru"],
    ],
    places: [
      ["Grădina palatului", "Domeniul Știrbey, Buftea"],
      ["Salonul Albastru", "Strada Știrbey Vodă, Buftea"],
    ],
    rsvp: [
      "Vă așteptăm la palat",
      "Spuneți-ne câte locuri să pregătim și dacă doriți să veniți cu autocarul din București.",
    ],
    dress: [
      "Ținută de seară",
      "Costum închis sau rochie de seară. Pentru plimbarea pe aleile cu pietriș vă recomandăm pantofi comozi.",
      ["#173460", "#557DB3", "#C4D7E8", "#CAB598", "#F1E5D4"],
    ],
    questions: [
      [
        "De unde pleacă autocarul?",
        "De la Piața Victoriei la ora 15:00. Vă trimitem punctul de întâlnire după confirmare.",
      ],
      ["Dacă plouă?", "Vom ține ceremonia în galerie, cu vedere spre grădină."],
    ],
  }),
  cala: examples({
    story: [
      "Rânduri pentru voi",
      "Ne-am dorit o masă lungă la care să încapă toți cei cu care am împărțit până acum duminicile. Înainte de cină ne vom citi jurămintele în curtea casei.",
      "Vă invităm să ne fiți martori.",
    ],
    countdown: "Până la jurăminte",
    scheduleTitle: "În lumina după-amiezii",
    schedule: [
      ["15:30", "Bun venit", "Pe terasa casei"],
      ["16:00", "Jurămintele", "În curtea interioară"],
      ["17:00", "Un pahar împreună", "La umbra magnoliei"],
      ["18:30", "Cina", "La masa din salon"],
    ],
    places: [["Casa cu magnolie", "Strada Polonă, București"]],
    rsvp: [
      "Vă păstrăm un loc?",
      "Vă rugăm să ne lăsați numele celor care vin și eventualele preferințe pentru meniu.",
    ],
    dress: [
      "Tonuri naturale",
      "In, mătase sau lână fină în tonuri de nisip, piatră și cafea.",
      ["#503B31", "#8C7364", "#B49F89", "#DACCBF", "#EDE3D7"],
    ],
    questions: [
      [
        "Aducem flori?",
        "Ne-ar bucura mai mult un gând scris de mână. Am pregătit un album pentru toate scrisorile.",
      ],
      [
        "Putem face fotografii?",
        "Da. Vă rugăm doar să păstrați telefoanele deoparte cât ne citim jurămintele.",
      ],
    ],
  }),
  voal: examples({
    story: [
      "Ziua de la starea civilă",
      "Când am ales data cununiei, am știut și unde vrem să luăm prânzul. E micul restaurant de lângă primărie, unde am avut prima întâlnire.",
      "După ce semnăm, mergem împreună pe jos.",
    ],
    countdown: "Până la ziua noastră",
    scheduleTitle: "Duminică în oraș",
    schedule: [
      ["11:00", "Întâlnirea", "Pe treptele primăriei"],
      ["11:30", "Cununia civilă", "În sala de ceremonii"],
      ["12:00", "Portrete", "În curtea interioară"],
      ["13:00", "Prânzul", "La restaurant, în salonul de la etaj"],
    ],
    places: [
      ["Primăria", "Piața Mare, Sibiu"],
      ["Salonul de la etaj", "Strada Cetății, Sibiu"],
    ],
    rsvp: [
      "Rămâneți la prânz?",
      "Spuneți-ne dacă veniți la ambele momente sau ne vedem doar la ceremonie.",
    ],
    dress: [
      "Alb-negru",
      "Vă propunem o ținută de zi în negru, gri sau alb, ca în fotografiile de familie.",
      ["#141414", "#3F3F3F", "#838383", "#C3C3C3", "#F3F3F3"],
    ],
    questions: [
      [
        "Unde putem parca?",
        "Cel mai ușor este să lăsați mașina la Piața Teatrului și să continuați pe jos.",
      ],
      [
        "Avem timp între ceremonie și masă?",
        "Da, am lăsat o oră pentru fotografii și plimbare.",
      ],
    ],
  }),
  livada: examples({
    story: [
      "O masă în livadă",
      "În prima noastră vacanță în Toscana am rămas la cină într-o livadă. La capătul mesei se vorbeau trei limbi și toată lumea își trecea pâinea din mână în mână.",
      "Ne întoarcem acolo pentru nuntă, de data aceasta cu voi.",
    ],
    countdown: "Până ne revedem",
    scheduleTitle: "Duminică la vilă",
    schedule: [
      ["15:00", "Sosirea la vilă", "Limonadă rece în curte"],
      ["16:00", "Ceremonia", "În livada de măslini"],
      ["17:30", "Aperitiv", "Pe terasa spre vale"],
      ["19:30", "Cina la apus", "Sub șirurile de lumini"],
    ],
    places: [["Vila din livadă", "Val d’Orcia, Toscana"]],
    rsvp: [
      "Ne întâlnim în Toscana?",
      "Pentru transferul la vilă, scrieți-ne unde sunteți cazați și câte persoane vin.",
    ],
    dress: [
      "Culorile livezii",
      "O ținută lejeră de vară și un șal pentru seara răcoroasă din vale.",
      ["#4B5433", "#8F9065", "#C79261", "#A45B3E", "#F0D7A6"],
    ],
    questions: [
      [
        "Cum ajungem de la gară?",
        "Organizăm un transfer de la gara din Chiusi. Ora va fi stabilită după confirmări.",
      ],
      [
        "În ce fus orar este programul?",
        "Am trecut toate orele în ora locală a Italiei.",
      ],
    ],
  }),
  cununi: examples({
    story: [
      "Alături de părinți și nași",
      "Cu binecuvântarea părinților și alături de nașii noștri, vă invităm să ne fiți aproape la Taina Sfintei Cununii.",
      "După slujbă, ne vom așeza împreună la masă.",
    ],
    countdown: "Până la cununie",
    scheduleTitle: "Rânduiala zilei",
    schedule: [
      ["14:30", "Întâmpinarea invitaților", "În curtea bisericii"],
      ["15:00", "Sfânta Cununie", "În biserică"],
      ["16:00", "Fotografii cu familia", "În pridvor"],
      ["18:00", "Masa de nuntă", "În salonul conacului"],
    ],
    places: [
      ["Biserica Sfântul Nicolae", "Piața Unirii, Brașov"],
      ["Salonul conacului", "Poiana Brașov"],
    ],
    rsvp: [
      "Vă așteptăm cu drag",
      "Vă rugăm să ne spuneți câți veți fi la masă și dacă doriți transport de la biserică.",
    ],
    dress: [
      "Ținută de sărbătoare",
      "Pentru ceremonie vă propunem o ținută clasică, iar pentru cină o ținută de seară.",
      ["#45121D", "#783241", "#BD9161", "#E3C790", "#30252A"],
    ],
    questions: [
      [
        "La ce oră să ajungem la biserică?",
        "Vă așteptăm cu o jumătate de oră înainte de slujbă pentru a vă întâmpina pe fiecare.",
      ],
      [
        "Cum ne întoarcem în oraș?",
        "La finalul serii vor fi două curse spre centrul Brașovului.",
      ],
    ],
  }),
  inger: examples({
    story: [
      "Prima ei sărbătoare",
      "În seara în care i-am ales numele, bunica ne-a adus rochița în care am fost botezată și eu. Duminică o vom îmbrăca pe Elena în aceeași rochiță.",
      "Vă invităm să fiți lângă noi, părinții și nașii ei.",
    ],
    countdown: "Până la botez",
    scheduleTitle: "Duminică în familie",
    schedule: [
      ["11:00", "Slujba de botez", "În biserica de lângă parc"],
      ["12:00", "Fotografii cu nașii", "Pe aleea din curte"],
      ["13:00", "Prânzul", "În salonul de la parter"],
      ["15:00", "Tortul", "Lângă masa cu flori"],
    ],
    places: [
      ["Biserica Albă", "Calea Victoriei, București"],
      ["Casa din grădină", "Strada Paris, București"],
    ],
    rsvp: [
      "Vă așteptăm la prânz",
      "Spuneți-ne câți veniți și dacă să pregătim un scaun înalt pentru cel mic.",
    ],
    dress: [
      "Culori delicate",
      "Nuanțe calde de piersică, bej și roz prăfuit pentru o întâlnire de zi.",
      ["#9D6C59", "#BD927A", "#D8B7AA", "#E8D3C4", "#F5E9DA"],
    ],
    questions: [
      [
        "Este un loc liniștit pentru copii?",
        "Da, camera de lângă salon este rezervată familiilor cu bebeluși.",
      ],
      [
        "Putem veni cu căruciorul?",
        "Da. Intrarea dinspre grădină este la nivelul aleii.",
      ],
    ],
  }),
  cristelnita: examples({
    story: [
      "Cu numele bunicului",
      "Fiul nostru va purta numele bunicului său. Duminică, în aceeași biserică în care ne-am cununat, îl vom aduce la botez alături de nași.",
      "Ne bucurăm să vă știm aproape de familia noastră.",
    ],
    countdown: "Până la Sfântul Botez",
    scheduleTitle: "Ziua lui Andrei",
    schedule: [
      ["10:30", "Întâlnirea cu nașii", "La intrarea în curte"],
      ["11:00", "Sfântul Botez", "În biserică"],
      ["12:15", "Portrete de familie", "În grădina parohiei"],
      ["13:00", "Prânzul de botez", "Pe terasa acoperită"],
    ],
    places: [
      ["Biserica Sfântul Andrei", "Strada Ioan Vodă cel Viteaz, Iași"],
      ["Terasa din Copou", "Bulevardul Carol I, Iași"],
    ],
    rsvp: [
      "Ne vedem duminică?",
      "Vă rugăm să ne spuneți câți adulți și copii vin la prânz și dacă aveți nevoie de un meniu special.",
    ],
    dress: [
      "Bleu și argintiu",
      "Pentru fotografiile în familie am ales tonuri senine de albastru și gri perlat.",
      ["#244764", "#5881A3", "#9FC4DE", "#B9C2C5", "#E3F2F9"],
    ],
    questions: [
      [
        "Există parcare la terasă?",
        "Da, intrarea în parcare este în spatele clădirii.",
      ],
      [
        "Până la ce oră rămânem?",
        "După prânz vom servi tortul în jurul orei 15:30.",
      ],
    ],
  }),
  jubileu: examples({
    story: [
      "Din albumul nostru",
      "În ziua nunții noastre, în 1977, am plantat un stejar în curtea părinților. Astăzi copiii și nepoții pun masa la umbra lui.",
      "Vă așteptăm să ne așezăm din nou împreună.",
    ],
    countdown: "Până la nunta de aur",
    scheduleTitle: "Cincizeci de ani împreună",
    schedule: [
      ["12:00", "Slujba de mulțumire", "La biserica din sat"],
      ["13:00", "Fotografia de familie", "Lângă stejar"],
      ["13:30", "Prânzul aniversar", "În curtea casei"],
      ["16:00", "Albumul de nuntă", "Povești și fotografii de atunci"],
    ],
    places: [
      ["Biserica din sat", "Rășinari, Sibiu"],
      ["Casa părintească", "Strada Principală, Rășinari"],
    ],
    rsvp: [
      "Pe cine așteptăm la masă?",
      "Lăsați-ne numele celor care vin și spuneți-ne dacă vă luăm de la gară.",
    ],
    dress: [
      "O duminică de sărbătoare",
      "Veniți în ținuta voastră de duminică. Dacă vă face plăcere, purtați un detaliu auriu.",
      ["#173E2C", "#51624A", "#94723D", "#C4A561", "#EAD9B1"],
    ],
    questions: [
      [
        "Ce v-ar bucura să aducem?",
        "O fotografie veche cu noi și câteva rânduri despre ziua în care a fost făcută.",
      ],
      [
        "Se poate ajunge cu mașina până la masă?",
        "Da, puteți opri la poartă. Din curte până la masă nu sunt trepte.",
      ],
    ],
  }),
  premii: examples({
    story: [
      "Echipele din spatele proiectelor",
      "La gala din acest an, fiecare proiect finalist va fi prezentat de un membru al echipei care l-a realizat. După decernarea premiilor, vă invităm să îi cunoașteți pe finaliști la cină.",
      "Premiem inițiative în educație, tehnologie și dezvoltare locală.",
    ],
    countdown: "Până la deschiderea sălii",
    scheduleTitle: "Agenda galei",
    schedule: [
      ["18:00", "Înregistrare", "Foaierul principal"],
      ["18:45", "Deschiderea galei", "Mesajul președintei juriului"],
      ["19:00", "Premiile anului", "Prezentarea proiectelor și a laureaților"],
      ["20:30", "Cina de gală", "Salonul central"],
    ],
    places: [["Sala de gală", "Piața Unirii, Timișoara"]],
    rsvp: [
      "Confirmați participarea",
      "Pentru ecuson, vă rugăm să precizați numele complet, organizația și funcția.",
    ],
    dress: [
      "Ținută formală",
      "Costum închis la culoare sau ținută de seară. Pentru fotografiile oficiale recomandăm culori uni.",
      ["#0A1B24", "#16384B", "#525960", "#A36C4B", "#EBB58C"],
    ],
    questions: [
      [
        "Pot transmite invitația unui coleg?",
        "Invitația este nominală. Contactați organizatorii pentru actualizarea listei de acces.",
      ],
      [
        "Când au loc fotografiile oficiale?",
        "Imediat după premiere, în foaier. Echipele vor fi invitate pe rând.",
      ],
    ],
  }),
  recital: examples({
    story: [
      "O seară pentru tinerii muzicieni",
      "Un violoncel și un pian deschid seara dedicată elevilor care au nevoie de sprijin pentru a-și continua studiile. În pauză, profesorii lor vor prezenta programul de burse.",
      "Donațiile din această seară vor acoperi ore de studiu și închirierea instrumentelor.",
    ],
    countdown: "Până la recital",
    scheduleTitle: "Programul recitalului",
    schedule: [
      ["18:00", "Accesul în sală", "Primirea invitaților în foaier"],
      ["18:30", "Partea întâi", "Sonată pentru violoncel și pian"],
      ["19:10", "Pauză", "Întâlnire cu profesorii și bursierii"],
      ["19:30", "Partea a doua", "Miniaturi pentru duo"],
      ["20:00", "Recepție", "În foaierul de la etaj"],
    ],
    places: [["Sala de concerte", "Piața George Enescu, București"]],
    rsvp: [
      "Rezervați un loc în sală",
      "Precizați numărul de locuri și dacă aveți nevoie de acces fără trepte.",
    ],
    dress: [
      "Ținută de concert",
      "Vă invităm să alegeți o ținută elegantă de seară.",
      ["#38231D", "#693626", "#9D6244", "#D2A36C", "#F2DDBA"],
    ],
    questions: [
      [
        "Cum pot sprijini programul?",
        "În pauză puteți discuta cu reprezentanții asociației la masa de informare din foaier.",
      ],
      [
        "Pot intra după începerea recitalului?",
        "Personalul sălii vă va conduce la loc în prima pauză dintre lucrări.",
      ],
    ],
  }),
} satisfies Record<Ceremony, ReturnType<typeof examples>>;
