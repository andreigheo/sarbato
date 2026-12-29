import { examples } from "./programme";
export const ulita = {
  cartepostala: {
    event: "wedding",
    name: "Cu drag din Sighișoara",
    description: "Cununie în cetate · Carte poștală colorată de mână",
    action: "Întoarce ilustrata",
    names: "Ana & Șerban",
    eyebrow: "Ne întâlnim în cetate",
    button: "Vin în cetate",
    agenda: "Pe străzile Sighișoarei",
    accent: "#15535B",
    background: "#10434A",
    surface: "#FAF1DD",
    text: "#302C23",
    foil: "#853623",
  },
  potcoava: {
    event: "wedding",
    name: "Trăsura de la conac",
    description: "Nuntă în Muntenia · Potcoavă de aur pe piele verde",
    action: "Ridică potcoava",
    names: "Alina & Mihai",
    eyebrow: "Vă invităm la nunta noastră",
    button: "Venim la conac",
    agenda: "Cununia și balul",
    accent: "#FFDC9D",
    background: "#103629",
    surface: "#103629",
    text: "#FFF6E7",
    foil: "#F7DFA6",
  },
  nalba: {
    event: "wedding",
    name: "Obloane cu nalbe",
    description: "Nuntă în Dobrogea · Acuarelă cu gospodărie lipovenească",
    action: "Deschide obloanele",
    names: "Mira & Ivan",
    eyebrow: "Nuntă la Sfântu Gheorghe",
    button: "Vin în Deltă",
    agenda: "Ziua noastră",
    accent: "#174D8A",
    background: "#113A68",
    surface: "#F9FBF8",
    text: "#183B57",
    foil: "#833350",
  },
  vinoteca: {
    event: "wedding",
    name: "Un toast în Dealu Mare",
    description: "Nuntă la cramă · Cristal și gravură în cupru pe fond merlot",
    action: "Ciocnește paharul",
    names: "Irina & Paul",
    eyebrow: "Vă invităm la nunta dintre vii",
    button: "Vin la nuntă",
    agenda: "Programul serii",
    accent: "#FFD2A8",
    background: "#300B17",
    surface: "#390F1D",
    text: "#FFF1E6",
    foil: "#FFD1A2",
  },
  roata: {
    event: "wedding",
    name: "Soare de aramă",
    description: "Cununie la Mogoșoaia · Arcade din hârtie și foiță de cupru",
    action: "Învârte soarele",
    names: "Eva & Tudor",
    eyebrow: "Cununia noastră la Mogoșoaia",
    button: "Vin la cununie",
    agenda: "Orele întâlnirii",
    accent: "#713017",
    background: "#703521",
    surface: "#FBE8D9",
    text: "#42261F",
    foil: "#80351F",
  },
  vulpisor: {
    event: "baptism",
    name: "Vulpișorul din livadă",
    description:
      "Botez la Voinești · Vulpișor în vestă cusută, modelat din lut",
    action: "Pornește prin livadă",
    names: "Luca",
    eyebrow: "Botezul băiețelului nostru",
    button: "Vin la botez",
    agenda: "Ziua lui Luca",
    accent: "#8A351B",
    background: "#6B301E",
    surface: "#FFF0D7",
    text: "#402719",
    foil: "#195448",
  },
  broscuta: {
    event: "baptism",
    name: "Broscuța cu coroniță",
    description: "Botez la Sinaia · Basm în guașă cu nuferi și castel",
    action: "Fă broscuța să sară",
    names: "Ilinca",
    eyebrow: "Botezul micuței noastre",
    button: "Vin să o cunosc",
    agenda: "Ziua Ilincăi",
    accent: "#215541",
    background: "#184C40",
    surface: "#EDF7E3",
    text: "#20392E",
    foil: "#684715",
  },
  lacramioare: {
    event: "baptism",
    name: "Pași printre lăcrămioare",
    description: "Botez la Pitești · Botoșei croșetați și funde bleu",
    action: "Desfă fundițele",
    names: "David",
    eyebrow: "Prima sărbătoare a lui David",
    button: "Vin la botez",
    agenda: "Slujba și prânzul",
    accent: "#365471",
    background: "#364B5C",
    surface: "#FCF9EF",
    text: "#263849",
    foil: "#405A38",
  },
  mure: {
    event: "baptism",
    name: "Somn în coșul cu mure",
    description: "Botez în Bucovina · Pârș de pădure în creion colorat",
    action: "Descoperă poienița",
    names: "Sonia",
    eyebrow: "Vă invităm la botezul Soniei",
    button: "Venim cu drag",
    agenda: "Sâmbăta Soniei",
    accent: "#573669",
    background: "#432B50",
    surface: "#F5ECFA",
    text: "#3B2444",
    foil: "#55345F",
  },
  steluta: {
    event: "baptism",
    name: "Steaua din Bucovina",
    description: "Botez de iarnă la Suceava · Mozaic de sticlă și aur",
    action: "Aprinde steaua",
    names: "Matei",
    eyebrow: "Sfântul Botez al fiului nostru",
    button: "Confirm participarea",
    agenda: "Ziua botezului",
    accent: "#FFDA84",
    background: "#10204B",
    surface: "#112655",
    text: "#FFF7DC",
    foil: "#F8D587",
  },
} as const;
export type Ulita = keyof typeof ulita;
export function isUlita(id: string): id is Ulita {
  return Object.hasOwn(ulita, id);
}
export const ulitaDates = {
  cartepostala: {
    date: "22 mai 2027",
    iso: "2027-05-22",
    deadline: "22 aprilie 2027",
  },
  potcoava: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "11 august 2027",
  },
  nalba: {
    date: "24 iulie 2027",
    iso: "2027-07-24",
    deadline: "24 iunie 2027",
  },
  vinoteca: {
    date: "2 octombrie 2027",
    iso: "2027-10-02",
    deadline: "2 septembrie 2027",
  },
  roata: { date: "12 iunie 2027", iso: "2027-06-12", deadline: "22 mai 2027" },
  vulpisor: {
    date: "18 septembrie 2027",
    iso: "2027-09-18",
    deadline: "4 septembrie 2027",
  },
  broscuta: { date: "15 mai 2027", iso: "2027-05-15", deadline: "1 mai 2027" },
  lacramioare: {
    date: "29 mai 2027",
    iso: "2027-05-29",
    deadline: "15 mai 2027",
  },
  mure: {
    date: "21 august 2027",
    iso: "2027-08-21",
    deadline: "7 august 2027",
  },
  steluta: {
    date: "16 ianuarie 2027",
    iso: "2027-01-16",
    deadline: "3 ianuarie 2027",
  },
} satisfies Record<Ulita, { date: string; iso: string; deadline: string }>;
export const ulitaCopy = {
  cartepostala: examples({
    story: [
      "O ilustrată pentru acasă",
      "Din fiecare loc în care am ajuns împreună ne-am trimis acasă câte o carte poștală. Pe cea din Sighișoara scrie, cu două scrisuri diferite, „Aici să fie nunta!”.",
      "Veniți să ne fiți alături la cununia civilă, împreună cu martorii noștri, Dora și Vlad.",
    ],
    countdown: "Până ne vedem sub turn",
    scheduleTitle: "O după-amiază în cetate",
    schedule: [
      ["14:00", "Cununia civilă", "În sala de ceremonii"],
      ["15:00", "Fotografia de grup", "La Turnul cu Ceas"],
      ["16:00", "Cafea și plăcinte", "În curtea cu mușcate"],
      ["18:00", "Cina de nuntă", "La casa din piață"],
    ],
    places: [
      ["Sala de ceremonii", "Piața Muzeului 7, Sighișoara"],
      ["Turnul cu Ceas", "Strada Turnului, Sighișoara"],
      ["Casa cu Mușcate", "Piața Cetății 9, Sighișoara"],
    ],
    rsvp: [
      "Cui îi scriem următoarea ilustrată?",
      "Lăsați-ne numele celor care vin la cină și spuneți-ne dacă rămâneți în cetate peste noapte.",
    ],
    dress: [
      "Culorile caselor din piață",
      "Alegeți o nuanță pastelată și pantofi comozi pentru străduțele pietruite.",
      ["#247D81", "#CE6552", "#E4BC76", "#F5E6CD"],
    ],
    questions: [
      [
        "Unde ne lăsăm mașina?",
        "Vă așteptăm la parcarea de la baza cetății la 13:15 și urcăm împreună.",
      ],
      [
        "Putem ajunge direct la cină?",
        "Da, ne găsiți în curtea Casei cu Mușcate începând cu ora 16.",
      ],
    ],
  }),
  potcoava: examples({
    story: [
      "Pe aleea de castani",
      "Prima noastră întâlnire a fost la manej, într-o sâmbătă în care amândoi am ajuns cu o oră prea devreme. Am pornit pe jos pe aleea de castani. În ziua nunții o străbatem în trăsură.",
      "Cu părinții aproape și cu nașii noștri, Maria și Sorin, vă poftim la conac.",
    ],
    countdown: "Până pornește trăsura",
    scheduleTitle: "Sâmbătă la domeniu",
    schedule: [
      ["15:00", "Cununia religioasă", "La biserica din sat"],
      ["16:30", "Sosirea mirilor", "Pe aleea de castani"],
      ["17:00", "Primirea invitaților", "În grădina conacului"],
      ["19:00", "Masa și balul", "În salonul de la parter"],
    ],
    places: [
      ["Biserica din sat", "Strada Bisericii 4, Florești, Prahova"],
      ["Conacul Castanilor", "Aleea Manejului 12, Florești, Prahova"],
    ],
    rsvp: [
      "Ne vedem la bal?",
      "Spuneți-ne câte locuri rezervăm la masă și dacă vă trebuie transport din Ploiești.",
    ],
    dress: [
      "Verde de pădure și auriu",
      "O ținută de seară și un accesoriu de catifea se vor potrivi de minune. Luați pantofi comozi pentru grădină.",
      ["#174436", "#752A3B", "#D6AD64", "#F4ECD8"],
    ],
    questions: [
      [
        "Cum ajungem de la biserică la conac?",
        "Microbuzul pleacă la ora 16 din fața bisericii.",
      ],
      [
        "Se poate dormi la conac?",
        "Avem câteva camere rezervate. Scrieți-ne la confirmare dacă vă trebuie una.",
      ],
    ],
  }),
  nalba: examples({
    story: [
      "Casa de la capătul uliței",
      "În fiecare vară vopsim obloanele în albastru. Anul acesta, când am dat scara jos, bunica ne-a întrebat unde punem masa mirilor. Am ales locul de lângă nalbe.",
      "Alături de nașii noștri, Ana și Pavel, vă așteptăm la nuntă în satul de la vărsarea Dunării.",
    ],
    countdown: "Până acostează barca",
    scheduleTitle: "Din port în grădină",
    schedule: [
      ["13:30", "Întâlnirea în sat", "La fântâna de lângă debarcader"],
      ["14:00", "Cununia religioasă", "În biserica din centru"],
      ["16:00", "Masa de nuntă", "În curtea cu nalbe"],
      ["19:30", "Dans la apus", "Pe terasa dinspre apă"],
    ],
    places: [
      ["Biserica din sat", "Strada I, Sfântu Gheorghe, Tulcea"],
      ["Casa cu Nalbe", "Strada a III-a 14, Sfântu Gheorghe, Tulcea"],
    ],
    rsvp: [
      "Pe cine așteptăm în port?",
      "Spuneți-ne când ajungeți cu barca și câți dintre voi preferă un meniu fără pește.",
    ],
    dress: [
      "Alb, albastru și roz",
      "Inul și bumbacul sunt numai bune pentru o zi pe mal. Seara prinde bine o cămașă cu mânecă lungă.",
      ["#245C9C", "#8DBADA", "#E59ABB", "#F4EADD"],
    ],
    questions: [
      [
        "Când să ajungem în sat?",
        "Vă așteptăm de vineri. Ne vedem la debarcader și vă însoțim la pensiune.",
      ],
      [
        "Ce facem dacă plouă?",
        "Mutăm mesele în foișorul acoperit din aceeași curte.",
      ],
    ],
  }),
  vinoteca: examples({
    story: [
      "Primul nostru toast",
      "La prima cină în doi ne-am propus să facem un toast pentru fiecare lucru bun care ni se întâmplă. Am umplut între timp un caiet cu motive. Pe ultima pagină am trecut data nunții.",
      "Împreună cu nașii Elena și Radu, vă invităm să ridicăm un pahar pentru începutul nostru.",
    ],
    countdown: "Până la primul toast",
    scheduleTitle: "O seară în podgorie",
    schedule: [
      ["15:30", "Cununia religioasă", "La biserica din Valea Călugărească"],
      ["17:30", "Aperitive în vie", "Pe terasa cramei"],
      ["18:30", "Toastul nașilor", "La masa de sub lumini"],
      ["20:00", "Primul dans", "În sala butoaielor"],
    ],
    places: [
      ["Biserica din centru", "Strada Principală 36, Valea Călugărească"],
      ["Crama de pe Deal", "Drumul Vinului 18, Valea Călugărească"],
    ],
    rsvp: [
      "Câte pahare pregătim?",
      "Lăsați-ne numele voastre și spuneți-ne câți vă întoarceți cu microbuzul.",
    ],
    dress: [
      "Nuanțe de toamnă",
      "Vișiniu, arămiu sau bleumarin. Pentru fotografiile în vie vă recomandăm un toc lat.",
      ["#64132A", "#C78956", "#283549", "#E5C7A7"],
    ],
    questions: [
      [
        "Avem transport la întoarcere?",
        "Da, spre Ploiești pleacă două microbuze, la miezul nopții și la ora două.",
      ],
      [
        "Există și băuturi fără alcool?",
        "Da, avem must, limonadă și un bar de cocktailuri fără alcool.",
      ],
    ],
  }),
  roata: examples({
    story: [
      "Sub aceeași arcadă",
      "Avem două fotografii din copilărie, făcute în ani diferiți, în același loc din curtea palatului. Le-am descoperit abia când părinții noștri au adus albumele la prima masă împreună.",
      "Vă invităm la cununia civilă, alături de martorii noștri, Raluca și Matei.",
    ],
    countdown: "Până facem poza în doi",
    scheduleTitle: "O zi lângă palat",
    schedule: [
      ["14:00", "Cununia civilă", "La casa de căsătorii"],
      ["15:15", "Fotografii", "La intrarea în parc"],
      ["16:30", "Prânzul târziu", "La pavilionul de lângă lac"],
      ["19:00", "Tortul", "Pe terasă"],
    ],
    places: [
      ["Casa de căsătorii", "Șoseaua București–Târgoviște 138, Mogoșoaia"],
      ["Intrarea în parc", "Strada Valea Parcului 1, Mogoșoaia"],
      ["Pavilionul de pe Lac", "Strada Lacului 8, Mogoșoaia"],
    ],
    rsvp: [
      "Veniți la masa de pe lac?",
      "Scrieți-ne cine vă însoțește și dacă doriți meniu vegetarian.",
    ],
    dress: [
      "Teracotă și piersică",
      "Ne-ar bucura ținutele de zi, în culori calde. La apus ne strângem pentru fotografia de grup.",
      ["#BE7455", "#E7AB84", "#F6D7BC", "#814831"],
    ],
    questions: [
      [
        "E nevoie de bilet pentru fotografii?",
        "Ne întâlnim în parc, fără să intrăm în sălile palatului.",
      ],
      [
        "Ce facem dacă întârziem?",
        "Ne găsiți la pavilion după ora 16:30. Păstrăm locurile pentru voi.",
      ],
    ],
  }),
  vulpisor: examples({
    story: [
      "Mărul din dreptul ferestrei",
      "În primăvara când l-am adus pe Luca acasă, bunicul a legat o panglică de mărul din fața ferestrei. La botez o să culegem împreună primele mere din pomul lui.",
      "Noi, Ioana și Alex, împreună cu nașii Mara și Filip, vă invităm la botez în satul bunicilor.",
    ],
    countdown: "Până ne adunăm în livadă",
    scheduleTitle: "O sâmbătă la Voinești",
    schedule: [
      ["11:00", "Botezul lui Luca", "În biserica din sat"],
      ["12:30", "Fotografii în livadă", "Sub mărul cu panglică"],
      ["13:30", "Masa în familie", "Pe terasa casei"],
      ["16:00", "Tort și mere coapte", "În foișor"],
    ],
    places: [
      ["Biserica din Voinești", "Strada Principală 16, Voinești, Dâmbovița"],
      ["Casa din Livadă", "Strada Merilor 5, Voinești, Dâmbovița"],
    ],
    rsvp: [
      "Cine vine la cules?",
      "Spuneți-ne câți veniți la masă și câte coșulețe să punem deoparte pentru copii.",
    ],
    dress: [
      "Portocaliu și verde de măr",
      "Alegeți haine comode pentru iarbă și ceva călduros pentru după-amiază.",
      ["#C65227", "#278078", "#E8AB54", "#F9DBC0"],
    ],
    questions: [
      [
        "Putem veni cu cei mici în livadă?",
        "Da, copiii vor culege mere împreună cu părinții, după prânz.",
      ],
      [
        "Ce facem dacă plouă?",
        "Rămânem pe terasa acoperită și pictăm mere de lemn.",
      ],
    ],
  }),
  broscuta: examples({
    story: [
      "Povestea de la ora șapte",
      "Tatăl Ilincăi a inventat o poveste cu o broscuță care își pierde coronița în lac. În fiecare seară o găsește altcineva. Pentru ziua botezului, fratele ei cel mare a pregătit un final nou.",
      "Noi, Andreea și Dan, alături de nașii Teodora și Rareș, vă așteptăm la Sinaia.",
    ],
    countdown: "Până începe povestea",
    scheduleTitle: "De la biserică la vilă",
    schedule: [
      ["12:00", "Sfântul Botez", "Biserica din centru"],
      ["13:15", "Poze în familie", "În parc, lângă fântână"],
      ["14:00", "Masa de botez", "În salonul de la vilă"],
      ["16:30", "Poveste și tort", "La colțul de lectură"],
    ],
    places: [
      ["Biserica din centru", "Strada Spătar Mihail Cantacuzino 6, Sinaia"],
      ["Vila cu Turn", "Strada Furnica 18, Sinaia"],
    ],
    rsvp: [
      "Ne vedem la vilă?",
      "Lăsați-ne numele celor care vin și vârsta copiilor care vor asculta povestea.",
    ],
    dress: [
      "Verde de nufăr",
      "Ținute de zi în tonuri de verde, crem sau galben. Coronițele pentru copii le aducem noi.",
      ["#508960", "#B9D8AF", "#E5BF58", "#F8F0D8"],
    ],
    questions: [
      [
        "Unde se citește povestea?",
        "Am pregătit perne și cărți în camera de lângă salon.",
      ],
      [
        "E loc pentru cărucioare?",
        "Da, puteți folosi intrarea din curtea interioară, fără trepte.",
      ],
    ],
  }),
  lacramioare: examples({
    story: [
      "Două fundițe albastre",
      "Când am aflat că vom avea un băiețel, mama a început să croșeteze. A terminat botoșeii chiar în ziua în care au înflorit lăcrămioarele de lângă poartă.",
      "Cu drag, părinții Alina și Ștefan și nașii Ioana și Cătălin vă invită la botezul lui David.",
    ],
    countdown: "Până ne întâlnim în grădină",
    scheduleTitle: "Sâmbătă la Pitești",
    schedule: [
      ["11:30", "Slujba de botez", "La biserica de lângă parc"],
      ["13:00", "Primirea invitaților", "Pe veranda albă"],
      ["13:30", "Prânzul în familie", "În salonul din grădină"],
      ["16:00", "Tortul lui David", "Lângă masa nașilor"],
    ],
    places: [
      ["Biserica de lângă parc", "Strada Trivale 11, Pitești"],
      ["Vila cu Lăcrămioare", "Strada Pădurii 7, Pitești"],
    ],
    rsvp: [
      "Luați prânzul cu noi?",
      "Confirmați pentru întreaga familie și spuneți-ne dacă aveți nevoie de scaun înalt.",
    ],
    dress: [
      "Bleu și alb cald",
      "Cămășile deschise la culoare și imprimeurile florale se potrivesc cu grădina.",
      ["#97B6D1", "#F6F0DF", "#809C78", "#456484"],
    ],
    questions: [
      [
        "Avem unde să schimbăm un bebeluș?",
        "Da, lângă garderobă este o cameră cu masă de schimb.",
      ],
      ["Putem parca la vilă?", "Da, intrați pe poarta din stânga verandei."],
    ],
  }),
  mure: examples({
    story: [
      "Coșulețul bunicii",
      "În coșul în care mergeam la cules de mure ținem acum jucăriile Soniei. Seara, înainte de culcare, le învelim pe toate cu o batistă. Pârșul de pluș primește mereu locul din mijloc.",
      "Noi, Ana și Claudiu, împreună cu nașii Sorina și Victor, vă poftim la botez în Bucovina.",
    ],
    countdown: "Până ne vedem la munte",
    scheduleTitle: "La Vatra Dornei",
    schedule: [
      ["12:30", "Sfântul Botez", "În biserica de lemn"],
      ["14:00", "Masa în familie", "La pensiunea de lângă pădure"],
      ["16:00", "Jocuri pe iarbă", "În poieniță"],
      ["17:00", "Tortul cu mure", "La umbra alunului"],
    ],
    places: [
      ["Biserica de lemn", "Strada Parcului 8, Vatra Dornei"],
      ["Pensiunea cu Mure", "Strada Negrești 12, Vatra Dornei"],
    ],
    rsvp: [
      "Cine vine în poieniță?",
      "Scrieți-ne câți sunteți și dacă vă trebuie o cameră pentru noaptea de sâmbătă.",
    ],
    dress: [
      "Culori de fructe de pădure",
      "Mov, roz sau o nuanță de verde. Pentru seară puneți în bagaj un pulover.",
      ["#6B457B", "#C8A2C7", "#8EA38D", "#ECC7C3"],
    ],
    questions: [
      [
        "Putem ajunge direct la pensiune?",
        "Da, gazdele vă primesc de la ora 13.",
      ],
      [
        "Unde pot dormi copiii după prânz?",
        "Am păstrat două camere la etajul de deasupra terasei.",
      ],
    ],
  }),
  steluta: examples({
    story: [
      "O stea la fereastră",
      "În prima iarnă cu Matei, sora lui a lipit opt romburi aurii pe geam. Din stradă se vede o stea mare, chiar deasupra pătuțului. Am păstrat-o și pentru ziua botezului.",
      "Noi, Irina și Andrei, alături de nașii Elena și Tudor, vă așteptăm la slujba de botez.",
    ],
    countdown: "Până ne strângem cu toții",
    scheduleTitle: "O zi de iarnă la Suceava",
    schedule: [
      ["11:00", "Botezul lui Matei", "În biserica din centru"],
      ["12:30", "Ceai și cozonac", "În holul hanului"],
      ["13:00", "Prânzul de botez", "În sala cu sobă"],
      ["16:00", "Tortul cu stele", "La masa familiei"],
    ],
    places: [
      ["Biserica din centru", "Strada Ștefan cel Mare 18, Suceava"],
      ["Hanul cu Stele", "Strada Cetății 21, Suceava"],
    ],
    rsvp: [
      "Ne sunteți alături?",
      "Spuneți-ne dacă veniți la biserică, la masa de botez sau la amândouă.",
    ],
    dress: [
      "Albastru de iarnă",
      "Purtați cu drag o ie sau o cămașă cu broderie. În holul hanului avem garderobă.",
      ["#173777", "#CCA74E", "#F8ECCB", "#7FA5CB"],
    ],
    questions: [
      ["La ce oră să fim la biserică?", "Ne întâlnim în pridvor la 10:45."],
      [
        "Aveți transport de la biserică?",
        "Da, la ora 12 pleacă un microbuz către han. Spuneți-ne dacă doriți locuri.",
      ],
    ],
  }),
} satisfies Record<Ulita, ReturnType<typeof examples>>;
const motifs: Record<Ulita, string> = {
  cartepostala: "Transilvania turnul cu ceas ilustrată retro călătorie",
  potcoava: "cai alb trăsură echitație conac auriu",
  nalba: "Delta Dunării lipovenesc Sfântu Gheorghe flori albastre",
  vinoteca: "vin roșu struguri vie podgorie pahar catifea",
  roata: "palat brâncovenesc teracotă portocali",
  vulpisor: "vulpe măr mere livadă portocaliu",
  broscuta: "Peleș coroană prințesă castel lac nufăr",
  lacramioare: "croșet botez băiat cărucior panglică satin",
  mure: "coș fructe de pădure mov căsuță",
  steluta: "stea biserică zăpadă albastru auriu",
};
export function ulitaSearchTerms(id: string) {
  return isUlita(id)
    ? `uliță ulițele românesc românească românești România ${motifs[id]}`
    : "";
}
