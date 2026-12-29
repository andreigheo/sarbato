import { examples } from "./programme";
export const meleag = {
  scoarta: {
    event: "wedding",
    name: "Pomul vieții",
    description: "Nuntă oltenească · Scoarță țesută cu păsări și ramuri",
    action: "Desfă țesătura",
    names: "Lina & Dinu",
    eyebrow: "Vă poftim la nunta noastră",
    button: "Venim la nuntă",
    agenda: "Ziua nunții",
    accent: "#F9CF82",
    background: "#121F34",
    surface: "#152339",
    text: "#FFF4DC",
    foil: "#FFDB98",
  },
  peles: {
    event: "wedding",
    name: "Albumul de la Peleș",
    description: "Nuntă de iarnă la Sinaia · Album verde și gravură în argint",
    action: "Deschide albumul",
    names: "Vera & Andrei",
    eyebrow: "Nunta noastră la munte",
    button: "Vin la Sinaia",
    agenda: "Sâmbăta noastră",
    accent: "#285141",
    background: "#072C25",
    surface: "#F9F2E2",
    text: "#213931",
    foil: "#435947",
  },
  faleza: {
    event: "wedding",
    name: "Pe faleza din Constanța",
    description: "Cununie la Marea Neagră · Litografie Art Nouveau",
    action: "Deschide fereastra",
    names: "Mira & Tudor",
    eyebrow: "Cununia noastră la mare",
    button: "Vin pe faleză",
    agenda: "Întâlnirea pe mal",
    accent: "#164E68",
    background: "#13394F",
    surface: "#E8F7FA",
    text: "#16354C",
    foil: "#70462D",
  },
  verighete: {
    event: "wedding",
    name: "Cutia de catifea",
    description: "Nuntă la Iași · Verighete de aur, iasomie și catifea vișinie",
    action: "Ridică capacul cutiei",
    names: "Sofia & Rareș",
    eyebrow: "Vă invităm la cununia religioasă",
    button: "Confirm participarea",
    agenda: "Cununia și petrecerea",
    accent: "#FFDB92",
    background: "#430817",
    surface: "#500B1D",
    text: "#FFF1DD",
    foil: "#F7C37A",
  },
  oas: {
    event: "wedding",
    name: "Cununa din Oaș",
    description: "Nuntă oșenească · Mărgele roșii, oglinzi și panglici",
    action: "Învârte rozeta",
    names: "Ancuța & Petru",
    eyebrow: "Vă chemăm la nuntă în Țara Oașului",
    button: "Venim la joc",
    agenda: "Rânduiala nunții",
    accent: "#8D1D28",
    background: "#53181A",
    surface: "#FFF4DB",
    text: "#382119",
    foil: "#175444",
  },
  pelican: {
    event: "baptism",
    name: "Cuibul din Deltă",
    description: "Botez în Dobrogea · Pelicani și nuferi din hârtie decupată",
    action: "Deschide nufărul",
    names: "Luca",
    eyebrow: "Botez în Delta Dunării",
    button: "Vin la botez",
    agenda: "Slujba și prânzul",
    accent: "#115168",
    background: "#084454",
    surface: "#E4F6FC",
    text: "#15384C",
    foil: "#883C33",
  },
  scutec: {
    event: "baptism",
    name: "Pânza de mir",
    description: "Botez de fetiță · Pânză de mir cu broderie roz și trandafiri",
    action: "Desfă pânza",
    names: "Ilinca",
    eyebrow: "Botezul fetiței noastre",
    button: "Vin să o cunosc",
    agenda: "Ziua Ilincăi",
    accent: "#903954",
    background: "#542536",
    surface: "#FFF5EC",
    text: "#422632",
    foil: "#775131",
  },
  mosor: {
    event: "baptism",
    name: "Păpușa cu fir roșu",
    description: "Botez · Păpușă în ie și atelier de cusut în miniatură",
    action: "Derulează mosorul",
    names: "Măriuca",
    eyebrow: "Botezul fetiței noastre",
    button: "Venim la botez",
    agenda: "Ziua Măriucăi",
    accent: "#902C20",
    background: "#542719",
    surface: "#FFF1D8",
    text: "#41281B",
    foil: "#64501E",
  },
  strugurel: {
    event: "baptism",
    name: "Ariciul din podgorie",
    description: "Botez în Dealu Mare · Acuarelă de toamnă cu viță și struguri",
    action: "Ridică frunzele",
    names: "Matei",
    eyebrow: "Botezul băiețelului nostru",
    button: "Vin la podgorie",
    agenda: "Ziua lui Matei",
    accent: "#603865",
    background: "#423220",
    surface: "#FFF2D7",
    text: "#3A3020",
    foil: "#43542C",
  },
  clopotel: {
    event: "baptism",
    name: "Clopoțel de Maramureș",
    description: "Botez de iarnă · Biserică de lemn în guașă și lumină aurie",
    action: "Leagănă clopoțelul",
    names: "Ștefan",
    eyebrow: "Botez în satul bunicilor",
    button: "Vin la botez",
    agenda: "Ziua botezului",
    accent: "#FFDA8C",
    background: "#121E46",
    surface: "#111D40",
    text: "#FDF4DD",
    foil: "#FFE3AF",
  },
} as const;
export type Meleag = keyof typeof meleag;
export function isMeleag(id: string): id is Meleag {
  return Object.hasOwn(meleag, id);
}
export const meleagDates = {
  scoarta: {
    date: "4 septembrie 2027",
    iso: "2027-09-04",
    deadline: "4 august 2027",
  },
  peles: {
    date: "13 februarie 2027",
    iso: "2027-02-13",
    deadline: "10 ianuarie 2027",
  },
  faleza: { date: "5 iunie 2027", iso: "2027-06-05", deadline: "15 mai 2027" },
  verighete: {
    date: "29 mai 2027",
    iso: "2027-05-29",
    deadline: "29 aprilie 2027",
  },
  oas: { date: "21 august 2027", iso: "2027-08-21", deadline: "21 iulie 2027" },
  pelican: {
    date: "10 iulie 2027",
    iso: "2027-07-10",
    deadline: "20 iunie 2027",
  },
  scutec: { date: "12 iunie 2027", iso: "2027-06-12", deadline: "29 mai 2027" },
  mosor: {
    date: "18 septembrie 2027",
    iso: "2027-09-18",
    deadline: "4 septembrie 2027",
  },
  strugurel: {
    date: "2 octombrie 2027",
    iso: "2027-10-02",
    deadline: "18 septembrie 2027",
  },
  clopotel: {
    date: "30 ianuarie 2027",
    iso: "2027-01-30",
    deadline: "15 ianuarie 2027",
  },
} satisfies Record<Meleag, { date: string; iso: string; deadline: string }>;
export const meleagCopy = {
  scoarta: examples({
    story: [
      "Două păsări pe aceeași ramură",
      "Pe scoarța din casa bunicii sunt două păsări care se privesc de o parte și de alta a unui pom. Am crescut numărându-i ramurile. La nuntă o să o vedeți în spatele mesei noastre.",
      "Vă invităm la Horezu, împreună cu părinții și cu nașii noștri, Silvia și Ion.",
    ],
    countdown: "Până ne adunăm la Horezu",
    scheduleTitle: "De la biserică la joc",
    schedule: [
      ["15:00", "Cununia religioasă", "Biserica din târg"],
      ["16:30", "Fotografii cu familia", "În curtea olarilor"],
      ["18:00", "Masa de nuntă", "La Hanul cu Scoarțe"],
      ["19:30", "Sârba mirilor", "În sala mare"],
    ],
    places: [
      ["Biserica din târg", "Strada Unirii 8, Horezu"],
      ["Curtea olarilor", "Strada Olari 14, Horezu"],
      ["Hanul cu Scoarțe", "Strada Tudor Vladimirescu 27, Horezu"],
    ],
    rsvp: [
      "Pe cine așezăm la masă?",
      "Lăsați-ne numele celor care vin și câte porții pentru copii să pregătim.",
    ],
    dress: [
      "Culori din țesătură",
      "O cămașă cu broderie sau un accesoriu de culoarea șofranului se vor potrivi de minune.",
      ["#18283C", "#CA573B", "#E6B967", "#FAF1D9"],
    ],
    questions: [
      ["Putem veni direct la han?", "Da, primim oaspeții de la ora 18."],
      [
        "Unde putem dormi?",
        "Am păstrat câteva camere la han. Spuneți-ne la confirmare dacă rămâneți până duminică.",
      ],
    ],
  }),
  peles: examples({
    story: [
      "Pe aleea către castel",
      "Prima fotografie în doi ne-a făcut-o un domn care cobora de la Peleș. Era februarie și ningea atât de tare încât în poză aproape că nu ni se văd fețele. Anul acesta încercăm din nou, în haine de nuntă.",
      "Ne-ar bucura să apăreți în albumul nostru, alături de nașii Ioana și Victor.",
    ],
    countdown: "Până la nunta din Sinaia",
    scheduleTitle: "O după-amiază de iarnă",
    schedule: [
      ["13:00", "Cununia civilă", "La primărie"],
      ["14:30", "Plimbare și fotografii", "Pe aleea spre Peleș"],
      ["16:00", "Ceai cald", "În salonul vilei"],
      ["18:00", "Cina și valsul", "În sala cu șemineu"],
    ],
    places: [
      ["Primăria Sinaia", "Bulevardul Carol I 47, Sinaia"],
      ["Aleea Peleșului", "Aleea Peleșului, Sinaia"],
      ["Vila cu Brazi", "Strada Furnica 18, Sinaia"],
    ],
    rsvp: [
      "Ne vedem la vilă?",
      "Scrieți-ne dacă veniți la plimbare și câte camere să vă oprim pentru sâmbătă seară.",
    ],
    dress: [
      "Verde de brad și argintiu",
      "Pentru alee luați încălțăminte de iarnă. La vilă avem garderobă și loc de schimbat.",
      ["#083E32", "#AEC6BF", "#DEE5EB", "#FFFDF6"],
    ],
    questions: [
      [
        "Intrăm în castel?",
        "Fotografiile sunt în aer liber, pe alee. Nu avem nevoie de bilete.",
      ],
      [
        "Ce facem dacă ninge puternic?",
        "Mergem de la primărie la vilă și facem fotografiile în salon.",
      ],
    ],
  }),
  faleza: examples({
    story: [
      "O bancă spre mare",
      "Cât am stat departe de Constanța, ne-am trimis cărți poștale cu faleza. Acum avem din nou marea la câteva străzi de casă și o bancă preferată în dreptul Cazinoului.",
      "Vă invităm să ne fiți alături la cununia civilă, împreună cu martorii noștri, Iulia și Robert.",
    ],
    countdown: "Până la întâlnirea de pe faleză",
    scheduleTitle: "Sâmbătă în peninsulă",
    schedule: [
      ["11:00", "Cununia civilă", "La Casa Căsătoriilor"],
      ["12:30", "Fotografii", "Pe faleză, în fața Cazinoului"],
      ["14:00", "Prânz la terasă", "În portul turistic"],
    ],
    places: [
      ["Casa Căsătoriilor", "Strada Mihai Eminescu 20, Constanța"],
      ["Faleza Cazinoului", "Bulevardul Regina Elisabeta, Constanța"],
      ["Terasa de pe Chei", "Portul Tomis, Constanța"],
    ],
    rsvp: [
      "Câte locuri oprim pe terasă?",
      "Spuneți-ne cine vine și dacă preferați un meniu fără pește sau fructe de mare.",
    ],
    dress: [
      "Albastru de mare",
      "Ținută lejeră de zi și un sacou pentru briza de pe faleză.",
      ["#156187", "#83C7DA", "#F3B27F", "#FFFAE9"],
    ],
    questions: [
      [
        "Unde ne vedem pentru poze?",
        "Lângă balustrada din dreptul intrării în Cazino, la 12:30.",
      ],
      [
        "Dacă plouă, se schimbă ora mesei?",
        "Păstrăm ora 14. Restaurantul ne primește și în salonul interior.",
      ],
    ],
  }),
  verighete: examples({
    story: [
      "În grija nașilor",
      "În dimineața nunții îi încredințăm nașei o cutiuță de catifea. Înăuntru sunt cele două verighete pe care am gravat, fiecare în taină, câte un cuvânt pentru celălalt.",
      "Alături de părinți și de nașii Cristina și Paul, vă așteptăm la Iași.",
    ],
    countdown: "Până purtăm verighetele",
    scheduleTitle: "O seară în Copou",
    schedule: [
      ["16:00", "Slujba cununiei", "Biserica din Copou"],
      ["17:00", "Fotografii", "În grădina bisericii"],
      ["19:00", "Primirea invitaților", "La Vila cu Iasomie"],
      ["20:00", "Primul dans", "În sala de bal"],
    ],
    places: [
      ["Biserica din Copou", "Strada Toma Cozma 41, Iași"],
      ["Vila cu Iasomie", "Aleea Trandafirilor 14, Iași"],
    ],
    rsvp: [
      "Veți fi alături de noi?",
      "Indicați numele fiecărui invitat și eventualele alergii pe care să le comunicăm bucătarului.",
    ],
    dress: [
      "Ținută de seară",
      "Am ales vișiniu, auriu și accente de iasomie pentru sala de bal.",
      ["#6D1126", "#C79A4C", "#F7E8C6", "#2F1724"],
    ],
    questions: [
      [
        "Putem face fotografii în timpul slujbei?",
        "Vă rugăm să lăsați telefoanele deoparte în biserică. Vă trimitem fotografiile după nuntă.",
      ],
      [
        "Există locuri de parcare la vilă?",
        "Da, accesul în curtea din spate se face pe lângă poarta mică.",
      ],
    ],
  }),
  oas: examples({
    story: [
      "Mărgea cu mărgea",
      "De câte ori mergeam la mătușa mea, îmi arăta câte un rând nou de mărgele. Abia când mi-a așezat cununa pe cap am văzut că în mijloc pusese și florile de pe cununa mamei.",
      "Împreună cu nașii Ileana și Vasile, vă poftim acasă la noi, în Negrești-Oaș.",
    ],
    countdown: "Până la jocul din Oaș",
    scheduleTitle: "De la gătitul miresei la masa mare",
    schedule: [
      ["10:00", "Gătitul miresei", "În casa părintească"],
      ["13:00", "Pornirea alaiului", "Din fața porții"],
      ["14:00", "Cununia religioasă", "La biserică"],
      ["17:00", "Masa și jocul", "La Casa Oșenească"],
    ],
    places: [
      ["Casa miresei", "Strada Livezii 12, Negrești-Oaș"],
      ["Biserica din centru", "Strada Victoriei 18, Negrești-Oaș"],
      ["Casa Oșenească", "Strada Turului 7, Negrești-Oaș"],
    ],
    rsvp: [
      "Cine vine cu noi în alai?",
      "Scrieți-ne câți veniți la masă și dacă vă pregătim loc în microbuzul care însoțește alaiul.",
    ],
    dress: [
      "Haine de sărbătoare",
      "Costumul popular e binevenit. Alegeți ceva în care puteți juca până târziu.",
      ["#B12530", "#17674B", "#DEAC49", "#FDF0D1"],
    ],
    questions: [
      [
        "Putem veni doar la cununie și la masă?",
        "Sigur. Vă așteptăm în fața bisericii la ora 14.",
      ],
      [
        "Cât de devreme putem ajunge la casa miresei?",
        "De la 9:30 găsiți poarta deschisă și cafeaua pregătită.",
      ],
    ],
  }),
  pelican: examples({
    story: [
      "Un pui la noi în cuib",
      "Din camera în care am copilărit se vede lacul. De când a venit Luca, dimineața ne așezăm cu el la fereastră să vedem cum trec pelicanii.",
      "Noi, Ana și Horia, împreună cu nașii Paula și Cătălin, vă invităm la botezul lui Luca în Mahmudia.",
    ],
    countdown: "Până la botezul lui Luca",
    scheduleTitle: "O zi pe malul Dunării",
    schedule: [
      ["11:00", "Slujba de botez", "La biserica din sat"],
      ["12:00", "Fotografii cu nașii", "În curte"],
      ["13:00", "Prânz la pensiune", "Pe terasa acoperită"],
      ["16:00", "Tortul", "Lângă masa copiilor"],
    ],
    places: [
      ["Biserica din sat", "Strada Bisericii 4, Mahmudia, Tulcea"],
      ["Pensiunea cu Nuferi", "Strada Dunării 15, Mahmudia, Tulcea"],
    ],
    rsvp: [
      "Vă așteptăm pe terasă?",
      "Spuneți-ne câți adulți și copii vin și câte porții fără pește doriți.",
    ],
    dress: [
      "Culorile Deltei",
      "Albastru deschis, corai și alb pentru o zi călduroasă pe malul apei.",
      ["#187789", "#F1806B", "#EFC156", "#F9FAF0"],
    ],
    questions: [
      [
        "Avem nevoie de barcă?",
        "Nu, puteți ajunge cu mașina până la pensiune.",
      ],
      [
        "Unde putem schimba bebelușul?",
        "În camera de lângă recepție găsiți o masă de înfășat.",
      ],
    ],
  }),
  scutec: examples({
    story: [
      "O floare în fiecare colț",
      "Nașa i-a cusut Ilincăi patru flori mici pe pânza de mir. Pe ultima a terminat-o la noi în bucătărie, într-o după-amiază în care cea mică a dormit în brațele tatălui ei.",
      "Diana și Sebastian, alături de nașii Oana și Liviu, vă invită la botezul Ilincăi.",
    ],
    countdown: "Până la întâlnirea cu Ilinca",
    scheduleTitle: "Sâmbătă în familie",
    schedule: [
      ["12:00", "Sfântul Botez", "La biserica de lângă parc"],
      ["13:30", "Bun venit", "Pe terasa cu trandafiri"],
      ["14:00", "Masa de botez", "În salon"],
      ["16:30", "Tortul Ilincăi", "În grădină"],
    ],
    places: [
      ["Biserica de lângă parc", "Strada Parcului 3, Bacău"],
      ["Casa Trandafirilor", "Strada Primăverii 16, Bacău"],
    ],
    rsvp: [
      "Câte locuri să pregătim?",
      "Lăsați-ne numărul de adulți și copii și câte scaune înalte să aducem la masă.",
    ],
    dress: [
      "Roz și fildeș",
      "Pentru pozele de familie am ales tonuri delicate de roz și crem. Purtați ce vă place.",
      ["#AC5168", "#E9ADAF", "#C8A56E", "#FFF1E3"],
    ],
    questions: [
      [
        "Se poate intra cu căruciorul?",
        "Da, pe intrarea din grădină ajungeți direct în salon.",
      ],
      [
        "Când putem face poze cu Ilinca?",
        "După slujbă, în parc, înainte de somnul ei de prânz.",
      ],
    ],
  }),
  mosor: examples({
    story: [
      "Prima păpușă",
      "Bunica a făcut o păpușă dintr-o bucată de pânză rămasă de la ia mea. I-a împletit două codițe și i-a legat funde roșii, exact cum mi le lega mie în prima zi de școală.",
      "Cu drag, Irina și Toma, împreună cu nașii Livia și Dragoș, vă așteptăm la botezul Măriucăi.",
    ],
    countdown: "Până ne adunăm la bunici",
    scheduleTitle: "De la slujbă în grădină",
    schedule: [
      ["11:30", "Botezul Măriucăi", "Biserica din centru"],
      ["13:00", "Prânzul", "Casa cu Prispă"],
      ["15:00", "Teatru de păpuși", "În foișor"],
      ["16:00", "Tortul", "În grădină"],
    ],
    places: [
      ["Biserica din centru", "Strada Bisericii 2, Câmpulung Muscel"],
      ["Casa cu Prispă", "Strada Grădinii 12, Câmpulung Muscel"],
    ],
    rsvp: [
      "Cine vine la spectacol?",
      "Spuneți-ne câți veniți la masă și câte locuri mici să pregătim în primul rând.",
    ],
    dress: [
      "Pânză și fir roșu",
      "O panglică, o batistă sau o ie cu fir roșu vor arăta tare frumos la fotografia de familie.",
      ["#BA3928", "#D99755", "#53705A", "#FFEFCE"],
    ],
    questions: [
      [
        "Cât ține spectacolul?",
        "Povestea durează douăzeci de minute. Părinții pot sta lângă cei mici.",
      ],
      [
        "Există loc de joacă dacă plouă?",
        "Da, mutăm teatrul și jucăriile în sala de lângă terasă.",
      ],
    ],
  }),
  strugurel: examples({
    story: [
      "Micul vecin din vie",
      "Vara asta, la plimbarea de seară cu Matei, am întâlnit un arici lângă poarta viei. Bunicul i-a făcut o căsuță din frunze și de atunci ne oprim acolo în fiecare zi.",
      "Vă invităm la botez în satul bunicilor, noi, Andreea și Răzvan, împreună cu nașii Laura și Vlad.",
    ],
    countdown: "Până la prânzul dintre vii",
    scheduleTitle: "Sâmbătă la podgorie",
    schedule: [
      ["12:30", "Slujba", "Biserica din Ceptura"],
      ["14:00", "Fotografii în vie", "La foișor"],
      ["14:30", "Masa de botez", "În salonul podgoriei"],
      ["17:00", "Tortul lui Matei", "Lângă fereastra spre vie"],
    ],
    places: [
      ["Biserica din Ceptura", "Strada Principală 19, Ceptura de Jos, Prahova"],
      ["Foișorul dintre Vii", "Strada Viilor 24, Ceptura de Sus, Prahova"],
    ],
    rsvp: [
      "Ne vedem între vii?",
      "Scrieți-ne câte porții să pregătim și dacă aveți nevoie de transport între biserică și salon.",
    ],
    dress: [
      "Toamna în vie",
      "Verde măsliniu, prună și ocru. Pentru plimbarea pe deal luați pantofi comozi.",
      ["#653D6A", "#798547", "#D8A041", "#FFEFD0"],
    ],
    questions: [
      [
        "E departe foișorul de salon?",
        "Sunt alături, la capătul unei alei scurte.",
      ],
      [
        "Unde pot dormi copiii?",
        "Am rezervat două camere la parter pentru somnul de după-amiază.",
      ],
    ],
  }),
  clopotel: examples({
    story: [
      "Clopoțelul de la poartă",
      "Când eram mici, legam un clopoțel la poartă ca să auzim când sosesc bunicii. Acum ei sunt cei care ne așteaptă acasă, cu soba aprinsă și un pătuț pentru Ștefan.",
      "Noi, Mara și Daniel, împreună cu nașii Anca și Petru, vă poftim la botezul lui Ștefan.",
    ],
    countdown: "Până ne vedem în Maramureș",
    scheduleTitle: "O sâmbătă de iarnă",
    schedule: [
      ["11:00", "Botezul lui Ștefan", "În biserica de lemn"],
      ["12:30", "Primirea la han", "Cu ceai și cozonac"],
      ["13:00", "Masa în familie", "În salonul cu sobă"],
      ["16:30", "Tortul", "Lângă ferestrele spre sat"],
    ],
    places: [
      ["Biserica de lemn", "Strada Principală 15, Budești, Maramureș"],
      ["Hanul de sub Deal", "Strada Principală 48, Budești, Maramureș"],
    ],
    rsvp: [
      "Cine vine la Budești?",
      "Spuneți-ne câți veniți la botez, dacă doriți cazare și în ce zi ajungeți.",
    ],
    dress: [
      "Albastru de iarnă",
      "Haine călduroase pentru biserica de lemn și încălțăminte de schimb pentru han.",
      ["#142348", "#48618C", "#DCAD56", "#FFFAEA"],
    ],
    questions: [
      [
        "Putem ajunge de vineri?",
        "Da, putem rezerva camere de vineri după-amiază. Scrieți-ne la confirmare.",
      ],
      [
        "Există transport de la biserică?",
        "Microbuzul hanului ne așteaptă la poartă după slujbă.",
      ],
    ],
  }),
} satisfies Record<Meleag, ReturnType<typeof examples>>;
const motifs: Record<Meleag, string> = {
  scoarta: "scoarță covor oltenesc Horezu pom păsări",
  peles: "castel Peleș munte Sinaia cununie civilă iarnă",
  faleza: "Constanța mare Cazino faleză cununie civilă",
  verighete: "Iași cununie religioasă biserică iasomie inele",
  oas: "Oaș port popular mireasă cunună mărgele",
  pelican: "botez nufăr Dobrogea Deltă băiețel",
  scutec: "mir pânză trandafiri fetiță",
  mosor: "păpușă ie cusut fetiță",
  strugurel: "arici podgorie toamnă băiețel",
  clopotel: "clopoțel Maramureș iarnă băiețel",
};
export function meleagSearchTerms(id: string) {
  return isMeleag(id)
    ? `meleaguri românesc românească românești tradițional național ${motifs[id]}`
    : "";
}
