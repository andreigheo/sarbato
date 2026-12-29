import { examples } from "./programme";
export const prism = {
  paste: {
    event: "private_party",
    name: "Oul încondeiat",
    description: "Prânz de Paște · Guașă pe in și motive bucovinene",
    action: "Ciocnește oul",
    names: "Paște în familie",
    eyebrow: "La noi în Bucovina",
    button: "Venim la masă",
    agenda: "Duminica împreună",
    accent: "#8D1D1C",
    background: "#793129",
    surface: "#FFF1D9",
    text: "#42261A",
    foil: "#75311B",
  },
  patine: {
    event: "private_party",
    name: "Urme pe gheață",
    description: "Petrecere la patinoar · Peisaj nordic în guașă",
    action: "Alunecă pe gheață",
    names: "Seara pe patine",
    eyebrow: "Patinoarul dintre brazi",
    button: "Vin pe gheață",
    agenda: "Programul serii",
    accent: "#1D4367",
    background: "#1E4568",
    surface: "#DCEFFB",
    text: "#18334B",
    foil: "#812338",
  },
  laborator: {
    event: "other",
    name: "Reacția în lanț",
    description: "Târg de știință · Sticlă și lichide fluorescente",
    action: "Pornește reacția",
    names: "Laborator deschis",
    eyebrow: "Târgul de știință al școlii",
    button: "Vin la târg",
    agenda: "Traseul vizitei",
    accent: "#77FFE0",
    background: "#08293A",
    surface: "#041E2D",
    text: "#E6FFFF",
    foil: "#96F9F3",
  },
  hipic: {
    event: "other",
    name: "Potcoava de aur",
    description:
      "Concurs de dresaj ecvestru · Gravură englezească pe pergament",
    action: "Întoarce potcoava",
    names: "Cupa manejului",
    eyebrow: "Concurs de dresaj ecvestru",
    button: "Rezerv în tribună",
    agenda: "Ordinea probelor",
    accent: "#174332",
    background: "#153B2C",
    surface: "#F9EFD5",
    text: "#213526",
    foil: "#79511D",
  },
  florarie: {
    event: "corporate",
    name: "Buchetul de la colț",
    description:
      "Inaugurare de florărie · Ilustrație pariziană în creion colorat",
    action: "Desfă buchetul",
    names: "Casa Bujorilor",
    eyebrow: "Deschidem florăria",
    button: "Vin la deschidere",
    agenda: "În prima zi",
    accent: "#941B45",
    background: "#8D2F4D",
    surface: "#FFE6EA",
    text: "#50142D",
    foil: "#8C2447",
  },
  bowling: {
    event: "corporate",
    name: "Dintr-o aruncare",
    description:
      "Seară de bowling cu echipa · Afiș retro american în serigrafie",
    action: "Dă lovitura",
    names: "Cupa colegilor",
    eyebrow: "Ieșim la bowling",
    button: "Intru în echipă",
    agenda: "Ordinea rundelor",
    accent: "#8D1C19",
    background: "#105652",
    surface: "#FFF0CE",
    text: "#123D3D",
    foil: "#8C2720",
  },
  submarin: {
    event: "birthday",
    name: "Micul submarin",
    description:
      "Aniversare subacvatică · Personaje din plastilină și hublou de alamă",
    action: "Deschide hubloul",
    names: "Luca, 6 ani",
    eyebrow: "Expediție de ziua mea",
    button: "Urc la bord",
    agenda: "Jurnalul de bord",
    accent: "#034C61",
    background: "#00616C",
    surface: "#BEF4EF",
    text: "#103C47",
    foil: "#78451D",
  },
  caseta: {
    event: "birthday",
    name: "Derulează la ’97",
    description: "Aniversare de 30 de ani · Casetă transparentă în culori neon",
    action: "Derulează caseta",
    names: "Daria, 30",
    eyebrow: "Petrecere ca în anii ’90",
    button: "Vin pe ring",
    agenda: "Fețele casetei",
    accent: "#DEFF51",
    background: "#58147F",
    surface: "#300656",
    text: "#FFF4FE",
    foil: "#FFB5F8",
  },
  rulota: {
    event: "private_party",
    name: "Drum bun",
    description: "Petrecere de rămas-bun · Risografie în culorile deșertului",
    action: "Pornește la drum",
    names: "Ioana & Alex",
    eyebrow: "Ultima seară înainte de plecare",
    button: "Vin să vă conduc",
    agenda: "Opririle serii",
    accent: "#862E17",
    background: "#7B3325",
    surface: "#FFD5AF",
    text: "#4B271A",
    foil: "#72351F",
  },
  cacao: {
    event: "other",
    name: "Inima de cacao",
    description: "Degustare de ciocolată · Macrofotografie în tonuri de bronz",
    action: "Desfă tableta",
    names: "Atelier de praline",
    eyebrow: "Degustare ghidată",
    button: "Rezerv la degustare",
    agenda: "Ordinea degustării",
    accent: "#F5CF89",
    background: "#3C1B12",
    surface: "#24100B",
    text: "#FFF0DD",
    foil: "#FFD193",
  },
} as const;
export type Prism = keyof typeof prism;
export function isPrism(id: string): id is Prism {
  return Object.hasOwn(prism, id);
}
export const prismDates = {
  paste: { date: "2 mai 2027", iso: "2027-05-02", deadline: "20 aprilie 2027" },
  patine: {
    date: "30 ianuarie 2027",
    iso: "2027-01-30",
    deadline: "20 ianuarie 2027",
  },
  laborator: {
    date: "13 martie 2027",
    iso: "2027-03-13",
    deadline: "5 martie 2027",
  },
  hipic: {
    date: "18 septembrie 2027",
    iso: "2027-09-18",
    deadline: "8 septembrie 2027",
  },
  florarie: { date: "22 mai 2027", iso: "2027-05-22", deadline: "15 mai 2027" },
  bowling: {
    date: "15 aprilie 2027",
    iso: "2027-04-15",
    deadline: "8 aprilie 2027",
  },
  submarin: {
    date: "5 iunie 2027",
    iso: "2027-06-05",
    deadline: "27 mai 2027",
  },
  caseta: {
    date: "21 august 2027",
    iso: "2027-08-21",
    deadline: "7 august 2027",
  },
  rulota: {
    date: "25 iunie 2027",
    iso: "2027-06-25",
    deadline: "15 iunie 2027",
  },
  cacao: {
    date: "13 februarie 2027",
    iso: "2027-02-13",
    deadline: "6 februarie 2027",
  },
} satisfies Record<Prism, { date: string; iso: string; deadline: string }>;
export const prismCopy = {
  paste: examples({
    story: [
      "Pe masa bunicii",
      "Am scos din ladă ștergarul pe care bunica îl păstra pentru Paște. Alături am pus ouăle încondeiate de copii. Pe unul dintre ele, dacă vă uitați bine, e desenată casa noastră.",
      "Ținem cozonacul la cald până ajungeți cu toții.",
    ],
    countdown: "Până ciocnim ouăle",
    scheduleTitle: "De la prânz la joacă",
    schedule: [
      ["12:00", "Primirea musafirilor", "În pridvor"],
      ["12:30", "Masa de Paște", "În odaia mare"],
      ["14:30", "Vânătoarea de ouă", "Printre meri"],
      ["16:00", "Pască și cafea", "Pe prispă"],
    ],
    places: [["Casa bunicilor", "Strada Livezii 12, Vama, Suceava"]],
    rsvp: [
      "Câți ne așezăm la masă?",
      "Spuneți-ne câți copii vin, ca să ascundem destule ouă în livadă.",
    ],
    dress: [
      "De sărbătoare",
      "Dacă aveți o ie de familie, acum e ocazia să o purtați.",
      ["#972422", "#F6E6C9", "#BA8935", "#394B2A"],
    ],
    questions: [
      ["Ce putem aduce?", "Câte un ou încondeiat pentru coșul de la intrare."],
      [
        "Dacă plouă?",
        "Mutăm jocul copiilor în podul casei, unde am pregătit ascunzători.",
      ],
    ],
  }),
  patine: examples({
    story: [
      "Încă o tură",
      "Când eram mici, ceream mereu încă o tură înainte să se stingă luminile. De data asta am închiriat patinoarul până la ultima ciocolată caldă.",
      "Cine nu patinează ne poate încuraja de la cabană.",
    ],
    countdown: "Până aprindem luminile",
    scheduleTitle: "Sub ghirlande",
    schedule: [
      ["17:00", "Ridicarea patinelor", "La vestiar"],
      ["17:30", "Primii pași", "Cu instructorul"],
      ["18:00", "Patinaj liber", "Pe tot patinoarul"],
      ["19:30", "Ciocolată caldă", "În cabana de lemn"],
    ],
    places: [["Patinoarul dintre brazi", "Aleea Sportului 5, Predeal"]],
    rsvp: [
      "Îți păstrăm patine?",
      "Scrie-ne ce număr porți sau dacă vii doar la ciocolată caldă.",
    ],
    dress: [
      "În straturi",
      "Mănuși, căciulă și șosete groase pentru seara în aer liber.",
      ["#2D5573", "#B82D3D", "#EBF7FF", "#83ACC7"],
    ],
    questions: [
      [
        "Se pot închiria patine?",
        "Da, rezervăm din timp perechile cerute la confirmare.",
      ],
      [
        "E loc și pentru începători?",
        "Da, prima jumătate de oră le este dedicată.",
      ],
    ],
  }),
  laborator: examples({
    story: [
      "De ce e cerul albastru?",
      "De la o întrebare pusă în pauză am ajuns la o sală întreagă cu oglinzi, prisme și lumini. Elevii au pregătit câte un stand pentru fiecare întrebare care nu le-a dat pace.",
      "Aduceți o întrebare pentru panoul de la intrare.",
    ],
    countdown: "Până deschidem ușile",
    scheduleTitle: "Patru opriri curioase",
    schedule: [
      ["10:00", "Turul standurilor", "În atriu"],
      ["10:45", "Lumini și umbre", "În camera întunecată"],
      ["11:30", "Ora culorilor", "În amfiteatru"],
      ["12:15", "Votul publicului", "La panoul de întrebări"],
    ],
    places: [["Centrul de științe", "Strada Școlii 20, Brașov"]],
    rsvp: [
      "Câte ecusoane tipărim?",
      "Indicați câți vizitatori sunteți și ce stand vreți să vedeți primul.",
    ],
    dress: [
      "O zi în mișcare",
      "Încălțăminte comodă pentru turul sălilor și un buzunar pentru cartonașul de vot.",
      ["#0B3149", "#44EAC7", "#9680FF", "#E2F8FD"],
    ],
    questions: [
      ["Cine prezintă proiectele?", "Elevii, alături de profesorii lor."],
      [
        "Cum votăm?",
        "Fiecare vizitator primește un cartonaș pe care scrie numele standului preferat.",
      ],
    ],
  }),
  hipic: examples({
    story: [
      "O conversație în șa",
      "La prima vedere se mișcă doar calul. Din tribună, urmăriți mâinile călărețului și schimbările fine de ritm. Înainte de concurs, antrenoarea clubului ne va arăta la ce să fim atenți.",
      "Recunoașteți perechea favorită după culoarea rozetei.",
    ],
    countdown: "Până la intrarea în manej",
    scheduleTitle: "De la pas la galop",
    schedule: [
      ["09:30", "Accesul în tribună", "Pe aleea castanilor"],
      ["10:00", "Demonstrație comentată", "În manejul mare"],
      ["11:00", "Proba juniorilor", "Pe pista centrală"],
      ["13:30", "Finala și premierea", "În fața tribunei"],
    ],
    places: [["Clubul ecvestru", "Aleea Cailor 2, Balotești"]],
    rsvp: [
      "Câte locuri vă păstrăm?",
      "Menționați dacă doriți locuri în zona acoperită a tribunei.",
    ],
    dress: [
      "Eleganță în aer liber",
      "O jachetă ușoară și pantofi cu talpă joasă pentru aleile de pietriș.",
      ["#173F30", "#B98D43", "#EDE5C8", "#6B4029"],
    ],
    questions: [
      ["Pot face fotografii?", "Da, din tribună, fără bliț."],
      [
        "Există parcare?",
        "Da, pe terenul marcat de lângă intrarea principală.",
      ],
    ],
  }),
  florarie: examples({
    story: [
      "Prima floare e din grădină",
      "Am crescut cu bujori în fiecare vază din casă. Acum am o vitrină întreagă pentru ei. Sâmbătă, primul buchet îl leg împreună cu voi.",
      "Intrați pe sub copertina cu dungi. O să miroasă a mai.",
    ],
    countdown: "Până deschidem vitrina",
    scheduleTitle: "De dimineață între flori",
    schedule: [
      ["10:00", "Cafea pe trotuar", "În fața florăriei"],
      ["10:30", "Turul florilor", "La masa de lucru"],
      ["11:00", "Atelier de buchete", "În curtea interioară"],
      ["13:00", "Portrete cu flori", "Lângă vitrină"],
    ],
    places: [["Casa Bujorilor", "Strada Florilor 15, Timișoara"]],
    rsvp: [
      "Îți pregătim un șorț?",
      "Lasă-ne un mesaj dacă vrei să participi și la atelierul de buchete.",
    ],
    dress: [
      "În ton cu vitrina",
      "Roz pudrat, alb sau un strop de roșu pentru fotografii.",
      ["#E98199", "#A32241", "#FFF2DA", "#78905A"],
    ],
    questions: [
      [
        "Trebuie să aduc flori?",
        "Avem tot ce îți trebuie, de la bujori la panglici.",
      ],
      ["Pot lua buchetul acasă?", "Da, îl împachetăm la finalul atelierului."],
    ],
  }),
  bowling: examples({
    story: [
      "De la birou la pistă",
      "Am pus toate departamentele într-un bol și am tras echipele la sorți. De data asta, colega de la contabilitate ține scorul doar dacă vrea.",
      "Trofeul rămâne pe biroul câștigătorilor până la revanșă.",
    ],
    countdown: "Până la prima bilă",
    scheduleTitle: "Două runde și o finală",
    schedule: [
      ["18:00", "Aflăm echipele", "La recepție"],
      ["18:30", "Prima rundă", "Pe cele patru piste"],
      ["19:15", "Schimbăm pistele", "Runda a doua"],
      ["20:00", "Finala", "Urmată de pizza"],
    ],
    places: [["Clubul Popicelor", "Strada Stadionului 7, Pitești"]],
    rsvp: [
      "Îți trecem numele pe tabelă?",
      "Spune-ne dacă joci sau vii să susții echipa din galerie.",
    ],
    dress: [
      "Gata de joc",
      "Pantaloni comozi și șosete pentru pantofii de bowling.",
      ["#B91F24", "#147071", "#FFE9B9", "#222425"],
    ],
    questions: [
      [
        "Am nevoie de pantofi speciali?",
        "Îi primești la intrare, în schimbul celor de stradă.",
      ],
      [
        "Pot veni doar la pizza?",
        "Da, scrie-ne și îți păstrăm loc la masă de la ora 20.",
      ],
    ],
  }),
  submarin: examples({
    story: [
      "O scrisoare cu opt semnături",
      "Luca a primit o scrisoare de la o caracatiță. Are opt semnături și o hartă cu un singur semn de întrebare. Acolo e ascuns tortul.",
      "Căutăm încă o mână de ajutor. Sau opt!",
    ],
    countdown: "Până ne scufundăm",
    scheduleTitle: "O aventură în adâncuri",
    schedule: [
      ["15:00", "Îmbarcarea", "Primim insigne de marinar"],
      ["15:30", "Comoara pierdută", "Urmărim harta"],
      ["16:30", "Baloane de săpun", "În grădina albastră"],
      ["17:00", "Tortul", "Șase lumânări de stins"],
    ],
    places: [["Clubul Delfinilor", "Strada Corabiei 6, Constanța"]],
    rsvp: [
      "Câți marinari vin?",
      "Spuneți-ne câți copii și câți adulți urcă la bord și ce alergii alimentare să avem în vedere.",
    ],
    dress: [
      "În culorile mării",
      "Tricouri cu dungi și șosete pentru spațiul de joacă.",
      ["#087995", "#FF9032", "#FED143", "#C2F3E6"],
    ],
    questions: [
      [
        "Avem nevoie de costum de baie?",
        "Nu, explorăm oceanul prin jocuri, pe uscat.",
      ],
      [
        "Rămânem și noi, părinții?",
        "Da, vă așteptăm la masa de lângă zona de joacă.",
      ],
    ],
  }),
  caseta: examples({
    story: [
      "O cutie din pod",
      "Am găsit într-o cutie prima mea casetă, elastice de păr cu sclipici și poze de la serbări. Pe una din poze scria mare, cu pixul, «Daria face trei ani». Am adăugat un zero.",
      "Adu o fotografie din copilărie. Încercăm să ghicim cine e în ea.",
    ],
    countdown: "Până apăsăm pe play",
    scheduleTitle: "Fața A și fața B",
    schedule: [
      ["19:00", "Fața A", "Poze cu bliț la intrare"],
      ["20:00", "Ghicește copilul", "Deschidem cutia cu poze"],
      ["21:00", "Fața B", "Dans în lumini neon"],
      ["22:30", "Tortul", "Treizeci de lumânări"],
    ],
    places: [["Studio Violet", "Strada Fabricii 30, Cluj-Napoca"]],
    rsvp: [
      "Dai play cu mine?",
      "Scrie-mi ce piesă ai pune prima pe o casetă pentru petrecere.",
    ],
    dress: [
      "Ca în pozele vechi",
      "Blugi largi, jachete colorate și ochelari cu lentile mici.",
      ["#CFFF45", "#FF53CA", "#6D1AAC", "#201235"],
    ],
    questions: [
      [
        "Fotografia trebuie tipărită?",
        "Da, pune-o într-un plic fără nume la intrare.",
      ],
      ["Pot veni cu cineva?", "Sigur, treceți ambele nume în mesaj."],
    ],
  }),
  rulota: examples({
    story: [
      "Casa noastră are roți",
      "Ne-am vândut canapeaua, am păstrat ibricul și am făcut loc pentru două biciclete. Înainte să plecăm pentru un an cu rulota, mai avem o oprire în curtea prietenilor.",
      "Pe ușa frigiderului am lăsat loc pentru o fotografie cu voi.",
    ],
    countdown: "Până ne luăm rămas-bun",
    scheduleTitle: "Seara dinaintea plecării",
    schedule: [
      ["17:00", "Turul rulotei", "În curte"],
      ["18:00", "Picnic", "Pe pături, sub nuc"],
      ["19:30", "Harta prietenilor", "Punem câte un ac pe hartă"],
      ["20:30", "Poza de grup", "Pe treapta rulotei"],
    ],
    places: [["Curtea cu nuc", "Strada Viilor 24, Brașov"]],
    rsvp: [
      "Ne vedem înainte să plecăm?",
      "Spune-ne câți veniți și ce loc să trecem pe harta noastră.",
    ],
    dress: [
      "De picnic",
      "Ceva comod pentru stat pe iarbă și un pulover pentru seară.",
      ["#B94D2F", "#E1944A", "#FFDCB6", "#754235"],
    ],
    questions: [
      [
        "Ce aducem pentru drum?",
        "O carte poștală cu adresa voastră, ca să știm unde să vă scriem.",
      ],
      [
        "Cum vă urmărim călătoria?",
        "La picnic vă arătăm albumul în care vom aduna fotografiile.",
      ],
    ],
  }),
  cacao: examples({
    story: [
      "Ce auzi când rupi o tabletă?",
      "Începem cu o bucată de ciocolată simplă. Ascultăm cum se rupe, îi urmărim luciul și încercăm să-i descriem aroma înainte să vedem eticheta.",
      "La final deschidem cutia cu praline făcute în dimineața aceea.",
    ],
    countdown: "Până la prima pralină",
    scheduleTitle: "Patru gusturi pe rând",
    schedule: [
      ["16:00", "Boabele de cacao", "La masa de sortare"],
      ["16:30", "Degustare în orb", "Trei origini diferite"],
      ["17:15", "Prima pralină", "Demonstrație de umplere"],
      ["18:00", "Cutia pentru acasă", "Alegem patru arome"],
    ],
    places: [["Atelierul de ciocolată", "Strada Turnului 9, Sibiu"]],
    rsvp: [
      "Câte cutii pregătim?",
      "Spune-ne câte persoane vin și ce alergii alimentare să discutăm înainte de degustare.",
    ],
    dress: [
      "În tonuri calde",
      "Un șorț te așteaptă la atelier. Te rugăm să eviți parfumurile puternice.",
      ["#3B1A0E", "#8B492B", "#D5A660", "#F6DFC1"],
    ],
    questions: [
      [
        "Pot vedea lista ingredientelor?",
        "Da, îți trimitem lista la cerere înainte de atelier.",
      ],
      [
        "Trebuie să știu să fac praline?",
        "Nu, ciocolatierul explică fiecare etapă și lucrează alături de noi.",
      ],
    ],
  }),
} satisfies Record<Prism, ReturnType<typeof examples>>;
