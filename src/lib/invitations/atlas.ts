import { examples } from "./programme";
export const atlas = {
  origami: {
    event: "wedding",
    name: "O mie de cocori",
    description: "Nuntă · Origami alb și roșu vermilion",
    action: "Desfă hârtia",
    names: "Ioana & Radu",
    eyebrow: "Nuntă sub arțarul roșu",
    button: "Vin la nuntă",
    agenda: "Ziua noastră",
    accent: "#A6231A",
    background: "#A81A10",
    surface: "#FAF5EB",
    text: "#381B19",
    foil: "#BA3226",
  },
  zmeu: {
    event: "birthday",
    name: "Zmeul cu fundițe",
    description: "Prima aniversare · Broderie pe in bleu",
    action: "Ridică zmeul",
    names: "Luca, 1 an",
    eyebrow: "Primul meu picnic",
    button: "Venim la picnic",
    agenda: "Orele de joacă",
    accent: "#205478",
    background: "#326689",
    surface: "#E5F3FA",
    text: "#14364C",
    foil: "#A44429",
  },
  santorini: {
    event: "wedding",
    name: "Dincolo de poarta albastră",
    description: "Nuntă în Santorini · Acuarelă cu bougainvillea",
    action: "Deschide poarta",
    names: "Iris & Dinu",
    eyebrow: "O nuntă la Marea Egee",
    button: "Voi fi acolo",
    agenda: "Programul de pe insulă",
    accent: "#123F90",
    background: "#104A99",
    surface: "#FFFCF6",
    text: "#152E54",
    foil: "#A12B57",
  },
  linogravura: {
    event: "other",
    name: "Pe creasta muntelui",
    description: "Alergare montană · Linogravură în două culori",
    action: "Urcă pe creastă",
    names: "Poteca Nord",
    eyebrow: "Crosul de toamnă",
    button: "Vin la start",
    agenda: "Orele de plecare",
    accent: "#143D2F",
    background: "#18392C",
    surface: "#EEC66A",
    text: "#152F24",
    foil: "#325130",
  },
  tipar: {
    event: "other",
    name: "Păsări de tuș",
    description:
      "Lansare de carte · Colaj suprarealist și tipar în două culori",
    action: "Întoarce pagina",
    names: "A cincea fereastră",
    eyebrow: "Lectură și lansare de carte",
    button: "Vreau un loc",
    agenda: "Cuprinsul serii",
    accent: "#A71F1D",
    background: "#282420",
    surface: "#F8F3E9",
    text: "#231F1D",
    foil: "#A82422",
  },
  circuit: {
    event: "corporate",
    name: "Nucleu",
    description: "Hackathon · Circuite neon și arhitectură 3D",
    action: "Pornește circuitul",
    names: "Build Lab",
    eyebrow: "Hackathon de produs",
    button: "Intru în echipă",
    agenda: "Etapele zilei",
    accent: "#C2FF49",
    background: "#101410",
    surface: "#111510",
    text: "#F0F7E7",
    foil: "#B7F84C",
  },
  lotus: {
    event: "private_party",
    name: "Dimineața lotusului",
    description: "Retreat de relaxare · Fotografie botanică în verde salvie",
    action: "Deschide lotusul",
    names: "Răgaz",
    eyebrow: "O zi între prietene",
    button: "Îmi păstrez locul",
    agenda: "Ritmul zilei",
    accent: "#315746",
    background: "#537361",
    surface: "#E3ECDB",
    text: "#253E31",
    foil: "#486752",
  },
  carnaval: {
    event: "fundraiser",
    name: "Sub cupola de catifea",
    description: "Gală caritabilă · Litografie de circ Belle Époque",
    action: "Ridică cortina",
    names: "O seară în aer",
    eyebrow: "Gală pentru bursele de circ",
    button: "Vin la gală",
    agenda: "Programul spectacolului",
    accent: "#F9D89D",
    background: "#4A0C19",
    surface: "#580F22",
    text: "#FFF4DC",
    foil: "#EFCA84",
  },
  role: {
    event: "birthday",
    name: "Disco pe role",
    description:
      "Aniversare de 30 de ani · Serigrafie retro în stilul anilor ’70",
    action: "Dă o tură",
    names: "Ana, 30",
    eyebrow: "Îmi serbez ziua pe role",
    button: "Vin pe ring",
    agenda: "Turele serii",
    accent: "#622046",
    background: "#451633",
    surface: "#FFDCB5",
    text: "#451732",
    foil: "#8B2045",
  },
  vulpe: {
    event: "baptism",
    name: "Puiul din luminiș",
    description: "Botez · Acuarelă de poveste cu vulpi și ferigi",
    action: "Trezește pădurea",
    names: "Ilinca",
    eyebrow: "Vă invităm la botezul ei",
    button: "Venim cu drag",
    agenda: "Programul zilei",
    accent: "#894021",
    background: "#6E472C",
    surface: "#FFF4DE",
    text: "#45311E",
    foil: "#815126",
  },
} as const;
export type Atlas = keyof typeof atlas;
export function isAtlas(id: string): id is Atlas {
  return Object.hasOwn(atlas, id);
}
export const atlasDates = {
  origami: {
    date: "22 mai 2027",
    iso: "2027-05-22",
    deadline: "22 aprilie 2027",
  },
  zmeu: { date: "6 iunie 2027", iso: "2027-06-06", deadline: "23 mai 2027" },
  santorini: {
    date: "4 septembrie 2027",
    iso: "2027-09-04",
    deadline: "1 iulie 2027",
  },
  linogravura: {
    date: "18 septembrie 2027",
    iso: "2027-09-18",
    deadline: "4 septembrie 2027",
  },
  tipar: {
    date: "26 martie 2027",
    iso: "2027-03-26",
    deadline: "19 martie 2027",
  },
  circuit: {
    date: "17 aprilie 2027",
    iso: "2027-04-17",
    deadline: "7 aprilie 2027",
  },
  lotus: { date: "16 mai 2027", iso: "2027-05-16", deadline: "2 mai 2027" },
  carnaval: {
    date: "13 noiembrie 2027",
    iso: "2027-11-13",
    deadline: "30 octombrie 2027",
  },
  role: {
    date: "21 august 2027",
    iso: "2027-08-21",
    deadline: "7 august 2027",
  },
  vulpe: { date: "4 iulie 2027", iso: "2027-07-04", deadline: "13 iunie 2027" },
} satisfies Record<Atlas, { date: string; iso: string; deadline: string }>;
export const atlasCopy = {
  origami: examples({
    story: [
      "Primul cocor",
      "În tren spre munte, Radu a împăturit un bilet vechi până a ieșit un cocor. Îl mai avem și azi. Pentru nuntă am mai făcut câteva sute, câte unul pentru fiecare loc la masă.",
      "Pe aripa ta am scris un gând pentru tine.",
    ],
    countdown: "Până ne spunem da",
    scheduleTitle: "Din grădină la dans",
    schedule: [
      ["16:00", "Ceremonia", "Sub arțarul roșu"],
      ["17:00", "Ceai rece și fotografii", "În curtea interioară"],
      ["19:00", "Masa de nuntă", "La pavilion, lângă iaz"],
      ["21:00", "Primul dans", "Pe terasa cu felinare"],
    ],
    places: [["Pavilionul Arțarilor", "Strada Grădinarilor 12, Oradea"]],
    rsvp: [
      "Îți păstrăm un loc?",
      "Spune-ne câți veniți și dacă alegeți meniul clasic sau vegetarian.",
    ],
    dress: [
      "O pată de roșu",
      "Ne-ar bucura un mic detaliu roșu, fie el o batistă, o broșă sau o panglică.",
      ["#9C141C", "#D55439", "#F9EFE0", "#402F2A", "#DCA572"],
    ],
    questions: [
      [
        "Unde se ține ceremonia dacă plouă?",
        "În pavilionul de lângă iaz, la aceeași oră.",
      ],
      [
        "Pot lua cocorul acasă?",
        "Da, l-am făcut pentru tine. Desfă ușor aripa ca să citești mesajul.",
      ],
    ],
  }),
  zmeu: examples({
    story: [
      "Un an în fotografii",
      "Avem câte o fotografie pentru fiecare lună, de la prima zi acasă până la primii pași pe iarbă. Le-am prins cu clești de lemn pe sfoara unui zmeu.",
      "Pentru ultima poză avem nevoie de voi.",
    ],
    countdown: "Până la primul tort",
    scheduleTitle: "Duminică în parc",
    schedule: [
      ["10:30", "Întâlnirea", "La foișorul de lângă leagăne"],
      ["11:00", "Atelier de zmeie", "Lemn, hârtie și panglici colorate"],
      ["12:00", "Picnic", "Pe pături, la umbra teilor"],
      ["13:00", "Prima lumânare", "Tort și poza de grup"],
    ],
    places: [["Foișorul cu tei", "Parcul Central, Cluj-Napoca"]],
    rsvp: [
      "Câte pături întindem?",
      "Spuneți-ne câți adulți și câți copii vin și ce vârste au cei mici.",
    ],
    dress: [
      "Haine de joacă",
      "Dungi, buline și culori vesele. Aduceți o pălărie de soare și haine de schimb pentru cei mici.",
      ["#3D81A6", "#F7C745", "#F7F4DF", "#EF765D", "#89AB65"],
    ],
    questions: [
      [
        "Trebuie să aducem un zmeu?",
        "Pregătim noi materialele. Dacă nu bate vântul, decorăm zmeiele și le luăm acasă.",
      ],
      [
        "Se poate ajunge cu căruciorul?",
        "Da. Alegeți aleea asfaltată dinspre lac, fără trepte.",
      ],
    ],
  }),
  santorini: examples({
    story: [
      "O masă deasupra mării",
      "În fiecare vacanță am căutat aceeași terasă, cu poarta ei albastră și mesele la marginea stâncii. Anul acesta o avem pentru noi de la apus până în zori.",
      "Ne-ar plăcea să prindem ultimul strop de soare împreună.",
    ],
    countdown: "Până la apusul nostru",
    scheduleTitle: "Sâmbătă în Oia",
    schedule: [
      ["16:30", "Plecare din Fira", "Microbuzul așteaptă în piață"],
      ["17:30", "Jurămintele", "Pe terasa de sus"],
      ["19:00", "Cina la apus", "Pește, lămâi și pâine de casă"],
      ["21:00", "Dans în curte", "Sub ghirlandele de flori"],
    ],
    places: [
      ["Terasa Albastră", "Oia, Santorini, Grecia"],
      ["Punctul de plecare", "Piața centrală, Fira"],
    ],
    rsvp: [
      "Vii cu noi pe insulă?",
      "Spune-ne dacă ai nevoie de transfer din Fira și câte locuri rezervăm.",
    ],
    dress: [
      "In și mătase",
      "Alege materiale ușoare și încălțăminte comodă pentru străduțele pietruite.",
      ["#193C82", "#66ACD6", "#F6E6C7", "#BD285E", "#699087"],
    ],
    questions: [
      [
        "Orele sunt cele din Grecia?",
        "Da, toate orele din program sunt locale.",
      ],
      [
        "Cum ne întoarcem în Fira?",
        "Microbuzele pleacă de la poarta terasei la miezul nopții și la ora două.",
      ],
    ],
  }),
  linogravura: examples({
    story: [
      "O potecă, două ritmuri",
      "Pornim din livadă și urcăm până la refugiul de pe culme. Acolo ne despărțim pentru o vreme. Drumeții coboară prin sat, alergătorii fac bucla lungă prin pădure.",
      "La sosire împărțim o masă lungă și o oală cu supă.",
    ],
    countdown: "Până la start",
    scheduleTitle: "Ziua cursei",
    schedule: [
      ["08:00", "Ridicarea numerelor", "La cortul din livadă"],
      ["09:00", "Prezentarea traseelor", "Lângă poarta de start"],
      ["09:30", "Startul alergătorilor", "Bucla de 14 km"],
      ["09:45", "Plecarea drumeților", "Circuitul de 6 km"],
      ["13:30", "Masa de la sosire", "În curtea cabanei"],
    ],
    places: [["Livada de la cabană", "Satul Măgura, Brașov"]],
    rsvp: [
      "Pe ce traseu vii?",
      "Scrie-ne dacă alegi alergarea de 14 km sau drumeția de 6 km și ce mărime porți la tricou.",
    ],
    dress: [
      "Pentru potecă",
      "Ia încălțăminte de teren, o jachetă de ploaie și o sticlă pe care o poți reumple.",
      ["#143D2F", "#6D853C", "#EEC66A", "#B55021", "#323833"],
    ],
    questions: [
      [
        "Pot veni ca spectator?",
        "Da, zona de sosire e deschisă tuturor. Spune-ne dacă rămâi și la masă.",
      ],
      [
        "Unde las rucsacul?",
        "La cortul de înscrieri există garderobă. Folosește eticheta cu numărul de concurs.",
      ],
    ],
  }),
  tipar: examples({
    story: [
      "Înainte de primul capitol",
      "Romanul a început pe spatele unei hărți, într-o gară în care nu oprea niciun tren. Vineri aduc harta la librărie și citesc prima versiune a paginii care a schimbat toată povestea.",
      "La final alegem împreună ce fragment mai citim.",
    ],
    countdown: "Până la lectură",
    scheduleTitle: "În trei capitole",
    schedule: [
      ["18:00", "I. Manuscrisul", "O mică expoziție de pagini corectate"],
      ["18:30", "II. Lectura", "Autoarea citește din roman"],
      ["19:00", "III. Conversația", "Întrebări din public, apoi autografe"],
    ],
    places: [["Librăria din Pasaj", "Strada Lipscani 42, București"]],
    rsvp: [
      "Îți păstrăm un scaun?",
      "Intrarea este liberă. Spune-ne câte persoane vin la lectură.",
    ],
    dress: [
      "Ca într-o fotografie veche",
      "Dacă ai chef de joc, alege alb și negru cu un detaliu roșu.",
      ["#A71F1D", "#282420", "#F8F3E9", "#B3A697", "#606266"],
    ],
    questions: [
      [
        "Pot aduce exemplarul meu?",
        "Sigur. La final, autoarea semnează și cărțile aduse de acasă.",
      ],
      [
        "Cartea se găsește la eveniment?",
        "Da, o poți cumpăra de la librărie înainte sau după lectură.",
      ],
    ],
  }),
  circuit: examples({
    story: [
      "Un oraș mai ușor de parcurs",
      "La prima oră primiți o hartă, un set de date și o întrebare. Cum ar putea găsi un vizitator cel mai potrivit traseu prin oraș într-o zi aglomerată?",
      "La final vrem să încercăm prototipul chiar pe telefon.",
    ],
    countdown: "Până la start",
    scheduleTitle: "De la idee la prototip",
    schedule: [
      ["09:00", "Formarea echipelor", "Cafea și prezentări fulger"],
      ["10:00", "Tema zilei", "Datele și criteriile de evaluare"],
      ["13:00", "Pauza de prânz", "Întâlniri cu mentorii"],
      ["17:30", "Demonstrații", "Cinci minute pentru fiecare echipă"],
      ["19:00", "Premiile", "Pe scena principală"],
    ],
    places: [["Laboratorul Urban", "Splaiul Independenței 32, București"]],
    rsvp: [
      "Te înscrii cu echipa?",
      "Lasă-ne numele echipei sau spune-ne ce rol ai vrea să încerci dacă vii pe cont propriu.",
    ],
    dress: [
      "O zi de lucru",
      "Vino în haine comode. Adu laptopul, încărcătorul și căștile.",
      ["#C2FF49", "#101410", "#495952", "#F0F7E7", "#83988C"],
    ],
    questions: [
      [
        "Pot veni fără echipă?",
        "Da. La întâlnirea de dimineață formăm grupuri de trei până la cinci persoane.",
      ],
      [
        "Trebuie să scriu cod?",
        "Nu. Avem loc și pentru cercetare, design, testare și prezentare.",
      ],
    ],
  }),
  lotus: examples({
    story: [
      "O duminică fără grabă",
      "Ne dăm întâlnire în grădina cu nuferi, cu ceaiul pregătit și telefoanele lăsate în genți. Între atelier și prânz avem timp să ne plimbăm sau pur și simplu să stăm pe mal.",
      "Alege ce ți-ar prinde bine în ziua aceea.",
    ],
    countdown: "Până la întâlnire",
    scheduleTitle: "De dimineață până la ceai",
    schedule: [
      ["09:30", "Ceai de bun venit", "În sera cu lămâi"],
      ["10:30", "Mișcare blândă", "Pe terasa din lemn"],
      ["12:30", "Prânz în grădină", "La masa de lângă iaz"],
      ["14:00", "Timp liber", "Bazin, lectură sau plimbare"],
      ["16:30", "Ceaiul de încheiere", "Înapoi în seră"],
    ],
    places: [["Grădina cu nuferi", "Strada Izvorului 8, Băile Felix"]],
    rsvp: [
      "Îți rezerv un loc?",
      "Spune-mi dacă rămâi la prânz și dacă vrei să mergi și la bazin.",
    ],
    dress: [
      "În ton cu grădina",
      "Haine lejere pentru atelier, costum de baie și papuci dacă alegi bazinul.",
      ["#315746", "#95AC87", "#FFF0D8", "#F0B5AE", "#9E5960"],
    ],
    questions: [
      [
        "Trebuie să aduc saltea?",
        "Nu, avem câte una pentru fiecare participantă.",
      ],
      [
        "Pot veni doar la prânz?",
        "Desigur. Te așteptăm la intrarea în grădină la 12:30.",
      ],
    ],
  }),
  carnaval: examples({
    story: [
      "Primul pas pe sârmă",
      "În fiecare toamnă, școala de circ își deschide porțile pentru o nouă generație. În seara galei, absolvenții revin în arenă pentru a susține bursele celor care abia încep.",
      "Fiecare număr din spectacol este dedicat unui profesor.",
    ],
    countdown: "Până la ridicarea cortinei",
    scheduleTitle: "În lumina reflectoarelor",
    schedule: [
      ["18:00", "Primirea invitaților", "În foaierul cu afișe vechi"],
      ["18:45", "Primul act", "Echilibru și jonglerie"],
      ["19:30", "Pauza", "Întâlnire cu profesorii școlii"],
      ["20:00", "Al doilea act", "Trapez și acrobație aeriană"],
      ["21:00", "Finalul", "Salutul artiștilor și bufetul de seară"],
    ],
    places: [["Arena de Varietăți", "Bulevardul Circului 5, București"]],
    rsvp: [
      "Câte locuri rezervăm?",
      "Spune-ne câți veniți și dacă ai nevoie de un loc cu acces fără trepte.",
    ],
    dress: [
      "Catifea și auriu",
      "O ținută de seară, cu un detaliu inspirat din afișele de odinioară.",
      ["#F9D89D", "#4A0C19", "#12213D", "#FFF4DC", "#A32E31"],
    ],
    questions: [
      [
        "Cum pot sprijini bursele?",
        "Echipa școlii va fi în foaier la pauză, cu detalii despre program și donații.",
      ],
      [
        "Pot fotografia în timpul spectacolului?",
        "Te rugăm să păstrezi fotografiile pentru final, când artiștii revin în arenă.",
      ],
    ],
  }),
  role: examples({
    story: [
      "Încă o tură",
      "La zece ani am primit prima pereche de role. La treizeci am închiriat tot ringul, inclusiv colțul de unde mă țineam de bară.",
      "Dacă nu vii pe role, te aștept pe ringul de dans.",
    ],
    countdown: "Până la prima tură",
    scheduleTitle: "Seara disco",
    schedule: [
      ["18:00", "Alegem rolele", "La standul de închiriere"],
      ["18:30", "Primii pași", "O tură cu instructorul"],
      ["19:30", "Disco pe patru roți", "Se aprinde globul cu oglinzi"],
      ["21:00", "Tortul", "Lângă tonomat, în teniși"],
    ],
    places: [["Patinoarul Retro", "Strada Fabricii 14, Timișoara"]],
    rsvp: [
      "Te numeri printre noi?",
      "Scrie-mi ce număr porți la încălțăminte dacă ai nevoie de role.",
    ],
    dress: [
      "Ca în anii ’70",
      "Pantaloni evazați pentru dans, tricouri cu dungi și șosete colorate.",
      ["#622046", "#F65172", "#FFDCB5", "#DB5429", "#FFB546"],
    ],
    questions: [
      [
        "Pot veni cu rolele mele?",
        "Da, dacă sunt potrivite pentru interior. La intrare găsești și perechi de închiriat.",
      ],
      [
        "E loc și pentru începători?",
        "Da. Prima jumătate de oră e rezervată celor care vor să învețe.",
      ],
    ],
  }),
  vulpe: examples({
    story: [
      "Mica noastră vulpiță",
      "Înainte să se nască Ilinca, i-am pictat pe peretele camerei un luminiș cu trei vulpi. La botez am adus povestea în grădină, sub merii bunicilor.",
      "Ne-ar bucura să-i fiți aproape la prima ei sărbătoare.",
    ],
    countdown: "Până la botez",
    scheduleTitle: "Duminică în familie",
    schedule: [
      ["11:30", "Botezul", "Ne întâlnim în curtea bisericii"],
      ["13:00", "Fotografii", "Sub mărul din livadă"],
      ["13:30", "Prânzul", "La mesele de pe verandă"],
      ["16:00", "Tortul", "În grădină, lângă leagăn"],
    ],
    places: [
      ["Biserica din deal", "Strada Bisericii 4, Rășinari"],
      ["Livada bunicilor", "Strada Livezii 12, Rășinari"],
    ],
    rsvp: [
      "Vă așteptăm la prânz?",
      "Spuneți-ne câți veniți și dacă pregătim un scaun înalt pentru cel mic.",
    ],
    dress: [
      "Culori de pădure",
      "Verde mușchi, crem și tonuri de scorțișoară. Prânzul va fi în aer liber.",
      ["#6B772E", "#D29A4E", "#FFF4DE", "#45311E", "#AC5125"],
    ],
    questions: [
      [
        "Avem un loc liniștit pentru copii?",
        "Da, camera de lângă verandă este pregătită pentru somnul de prânz.",
      ],
      [
        "Cât de departe este livada?",
        "O plimbare de zece minute de la biserică. Se poate ajunge și cu mașina.",
      ],
    ],
  }),
} satisfies Record<Atlas, ReturnType<typeof examples>>;
