import { editions, editionCopy } from "./editions";
import { examples } from "./programme";

// The scene key is saved in invitations. Keep it independent of the display name.
export const collection = {
  amalfi: {
    event: "wedding",
    name: "Limoni di Amalfi",
    description: "Nuntă la mare · Obloane albastre și lămâi",
    action: "Deschide obloanele",
    names: "Sofia & Luca",
    eyebrow: "Nunta noastră",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#153D82",
    background: "#ACC6DE",
    surface: "#FFFAEE",
    text: "#142D55",
    foil: "#B98419",
  },
  perla: {
    event: "wedding",
    name: "Sidef",
    description: "Nuntă · Scoică și perlă pe satin",
    action: "Descoperă perla",
    names: "Iris & Matei",
    eyebrow: "Ne unim destinele",
    button: "Voi fi acolo",
    agenda: "Vezi programul",
    accent: "#803F52",
    background: "#EACDC4",
    surface: "#FFF9F5",
    text: "#603340",
    foil: "#AB7361",
  },
  bujor: {
    event: "wedding",
    name: "Fir de bujor",
    description: "Nuntă românească · Pânză cusută și brâu",
    action: "Desfă brâul",
    names: "Ilinca & Tudor",
    eyebrow: "Vă poftim la nuntă",
    button: "Vin la nuntă",
    agenda: "Rânduiala zilei",
    accent: "#8D182B",
    background: "#450E1A",
    surface: "#F9F1DF",
    text: "#501624",
    foil: "#A02630",
  },
  vie: {
    event: "wedding",
    name: "Jurăminte în vie",
    description: "Nuntă de toamnă · Verighete în catifea",
    action: "Deschide cutia",
    names: "Daria & Paul",
    eyebrow: "Spunem da",
    button: "Confirmă prezența",
    agenda: "Programul serii",
    accent: "#57273B",
    background: "#291421",
    surface: "#FCF1DD",
    text: "#462133",
    foil: "#95662F",
  },
  padure: {
    event: "baptism",
    name: "Poiana cu licurici",
    description: "Botez · Ușiță de poveste în pădure",
    action: "Deschide ușița",
    names: "Sânziana",
    eyebrow: "Botezul micuței",
    button: "Confirmă prezența",
    agenda: "Vezi programul",
    accent: "#33523B",
    background: "#18382B",
    surface: "#FFF7E5",
    text: "#283B30",
    foil: "#AB5B26",
  },
  cosmos: {
    event: "birthday",
    name: "Misiunea cosmică",
    description: "Petrecere pentru copii · Rachetă printre planete",
    action: "Lansează racheta",
    names: "Teo, 7 ani",
    eyebrow: "Petrecere în spațiu",
    button: "Vin la petrecere",
    agenda: "Planul de zbor",
    accent: "#FFAD64",
    background: "#090D29",
    surface: "#11163C",
    text: "#FFF3D6",
    foil: "#FFB961",
  },
  ceai: {
    event: "private_party",
    name: "Ceai cu fluturi",
    description: "Baby shower · Ceainic pictat și glicine",
    action: "Toarnă ceaiul",
    names: "Bebe Ilie",
    eyebrow: "În așteptarea ta",
    button: "Vin la ceai",
    agenda: "Vezi programul",
    accent: "#65407C",
    background: "#E4D5ED",
    surface: "#FBF6FF",
    text: "#4C365C",
    foil: "#8455A1",
  },
  cinema: {
    event: "other",
    name: "Prima proiecție",
    description: "Premieră de film · Rolă, proiector și bilet",
    action: "Pornește proiectorul",
    names: "Ultimul tramvai",
    eyebrow: "Premieră de scurtmetraj",
    button: "Rezervă un loc",
    agenda: "Vezi programul",
    accent: "#8C1925",
    background: "#2A0A0B",
    surface: "#FFF2CD",
    text: "#501617",
    foil: "#A6521B",
  },
  disco: {
    event: "private_party",
    name: "La miezul nopții",
    description: "Revelion · Șampanie și artificii aurii",
    action: "Deschide șampania",
    names: "Revelion",
    eyebrow: "Numărăm împreună",
    button: "Vin la petrecere",
    agenda: "Vezi programul",
    accent: "#F9D89A",
    background: "#100F10",
    surface: "#141211",
    text: "#FFF4DA",
    foil: "#D9AE5E",
  },
  atelier: {
    event: "other",
    name: "Hârtie și culoare",
    description: "Atelier creativ · Carnet cu forme decupate",
    action: "Deschide carnetul",
    names: "Atelier de colaj",
    eyebrow: "O dimineață creativă",
    button: "Vreau să particip",
    agenda: "Cum lucrăm",
    accent: "#203898",
    background: "#E34F25",
    surface: "#FFF6E0",
    text: "#202648",
    foil: "#CC4420",
  },
  ...editions,
} as const;

export type CollectionScene = keyof typeof collection;
export function isCollectionScene(id: string): id is CollectionScene {
  return Object.hasOwn(collection, id);
}

export const collectionCopy = {
  ...editionCopy,
  amalfi: examples({
    story: [
      "Sub lămâi",
      "În prima noastră vacanță am urcat trei sute de trepte după cea mai bună înghețată de lămâie. Sus am găsit și locul în care vrem să ne fim alături o viață.",
      "Păstrăm pentru voi locurile cu vedere la mare.",
    ],
    countdown: "Până la nunta de pe coastă",
    schedule: [
      ["16:00", "Jurăminte", "În grădina de lămâi"],
      ["17:00", "Aperitivo", "Pe terasă, la umbra pergolei"],
      ["19:30", "Cină și dans", "În curtea cu felinare"],
    ],
    places: [["Ceremonie și petrecere", "Villa Limone, Amalfi"]],
    rsvp: [
      "Vii cu noi pe coastă?",
      "Spune-ne câte locuri să păstrăm la masă și dacă vii cu microbuzul.",
    ],
    dress: [
      "Albăstrui și citrice",
      "În grădină sunt alei de piatră. Alege încălțări comode și o ținută de vară.",
      ["#1D4688", "#82B2D3", "#EFCE57", "#A6B377", "#E49A6B"],
    ],
    questions: [
      [
        "Cum urcăm la vilă?",
        "Microbuzul pleacă la 15:15 din piața de lângă port.",
      ],
      [
        "Unde se ține ceremonia dacă plouă?",
        "Ne întâlnim la aceeași oră în sera vilei.",
      ],
    ],
  }),
  perla: examples({
    story: [
      "Din scoică în scoică",
      "În fiecare vară plecăm de la mare cu buzunarele pline de scoici. Anul acesta ne întoarcem pe plaja noastră ca să ne facem o promisiune.",
      "La apus, ne vedem pe nisip.",
    ],
    countdown: "Până ne vedem la mare",
    schedule: [
      ["16:00", "Bun venit", "Pe ponton"],
      ["17:00", "Ceremonia", "La malul mării"],
      ["19:00", "Primul dans", "În pavilion"],
    ],
    places: [["Pontonul alb", "Plaja Corbu, Constanța"]],
    rsvp: [
      "Ne vedem la mal?",
      "Te rugăm să ne spui dacă ai nevoie de transport din oraș.",
    ],
    dress: [
      "Tonuri de sidef",
      "Mătase, in sau voal, în culorile apusului. Ia și un șal pentru seara pe ponton.",
      ["#AD7880", "#E5B5B1", "#DBC8BE", "#ABBAC5", "#858192"],
    ],
    questions: [
      [
        "Se poate ajunge cu căruciorul?",
        "De la parcare până la pavilion există o alee din lemn.",
      ],
    ],
  }),
  bujor: examples({
    story: [
      "La noi acasă",
      "Bunica ne-a cusut pe același ștergar doi bujori. Îl așezăm la masa de nuntă, lângă pâinea pe care o vom împărți cu voi.",
      "Să ne țină hora până în zori!",
    ],
    countdown: "Până la horă",
    schedule: [
      ["16:00", "Cununia", "În biserica de lemn"],
      ["17:30", "Alaiul", "Pornim împreună spre șură"],
      ["18:00", "Hora mirilor", "Cu taraf și voie bună"],
    ],
    places: [
      ["Biserica de lemn", "Breb, Maramureș"],
      ["Șura cu bujori", "Ulița Morii, Breb"],
    ],
    rsvp: [
      "Te prindem în horă?",
      "Dă-ne de veste câți veniți, să vă așezăm împreună.",
    ],
    dress: [
      "Cu un strop de tradiție",
      "Dacă ai o ie dragă sau un brâu țesut, poartă-l cu noi.",
      ["#8C142A", "#BA373C", "#E9DAB9", "#596341", "#211D21"],
    ],
    questions: [
      [
        "Trebuie să venim în costum popular?",
        "Nu, bucuria de a fi împreună e de ajuns.",
      ],
      [
        "Cum ajungem de la biserică la șură?",
        "Mergem pe jos, în alai. Drumul durează zece minute.",
      ],
    ],
  }),
  vie: examples({
    story: [
      "În lumina toamnei",
      "La capătul unui rând de vie, într-o după-amiază de septembrie, a venit întrebarea. Acum vă așteptăm în același loc să ne auziți răspunsul.",
      "Ridicăm primul pahar împreună.",
    ],
    countdown: "Până la jurăminte",
    schedule: [
      ["16:00", "Ceremonia", "Pe dealul cu viță"],
      ["17:00", "Fotografii", "La foișor"],
      ["19:00", "Cina", "În sala cu butoaie"],
    ],
    places: [["Domeniul dintre vii", "Dealu Mare, Prahova"]],
    rsvp: [
      "Ciocnim un pahar?",
      "Spune-ne dacă rămâi peste noapte, ca să putem rezerva camerele.",
    ],
    dress: [
      "Culorile viei",
      "Vișiniu, arămiu și verde măsliniu. Seara se lasă răcoare pe deal.",
      ["#532139", "#A0473B", "#BF803E", "#D7B784", "#646642"],
    ],
    questions: [
      [
        "La ce oră pleacă microbuzul?",
        "Prima cursă spre pensiune pleacă la miezul nopții. Următoarea este la ora două.",
      ],
    ],
  }),

  padure: examples({
    story: [
      "O poveste cât un degețel",
      "Diminețile noastre încep acum cu un zâmbet mic și două mâini care ne caută. Vrem să o cunoașteți și voi pe cea care ne-a schimbat lumea.",
      "Faceți loc la povești pentru încă un pui de om.",
    ],
    countdown: "Până în ziua botezului",
    schedule: [
      ["12:00", "Slujba de botez", "Alături de nași"],
      ["13:30", "Fotografii în familie", "La umbra stejarului"],
      ["14:00", "Masa de prânz", "În poiană"],
    ],
    places: [
      ["Biserica din sat", "Râșnov, Brașov"],
      ["Poiana cu stejari", "Valea Glăjăriei, Râșnov"],
    ],
    rsvp: [
      "Veniți în poiană?",
      "Spuneți-ne câți adulți și copii vin și câte scaune pentru cei mici să pregătim.",
    ],
    dress: [
      "Nuanțe de pădure",
      "Verde mușchi, miere și scorțișoară, în ținute lejere pentru iarbă.",
      ["#2B523B", "#98A881", "#EBC68C", "#BE6F37", "#A4472B"],
    ],
    questions: [
      [
        "Unde putem schimba bebelușii?",
        "Camera de lângă terasă e rezervată părinților și celor mici.",
      ],
      [
        "Avem loc pentru cărucioare?",
        "Da, pe veranda acoperită de lângă intrare.",
      ],
    ],
  }),
  cosmos: examples({
    story: [
      "Se caută echipaj",
      "Am încheiat încă un tur în jurul Soarelui. Am nevoie de prieteni pentru o misiune foarte serioasă.",
      "Trebuie să găsim tortul dispărut pe Saturn!",
    ],
    countdown: "Până la lansare",
    schedule: [
      ["16:00", "Pregătirea echipajului", "Ne facem insigne de astronauți"],
      ["16:30", "Explorăm planetele", "Joc de echipă"],
      ["18:00", "Misiune îndeplinită", "Tort și lumânări"],
    ],
    places: [["Baza de lansare", "Clubul Micilor Exploratori, București"]],
    rsvp: [
      "Te îmbarci?",
      "Spune-ne câți copii vin și dacă trebuie să ținem cont de alergii alimentare.",
    ],
    dress: [
      "Echipament de zbor",
      "Tricou, pantaloni comozi și șosete antiderapante pentru joacă.",
      ["#20296A", "#4496CB", "#F5A245", "#F0694B", "#F2D85B"],
    ],
    questions: [
      [
        "Pot rămâne și părinții?",
        "Bineînțeles. Avem o masă pentru adulți lângă spațiul de joacă.",
      ],
      ["Când îi luăm pe cei mici?", "Ne întoarcem pe Pământ la 18:30."],
    ],
  }),
  ceai: examples({
    story: [
      "Înainte să te cunoaștem",
      "Până apare și cel mai mic invitat, ne adunăm la o ceașcă de ceai să-i scriem primele urări.",
      "Un rând de la tine va intra în albumul lui.",
    ],
    countdown: "Până la ceai",
    schedule: [
      ["16:00", "Ceai și tarte", "În grădina de iasomie"],
      ["16:45", "Scrisori pentru bebe", "Hârtia și plicurile sunt pe masă"],
      ["17:30", "O fotografie împreună", "Sub glicină"],
    ],
    places: [["Ceainăria Violet", "Grădina Icoanei, București"]],
    rsvp: [
      "Păstrăm o ceașcă?",
      "Lasă-ne un răspuns ca să pregătim locul tău la masă.",
    ],
    dress: [
      "Pasteluri de grădină",
      "Dacă îți plac imprimeurile florale, e momentul lor.",
      ["#806497", "#C6A7DC", "#F6D6D8", "#F6E5B1", "#ACC7A1"],
    ],
    questions: [
      [
        "Ce să aduc?",
        "Dacă vrei, adu o fotografie cu tine în copilărie, pentru jocul de ghicit.",
      ],
      [
        "Pot veni cu cei mici?",
        "Da, îi așteptăm cu limonadă și creioane colorate.",
      ],
    ],
  }),
  cinema: examples({
    story: [
      "Dincolo de cadru",
      "Într-o noapte, am mers cu ultimul tramvai până la capătul liniei. Din poveștile auzite pe drum s-a născut un film de douăzeci de minute.",
      "Vino la prima proiecție și rămâi la povești cu echipa.",
    ],
    countdown: "Până se sting luminile",
    schedule: [
      ["19:00", "Primirea invitaților", "În foaier"],
      ["19:30", "Proiecția", "Sala mare"],
      ["20:00", "Dialog cu echipa", "Întrebări din public"],
    ],
    places: [["Cinema Central", "Piața Unirii, Cluj-Napoca"]],
    rsvp: [
      "Ne vedem în sală?",
      "Anunță-ne dacă vii cu cineva ca să vă păstrăm locuri alăturate.",
    ],
    dress: [
      "Covorul roșu",
      "O ținută de seară sau un accesoriu inspirat din filmul tău preferat.",
      ["#241518", "#82303A", "#B54232", "#C49452", "#EEC99A"],
    ],
    questions: [
      [
        "Am nevoie de bilet tipărit?",
        "Nu. La intrare te căutăm pe lista de confirmări după nume.",
      ],
      [
        "Pot veni după începerea filmului?",
        "După stingerea luminilor, accesul se reia la discuția cu echipa.",
      ],
    ],
  }),
  disco: examples({
    story: [
      "Un ultim dans în decembrie",
      "Am păstrat ultima seară din an pentru oamenii cu care vrem să o petrecem și pe prima din anul viitor.",
      "La miezul nopții ne găsești pe terasă.",
    ],
    countdown: "Până începe petrecerea",
    schedule: [
      ["20:00", "Un pahar de bun venit", "În salon"],
      ["21:00", "Cina festivă", "La masa lungă"],
      ["00:00", "La mulți ani!", "Pe terasă, sub artificii"],
    ],
    places: [["Salonul de la etaj", "Casa de pe Deal, Sibiu"]],
    rsvp: [
      "Numărăm împreună?",
      "Spune-ne câte locuri rezervăm și dacă alegi meniul vegetarian.",
    ],
    dress: [
      "Negru și auriu",
      "Poartă ceva în care poți dansa și pune deoparte un palton pentru terasă.",
      ["#161518", "#6E624B", "#CD9F4F", "#F7DFAD", "#EEE9DF"],
    ],
    questions: [
      [
        "Cum ne întoarcem în oraș?",
        "De la ora unu, un microbuz pleacă la fiecare oră din fața salonului.",
      ],
    ],
  }),
  atelier: examples({
    story: [
      "O masă plină de idei",
      "Pornim de la reviste vechi, hârtii colorate și o pereche de foarfece. Până la prânz, fiecare va avea un mic afiș de luat acasă.",
      "Nu trebuie să știi să desenezi.",
    ],
    countdown: "Până deschidem atelierul",
    schedule: [
      ["10:00", "Cafea și materiale", "Alegem culorile"],
      ["10:30", "Tăiem și compunem", "Demonstrație și lucru individual"],
      ["12:00", "Expoziție de o zi", "Ne vedem lucrările pe perete"],
    ],
    places: [["Studioul de hârtie", "Piața Traian, Timișoara"]],
    rsvp: [
      "Îți pregătim o masă?",
      "Confirmă participarea ca să îți pregătim un set de materiale.",
    ],
    dress: [
      "Haine de lucru",
      "Un tricou pe care nu te superi dacă ajunge puțină vopsea.",
      ["#223A9E", "#E95224", "#F8C530", "#FFEDC4", "#252527"],
    ],
    questions: [
      [
        "Ce materiale aduc?",
        "Găsești hârtie, lipici și foarfece la atelier. Poți aduce fotografii de care te poți despărți.",
      ],
      [
        "Pot să vin dacă sunt la început?",
        "Da. Lucrăm pas cu pas, de la prima formă până la afiș.",
      ],
    ],
  }),
} satisfies Record<CollectionScene, ReturnType<typeof examples>>;
