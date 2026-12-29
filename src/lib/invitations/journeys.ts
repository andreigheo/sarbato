import { ceremonies, ceremonyCopy } from "./ceremonies";
import { fantasies, fantasyCopy } from "./fantasies";
import { examples } from "./programme";

export const journeys = {
  expres: {
    event: "wedding",
    name: "Expresul de seară",
    description: "Nuntă în tren · Locomotivă Art Deco și viaduct în Alpi",
    action: "Urcă în tren",
    names: "Daria & Vlad",
    eyebrow: "Trenul nunții noastre",
    button: "Rezervă-mi locul",
    agenda: "Opririle trenului",
    accent: "#FFCF7C",
    background: "#07121F",
    surface: "#0C1C30",
    text: "#FFF3D7",
    foil: "#EDBD76",
  },
  nuferi: {
    event: "wedding",
    name: "Lacul cu nuferi",
    description: "Nuntă pe malul apei · Lebede și nuferi în ulei",
    action: "Atinge apa",
    names: "Ilinca & Tudor",
    eyebrow: "Nunta de pe lac",
    button: "Vin la nuntă",
    agenda: "Vezi programul",
    accent: "#205348",
    background: "#25483D",
    surface: "#FAF6E9",
    text: "#183F3F",
    foil: "#A95660",
  },
  riad: {
    event: "wedding",
    name: "Felinarul din Marrakech",
    description: "Nuntă în Maroc · Felinar de alamă și mozaic",
    action: "Aprinde felinarul",
    names: "Soraya & Gabriel",
    eyebrow: "Jurăminte la apus",
    button: "Venim cu drag",
    agenda: "Seara noastră",
    accent: "#233E83",
    background: "#191132",
    surface: "#FFF0D7",
    text: "#372239",
    foil: "#AE462C",
  },
  balena: {
    event: "baptism",
    name: "Un strop de mare",
    description: "Botez · Balenă din fetru și perle de apă",
    action: "Fă valuri",
    names: "Botezul lui Noe",
    eyebrow: "Vă așteptăm la",
    button: "Suntem alături de voi",
    agenda: "Descoperă ziua",
    accent: "#104878",
    background: "#72BFCF",
    surface: "#DCF5F4",
    text: "#113451",
    foil: "#217A87",
  },
  jurasic: {
    event: "birthday",
    name: "Micul Jurasic",
    description: "Zi de naștere · Dinozaur din plastilină și ou surpriză",
    action: "Sparge coaja",
    names: "Teo, 5 ani",
    eyebrow: "Expediție în junglă",
    button: "Vin în expediție",
    agenda: "Vezi misiunile",
    accent: "#A83712",
    background: "#0D3831",
    surface: "#FFF1D6",
    text: "#163C31",
    foil: "#287764",
  },
  arcade: {
    event: "birthday",
    name: "Nivelul următor",
    description: "Majorat · Joc arcade și castel din pixeli",
    action: "Pornește jocul",
    names: "Dani, 18",
    eyebrow: "E ziua mea!",
    button: "Intru în joc",
    agenda: "Vezi nivelurile",
    accent: "#5EFFF3",
    background: "#100825",
    surface: "#170D32",
    text: "#FFF1FF",
    foil: "#FF81C5",
  },
  gambit: {
    event: "corporate",
    name: "Gambit",
    description: "Eveniment corporate · Șah și arhitectură în alb și negru",
    action: "Mută calul",
    names: "Strategie",
    eyebrow: "Întâlnirea echipei",
    button: "Confirm participarea",
    agenda: "Ordinea de zi",
    accent: "#AD261B",
    background: "#393733",
    surface: "#F1F0EA",
    text: "#191917",
    foil: "#BE3022",
  },
  parfum: {
    event: "private_party",
    name: "Esență de rubin",
    description: "Lansare de parfum · Cristal rubiniu, petale și bergamotă",
    action: "Pulverizează",
    names: "Rouge",
    eyebrow: "Premieră olfactivă",
    button: "Îmi rezerv un loc",
    agenda: "Notele serii",
    accent: "#86172C",
    background: "#480715",
    surface: "#FFF0ED",
    text: "#541321",
    foil: "#B15156",
  },
  jazz: {
    event: "festival",
    name: "Jazz pe acoperiș",
    description: "Festival urban · Saxofon și afiș de jazz în serigrafie",
    action: "Dă tonul",
    names: "Jazz sus",
    eyebrow: "Concerte la înălțime",
    button: "Vin la festival",
    agenda: "Cine cântă",
    accent: "#1C3893",
    background: "#E2521B",
    surface: "#FFF2D4",
    text: "#191817",
    foil: "#C44019",
  },
  stup: {
    event: "private_party",
    name: "Dulce zumzet",
    description: "Baby shower · Albină de pluș și căsuță din ceară",
    action: "Urmează albina",
    names: "Bebe pe drum",
    eyebrow: "Petrecere în familie",
    button: "Vin cu drag",
    agenda: "Planul zilei",
    accent: "#80400D",
    background: "#B07023",
    surface: "#FFF6D6",
    text: "#4C3215",
    foil: "#AA6816",
  },
  ...fantasies,
  ...ceremonies,
} as const;

export type Journey = keyof typeof journeys;
export function isJourney(id: string): id is Journey {
  return Object.hasOwn(journeys, id);
}

export const journeyCopy = {
  ...fantasyCopy,
  ...ceremonyCopy,
  expres: examples({
    story: [
      "Două bilete la geam",
      "Am împărțit un compartiment, două sandvișuri și o întârziere de trei ore. La destinație, niciunul dintre noi nu se mai grăbea să coboare.",
      "Pentru nuntă am rezervat tot vagonul.",
    ],
    countdown: "Până la plecarea din gară",
    scheduleTitle: "Foaie de parcurs",
    schedule: [
      ["14:30", "Îmbarcarea", "La ceasul din holul gării"],
      ["15:00", "Plecarea", "Un toast în vagonul restaurant"],
      ["16:30", "Cununia", "Pe terasa de la capătul liniei"],
      ["18:00", "Balul", "În sala mare a vechii gări"],
    ],
    places: [
      ["Punctul de întâlnire", "Gara Brașov, Bulevardul Gării"],
      ["Petrecerea", "Gara Sinaia, Prahova"],
    ],
    rsvp: [
      "Păstrăm un loc la geam?",
      "Spuneți-ne câte locuri rezervăm în tren și dacă vă întoarceți cu noi.",
    ],
    dress: [
      "Eleganță de epocă",
      "Costume cu vestă, rochii fluide și câte un detaliu auriu.",
      ["#071C33", "#104462", "#5C9598", "#CB9C55", "#F2D9AE"],
    ],
    questions: [
      [
        "Avem nevoie de bilet?",
        "Am rezervat vagonul pentru voi. Vă dăm biletele la întâlnirea de sub ceas.",
      ],
      [
        "Cum ne întoarcem?",
        "După ultimul dans, două autocare ne duc înapoi la Brașov.",
      ],
    ],
  }),
  nuferi: examples({
    story: [
      "Podul de lemn",
      "Pe aici ne plimbam în fiecare duminică. Într-o dimineață, chiar la mijlocul podului, am uitat amândoi discursul pregătit și am spus da.",
      "Ne întoarcem pe același drum, cu voi.",
    ],
    countdown: "Până la întâlnirea pe ponton",
    scheduleTitle: "O zi pe malul lacului",
    schedule: [
      ["15:30", "Limonadă la umbră", "În livada de lângă apă"],
      ["16:00", "Cununia", "Pe ponton, între sălcii"],
      ["17:30", "Plimbări cu barca", "De la debarcader"],
      ["19:00", "Cina și dansul", "În pavilionul de sticlă"],
    ],
    places: [["Grădina cu nuferi", "Malul lacului, Cernica"]],
    rsvp: [
      "Ne vedem pe ponton?",
      "Spuneți-ne câți veniți și dacă doriți o plimbare cu barca înainte de cină.",
    ],
    dress: [
      "Acuarelă de vară",
      "Nuanțe deschise și încălțăminte potrivită pentru gazon și ponton.",
      ["#275748", "#86A691", "#E8C3C0", "#AD636E", "#ECE1B7"],
    ],
    questions: [
      [
        "Dacă plouă?",
        "Mutăm ceremonia în pavilionul vitrat, cu vedere spre lac.",
      ],
      [
        "Unde putem lăsa mașina?",
        "Parcarea este la intrarea în livadă. Urmați aleea cu pietriș până la apă.",
      ],
    ],
  }),
  riad: examples({
    story: [
      "Când se aprind luminile",
      "În prima noastră seară în Marrakech am urcat pe o terasă mică. La apus, toate casele din jur au început să se aprindă, felinar după felinar.",
      "Am păstrat terasa pentru voi.",
    ],
    countdown: "Până la apus",
    scheduleTitle: "Din curte pe terasă",
    schedule: [
      ["17:30", "Ceai de mentă", "În curtea cu portocali"],
      ["18:30", "Jurămintele", "Pe acoperiș, la apus"],
      ["20:00", "Cina", "La mesele de sub felinare"],
      ["22:00", "Dans", "În salonul de mozaic"],
    ],
    places: [["Casa cu portocali", "Medina, Marrakech, Maroc"]],
    rsvp: [
      "Veți fi cu noi?",
      "Scrieți-ne ziua sosirii și câte locuri să vă păstrăm în microbuz.",
    ],
    dress: [
      "Culorile medinei",
      "In, mătase și culori de pământ. Luați un șal ușor pentru seară.",
      ["#1B326C", "#C16D41", "#A62F63", "#CCAD69", "#EEC99F"],
    ],
    questions: [
      [
        "Cum ajungem la terasă?",
        "Ne întâlnim la fântâna din curte. De acolo urcăm împreună.",
      ],
      [
        "Orele din program sunt locale?",
        "Da, toate întâlnirile sunt trecute la ora din Marrakech.",
      ],
    ],
  }),
  balena: examples({
    story: [
      "O balenă cât o palmă",
      "În prima zi acasă, lângă pătuț l-a așteptat o balenă cusută de bunica. Între timp i-am inventat un nume, un cântecel și o mare întreagă.",
      "Veniți să faceți cunoștință cu cel mai mic marinar.",
    ],
    countdown: "Până în ziua botezului",
    scheduleTitle: "În pas cu cel mic",
    schedule: [
      ["11:00", "Slujba de botez", "În biserica de lângă parc"],
      ["12:00", "Fotografii cu nașii", "Pe aleea de castani"],
      ["13:00", "Prânz în familie", "La terasa de pe faleză"],
      ["15:00", "Tortul", "Lângă barca albastră"],
    ],
    places: [
      ["Biserica Sf. Mina", "Parcul Tăbăcărie, Constanța"],
      ["Terasa cu scoici", "Faleza Cazinoului, Constanța"],
    ],
    rsvp: [
      "Vă așteptăm la masă?",
      "Ne ajută să știm câți copii vin și pentru câți să pregătim scaune înalte.",
    ],
    dress: [
      "Albastru de mare",
      "Haine lejere, dungi marinărești și mici accente de galben.",
      ["#163C65", "#478CAD", "#9ADADB", "#F3CF63", "#FF8D6E"],
    ],
    questions: [
      [
        "Este loc pentru cărucioare?",
        "Da, pe terasa acoperită, lângă intrare.",
      ],
      [
        "Putem veni direct la prânz?",
        "Desigur. Menționați în răspuns ca să vă așteptăm pe terasă.",
      ],
    ],
  }),
  jurasic: examples({
    story: [
      "Un ou în grădină",
      "L-am găsit între ferigi. Are pete, se mișcă puțin și din când în când se aude un strănut. Avem nevoie de ajutoare ca să aflăm cine stă înăuntru.",
      "Aduceți-vă curiozitatea. Lupele le avem noi.",
    ],
    countdown: "Până începe expediția",
    scheduleTitle: "Misiunile echipei",
    schedule: [
      ["10:30", "Tabăra de bază", "Ne alegem nume de exploratori"],
      ["11:00", "Urme în nisip", "Căutăm și asamblăm fosile"],
      ["12:00", "Oul misterios", "Facem cunoștință cu puiul"],
      ["12:30", "Tortul vulcan", "Suflăm în lumânări"],
    ],
    places: [["Grădina dinozaurilor", "Aleea Sub Tâmpa, Brașov"]],
    rsvp: [
      "Cine vine la săpături?",
      "Scrie-ne numele copiilor, câți adulți rămân și dacă există alergii alimentare.",
    ],
    dress: [
      "Gata de joacă",
      "Încălțăminte comodă și haine care se pot murdări la săpături.",
      ["#1B4F38", "#78A84C", "#DDB76D", "#E7722E", "#3684A1"],
    ],
    questions: [
      [
        "Când se încheie petrecerea?",
        "La ora 13:30, după ce împachetăm descoperirile.",
      ],
      [
        "Ce facem dacă plouă?",
        "Mutăm săpăturile în sera acoperită din spatele grădinii.",
      ],
    ],
  }),
  arcade: examples({
    story: [
      "Încă o viață",
      "În copilărie schimbam toate monedele pe câteva minute de joc. De ziua mea am închiriat sala pentru o noapte întreagă.",
      "De data asta, jetoanele sunt din partea mea.",
    ],
    countdown: "Până apăsăm start",
    scheduleTitle: "Nivelurile serii",
    schedule: [
      ["18:00", "Alege-ți echipa", "Brățări colorate la intrare"],
      ["19:00", "Turneul în doi", "Curse pe ecran împărțit"],
      ["21:00", "Pauză de tort", "Premii pentru cele mai tari echipe"],
      ["22:00", "Joc liber", "Sala rămâne a noastră până târziu"],
    ],
    places: [["Sala cu jetoane", "Strada Memorandumului, Cluj-Napoca"]],
    rsvp: [
      "Jucăm în echipă?",
      "Lasă-mi numele tău de jucător și spune-mi dacă intri în turneu.",
    ],
    dress: [
      "Neon pe întuneric",
      "Un tricou în culoarea echipei sau un accesoriu care luminează sub ultraviolete.",
      ["#34235F", "#8B5CFA", "#F15CB8", "#55E8F0", "#FFDF5C"],
    ],
    questions: [
      [
        "Pot veni doar la petrecere?",
        "Sigur. Turneul e opțional, iar sala are și o zonă de relaxare.",
      ],
      ["Trebuie să aduc jetoane?", "Le primești la intrare, odată cu brățara."],
    ],
  }),
  gambit: examples({
    story: [
      "Prima mutare",
      "Cu ce începem trimestrul viitor și ce lăsăm deoparte? Lucrăm cu trei scenarii, apoi punem pe tablă resursele, riscurile și deciziile fiecărei echipe.",
      "Vino cu o idee pe care ești gata să o susții.",
    ],
    countdown: "Până la prima sesiune",
    scheduleTitle: "Ordinea de zi",
    schedule: [
      ["09:00", "Cafea și întâlniri", "În atrium"],
      ["09:30", "Deschiderea", "Prioritățile trimestrului"],
      ["10:15", "Trei scenarii", "Lucru în grupuri de șase"],
      ["12:00", "Decizii și responsabilități", "Discuție în plen"],
      ["13:00", "Prânz", "Pe terasa de la etaj"],
    ],
    places: [["Atrium, parter", "Piața Presei Libere, București"]],
    rsvp: [
      "Participi la atelier?",
      "Precizează echipa din care faci parte și dacă rămâi la prânz.",
    ],
    dress: [
      "Ținută de zi",
      "Ținută de birou relaxată. Pentru portretele de echipă propunem culori neutre.",
      ["#161616", "#565653", "#ADAFA8", "#ECEAE4", "#B22C20"],
    ],
    questions: [
      [
        "Trebuie să știu să joc șah?",
        "Nu. Tabla de șah ne ajută să reprezentăm vizual alegerile fiecărui grup.",
      ],
      [
        "Ce pregătesc înainte?",
        "Un exemplu de proiect în care ai renunța la o activitate ca să poți începe alta.",
      ],
    ],
  }),
  parfum: examples({
    story: [
      "Un parfum în trei timpi",
      "O coajă de bergamotă răsucită între degete. Un bujor deschis în zori. Lemn de santal încălzit de piele. Descoperim fiecare notă înainte să le simțim împreună.",
      "Prima impresie durează o clipă. Rămâi pentru ultima notă.",
    ],
    countdown: "Până la prima pulverizare",
    scheduleTitle: "Notele serii",
    schedule: [
      ["18:30", "Nota de vârf", "Bergamotă și un aperitiv citric"],
      ["19:00", "Nota de mijloc", "Atelier de acorduri florale"],
      ["19:45", "Nota de bază", "Prezentarea parfumului"],
      ["20:30", "În grădină", "Conversații cu parfumierul"],
    ],
    places: [["Salonul de sticlă", "Strada Paris, București"]],
    rsvp: [
      "Îți pregătim o mostră?",
      "Confirmă dacă vii la lansare și dacă vrei un loc la masa de lucru.",
    ],
    dress: [
      "O pată de roșu",
      "Alege un detaliu rubiniu. Ca să simțim mai bine aromele, te rugăm să vii fără parfum.",
      ["#490C1B", "#8D142C", "#D14453", "#EBA7A2", "#D2AE6D"],
    ],
    questions: [
      [
        "Cum se desfășoară atelierul?",
        "Testăm separat ingredientele pe benzi de hârtie și comparăm impresiile în grupuri mici.",
      ],
      [
        "Pot veni doar la prezentare?",
        "Da. Te așteptăm la intrarea în salon de la 19:30.",
      ],
    ],
  }),
  jazz: examples({
    story: [
      "Deasupra orașului",
      "Am urcat un pian cu macaraua, am adus scaune de la vecini și am întins ghirlande între coșuri. Așa a început prima noastră vară cu jazz pe acoperiș.",
      "Când apune soarele, începe primul solo.",
    ],
    countdown: "Până se deschid porțile",
    scheduleTitle: "Pe scenă",
    schedule: [
      ["17:30", "Acces pe terasă", "Discuri alese de colecționari locali"],
      ["18:30", "Trio de pian", "Concert la apus"],
      ["20:00", "Cvartet de suflători", "Saxofon, trompetă, bas și tobe"],
      ["21:30", "Scenă deschisă", "Improvizații cu publicul"],
    ],
    places: [["Acoperișul tipografiei", "Splaiul Bahlui, Iași"]],
    rsvp: [
      "Ți-am păstrat un scaun",
      "Confirmă locul și spune-ne dacă aduci un instrument pentru ultima parte a serii.",
    ],
    dress: [
      "În ritmul tău",
      "Ia o jachetă pentru seară. Pe acoperiș se face răcoare după apus.",
      ["#1B3495", "#EA5725", "#F3B62C", "#1B1A16", "#F3DEB0"],
    ],
    questions: [
      [
        "Există lift?",
        "Da. Intrarea cu lift este în curtea tipografiei, lângă poarta albastră.",
      ],
      [
        "Unde cântăm dacă plouă?",
        "În hala de la etajul al treilea. Intrarea și programul rămân aceleași.",
      ],
    ],
  }),
  stup: examples({
    story: [
      "Un loc în plus la masă",
      "Mai e puțin până când familia noastră crește. Ne-ar plăcea să petrecem o după-amiază cu cei care vor umple primii ani ai micuțului cu povești.",
      "În loc de felicitare, scrie o amintire din copilăria ta.",
    ],
    countdown: "Până la întâlnirea din grădină",
    scheduleTitle: "Printre margarete",
    schedule: [
      ["14:00", "Bun venit", "Limonadă și prăjituri în livadă"],
      [
        "14:45",
        "Povești de pus deoparte",
        "Scriem împreună prima carte a bebelușului",
      ],
      ["15:30", "Atelier de lumânări", "Rulăm foi de ceară de albine"],
      ["16:30", "Tort și fotografii", "La masa de sub nuc"],
    ],
    places: [["Livada cu stupi", "Strada Livezii, Râșnov"]],
    rsvp: [
      "Te așteptăm sub nuc?",
      "Spune-ne câți veniți, ca să pregătim materialele pentru fiecare.",
    ],
    dress: [
      "Miere și flori albe",
      "Rochii lejere, cămăși din in și pantofi comozi pentru iarbă.",
      ["#B36B11", "#F2BA37", "#F8E3AB", "#A7AE70", "#FFF9EB"],
    ],
    questions: [
      [
        "Sunt bineveniți și copiii?",
        "Da, la masa lor îi așteaptă foi de desen și creioane colorate.",
      ],
      [
        "Trebuie să aduc ceva la atelier?",
        "Punem noi la dispoziție ceara, fitilurile și panglicile.",
      ],
    ],
  }),
} satisfies Record<Journey, ReturnType<typeof examples>>;
