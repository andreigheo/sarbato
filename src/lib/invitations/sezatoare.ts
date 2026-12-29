import { examples } from "./programme";
export const sezatoare = {
  frivolite: {
    event: "wedding",
    name: "Dantelă cu suveică",
    description: "Nuntă la Craiova · Frivolité pe satin de prună",
    action: "Desfă firul",
    names: "Anca & Răzvan",
    eyebrow: "Nunta noastră în Oltenia",
    button: "Venim la nuntă",
    agenda: "Cununia și masa",
    accent: "#602045",
    background: "#38142C",
    surface: "#FFF4E0",
    text: "#361B30",
    foil: "#63324E",
  },
  ateneu: {
    event: "wedding",
    name: "Sub cupola Ateneului",
    description: "Cununie la București · Aur patinat și roșu de teatru",
    action: "Aprinde candelabrul",
    names: "Sofia & Rareș",
    eyebrow: "Cununia noastră civilă",
    button: "Vin la cununie",
    agenda: "Programul serii",
    accent: "#FFDB91",
    background: "#3C0C16",
    surface: "#430F1B",
    text: "#FFF1D8",
    foil: "#F7D185",
  },
  salcie: {
    event: "wedding",
    name: "Salcia de la Snagov",
    description: "Nuntă pe ponton · Peisaj în ulei și reflexe de apă",
    action: "Dă ramurile la o parte",
    names: "Daria & Matei",
    eyebrow: "Vă invităm la nunta de pe lac",
    button: "Vin la ponton",
    agenda: "După-amiaza pe lac",
    accent: "#204E4C",
    background: "#123535",
    surface: "#E9F5F3",
    text: "#183A3C",
    foil: "#335B46",
  },
  cobza: {
    event: "wedding",
    name: "Joc de cobză",
    description: "Nuntă în Botoșani · Linogravură cu păsări și flori",
    action: "Ciupește coardele",
    names: "Măriuca & Toader",
    eyebrow: "Vă poftim la nunta noastră",
    button: "Venim la joc",
    agenda: "Rânduiala nunții",
    accent: "#8A2C0F",
    background: "#251E13",
    surface: "#F9E8BF",
    text: "#302216",
    foil: "#66300F",
  },
  iris: {
    event: "wedding",
    name: "Iriși în albastru",
    description: "Cununie la Cluj · Cianotipie botanică în alb și indigo",
    action: "Expune floarea la lumină",
    names: "Lia & Victor",
    eyebrow: "Cununia noastră în grădină",
    button: "Confirm participarea",
    agenda: "Orele întâlnirii",
    accent: "#E4F6FF",
    background: "#0C225B",
    surface: "#112D73",
    text: "#F3FAFF",
    foil: "#D7F1FF",
  },
  iepuras: {
    event: "baptism",
    name: "Iepurașul cu fragi",
    description: "Botez în Bucovina · Acuarelă cu fragi și cămașă cusută",
    action: "Saltă în poiană",
    names: "Ema",
    eyebrow: "Botezul fetiței noastre",
    button: "Vin să o cunosc",
    agenda: "Ziua Emei",
    accent: "#862C3F",
    background: "#5C2230",
    surface: "#FFF2E5",
    text: "#452532",
    foil: "#773044",
  },
  casuta: {
    event: "baptism",
    name: "Căsuța cu uși albastre",
    description: "Botez în Maramureș · Sat în miniatură din lemn de arțar",
    action: "Deschide ușițele",
    names: "Ionuț",
    eyebrow: "Botezul băiețelului nostru",
    button: "Venim la botez",
    agenda: "Ziua lui Ionuț",
    accent: "#194C74",
    background: "#183D59",
    surface: "#FAEBD1",
    text: "#372C22",
    foil: "#704320",
  },
  candela: {
    event: "baptism",
    name: "Lumina din candelă",
    description: "Botez ortodox la Iași · Sticlă rubinie și aur bizantin",
    action: "Aprinde candela",
    names: "Andrei",
    eyebrow: "Sfântul Botez al fiului nostru",
    button: "Confirm participarea",
    agenda: "Slujba și masa",
    accent: "#FFDB91",
    background: "#111A36",
    surface: "#101C3C",
    text: "#FFF4DC",
    foil: "#FFDB93",
  },
  buburuza: {
    event: "baptism",
    name: "Buburuza din margarete",
    description: "Botez la Brașov · Colaj din hârtie roșie și verde mentă",
    action: "Deschide aripioarele",
    names: "Ilinca",
    eyebrow: "Vă invităm la botezul Ilincăi",
    button: "Vin la petrecere",
    agenda: "Ziua Ilincăi",
    accent: "#94251F",
    background: "#17483B",
    surface: "#E1F7EC",
    text: "#183D33",
    foil: "#245542",
  },
  norisor: {
    event: "baptism",
    name: "Nori peste Bucegi",
    description: "Botez la Sinaia · Norișor din fetru și stele brodate",
    action: "Leagănă stelele",
    names: "Toma",
    eyebrow: "Prima sărbătoare a lui Toma",
    button: "Vin la botez",
    agenda: "Sâmbătă la munte",
    accent: "#234671",
    background: "#173259",
    surface: "#E4F2FF",
    text: "#1D3653",
    foil: "#69461F",
  },
} as const;
export type Sezatoare = keyof typeof sezatoare;
export function isSezatoare(id: string): id is Sezatoare {
  return Object.hasOwn(sezatoare, id);
}
export const sezatoareDates = {
  frivolite: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "11 august 2027",
  },
  ateneu: {
    date: "6 noiembrie 2027",
    iso: "2027-11-06",
    deadline: "6 octombrie 2027",
  },
  salcie: { date: "5 iunie 2027", iso: "2027-06-05", deadline: "5 mai 2027" },
  cobza: {
    date: "28 august 2027",
    iso: "2027-08-28",
    deadline: "28 iulie 2027",
  },
  iris: { date: "29 mai 2027", iso: "2027-05-29", deadline: "9 mai 2027" },
  iepuras: {
    date: "12 iunie 2027",
    iso: "2027-06-12",
    deadline: "29 mai 2027",
  },
  casuta: {
    date: "18 septembrie 2027",
    iso: "2027-09-18",
    deadline: "4 septembrie 2027",
  },
  candela: {
    date: "13 februarie 2027",
    iso: "2027-02-13",
    deadline: "30 ianuarie 2027",
  },
  buburuza: {
    date: "10 iulie 2027",
    iso: "2027-07-10",
    deadline: "26 iunie 2027",
  },
  norisor: {
    date: "30 ianuarie 2027",
    iso: "2027-01-30",
    deadline: "15 ianuarie 2027",
  },
} satisfies Record<Sezatoare, { date: string; iso: string; deadline: string }>;
export const sezatoareCopy = {
  frivolite: examples({
    story: [
      "Nod după nod",
      "La masa din sufragerie, mama m-a învățat să trec firul prin buclă fără să-l încurc. Din primele noastre încercări a ieșit o floare de dantelă. Am prins-o în buchetul de mireasă.",
      "Cu părinții aproape și cu nașii noștri, Livia și Mihai, vă invităm la cununie.",
    ],
    countdown: "Până ne reunim la Craiova",
    scheduleTitle: "Sâmbătă în Bănie",
    schedule: [
      ["15:00", "Cununia religioasă", "La biserica din centru"],
      ["16:30", "Fotografii în parc", "Ne întâlnim la foișor"],
      ["18:00", "Masa de nuntă", "La conacul cu dalii"],
      ["20:00", "Sârba mirilor", "Pe terasa dinspre grădină"],
    ],
    places: [
      ["Biserica din centru", "Strada Madona Dudu 14, Craiova"],
      ["Foișorul din parc", "Parcul Nicolae Romanescu, Craiova"],
      ["Conacul cu Dalii", "Strada Potelu 27, Craiova"],
    ],
    rsvp: [
      "Vă păstrăm loc la conac?",
      "Scrieți-ne numele celor care vin și dacă aveți nevoie de transport din centru.",
    ],
    dress: [
      "Satin și dantelă",
      "Purtați o culoare de toamnă sau un accesoriu de familie. Păstrăm albul pentru mireasă.",
      ["#65354D", "#BA8E9A", "#B5915A", "#EEDBC2"],
    ],
    questions: [
      [
        "De unde luăm microbuzul?",
        "Vă așteaptă la intrarea principală în parc la ora 17:30.",
      ],
      [
        "Putem lăsa mașina la conac peste noapte?",
        "Da, parcarea rămâne deschisă și duminică dimineața.",
      ],
    ],
  }),
  ateneu: examples({
    story: [
      "Două locuri în rândul trei",
      "La primul concert la care am mers împreună am uitat biletele acasă. Am ajuns în sală chiar înainte să se stingă lumina. De data asta am lăsat o oră între cununie și întâlnirea de la Ateneu.",
      "Vă așteptăm la București, împreună cu martorii noștri, Ana și Vlad.",
    ],
    countdown: "Până se aprind luminile",
    scheduleTitle: "O seară pe Calea Victoriei",
    schedule: [
      ["15:30", "Cununia civilă", "La casa de căsătorii"],
      ["17:00", "Fotografia de grup", "În grădina Ateneului"],
      ["18:00", "Cvartet de coarde", "În salonul de la etaj"],
      ["19:00", "Cina festivă", "La masa lungă de lângă ferestre"],
    ],
    places: [
      ["Casa de căsătorii", "Bulevardul Mareșal Averescu 17, București"],
      ["Grădina Ateneului", "Strada Benjamin Franklin 1–3, București"],
      ["Salonul Roșu", "Calea Victoriei 112, București"],
    ],
    rsvp: [
      "Ne însoțiți la cină?",
      "Confirmați pentru fiecare persoană și spuneți-ne dacă preferați un meniu vegetarian.",
    ],
    dress: [
      "O ținută de concert",
      "Un costum închis la culoare sau o rochie de seară se potrivesc cu atmosfera salonului.",
      ["#5D1025", "#C3964F", "#191E35", "#F0DFCB"],
    ],
    questions: [
      [
        "Intrăm în sala Ateneului?",
        "Ne întâlnim doar în grădină pentru fotografii. Cvartetul va cânta la restaurant.",
      ],
      [
        "Ce facem dacă plouă?",
        "Mergem la Salonul Roșu de la ora 17 și facem fotografii în hol.",
      ],
    ],
  }),
  salcie: examples({
    story: [
      "La umbra aceleiași sălcii",
      "La început veneam aici cu două biciclete și un termos de cafea. Într-o dimineață, Matei a scos din geantă și o cutiuță. Ne-am întors pe mal să vă arătăm unde am spus primul da.",
      "Alături de nașii Ioana și Luca, vă invităm să ne fiți aproape în ziua nunții.",
    ],
    countdown: "Până la întâlnirea de pe mal",
    scheduleTitle: "O zi la Snagov",
    schedule: [
      ["16:00", "Bun venit", "Pe aleea cu sălcii"],
      [
        "16:30",
        "Ceremonia în aer liber",
        "În foișorul de la capătul pontonului",
      ],
      ["17:30", "Gustări în grădină", "Pe malul lacului"],
      ["19:00", "Cina și primul dans", "În pavilion"],
    ],
    places: [
      ["Foișorul de pe lac", "Strada Florilor 8, Snagov, Ilfov"],
      ["Pavilionul Sălciilor", "Aleea de lângă ponton, Snagov, Ilfov"],
    ],
    rsvp: [
      "Cine vine cu noi pe mal?",
      "Spuneți-ne câte locuri să pregătim la ceremonie și câte la cină.",
    ],
    dress: [
      "Nuanțe de apă",
      "Recomandăm țesături ușoare și încălțăminte cu talpă joasă pentru ponton.",
      ["#669491", "#87ABBB", "#BED1BB", "#E9D7B5"],
    ],
    questions: [
      [
        "Unde ținem ceremonia dacă plouă?",
        "Mutăm scaunele în pavilionul cu ferestre spre lac.",
      ],
      [
        "Cum ne întoarcem în București?",
        "Avem curse la miezul nopții și la ora două. Alegeți una la confirmare.",
      ],
    ],
  }),
  cobza: examples({
    story: [
      "Jocul de acasă",
      "Bunicul ne-a întrebat ce vrem să ne cânte la nuntă. Am ales hora pe care o repetam în curte, pe când eu îi călcam mereu pantofii lui Toader. Acum am învățat și pasul înapoi.",
      "Cu părinții și nașii noștri, Ileana și Petre, vă așteptăm acasă, la Botoșani.",
    ],
    countdown: "Până începe hora",
    scheduleTitle: "De la casa miresei la joc",
    schedule: [
      ["12:00", "Gătitul miresei", "În casa părintească"],
      ["14:30", "Cununia religioasă", "La biserica de lângă parc"],
      ["17:00", "Primirea la han", "Cu pâine și sare"],
      ["18:00", "Hora în curte", "Cu muzicanții bunicului"],
    ],
    places: [
      ["Casa miresei", "Strada Lalelelor 6, Botoșani"],
      ["Biserica de lângă parc", "Strada Marchian 9, Botoșani"],
      ["Hanul cu Pridvor", "Calea Iașului 32, Botoșani"],
    ],
    rsvp: [
      "Pe cine prindem în horă?",
      "Lăsați-ne numele celor care vin la masă și câte porții pentru copii doriți.",
    ],
    dress: [
      "Cămașa de sărbătoare",
      "Dacă aveți o ie sau un brâu țesut, scoateți-le la joc. Luați și pantofi comozi.",
      ["#28231D", "#C34D20", "#D89A39", "#F1E5CA"],
    ],
    questions: [
      [
        "E nevoie de costum popular?",
        "Nu, veniți în hainele de sărbătoare în care vă simțiți bine.",
      ],
      ["Putem veni direct la han?", "Da, vom fi acolo de la ora 17."],
    ],
  }),
  iris: examples({
    story: [
      "Floarea de pe hârtie",
      "Am așezat un iris pe o coală pregătită pentru cianotipie și am lăsat-o la soare. Când am spălat hârtia, fiecare nervură s-a văzut în alb pe albastru. Am făcut câte o astfel de carte poștală pentru voi.",
      "Împreună cu martorii noștri, Ilinca și Bogdan, vă invităm la cununia civilă.",
    ],
    countdown: "Până la ziua noastră",
    scheduleTitle: "Printre irișii Clujului",
    schedule: [
      ["13:00", "Cununia civilă", "În sala de ceremonii"],
      ["14:00", "Plimbare și fotografii", "La intrarea în Grădina Botanică"],
      ["16:00", "Prânzul festiv", "La terasa din apropiere"],
      ["18:00", "Tort și cafea", "În curtea interioară"],
    ],
    places: [
      ["Sala de ceremonii", "Strada Moților 5, Cluj-Napoca"],
      ["Grădina Botanică", "Strada Republicii 42, Cluj-Napoca"],
      ["Terasa Indigo", "Strada Republicii 37, Cluj-Napoca"],
    ],
    rsvp: [
      "Veniți la plimbare?",
      "Spuneți-ne dacă veniți în grădină, ca să luăm din timp biletele pentru tot grupul.",
    ],
    dress: [
      "Alb și indigo",
      "O eșarfă bleumarin sau o cămașă bleu sunt binevenite în fotografia de grup.",
      ["#143784", "#467EB3", "#A8D4EA", "#F3F9FA"],
    ],
    questions: [
      [
        "Aducem flori?",
        "Ne-ar bucura mai mult un gând scris pe spatele cărții poștale.",
      ],
      [
        "Putem sări peste plimbare?",
        "Sigur. Ne întâlnim direct la terasă la ora 16.",
      ],
    ],
  }),
  iepuras: examples({
    story: [
      "O ureche mai lungă",
      "Prima jucărie a Emei e un iepuraș cu o ureche puțin mai lungă decât cealaltă. De ea îl ține strâns la fiecare plimbare, până ajungem la poiana cu fragi.",
      "Noi, Ada și Paul, împreună cu nașii Dinu și Clara, vă invităm la botez la Vatra Dornei.",
    ],
    countdown: "Până ne vedem în poiană",
    scheduleTitle: "Sâmbăta Emei",
    schedule: [
      ["11:00", "Botezul Emei", "În biserica de lemn"],
      ["12:15", "Fotografii cu nașii", "Pe aleea din parc"],
      ["13:00", "Prânzul în familie", "Pe terasa pensiunii"],
      ["16:00", "Tortul cu fragi", "În foișor"],
    ],
    places: [
      ["Biserica de lemn", "Strada Parcului 8, Vatra Dornei"],
      ["Pensiunea din Poiană", "Strada Negrești 16, Vatra Dornei"],
    ],
    rsvp: [
      "Ne vedem la prânz?",
      "Scrieți-ne câți veniți și de câte scaune înalte aveți nevoie.",
    ],
    dress: [
      "Roz de fragi",
      "Haine lejere pentru grădină și un pulover pentru cei mici.",
      ["#B3505B", "#E8B0AB", "#79976D", "#F5DAB9"],
    ],
    questions: [
      [
        "Putem veni cu căruciorul?",
        "Da, pensiunea are o alee fără trepte pe partea dinspre parc.",
      ],
      [
        "Există o cameră pentru somnul copiilor?",
        "Da, avem două camere la parter, lângă terasă.",
      ],
    ],
  }),
  casuta: examples({
    story: [
      "La noi în sat",
      "Tata a făcut o căsuță din lemn după casa în care am copilărit. I-a pus și cele două uși albastre, cu zăvorul cât un bob de orez. Ionuț le caută cu degetul de câte ori luăm căsuța de pe raft.",
      "Noi, Maria și Vasile, alături de nașii Anca și Mircea, vă poftim la botez în Breb.",
    ],
    countdown: "Până ajungem în Maramureș",
    scheduleTitle: "Din biserică în bătătură",
    schedule: [
      ["12:00", "Sfântul Botez", "Biserica din sat"],
      ["13:00", "Poza de familie", "La poarta sculptată"],
      ["14:00", "Masa de botez", "În șura bunicilor"],
      ["16:30", "Plăcinte și tort", "Pe prispă"],
    ],
    places: [
      ["Biserica din Breb", "Strada Bisericii 4, Breb, Maramureș"],
      ["Casa cu Uși Albastre", "Strada Principală 88, Breb, Maramureș"],
    ],
    rsvp: [
      "Câți veniți la noi?",
      "Spuneți-ne dacă rămâneți peste noapte, ca să vă păstrăm o cameră în sat.",
    ],
    dress: [
      "Albastru de Maramureș",
      "O cămașă de sărbătoare și o vestă pentru seară se potrivesc de minune.",
      ["#265980", "#98704A", "#D8BA89", "#F3E3C9"],
    ],
    questions: [
      [
        "Cum recunoaștem casa?",
        "Căutați poarta înaltă de stejar și cele două uși albastre de pe prispă.",
      ],
      [
        "Putem ajunge de vineri?",
        "Da, vă așteptăm după ora 17 cu plăcinte calde.",
      ],
    ],
  }),
  candela: examples({
    story: [
      "Un dar pentru Andrei",
      "În seara când am venit acasă cu Andrei, nașii ne-au adus o candelă mică de sticlă roșie. Am așezat-o lângă icoana primită la cununie.",
      "Noi, Elena și Ioan, împreună cu nașii Ecaterina și Ștefan, vă invităm să fiți lângă noi la Sfânta Taină a Botezului.",
    ],
    countdown: "Până ne întâlnim la biserică",
    scheduleTitle: "Sâmbătă la Iași",
    schedule: [
      ["11:30", "Primirea familiei", "În pridvorul bisericii"],
      ["12:00", "Botezul lui Andrei", "În biserică"],
      ["13:30", "Masa în familie", "În salonul de la parter"],
      ["16:30", "Tortul", "Lângă masa nașilor"],
    ],
    places: [
      ["Biserica din Copou", "Strada Lascăr Catargi 19, Iași"],
      ["Salonul Tei", "Bulevardul Carol I 34, Iași"],
    ],
    rsvp: [
      "Ne sunteți alături?",
      "Spuneți-ne cine vine la slujbă și câte locuri rezervăm la masa de botez.",
    ],
    dress: [
      "Ținută de sărbătoare",
      "Alegeți haine potrivite pentru biserică și o după-amiază în familie.",
      ["#17284A", "#8A233D", "#C39F61", "#F8EBD2"],
    ],
    questions: [
      [
        "Unde putem parca?",
        "În spatele salonului avem locuri rezervate pentru invitați.",
      ],
      [
        "Putem schimba bebelușii la salon?",
        "Da, lângă garderobă este o cameră încălzită, cu masă de schimb.",
      ],
    ],
  }),
  buburuza: examples({
    story: [
      "Șapte buline",
      "La prima plimbare cu Ilinca s-a așezat o buburuză pe coviltirul căruciorului. Fratele ei i-a numărat bulinele de trei ori. Acasă a decupat una la fel și a lipit-o pe ușa camerei lor.",
      "Cu drag, noi, Oana și Călin, și nașii Ioana și Dan vă așteptăm la botez.",
    ],
    countdown: "Până ne vedem în grădină",
    scheduleTitle: "De la slujbă la joacă",
    schedule: [
      ["10:30", "Slujba de botez", "În biserica de lângă parc"],
      ["12:00", "Limonadă și poze", "În grădina cu margarete"],
      ["13:00", "Prânzul", "La pavilion"],
      ["15:30", "Atelier de colaj", "Pe terasa copiilor"],
    ],
    places: [
      ["Biserica de lângă parc", "Strada Nicolae Iorga 10, Brașov"],
      ["Pavilionul Margaretelor", "Strada Plopilor 6, Brașov"],
    ],
    rsvp: [
      "Cine vine la joacă?",
      "Scrieți-ne și vârstele copiilor, ca să pregătim materialele pentru atelier.",
    ],
    dress: [
      "Un strop de roșu",
      "Bulinele, fundițele sau șosetele roșii sunt binevenite în fotografia de familie.",
      ["#D43B2D", "#244E40", "#99D8BC", "#F8CF59"],
    ],
    questions: [
      [
        "Ce fac copiii la atelier?",
        "Decupează și lipesc flori și buburuze din hârtie, alături de un animator.",
      ],
      [
        "Unde ținem atelierul dacă plouă?",
        "În sala de lângă pavilion, la aceeași oră.",
      ],
    ],
  }),
  norisor: examples({
    story: [
      "Deasupra pătuțului",
      "În fiecare seară, Toma urmărește cele trei steluțe de sub norișorul cusut de bunica. Pe cea din mijloc am prins-o cu firul auriu rămas de la primul lui brăduț.",
      "Noi, Diana și Radu, alături de nașii Mara și Filip, vă invităm la botezul băiețelului nostru.",
    ],
    countdown: "Până ne adunăm la Sinaia",
    scheduleTitle: "O zi de iarnă în familie",
    schedule: [
      ["12:30", "Botezul lui Toma", "La biserica din vale"],
      ["13:45", "Ceai și cozonac", "În holul vilei"],
      ["14:30", "Prânzul festiv", "În salonul cu șemineu"],
      ["17:00", "Tortul cu steluțe", "La fereastra spre munte"],
    ],
    places: [
      ["Biserica din vale", "Strada Mănăstirii 5, Sinaia"],
      ["Vila dintre Brazi", "Strada Furnica 23, Sinaia"],
    ],
    rsvp: [
      "Veniți la munte cu noi?",
      "Lăsați-ne numele celor care vin și ziua în care ajungeți la Sinaia.",
    ],
    dress: [
      "Culori de iarnă",
      "Un tricot moale sau o cămașă bleu se potrivesc unei după-amiezi la căldură.",
      ["#355580", "#99BCE1", "#EAD28D", "#FFF5DD"],
    ],
    questions: [
      [
        "Venim cu trenul. Ne poate lua cineva?",
        "Da, trimiteți-ne ora sosirii și vă așteptăm la gară.",
      ],
      [
        "Avem unde să culcăm copiii?",
        "Am păstrat camera de lângă salon pentru somnul de după prânz.",
      ],
    ],
  }),
} satisfies Record<Sezatoare, ReturnType<typeof examples>>;
const motifs: Record<Sezatoare, string> = {
  frivolite: "suveică Craiova dantelă satin croșetat Oltenia mov",
  ateneu: "București Ateneu auriu concert roșu cupolă",
  salcie: "Snagov nuntă verde lac pădure romantic ponton",
  cobza: "Botoșani tradițional muzică horă folclor cobză Moldova",
  iris: "cianotipie iris Cluj floare albastru cununie civilă",
  iepuras: "iepure iepuraș fragi Bucovina roz fetiță",
  casuta: "Breb Maramureș casă lemn poartă albastru băiat",
  candela: "religios creștin ortodox Iași biserică aur băiat",
  buburuza: "buburuză flori margarete buline Brașov fetiță",
  norisor: "băiețel nor norișor lună stele iarnă munte Sinaia",
};
export function sezatoareSearchTerms(id: string) {
  return isSezatoare(id)
    ? `șezătoare românesc românească românești România ${motifs[id]}`
    : "";
}
