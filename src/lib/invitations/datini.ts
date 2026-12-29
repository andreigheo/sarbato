import { examples } from "./programme";
export const datini = {
  plosca: {
    event: "wedding",
    name: "Plosca de nuntă",
    description: "Nuntă la sat · Lemn pictat cu flori pe verde de brad",
    action: "Înclină plosca",
    names: "Anuța & Ilie",
    eyebrow: "Vă poftim la nunta noastră",
    button: "Ne vedem la joc",
    agenda: "Alaiul și masa",
    accent: "#FFE4AC",
    background: "#102A22",
    surface: "#103B30",
    text: "#FFF6E7",
    foil: "#FACC89",
  },
  targu: {
    event: "wedding",
    name: "Poarta de pe Jiu",
    description:
      "Cununie civilă la Târgu Jiu · Colaj modernist în albastru și portocaliu",
    action: "Urmează soarele",
    names: "Ana & Paul",
    eyebrow: "Cununia noastră civilă",
    button: "Vin la cununie",
    agenda: "Traseul zilei",
    accent: "#183F88",
    background: "#112B65",
    surface: "#FAEDDA",
    text: "#152A54",
    foil: "#923A14",
  },
  cetate: {
    event: "wedding",
    name: "Ceasul din cetate",
    description: "Nuntă în Sighișoara · Acuarelă săsească și cadran turcoaz",
    action: "Potrivește ceasul",
    names: "Irina & Șerban",
    eyebrow: "Nunta noastră în cetate",
    button: "Vin în cetate",
    agenda: "Orele nunții",
    accent: "#195658",
    background: "#174043",
    surface: "#FFF2DA",
    text: "#382F22",
    foil: "#813D2E",
  },
  batic: {
    event: "wedding",
    name: "Oglinda miresei",
    description: "Nuntă moldovenească · Gătitul miresei în ulei pe pânză",
    action: "Privește în oglindă",
    names: "Mara & Andrei",
    eyebrow: "Nunta noastră la Iași",
    button: "Suntem alături de voi",
    agenda: "Obiceiurile nunții",
    accent: "#812F40",
    background: "#53232B",
    surface: "#FFE9E6",
    text: "#48262B",
    foil: "#794628",
  },
  salcam: {
    event: "wedding",
    name: "Sub salcâmii în floare",
    description: "Nuntă în Oltenia · Gravură botanică pe verde pal",
    action: "Dă florile la o parte",
    names: "Eliza & Matei",
    eyebrow: "Vă invităm în grădina noastră",
    button: "Venim în grădină",
    agenda: "Ziua în grădină",
    accent: "#204632",
    background: "#254131",
    surface: "#E6F0DF",
    text: "#23372C",
    foil: "#5B5122",
  },
  trusou: {
    event: "baptism",
    name: "Trusoul de in",
    description: "Botez creștin · Dantelă albă și panglică satinată",
    action: "Ridică darul nașilor",
    names: "Ioan",
    eyebrow: "Sfântul Botez",
    button: "Vin la botez",
    agenda: "Slujba și prânzul",
    accent: "#684729",
    background: "#463422",
    surface: "#FAF4E7",
    text: "#38291C",
    foil: "#695027",
  },
  ciocarlie: {
    event: "baptism",
    name: "Ciocârlia de pe sticlă",
    description:
      "Botez în Țara Făgărașului · Pictură pe sticlă și lalele roșii",
    action: "Dă aripi ciocârliei",
    names: "Iris",
    eyebrow: "Botezul fetiței noastre",
    button: "Vin să o cunosc",
    agenda: "Ziua lui Iris",
    accent: "#FFDC81",
    background: "#063237",
    surface: "#073F46",
    text: "#FFF8E4",
    foil: "#FFCE95",
  },
  iedut: {
    event: "baptism",
    name: "Ieduțul din poiană",
    description: "Botez la munte · Poveste pastorală în creion colorat",
    action: "Deschide portița",
    names: "Matei",
    eyebrow: "Vă invităm la botezul lui",
    button: "Vin în poiană",
    agenda: "Programul lui Matei",
    accent: "#755021",
    background: "#483514",
    surface: "#FFF5CD",
    text: "#34331E",
    foil: "#34532A",
  },
  cerb: {
    event: "baptism",
    name: "Pui de cerb",
    description: "Botez de toamnă · Pădure din hârtie decupată și licurici",
    action: "Deschide luminișul",
    names: "Filip",
    eyebrow: "Botezul băiețelului nostru",
    button: "Îi sunt alături",
    agenda: "Orele botezului",
    accent: "#FFD494",
    background: "#0D2433",
    surface: "#0D263B",
    text: "#FFF1D8",
    foil: "#F5BD72",
  },
  cirese: {
    event: "baptism",
    name: "Cireșe la urechi",
    description: "Botez de vară la bunici · Guașă pe pătrățele roz",
    action: "Leagănă cireșele",
    names: "Eva",
    eyebrow: "Prima vară a Evei",
    button: "Vin în livadă",
    agenda: "Masa din livadă",
    accent: "#932839",
    background: "#551F2B",
    surface: "#FFF0EA",
    text: "#472323",
    foil: "#705024",
  },
} as const;
export type Datini = keyof typeof datini;
export function isDatini(id: string): id is Datini {
  return Object.hasOwn(datini, id);
}
export const datiniDates = {
  plosca: {
    date: "17 iulie 2027",
    iso: "2027-07-17",
    deadline: "17 iunie 2027",
  },
  targu: { date: "22 mai 2027", iso: "2027-05-22", deadline: "8 mai 2027" },
  cetate: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "11 august 2027",
  },
  batic: {
    date: "2 octombrie 2027",
    iso: "2027-10-02",
    deadline: "2 septembrie 2027",
  },
  salcam: { date: "29 mai 2027", iso: "2027-05-29", deadline: "1 mai 2027" },
  trusou: {
    date: "15 mai 2027",
    iso: "2027-05-15",
    deadline: "30 aprilie 2027",
  },
  ciocarlie: {
    date: "19 iunie 2027",
    iso: "2027-06-19",
    deadline: "5 iunie 2027",
  },
  iedut: {
    date: "24 iulie 2027",
    iso: "2027-07-24",
    deadline: "10 iulie 2027",
  },
  cerb: {
    date: "16 octombrie 2027",
    iso: "2027-10-16",
    deadline: "2 octombrie 2027",
  },
  cirese: { date: "12 iunie 2027", iso: "2027-06-12", deadline: "29 mai 2027" },
} satisfies Record<Datini, { date: string; iso: string; deadline: string }>;
export const datiniCopy = {
  plosca: examples({
    story: [
      "Din poartă în poartă",
      "Bunicul încă ține minte fiecare casă la care a bătut cu plosca atunci când a chemat satul la nunta lui. Am împrumutat-o și noi, să ajungă până la voi vestea cea bună.",
      "Vă invităm cu drag, alături de părinții noștri și de nașii Viorica și Petre.",
    ],
    countdown: "Până pornește alaiul",
    scheduleTitle: "De la casa mirelui în livadă",
    schedule: [
      ["13:30", "Întâlnirea alaiului", "Acasă la Ilie"],
      ["15:00", "Cununia religioasă", "Biserica din sat"],
      ["17:00", "Primirea cu plosca", "La poarta livezii"],
      ["18:00", "Masa mare", "Sub meri"],
    ],
    places: [
      ["Casa mirelui", "Strada Morii 18, Năsăud"],
      ["Biserica din sat", "Strada Principală 14, Salva"],
      ["Livada cu Meri", "Strada Livezii 9, Salva"],
    ],
    rsvp: [
      "Cu cine ne așezăm la masă?",
      "Lăsați-ne numele celor care vin și câte porții de copii să pregătim.",
    ],
    dress: [
      "Straie de joc",
      "Dacă aveți o cămașă cu broderie, e un prilej bun să o scoateți din dulap. În livadă se dansează pe iarbă.",
      ["#184834", "#AD3E31", "#DBAF61", "#FAEAD2"],
    ],
    questions: [
      [
        "Putem veni direct la cununie?",
        "Da, ne întâlnim la biserică de la ora 14:45.",
      ],
      [
        "Cum ne întoarcem în Năsăud?",
        "Microbuzul pleacă de la poarta livezii la miezul nopții și la ora 3.",
      ],
    ],
  }),
  targu: examples({
    story: [
      "O întâlnire la Poarta Sărutului",
      "Prima dată am așteptat fiecare de câte o parte a porții. Am întârziat amândoi la aceeași întâlnire, deși eram acolo de zece minute. Acum am stabilit și pe ce parte facem poza.",
      "Vă așteptăm la Târgu Jiu, împreună cu martorii noștri, Dora și Emil.",
    ],
    countdown: "Până la întâlnirea din parc",
    scheduleTitle: "Trei opriri în oraș",
    schedule: [
      ["11:30", "Cununia civilă", "În fața Casei Căsătoriilor"],
      ["12:30", "Fotografii în parc", "Pe partea dinspre Jiu a porții"],
      ["14:00", "Prânz cu prietenii", "Terasa de pe mal"],
    ],
    places: [
      ["Casa Căsătoriilor", "Strada Unirii 4, Târgu Jiu"],
      ["Poarta Sărutului", "Parcul Central, Târgu Jiu"],
      ["Terasa de pe mal", "Strada Jiului 7, Târgu Jiu"],
    ],
    rsvp: [
      "Ne vedem în parc?",
      "Spuneți-ne dacă ajungeți la cununie și câte locuri rezervăm la prânz.",
    ],
    dress: [
      "Un accent de culoare",
      "Am ales o ținută lejeră de zi. Un detaliu portocaliu se va vedea frumos în poza de grup.",
      ["#1949A3", "#FF8039", "#F8E7C3", "#283457"],
    ],
    questions: [
      [
        "Facem drumul pe jos?",
        "Da, mergem în grup până în parc. Dacă aveți nevoie de mașină, dați-ne de veste.",
      ],
      [
        "Unde ne vedem dacă plouă?",
        "După cununie mergem direct la restaurant, în salonul de lângă terasă.",
      ],
    ],
  }),
  cetate: examples({
    story: [
      "La ora patru, sub turn",
      "În fiecare toamnă ne întoarcem o zi la Sighișoara să căutăm casa galbenă în care am stat prima oară. Anul acesta am rezervat toată curtea și ne-ar bucura să o umplem împreună.",
      "Ne sunt alături părinții și nașii noștri, Felicia și Dan.",
    ],
    countdown: "Până bate ceasul de patru",
    scheduleTitle: "După-amiază pe străduțele cetății",
    schedule: [
      ["14:30", "Cununia religioasă", "Biserica din vale"],
      ["16:00", "Fotografie de grup", "Sub Turnul cu Ceas"],
      ["17:00", "Primirea la han", "În curtea interioară"],
      ["19:00", "Cina și dansul", "Sala de la etaj"],
    ],
    places: [
      ["Biserica din vale", "Strada Andrei Șaguna 2, Sighișoara"],
      ["Turnul cu Ceas", "Piața Muzeului, Sighișoara"],
      ["Hanul Galben", "Strada Școlii 6, Sighișoara"],
    ],
    rsvp: [
      "Cine rămâne peste noapte?",
      "Scrieți-ne câți veniți la nuntă și dacă vă păstrăm o cameră la han.",
    ],
    dress: [
      "Culorile cetății",
      "Teracotă, albastru stins și miere. Alegeți pantofi comozi pentru piatra cubică.",
      ["#267373", "#AD523D", "#E6AA58", "#FFEDCC"],
    ],
    questions: [
      [
        "Unde lăsăm mașina?",
        "În parcarea de la baza cetății. Venim să preluăm bagajele de acolo.",
      ],
      [
        "Putem urca înainte de ceremonie?",
        "Da, camerele de la han sunt pregătite de la ora 12.",
      ],
    ],
  }),
  batic: examples({
    story: [
      "Oglinda de la bunica",
      "În oglinda cu ramă de aur s-au privit înainte de cununie și bunica, și mama. O iau cu mine la petrecere, pentru clipa în care nașa îmi va pune pe cap basmaua de mătase.",
      "Alături de nașii Rodica și Florin, vă invităm să ne fiți aproape de dimineață până la ultimul dans.",
    ],
    countdown: "Până la gătitul miresei",
    scheduleTitle: "De la voal la basma",
    schedule: [
      ["11:00", "Gătitul miresei", "La casa părintească"],
      ["15:30", "Cununia", "În biserica din Copou"],
      ["18:30", "Masa de nuntă", "Salonul cu Oglinzi"],
      ["23:30", "Dezvelitul miresei", "În jurul nașei"],
    ],
    places: [
      ["Casa miresei", "Strada Sărărie 42, Iași"],
      ["Biserica din Copou", "Aleea Grigore Ghica Vodă 8, Iași"],
      ["Salonul cu Oglinzi", "Strada Păcurari 27, Iași"],
    ],
    rsvp: [
      "Vă prindem la dans?",
      "Spuneți-ne la ce momente ajungeți și câte locuri doriți la masă.",
    ],
    dress: [
      "Roz prăfuit și arămiu",
      "Ținută de sărbătoare. Păstrăm albul pentru rochia miresei.",
      ["#9A4155", "#DEA09B", "#C6985E", "#FBE0DB"],
    ],
    questions: [
      [
        "Cine poate veni la gătitul miresei?",
        "Ușa e deschisă tuturor celor care vor să fie alături de noi de dimineață.",
      ],
      [
        "Când aruncăm buchetul?",
        "După dezvelitul miresei, puțin înainte de miezul nopții.",
      ],
    ],
  }),
  salcam: examples({
    story: [
      "Parfumul de acasă",
      "De pe treptele casei din Oltenia se vede un singur lucru în luna mai. O mare de flori albe. Sub salcâmii aceștia am pus prima masă pentru părinții noștri și tot aici facem nunta.",
      "Vă așteptăm cu bucurie, alături de nașii Lavinia și Rareș.",
    ],
    countdown: "Până înfloresc salcâmii",
    scheduleTitle: "Sâmbătă în curtea casei",
    schedule: [
      ["16:00", "Ceremonia în grădină", "La capătul aleii"],
      ["17:00", "Socată și fotografii", "Pe trepte"],
      ["18:30", "Masa sub salcâmi", "La mesele din curte"],
      ["20:00", "Jocul mirilor", "În pridvor"],
    ],
    places: [["Casa cu Salcâmi", "Strada Viilor 17, Măldărești, Vâlcea"]],
    rsvp: [
      "Ne vedem la Măldărești?",
      "Lăsați-ne numele invitaților și dacă aveți nevoie de meniu fără carne.",
    ],
    dress: [
      "La umbra florilor",
      "In și mătase în nuanțe de verde. Pentru răcoarea serii vă recomandăm un șal.",
      ["#56775F", "#A1BBA4", "#C9AD54", "#FAF8E7"],
    ],
    questions: [
      [
        "Există un loc pentru copii?",
        "Am pus o masă cu cărți și creioane în pridvor, lângă mese.",
      ],
      [
        "Dacă plouă?",
        "Păstrăm programul și mutăm ceremonia și cina în sala de la parter.",
      ],
    ],
  }),
  trusou: examples({
    story: [
      "În cutia de in",
      "Nașa a brodat o cruciuliță pe prosopul lui Ioan, iar noi i-am pus alături o scrisoare pentru ziua în care va întreba cum a fost la botezul lui. Ne dorim să vă găsească în fotografii.",
      "Cu drag, Elena și Cristian, împreună cu nașii Loredana și Mihai.",
    ],
    countdown: "Până la botezul lui Ioan",
    scheduleTitle: "Sâmbătă în familie",
    schedule: [
      ["11:00", "Primirea la biserică", "Lângă clopotniță"],
      ["11:30", "Slujba de botez", "În biserică"],
      ["13:30", "Prânz în familie", "Casa de pe Deal"],
      ["16:00", "Tortul lui Ioan", "Pe terasă"],
    ],
    places: [
      ["Biserica din deal", "Strada Bisericii 10, Suceava"],
      ["Casa de pe Deal", "Strada Cetății 9, Suceava"],
    ],
    rsvp: [
      "Ne veți fi alături?",
      "Scrieți-ne câți adulți și copii vin la prânz și dacă aveți nevoie de scaun înalt.",
    ],
    dress: [
      "Tonuri de in",
      "Un costum deschis sau o rochie simplă se vor potrivi cu lumina de pe terasă.",
      ["#9A743E", "#D1B68D", "#FCFAF3", "#B6AC95"],
    ],
    questions: [
      [
        "Unde putem schimba copilul?",
        "La parter, în camera de lângă garderobă, găsiți o masă de înfășat.",
      ],
      [
        "Putem face poze cu Ioan?",
        "Da, după slujbă ne strângem pentru fotografii în curte.",
      ],
    ],
  }),
  ciocarlie: examples({
    story: [
      "Tabloul de lângă pătuț",
      "Când Iris se trezește, caută din ochi pasărea aurie de pe sticla pictată de bunica. La botez o aducem în grădină, pe masa unde vom strânge urările voastre.",
      "Noi, Maria și Vlad, alături de nașii Sânziana și Paul, vă invităm la un prânz cu toată familia.",
    ],
    countdown: "Până cântă ciocârlia",
    scheduleTitle: "De la biserică la grădină",
    schedule: [
      ["12:00", "Botezul lui Iris", "Biserica din sat"],
      ["13:00", "Poze cu nașii", "În fața porții"],
      ["14:00", "Prânzul", "Casa Pictată"],
      ["16:30", "Urări pentru Iris", "La masa cu lalele"],
    ],
    places: [
      ["Biserica din sat", "Strada Principală 5, Drăguș, Brașov"],
      ["Casa Pictată", "Strada Grădinii 12, Drăguș, Brașov"],
    ],
    rsvp: [
      "Cine vine la prânz?",
      "Spuneți-ne numărul de persoane și dacă doriți o cameră la pensiune.",
    ],
    dress: [
      "Lalele și cer senin",
      "Roșu și albastru pentru cine vrea să poarte culorile tabloului.",
      ["#AF3422", "#174C78", "#EAC361", "#FFF4D8"],
    ],
    questions: [
      [
        "Unde scriem urările?",
        "Găsiți cartonașe ilustrate lângă tabloul bunicii.",
      ],
      [
        "Avem loc pentru cărucioare?",
        "Da, pe terasa acoperită, la câțiva pași de mese.",
      ],
    ],
  }),
  iedut: examples({
    story: [
      "Primul clopoțel",
      "La prima vizită la bunici, Matei a dormit tot drumul până în poiană. L-a trezit clopoțelul unui ieduț. De atunci îi povestim seara despre micul lui vecin de peste gard.",
      "Vă așteptăm la Bran, noi, Ana și Cosmin, împreună cu nașii Ioana și Octavian.",
    ],
    countdown: "Până se deschide portița",
    scheduleTitle: "O zi în aer liber",
    schedule: [
      ["11:00", "Slujba de botez", "Biserica din Bran"],
      ["13:00", "Prânz în poiană", "La pensiune"],
      ["14:30", "Joacă în curte", "Lângă căsuța de lemn"],
      ["16:00", "Tort și cântece", "În foișor"],
    ],
    places: [
      ["Biserica din Bran", "Strada Bisericii 3, Bran"],
      ["Pensiunea Poienița", "Strada Valea Porții 19, Bran"],
    ],
    rsvp: [
      "Pe cine așteptăm în poiană?",
      "Lăsați-ne numărul de adulți și vârstele celor mici pentru meniul de prânz.",
    ],
    dress: [
      "Haine de munte",
      "În poiană se poartă încălțăminte comodă. La umbră prinde bine o vestă.",
      ["#617A36", "#C74831", "#F1C452", "#FFF4D2"],
    ],
    questions: [
      [
        "Este mult de mers până la poiană?",
        "Poiana începe în curtea pensiunii. Puteți parca lângă poartă.",
      ],
      [
        "Dacă plouă, se schimbă programul?",
        "Nu, mutăm prânzul și jocurile în sala de lângă foișor.",
      ],
    ],
  }),
  cerb: examples({
    story: [
      "O pădure din hârtie",
      "Tatăl lui Filip a decupat într-o seară un brad pentru peretele de lângă pătuț. Au urmat alți unsprezece, apoi o lună și un pui de cerb. La botez aducem toată pădurea cu noi.",
      "Alături de nașii Alexandra și Ștefan, noi, Daria și Robert, vă invităm să îl cunoașteți pe Filip.",
    ],
    countdown: "Până la întâlnirea din luminiș",
    scheduleTitle: "Sâmbătă la Sinaia",
    schedule: [
      ["13:00", "Botezul lui Filip", "În biserica de lângă parc"],
      ["15:00", "Masa de botez", "Salonul Carpați"],
      ["17:30", "Aprindem felinarele", "Pe terasa cabanei"],
      ["18:00", "Tortul", "Lângă pădurea de hârtie"],
    ],
    places: [
      ["Biserica de lângă parc", "Strada Mănăstirii 4, Sinaia"],
      ["Salonul Carpați", "Strada Cumpătu 8, Sinaia"],
    ],
    rsvp: [
      "Vă păstrăm loc?",
      "Spuneți-ne câți veniți, dacă rămâneți peste noapte și dacă vreți să vă luăm de la gară.",
    ],
    dress: [
      "Culori de toamnă",
      "Verde închis, arămiu și bleumarin. Luați o haină pentru pozele de seară.",
      ["#143349", "#B37649", "#28574F", "#FDCB7C"],
    ],
    questions: [
      [
        "Când pleacă mașina de la gară?",
        "La 12:20. Ne întâlnim lângă intrarea principală.",
      ],
      [
        "Este o cameră liniștită pentru copii?",
        "Da, am rezervat camera de lângă salon pentru somnul celor mici.",
      ],
    ],
  }),
  cirese: examples({
    story: [
      "În cireșul din curte",
      "În toate pozele mele de iunie, bunicul îmi agăța câte două cireșe la urechi. Acum a pregătit pentru Eva o pereche de pantofiori la fel de roșii și un coș cu fructe pentru noi.",
      "Ioana și David, împreună cu nașii Monica și Alexandru, vă invită la botezul Evei.",
    ],
    countdown: "Până se coc cireșele",
    scheduleTitle: "O sâmbătă în livadă",
    schedule: [
      ["10:30", "Botezul Evei", "La biserica din sat"],
      ["12:00", "Fotografii în livadă", "Sub cireșul bunicului"],
      ["13:00", "Masa de prânz", "Pe terasa casei"],
      ["15:30", "Tortul cu cireșe", "În grădină"],
    ],
    places: [
      ["Biserica din sat", "Strada Bisericii 2, Cireșu, Brăila"],
      ["Casa bunicilor", "Strada Livezii 18, Cireșu, Brăila"],
    ],
    rsvp: [
      "Cine vine sub cireș?",
      "Spuneți-ne câți sunteți și ce alergii alimentare să avem în vedere pentru masă și tort.",
    ],
    dress: [
      "Pătrățele și roșu de vară",
      "O fundă, un papion sau o rochie în carouri merg de minune la fotografia din livadă.",
      ["#B92B40", "#FFB9BB", "#75894A", "#FFF3DC"],
    ],
    questions: [
      [
        "Ce aducem pentru cei mici?",
        "O pălărie de soare și haine de schimb pentru joacă. Noi pregătim pături.",
      ],
      [
        "Există locuri la umbră?",
        "Da, luăm prânzul pe terasa acoperită și am pus bănci sub pomi.",
      ],
    ],
  }),
} satisfies Record<Datini, ReturnType<typeof examples>>;
const motifs: Record<Datini, string> = {
  plosca: "ploscă alai năsăud chemare sat",
  targu: "cununie civilă poarta sărutului gorj",
  cetate: "Sighișoara turnul cu ceas transilvania",
  batic: "basma dezvelitul miresei nașa Iași",
  salcam: "Oltenia salcâm grădină flori albe",
  trusou: "botez ortodox cruciuliță in prosop băiețel",
  ciocarlie: "sticlă pasăre fetiță transilvania",
  iedut: "ieduț poiană bran băiețel",
  cerb: "pui de cerb munte pădure sinaia băiețel",
  cirese: "cireșe livadă pantofiori fetiță",
};
export function datiniSearchTerms(id: string) {
  return isDatini(id)
    ? `datini românesc românească românești tradițional național ${motifs[id]}`
    : "";
}
