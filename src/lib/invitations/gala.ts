import { examples } from "./programme";
export const gala = {
  cristal15: {
    event: "anniversary",
    name: "Lumina de cristal",
    description: "Nuntă de cristal · Reflexii de prismă pe catifea lila",
    action: "Privește prin cristal",
    names: "Alina & Victor",
    eyebrow: "15 ani de la nuntă",
    button: "Vin să sărbătorim",
    agenda: "Seara aniversară",
    accent: "#513675",
    background: "#422959",
    surface: "#F2EAFE",
    text: "#32213E",
    foil: "#5B3978",
  },
  timbre: {
    event: "wedding",
    name: "Poșta de pe coastă",
    description:
      "Anunț de nuntă în străinătate · Timbre gravate și poștă aeriană",
    action: "Ridică timbrul",
    names: "Dora & Teo",
    eyebrow: "Păstrați data nunții",
    button: "Păstrăm data liberă",
    agenda: "Planul de călătorie",
    accent: "#8A211E",
    background: "#223C56",
    surface: "#FCF1D9",
    text: "#1B3244",
    foil: "#812727",
  },
  safari: {
    event: "private_party",
    name: "Safari pe roți",
    description: "Bun venit acasă pentru bebeluș · Jucării sculptate în lemn",
    action: "Trage girafa de sfoară",
    names: "Bun venit, Eric",
    eyebrow: "Prima întâlnire cu familia",
    button: "Venim să-l cunoaștem",
    agenda: "Vizita la noi",
    accent: "#38522B",
    background: "#334322",
    surface: "#EAF1D2",
    text: "#263922",
    foil: "#71441C",
  },
  opera: {
    event: "other",
    name: "Loja de catifea",
    description: "Premieră de operă · Pictură teatrală în carmin și aur",
    action: "Privește prin binoclu",
    names: "La premieră",
    eyebrow: "Deschiderea stagiunii",
    button: "Rezerv în sală",
    agenda: "Programul premierei",
    accent: "#FFDE97",
    background: "#510F18",
    surface: "#420913",
    text: "#FFF1D8",
    foil: "#F4CC7E",
  },
  baschet: {
    event: "fundraiser",
    name: "Trei la trei",
    description: "Turneu caritabil de baschet · Colaj urban în tuș și raster",
    action: "Aruncă la coș",
    names: "Coșuri pentru școală",
    eyebrow: "Baschet de stradă 3×3",
    button: "Intru în joc",
    agenda: "Meciurile zilei",
    accent: "#25221F",
    background: "#211F1B",
    surface: "#F5EBDD",
    text: "#201C19",
    foil: "#8D2F0C",
  },
  inghetata: {
    event: "corporate",
    name: "Cireașa de pe cornet",
    description: "Deschidere de gelaterie · Afiș italian pastel din anii ’60",
    action: "Alege prima cupă",
    names: "Dolce Mica",
    eyebrow: "Deschidem gelateria",
    button: "Vin la degustare",
    agenda: "Prima zi la tejghea",
    accent: "#8B1939",
    background: "#245847",
    surface: "#DBF3DA",
    text: "#163D31",
    foil: "#853041",
  },
  domino: {
    event: "private_party",
    name: "Piesă cu piesă",
    description: "Seară de jocuri de societate · Geometrie Bauhaus în lemn",
    action: "Răstoarnă prima piesă",
    names: "Seara de jocuri",
    eyebrow: "La masa prietenilor",
    button: "Intru în joc",
    agenda: "Rundele serii",
    accent: "#202021",
    background: "#7B1512",
    surface: "#FFF1D8",
    text: "#1D2023",
    foil: "#94251B",
  },
  scoala: {
    event: "other",
    name: "Primul clopoțel",
    description: "Prima zi de școală · Acuarelă și creion pe hârtie de desen",
    action: "Sună clopoțelul",
    names: "Clasa pregătitoare",
    eyebrow: "Bun venit la școală",
    button: "Venim la deschidere",
    agenda: "Prima dimineață",
    accent: "#234973",
    background: "#714928",
    surface: "#FFF3D6",
    text: "#25384B",
    foil: "#7B4017",
  },
  angrenaj: {
    event: "corporate",
    name: "Mecanismul celor 20 de ani",
    description:
      "Aniversare de companie · Mecanică de precizie în alamă și oțel",
    action: "Pune roata în mișcare",
    names: "Două decenii",
    eyebrow: "20 de ani de inginerie",
    button: "Confirm participarea",
    agenda: "Programul aniversar",
    accent: "#F9D48E",
    background: "#0A1D34",
    surface: "#0C192D",
    text: "#F1F4F8",
    foil: "#F2CC88",
  },
  lumini: {
    event: "festival",
    name: "Grădina meduzelor",
    description: "Festival de lumini · Instalații din mătase fluorescentă",
    action: "Aprinde felinarul",
    names: "Noaptea de lumină",
    eyebrow: "Festival în grădina lacului",
    button: "Rezerv turul",
    agenda: "Traseul de seară",
    accent: "#80F3FA",
    background: "#071237",
    surface: "#080F35",
    text: "#F1F5FF",
    foil: "#F5ACFF",
  },
} as const;
export type Gala = keyof typeof gala;
export function isGala(id: string): id is Gala {
  return Object.hasOwn(gala, id);
}
export const galaDates = {
  cristal15: {
    date: "12 iunie 2027",
    iso: "2027-06-12",
    deadline: "15 mai 2027",
  },
  timbre: {
    date: "4 septembrie 2027",
    iso: "2027-09-04",
    deadline: "1 martie 2027",
  },
  safari: { date: "16 mai 2027", iso: "2027-05-16", deadline: "9 mai 2027" },
  opera: {
    date: "1 octombrie 2027",
    iso: "2027-10-01",
    deadline: "15 septembrie 2027",
  },
  baschet: {
    date: "26 iunie 2027",
    iso: "2027-06-26",
    deadline: "12 iunie 2027",
  },
  inghetata: {
    date: "22 mai 2027",
    iso: "2027-05-22",
    deadline: "15 mai 2027",
  },
  domino: {
    date: "20 februarie 2027",
    iso: "2027-02-20",
    deadline: "14 februarie 2027",
  },
  scoala: {
    date: "6 septembrie 2027",
    iso: "2027-09-06",
    deadline: "30 august 2027",
  },
  angrenaj: {
    date: "15 octombrie 2027",
    iso: "2027-10-15",
    deadline: "1 octombrie 2027",
  },
  lumini: {
    date: "28 august 2027",
    iso: "2027-08-28",
    deadline: "20 august 2027",
  },
} satisfies Record<Gala, { date: string; iso: string; deadline: string }>;
export const galaCopy = {
  cristal15: examples({
    story: [
      "Paharele din vitrină",
      "La nuntă am primit două pahare de cristal. Le-am folosit în fiecare an pe 12 iunie, chiar și în vara în care am sărbătorit pe cutii de mutat. Acum scoatem tot serviciul.",
      "Anul acesta vrem să ciocnim cu voi.",
    ],
    countdown: "Până la primul toast",
    scheduleTitle: "O seară în trei fotografii",
    schedule: [
      ["17:00", "Portretul de familie", "Pe treptele terasei"],
      ["18:00", "Albumul din 2012", "În salonul oglinzilor"],
      ["19:00", "Cina aniversară", "La masa lungă"],
      ["21:00", "Dansul de atunci", "Sub candelabru"],
    ],
    places: [["Salonul Oglinzilor", "Strada Cetății 15, Sibiu"]],
    rsvp: [
      "Vă păstrăm două pahare?",
      "Spuneți-ne câți veniți și ce melodie vă amintește de nunta noastră.",
    ],
    dress: [
      "Lila și argint",
      "Un detaliu argintiu va prinde lumina candelabrului în fotografia de grup.",
      ["#D2BDEB", "#767089", "#F4F1FF", "#593D73"],
    ],
    questions: [
      [
        "Aducem un cadou?",
        "Ne-ar bucura o fotografie cu noi pe care n-am mai văzut-o.",
      ],
      ["Vin și copiii?", "Da, pregătim un colț pentru ei lângă ring."],
    ],
  }),
  timbre: examples({
    story: [
      "Vă scriem de pe coastă",
      "La primul drum împreună am uitat să punem timbru pe vederi. De data aceasta ne-am ocupat întâi de timbru. Am ales un colț din Liguria pentru nunta noastră și vrem să aveți timp să vă faceți planuri.",
      "Puneți deoparte primul weekend din septembrie.",
    ],
    countdown: "Până ne vedem în Italia",
    scheduleTitle: "Sâmbăta nunții, pe scurt",
    schedule: [
      ["15:00", "Întâlnire în port", "Lângă debarcader"],
      ["16:00", "Ceremonia", "În grădina vilei"],
      ["18:00", "Aperitiv", "Pe terasa cu lămâi"],
      ["20:00", "Cina", "La lumina felinarelor"],
    ],
    places: [
      ["Portul vechi", "Piazza Martiri dell’Olivetta, Portofino"],
      ["Vila de pe coastă", "Via Roma 8, Portofino"],
    ],
    rsvp: [
      "Credeți că ajungeți?",
      "Ne ajută un răspuns orientativ pentru cazare. Revenim în primăvară pentru confirmarea finală.",
    ],
    dress: [
      "Cu gândul la mare",
      "In deschis la culoare, albastru marin și pantofi comozi pentru străduțele pietruite.",
      ["#24475F", "#B84432", "#F0DAA3", "#F8F3DE"],
    ],
    questions: [
      [
        "Trebuie să rezervăm deja?",
        "Nu încă. În martie trimitem lista de pensiuni și opțiunile de transport.",
      ],
      [
        "Când vine invitația completă?",
        "În aprilie, împreună cu orele definitive și detaliile pentru copii.",
      ],
    ],
  }),
  safari: examples({
    story: [
      "Prima jucărie de la bunicul",
      "Cât timp l-am așteptat pe Eric, bunicul a meșterit o girafă cu roți. Apoi un elefant și o zebră. Acum avem o mică savană pe covor și un nou membru al familiei de prezentat.",
      "Vă invităm la o vizită scurtă, între două reprize de somn.",
    ],
    countdown: "Până faceți cunoștință",
    scheduleTitle: "O după-amiază liniștită",
    schedule: [
      ["15:00", "Ceai în grădină", "Sub salcâm"],
      ["15:30", "Îl cunoaștem pe Eric", "În camera cu jucării"],
      ["16:00", "Amintiri pentru mai târziu", "Scriem în album"],
    ],
    places: [["La noi acasă", "Strada Salcâmilor 6, Târgu Mureș"]],
    rsvp: [
      "Cine vine în vizită?",
      "Spuneți-ne câți veniți și la ce oră credeți că ajungeți.",
    ],
    dress: [
      "Ca acasă",
      "Bumbac moale și șosete pentru cine se așază pe covor.",
      ["#879C49", "#E3B76C", "#F9E8BF", "#53482E"],
    ],
    questions: [
      [
        "Ce putem aduce?",
        "O poveste scurtă sau o amintire pentru albumul lui Eric.",
      ],
      [
        "Putem face poze?",
        "Facem noi o fotografie împreună și v-o trimitem după vizită.",
      ],
    ],
  }),
  opera: examples({
    story: [
      "Dincolo de fosă",
      "Înainte să intre publicul, dirijorul va deschide partitura pe care s-au adunat însemnările unei veri întregi. Vă invităm în foaier să descoperiți cum a prins formă premiera.",
      "Apoi se sting luminile și rămâne doar scena.",
    ],
    countdown: "Până la prima ridicare de baghetă",
    scheduleTitle: "O seară în două acte",
    schedule: [
      ["18:00", "Întâlnire cu dirijorul", "În foaier"],
      ["19:00", "Actul întâi", "Sala mare"],
      ["20:05", "Pauză", "În galeria de portrete"],
      ["20:30", "Actul al doilea", "Sala mare"],
    ],
    places: [["Teatrul Liric", "Piața Teatrului 3, Craiova"]],
    rsvp: [
      "Câte locuri vă rezervăm?",
      "Spuneți-ne dacă preferați parterul sau balconul și dacă aveți nevoie de acces fără trepte.",
    ],
    dress: [
      "Ținută de premieră",
      "Culori profunde și un accesoriu auriu, în ton cu sala.",
      ["#771728", "#D2AE6B", "#130E13", "#F7E5CB"],
    ],
    questions: [
      [
        "Unde găsim invitațiile?",
        "La masa din foaier, pe numele folosit la confirmare.",
      ],
      [
        "Când se încheie spectacolul?",
        "Ultimele aplauze sunt estimate pentru ora 21:40.",
      ],
    ],
  }),
  baschet: examples({
    story: [
      "Terenul din spatele școlii",
      "Primul nostru coș a fost un cerc de metal prins pe un panou de lemn. Acum vrem să lăsăm copiilor două panouri noi. Strângem banii pe terenul pe care am învățat să jucăm.",
      "Trei prieteni fac o echipă. O tribună întreagă poate schimba terenul.",
    ],
    countdown: "Până la primul fluier",
    scheduleTitle: "De la grupe la finală",
    schedule: [
      ["09:00", "Validarea echipelor", "La cortul portocaliu"],
      ["10:00", "Meciurile din grupe", "Pe ambele terenuri"],
      ["13:00", "Concurs de aruncări", "Deschis și publicului"],
      ["16:00", "Finala", "Pe terenul central"],
    ],
    places: [["Curtea școlii", "Strada Sportului 3, Oradea"]],
    rsvp: [
      "Pe teren sau în tribună?",
      "Dacă joci, lasă-ne numele echipei și ale celor trei jucători. Poți veni și să încurajezi.",
    ],
    dress: [
      "De teren",
      "Tricouri de aceeași culoare pentru coechipieri și încălțăminte sport.",
      ["#FF6A16", "#25211D", "#ECE4D8", "#A29B91"],
    ],
    questions: [
      [
        "Cum pot contribui?",
        "La standul asociației de părinți găsești proiectul și cutia pentru donații.",
      ],
      [
        "Pot veni fără echipă?",
        "Da, la ora 9 formăm echipe și din jucătorii înscriși individual.",
      ],
    ],
  }),
  inghetata: examples({
    story: [
      "Un cărucior și trei arome",
      "La primul test, fisticul a câștigat cu un vot în fața căpșunilor. Vanilia a dispărut din cutie înainte să apucăm s-o numărăm. Sâmbătă le punem din nou la încercare.",
      "A patra aromă o alegeți voi.",
    ],
    countdown: "Până scoatem cornetele",
    scheduleTitle: "Pe terasa cu dungi",
    schedule: [
      ["11:00", "Deschidem vitrina", "Primele cupe"],
      ["12:00", "Cum facem cornetele", "Demonstrație la tejghea"],
      ["13:30", "Votul aromelor", "Cu jetoane colorate"],
      ["15:00", "Anunțăm câștigătoarea", "Pe terasă"],
    ],
    places: [["Gelateria Dolce Mica", "Bulevardul Tomis 22, Constanța"]],
    rsvp: [
      "Îți păstrăm un cornet?",
      "Spune-ne câți veniți și ce aromă ai vrea să găsești în vitrină.",
    ],
    dress: [
      "Pastel de vară",
      "Mentă, vanilie sau roz căpșună pentru poza de la cărucior.",
      ["#BCE7C8", "#EE91A2", "#F6DEA0", "#BF2633"],
    ],
    questions: [
      [
        "Unde găsesc ingredientele?",
        "Lista ingredientelor și a alergenilor este la tejghea.",
      ],
      [
        "Când putem gusta aroma aleasă?",
        "O pregătim duminică dimineață, pentru a doua zi de la deschidere.",
      ],
    ],
  }),
  domino: examples({
    story: [
      "Masa care se lungește",
      "A început cu un domino și patru scaune în bucătărie. Acum avem două mese, un dulap cu jocuri și vecini care se oferă să arbitreze.",
      "Adu jocul pe care tot încerci să-l explici la petreceri.",
    ],
    countdown: "Până împărțim piesele",
    scheduleTitle: "Trei mese, trei runde",
    schedule: [
      ["18:00", "Încălzirea", "O rundă de domino"],
      ["18:45", "Alegem jocurile", "Grupuri de câte patru"],
      ["20:00", "Pauza de pizza", "În bucătărie"],
      ["20:45", "Schimbăm mesele", "Ultima rundă"],
    ],
    places: [["La Lia și Paul", "Strada Paris 18, Cluj-Napoca"]],
    rsvp: [
      "Îți facem loc la masă?",
      "Scrie-ne câți veniți și dacă aduceți un joc, ca să nu scoatem două cutii la fel.",
    ],
    dress: [
      "Pentru o seară acasă",
      "Vino comod și alege o culoare pentru pionul tău.",
      ["#1A1B1F", "#B62216", "#113F90", "#F5CD4B"],
    ],
    questions: [
      ["Dacă nu știu regulile?", "Explicăm fiecare joc înainte să începem."],
      [
        "Se joacă pe echipe?",
        "La ultima masă da. Tragem perechile la sorți după pauză.",
      ],
    ],
  }),
  scoala: examples({
    story: [
      "Un loc pentru fiecare",
      "În fiecare bancă așteaptă o frunză de hârtie. Pe ea vom scrie împreună numele fiecărui copil. Până la prânz, copacul din clasă va avea toate frunzele.",
      "Părinții sunt invitați să ne ajute cu primele litere.",
    ],
    countdown: "Până la primul clopoțel",
    scheduleTitle: "Din curte până în bancă",
    schedule: [
      ["09:00", "Întâlnirea clasei", "Sub arțarul din curte"],
      ["09:30", "Deschiderea", "Pe treptele școlii"],
      ["10:00", "Copacul cu nume", "În sala de la parter"],
      ["10:45", "Fotografia clasei", "În curte"],
    ],
    places: [["Școala de lângă parc", "Aleea Arțarilor 4, Piatra Neamț"]],
    rsvp: [
      "Cine îl însoțește pe școlar?",
      "Vă rugăm să ne scrieți numele copilului și câți adulți îl însoțesc.",
    ],
    dress: [
      "O dimineață de toamnă",
      "Haine comode și o jachetă pentru întâlnirea din curte.",
      ["#426A9A", "#E4AE39", "#A7572B", "#F4E4C0"],
    ],
    questions: [
      [
        "Aducem ghiozdanul?",
        "Da, copiii vor primi o mapă pentru primele lor desene.",
      ],
      [
        "Pe unde intrăm?",
        "Folosim poarta mică dinspre parc. Ne recunoașteți după fundele albastre.",
      ],
    ],
  }),
  angrenaj: examples({
    story: [
      "Prima piesă",
      "Am păstrat primul angrenaj ieșit din atelier în 2007. La aniversare îl așezăm lângă prototipul la care lucrează cea mai nouă echipă a noastră.",
      "Între ele, o masă lungă pentru toți cei care au lucrat aici.",
    ],
    countdown: "Până ne reunim",
    scheduleTitle: "De la atelier la gală",
    schedule: [
      ["16:00", "Turul atelierului", "Intrarea dinspre curte"],
      ["17:00", "Douăzeci de prototipuri", "Expoziție în hala veche"],
      ["18:00", "Premiile echipei", "Pe scena principală"],
      ["19:30", "Cina aniversară", "În sala de evenimente"],
    ],
    places: [
      ["Hala de prototipuri", "Strada Industriei 20, Brașov"],
      ["Salonul Fabricii", "Strada Industriei 22, Brașov"],
    ],
    rsvp: [
      "Participați și la tur?",
      "Indicați dacă ajungeți de la ora 16 sau vă alăturați echipei direct la gală.",
    ],
    dress: [
      "De la tur la cină",
      "Pentru vizita în atelier vă rugăm să purtați pantofi închiși. La cină, ținuta este festivă.",
      ["#13243B", "#C6A46A", "#7F8F9F", "#ECE9DE"],
    ],
    questions: [
      [
        "Pot veni foștii colegi?",
        "Da, le rezervăm locuri la masa echipelor din care au făcut parte.",
      ],
      [
        "Cum ajungem de la hală la salon?",
        "Cele două clădiri au o curte comună și traseul este semnalizat.",
      ],
    ],
  }),
  lumini: examples({
    story: [
      "O mare printre copaci",
      "Timp de o vară, artiștii au cusut meduze uriașe din mătase și fire de lumină. Când se lasă seara, curenții de aer le poartă deasupra aleii, iar lacul dublează fiecare felinar.",
      "Încercați să găsiți meduza care își schimbă culoarea când treceți pe sub ea.",
    ],
    countdown: "Până se lasă seara",
    scheduleTitle: "De la una la o sută de lumini",
    schedule: [
      ["19:30", "Primirea vizitatorilor", "La intrarea dinspre lac"],
      ["20:15", "Aprinderea felinarelor", "Pe aleea de platani"],
      ["20:30", "Turul artiștilor", "Pornire de la pod"],
      ["21:30", "Reflexii pe lac", "Privim de pe ponton"],
    ],
    places: [["Grădina lacului", "Aleea Lacului 8, București"]],
    rsvp: [
      "Câte locuri la tur?",
      "Spune-ne câți veniți și dacă preferați traseul scurt prin grădină.",
    ],
    dress: [
      "O plimbare la apus",
      "Încălțăminte comodă și o jachetă subțire pentru malul lacului.",
      ["#102E66", "#46DCE8", "#D658D4", "#CED9FF"],
    ],
    questions: [
      [
        "Pot face fotografii?",
        "Da, fără bliț, ca să păstrăm culorile instalațiilor.",
      ],
      [
        "Cât de lung este traseul?",
        "Turul complet durează o oră. Varianta scurtă se termină la pod după 25 de minute.",
      ],
    ],
  }),
} satisfies Record<Gala, ReturnType<typeof examples>>;
