import { examples } from "./programme";
export const dor = {
  altita: {
    event: "baptism",
    name: "Ia de botez",
    description: "Botez românesc · Altiță cusută cu roșu și negru pe in",
    action: "Urmărește cusătura",
    names: "Ilinca",
    eyebrow: "Botezul fetiței noastre",
    button: "Venim la botez",
    agenda: "Rânduiala zilei",
    accent: "#912030",
    background: "#491724",
    surface: "#FFF9EF",
    text: "#321A1B",
    foil: "#692831",
  },
  leagan: {
    event: "baptism",
    name: "Leagăn de dor",
    description: "Botez · Leagăn românesc sculptat și sat de munte în guașă",
    action: "Leagănă încet",
    names: "Tudor",
    eyebrow: "Botezul băiețelului nostru",
    button: "Îi sunt alături",
    agenda: "Orele întâlnirii",
    accent: "#204D75",
    background: "#162F49",
    surface: "#EAF4FD",
    text: "#1B3043",
    foil: "#365377",
  },
  busuioc: {
    event: "baptism",
    name: "Fir de busuioc",
    description: "Botez creștin · Lumânare cu dantelă și busuioc proaspăt",
    action: "Urmărește lumina",
    names: "Maria",
    eyebrow: "Sfântul Botez",
    button: "Confirm prezența",
    agenda: "Slujba și masa",
    accent: "#2A4920",
    background: "#26361C",
    surface: "#F5F7E9",
    text: "#27311F",
    foil: "#665128",
  },
  zestre: {
    event: "baptism",
    name: "Lada cu trandafiri",
    description: "Botez bucovinean · Ladă de zestre pictată pe lemn verde",
    action: "Ridică capacul",
    names: "Sânziana",
    eyebrow: "Cumătria Sânzianei",
    button: "Vin la cumătrie",
    agenda: "Sărbătoarea din Bucovina",
    accent: "#853426",
    background: "#092F2C",
    surface: "#FFF4DF",
    text: "#19372E",
    foil: "#34573B",
  },
  ulcior: {
    event: "baptism",
    name: "Albastru de Corund",
    description: "Botez · Ceramica pictată a Transilvaniei și flori de câmp",
    action: "Învârte rozeta",
    names: "Luca",
    eyebrow: "Sunteți invitați la botezul lui",
    button: "Vin să-l cunosc",
    agenda: "Programul familiei",
    accent: "#153F86",
    background: "#132B56",
    surface: "#FFFDF5",
    text: "#192F4E",
    foil: "#234C91",
  },
  randunica: {
    event: "baptism",
    name: "Cuib la streașină",
    description: "Botez · Rândunică și flori de măr în acuarelă românească",
    action: "Urmărește zborul",
    names: "Daria",
    eyebrow: "Botezul fetiței noastre",
    button: "Vin să o cunosc",
    agenda: "Întâlnirea noastră",
    accent: "#873E56",
    background: "#472436",
    surface: "#FFF3EF",
    text: "#402531",
    foil: "#44375B",
  },
  hora: {
    event: "wedding",
    name: "Hora mirilor",
    description:
      "Nuntă românească · Horă din hârtie decupată pe roșu de scoarță",
    action: "Pornește hora",
    names: "Anca & Sorin",
    eyebrow: "Vă poftim la nunta noastră",
    button: "Ne prindem în horă",
    agenda: "Ziua nunții",
    accent: "#FFE0A4",
    background: "#520511",
    surface: "#710813",
    text: "#FFF2DA",
    foil: "#FFD28B",
  },
  spice: {
    event: "wedding",
    name: "Grâu și maci",
    description:
      "Nuntă la țară · Verighete pe dantelă românească în lumina verii",
    action: "Desparte spicele",
    names: "Iulia & Dinu",
    eyebrow: "Cununia noastră",
    button: "Sunt alături de voi",
    agenda: "Programul nunții",
    accent: "#893821",
    background: "#492712",
    surface: "#FFF4E2",
    text: "#432410",
    foil: "#704718",
  },
  suvita: {
    event: "birthday",
    name: "Fir roșu la moț",
    description:
      "Tăierea moțului la un an · Tăviță românească pictată și fir roșu",
    action: "Taie panglica",
    names: "Rareș, 1 an",
    eyebrow: "Vă invităm la tăierea moțului",
    button: "Vin la moț",
    agenda: "Petrecerea lui Rareș",
    accent: "#8E3518",
    background: "#4A2418",
    surface: "#FFF2D4",
    text: "#402719",
    foil: "#24514C",
  },
  cununa: {
    event: "wedding",
    name: "Cunună și botoșei",
    description:
      "Nuntă și botez · Cunună aurită și biserică românească sub stele",
    action: "Treci prin cunună",
    names: "Ana & Vlad",
    eyebrow: "Nunta noastră și botezul Evei",
    button: "Confirm participarea",
    agenda: "Cele două slujbe",
    accent: "#FFE1A6",
    background: "#04243A",
    surface: "#06283D",
    text: "#FFF6E5",
    foil: "#F3CA82",
  },
} as const;
export type Dor = keyof typeof dor;
export function isDor(id: string): id is Dor {
  return Object.hasOwn(dor, id);
}
export const dorDates = {
  altita: { date: "22 mai 2027", iso: "2027-05-22", deadline: "8 mai 2027" },
  leagan: { date: "5 iunie 2027", iso: "2027-06-05", deadline: "20 mai 2027" },
  busuioc: {
    date: "10 iulie 2027",
    iso: "2027-07-10",
    deadline: "26 iunie 2027",
  },
  zestre: {
    date: "21 august 2027",
    iso: "2027-08-21",
    deadline: "1 august 2027",
  },
  ulcior: { date: "29 mai 2027", iso: "2027-05-29", deadline: "15 mai 2027" },
  randunica: {
    date: "10 aprilie 2027",
    iso: "2027-04-10",
    deadline: "27 martie 2027",
  },
  hora: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "10 august 2027",
  },
  spice: {
    date: "17 iulie 2027",
    iso: "2027-07-17",
    deadline: "17 iunie 2027",
  },
  suvita: {
    date: "4 septembrie 2027",
    iso: "2027-09-04",
    deadline: "21 august 2027",
  },
  cununa: {
    date: "18 septembrie 2027",
    iso: "2027-09-18",
    deadline: "18 august 2027",
  },
} satisfies Record<Dor, { date: string; iso: string; deadline: string }>;
export const dorCopy = {
  altita: examples({
    story: [
      "Din mâinile bunicii",
      "Bunica a păstrat modelul de pe ia ei de mireasă și l-a cusut pe o cămășuță cât două palme. Pe 22 mai o îmbrăcăm pe Ilinca în prima ei ie și pornim spre biserică.",
      "Vă așteptăm cu drag, Ioana și Matei, împreună cu nașii Oana și Vlad.",
    ],
    countdown: "Până la prima ie",
    scheduleTitle: "De la biserică la șezătoare",
    schedule: [
      ["12:00", "Slujba de botez", "Biserica din deal"],
      ["13:00", "Fotografii cu nașii", "La poarta de lemn"],
      ["14:00", "Masa de botez", "Casa cu Cerdac"],
      ["17:00", "Tortul Ilincăi", "În foișor"],
    ],
    places: [
      ["Biserica din deal", "Strada Bisericii 4, Rășinari"],
      ["Casa cu Cerdac", "Strada Principală 82, Rășinari"],
    ],
    rsvp: [
      "Câte locuri să pregătim?",
      "Spuneți-ne câți adulți și câți copii veniți și dacă aveți nevoie de scaun înalt.",
    ],
    dress: [
      "O cusătură roșie",
      "Purtați o ie dacă aveți una dragă. Și o fundă roșie în păr ne va bucura.",
      ["#982637", "#232021", "#D0AC70", "#FFF6EB"],
    ],
    questions: [
      [
        "Putem veni direct la masă?",
        "Da, vă așteptăm la ora 14 la Casa cu Cerdac.",
      ],
      [
        "Unde putem schimba bebelușul?",
        "În camera de lângă foișor găsiți o masă de înfășat.",
      ],
    ],
  }),
  leagan: examples({
    story: [
      "Un leagăn pentru trei generații",
      "În lemnul de la căpătâi se mai văd inițialele tatălui. Bunicul a netezit din nou tălpile leagănului, iar acum Tudor adoarme în el cât ai cânta un vers din «Nani, nani».",
      "Ana și Ștefan, alături de nașii Irina și Radu, vă invită în satul bunicilor.",
    ],
    countdown: "Până ne vedem la poartă",
    scheduleTitle: "Ziua lui Tudor",
    schedule: [
      ["11:30", "Botezul", "Biserica de lemn"],
      ["12:30", "Pe uliță", "Facem câteva poze în livadă"],
      ["13:30", "Prânzul", "La Șura Albastră"],
      ["16:00", "Tortul", "Lângă leagăn"],
    ],
    places: [
      ["Biserica de lemn", "Strada Principală 12, Breb"],
      ["Șura Albastră", "Strada Principală 45, Breb"],
    ],
    rsvp: [
      "Ne vedem în Maramureș?",
      "Lăsați-ne numărul de persoane și spuneți-ne dacă rămâneți peste noapte.",
    ],
    dress: [
      "Albastru de munte",
      "Am ales bleu și alb pentru masa din șură. Luați și ceva călduros pentru seară.",
      ["#244B6A", "#A5C3DE", "#CD9B65", "#FFFCF6"],
    ],
    questions: [
      [
        "Cum ajungem de la biserică la șură?",
        "Mergem împreună pe jos, cam zece minute.",
      ],
      [
        "Există un loc pentru somnul de prânz?",
        "Da, am păstrat două camere la parter pentru cei mici.",
      ],
    ],
  }),
  busuioc: examples({
    story: [
      "Lumina pe care o ducem acasă",
      "Nașa a legat la lumânare o panglică din rochia ei de mireasă și câteva fire de busuioc din grădina noastră. Vă invităm să fiți lângă Maria când va primi Sfântul Botez.",
      "Cu drag, Cristina și Andrei, alături de nașii Teodora și Mihai.",
    ],
    countdown: "Până la botezul Mariei",
    scheduleTitle: "Ne întâlnim în curtea bisericii",
    schedule: [
      ["10:45", "Primirea oaspeților", "La clopotniță"],
      ["11:00", "Sfânta Taină a Botezului", "Biserica Sfântul Nicolae"],
      ["13:00", "Masa în familie", "Casa Teiului"],
    ],
    places: [
      ["Biserica Sfântul Nicolae", "Piața Unirii 1, Brașov"],
      ["Casa Teiului", "Strada Castelului 20, Brașov"],
    ],
    rsvp: [
      "Veți fi alături de Maria?",
      "Scrieți-ne dacă ajungeți la slujbă, la masă sau la amândouă.",
    ],
    dress: [
      "Verde de busuioc",
      "Pentru slujbă am ales haine de sărbătoare în tonuri de in și verde măsliniu.",
      ["#435B36", "#A7B492", "#F9F4E1", "#BB932B"],
    ],
    questions: [
      [
        "Putem face fotografii în biserică?",
        "Vă rugăm să lăsați fotografiile din timpul slujbei în grija fotografului.",
      ],
      [
        "Copiii au meniu separat?",
        "Da, spuneți-ne vârstele lor la confirmare.",
      ],
    ],
  }),
  zestre: examples({
    story: [
      "Primul dar din ladă",
      "Pe fundul lăzii pictate cu trandafiri am găsit un ștergar țesut de străbunica. Acum stă împăturit lângă trusoul Sânzianei, gata de drum spre biserică.",
      "Noi, Alexandra și Petru, vă așteptăm la cumătrie cu nașii Elena și Călin.",
    ],
    countdown: "Până se adună neamul",
    scheduleTitle: "Cumătria de la poalele Obcinelor",
    schedule: [
      ["13:00", "Botezul Sânzianei", "În biserica satului"],
      ["15:00", "Primirea cu pâine și sare", "La Hanul cu Flori"],
      ["16:00", "Masa mare", "În salonul pictat"],
      ["18:00", "Jocul cumetrilor", "Cu ceterașii"],
    ],
    places: [
      ["Biserica satului", "Strada Principală 10, Vama, Suceava"],
      ["Hanul cu Flori", "Strada Gării 8, Vama, Suceava"],
    ],
    rsvp: [
      "Vă păstrăm loc la joc?",
      "Trimiteți-ne numărul de locuri la masă și câte camere să oprim la han.",
    ],
    dress: [
      "Flori de pe ladă",
      "Un șal cu flori ori o cămașă cu broderie se potrivesc de minune.",
      ["#183E37", "#D35E52", "#EEC27B", "#F4E5C5"],
    ],
    questions: [
      [
        "Când ne putem caza?",
        "Camerele sunt disponibile de la ora 12. Lăsați bagajele înainte de slujbă.",
      ],
      [
        "Unde se joacă dacă plouă?",
        "În salonul de lângă terasă, la aceeași adresă.",
      ],
    ],
  }),
  ulcior: examples({
    story: [
      "Ulciorul de la Corund",
      "Am cumpărat un ulcior albastru în prima vacanță în trei. Acasă, la fiecare masă de duminică, îl umplem cu flori. La botezul lui Luca îl veți găsi pe masa nașilor.",
      "Vă invităm cu drag, Mara și Dan, împreună cu nașii Adina și Victor.",
    ],
    countdown: "Până înflorește masa",
    scheduleTitle: "Ziua lui Luca",
    schedule: [
      ["12:30", "Botezul lui Luca", "Biserica din centru"],
      ["14:30", "Masa de prânz", "În curtea Casei Olarului"],
      ["16:30", "Pictăm o farfurie", "Atelier pentru copii"],
      ["18:00", "Tortul", "În pridvor"],
    ],
    places: [
      ["Biserica din centru", "Strada Principală 22, Corund"],
      ["Casa Olarului", "Strada Morii 7, Corund"],
    ],
    rsvp: [
      "Cine vine la prânz?",
      "Spuneți-ne câte porții să pregătim și câți copii ar vrea să picteze.",
    ],
    dress: [
      "Alb și cobalt",
      "Dacă vă place albastrul, purtați-l la fotografia de grup din pridvor.",
      ["#1D4288", "#678FC2", "#E2C690", "#FFF9EB"],
    ],
    questions: [
      [
        "Trebuie să aducem culori?",
        "Gazdele au pregătit pensule, culori și șorțuri.",
      ],
      [
        "Se poate intra cu căruciorul?",
        "Da, folosiți poarta mare dinspre Strada Morii.",
      ],
    ],
  }),
  randunica: examples({
    story: [
      "Suntem trei acasă",
      "Când am adus-o pe Daria acasă, tata a pus o băncuță sub mărul din curte. Acolo stăm în fiecare dimineață și urmărim rândunelele de la streașină.",
      "Alina și Paul, împreună cu nașii Bianca și Florin, vă invită la botezul Dariei.",
    ],
    countdown: "Până la întâlnirea din livadă",
    scheduleTitle: "De la slujbă în livadă",
    schedule: [
      ["11:00", "Slujba", "Biserica din vale"],
      ["12:30", "Bun venit", "Pe terasa livezii"],
      ["13:00", "Prânz de familie", "Salonul Merilor"],
      ["15:30", "Amintiri pentru Daria", "Scriem câte o carte poștală"],
    ],
    places: [
      ["Biserica din vale", "Strada Bisericii 6, Voinești, Dâmbovița"],
      ["Salonul Merilor", "Strada Livezii 12, Voinești, Dâmbovița"],
    ],
    rsvp: [
      "Ne întâlnim sub măr?",
      "Scrieți-ne câte locuri să păstrăm și dacă aveți nevoie de un meniu de post.",
    ],
    dress: [
      "Culori de livadă",
      "Roz pal, fildeș și un strop de bleumarin, ca aripile rândunicii.",
      ["#29364C", "#C98092", "#F8D8D1", "#FFFBF5"],
    ],
    questions: [
      [
        "Ce scriem pe cartea poștală?",
        "Un gând pentru Daria. Le vom deschide împreună la 18 ani.",
      ],
      ["Dacă plouă?", "Terasa este acoperită și putem intra oricând în salon."],
    ],
  }),
  hora: examples({
    story: [
      "De mână, la joc",
      "La nunta surorii mele, Sorin a încercat trei hore la rând să ajungă lângă mine. La a patra i-am întins eu mâna. Acum avem de deschis o horă întreagă și ne-am bucura să vă prindem alături.",
      "Cu binecuvântarea părinților și alături de nașii noștri, Rodica și Doru, vă poftim la nuntă.",
    ],
    countdown: "Până la prima horă",
    scheduleTitle: "De la cununie la joc",
    schedule: [
      ["15:00", "Cununia religioasă", "Biserica din Deal"],
      ["17:30", "Primirea nuntașilor", "În curtea conacului"],
      ["18:30", "Hora miresei", "În jurul teiului"],
      ["20:00", "Masa mare", "În sala cu grinzi"],
    ],
    places: [
      ["Biserica din Deal", "Strada Viilor 24, Drăgășani"],
      ["Conacul dintre Vii", "Strada Dealul Olt 6, Drăgășani"],
    ],
    rsvp: [
      "Cu cine jucăm la nuntă?",
      "Lăsați-ne numele celor care vin și spuneți-ne dacă aveți nevoie de transport la întoarcere.",
    ],
    dress: [
      "Haine de joc",
      "Veniți în ce vă stă bine. Cei care vor să poarte costum popular sunt bineveniți.",
      ["#800E20", "#D5A452", "#23211C", "#FFF0D0"],
    ],
    questions: [
      [
        "Trebuie să știm pașii?",
        "Nașii vor conduce hora. Prindeți-vă lângă ei.",
      ],
      [
        "Când pleacă microbuzul?",
        "Avem două plecări spre centru, la miezul nopții și la ora 3.",
      ],
    ],
  }),
  spice: examples({
    story: [
      "Pe drumul dintre lanuri",
      "În fiecare vară mergem pe jos de la casa bunicilor până la marginea lanului. Acolo mi-a cerut Dinu mâna, cu un inel și trei maci pe care i-a ținut ascunși la spate.",
      "Vă invităm în curtea în care am crescut, alături de nașii noștri, Laura și George.",
    ],
    countdown: "Până în sâmbăta noastră",
    scheduleTitle: "Cununie sub nuc",
    schedule: [
      ["16:00", "Cununia civilă", "Sub nucul din curte"],
      ["16:45", "Fotografii", "La marginea lanului"],
      ["18:00", "Cina", "La mesele de sub viță"],
      ["20:00", "Primul dans", "În șura luminată"],
    ],
    places: [["Curtea bunicilor", "Strada Morii 18, Câmpina"]],
    rsvp: [
      "Vă așezăm la masă?",
      "Scrieți-ne numele invitaților și dacă preferați un meniu vegetarian.",
    ],
    dress: [
      "O nuntă în iarbă",
      "In, bumbac și încălțăminte cu talpă lată pentru drumul prin livadă.",
      ["#BC3929", "#C79947", "#A69866", "#FFF3D7"],
    ],
    questions: [
      [
        "Unde putem parca?",
        "Pe terenul de lângă șură. Urmați săgețile de la poartă.",
      ],
      [
        "Dacă plouă, se schimbă ora?",
        "Păstrăm ora 16 și mutăm cununia în șură.",
      ],
    ],
  }),
  suvita: examples({
    story: [
      "Ce va alege Rareș?",
      "Nașul a pus pe tavă un stilou, bunicul a adus o mașinuță, iar noi am strecurat lingurița lui preferată. La un an, Rareș are deja păreri foarte clare despre toate trei.",
      "Noi, Diana și Alex, împreună cu nașii Amalia și Silviu, vă invităm să aflăm ce alege.",
    ],
    countdown: "Până suflăm în lumânare",
    scheduleTitle: "După somnul de prânz",
    schedule: [
      ["15:00", "Ne strângem în curte", "Gustări și joacă"],
      ["15:45", "Tăierea moțului", "Cu nașii, pe prispă"],
      ["16:00", "Cele trei alegeri", "Tăvița lui Rareș"],
      ["17:00", "Primul tort", "Suflăm împreună"],
    ],
    places: [["Casa cu Prispă", "Strada Salcâmilor 16, Pitești"]],
    rsvp: [
      "Câți prieteni vin la joacă?",
      "Anunțați-ne câți adulți și copii vin și ce alimente să evităm la gustări.",
    ],
    dress: [
      "Gata de joacă",
      "Haine lejere și șosete pentru colțul de joacă din casă.",
      ["#BB4931", "#257369", "#DC9F37", "#FFEDC4"],
    ],
    questions: [
      [
        "Aducem ceva pentru tăviță?",
        "Nașii au pregătit deja tăvița. Voi veniți cu un pronostic!",
      ],
      [
        "Există loc pentru cărucioare?",
        "Da, le puteți lăsa pe prispa acoperită, lângă intrare.",
      ],
    ],
  }),
  cununa: examples({
    story: [
      "În trei, în fața altarului",
      "Când am ales data nunții, Eva încă nu făcuse primii pași. Acum își ține bine echilibrul între noi și are o pereche de botoșei pregătită pentru ziua ei de botez.",
      "Alături de Corina și Paul, nașii noștri, și de Irina și Dan, nașii Evei, vă invităm la ambele slujbe.",
    ],
    countdown: "Până la dubla sărbătoare",
    scheduleTitle: "Două slujbe, o singură masă",
    schedule: [
      ["14:00", "Botezul Evei", "Biserica Sfântul Ilie"],
      ["15:30", "Cununia religioasă", "În aceeași biserică"],
      ["18:00", "Primirea la conac", "Fotografii în grădină"],
      ["19:00", "Dansul mirilor", "Salonul de la parter"],
    ],
    places: [
      ["Biserica Sfântul Ilie", "Strada Bisericii 8, Iași"],
      ["Conacul de sub Tei", "Aleea Teilor 12, Iași"],
    ],
    rsvp: [
      "La ce momente ajungeți?",
      "Scrieți-ne dacă veniți la botez, la cununie sau la ambele și câte locuri rezervăm la petrecere.",
    ],
    dress: [
      "O seară sub stele",
      "Ținută de sărbătoare pentru biserică și pantofi de dans pentru seară.",
      ["#052B42", "#D0AA65", "#F7E5BC", "#FFFCF5"],
    ],
    questions: [
      [
        "Este timp între slujbe?",
        "Da, facem o pauză pentru poze și pentru a o schimba pe Eva.",
      ],
      [
        "Putem veni cu bebelușul la conac?",
        "Da, lângă salon avem o cameră liniștită cu pătuț și masă de înfășat.",
      ],
    ],
  }),
} satisfies Record<Dor, ReturnType<typeof examples>>;

// Search aliases stay separate from the invitation copy printed for guests.
const motifs: Record<Dor, string> = {
  altita: "ie cămășuță opinci broderie port popular",
  leagan: "Maramureș Breb lemn biserică",
  busuioc: "cruce ortodox lumânare dantelă",
  zestre: "cumătrie Bucovina trusou flori",
  ulcior: "ulcior ceramică albastră flori",
  randunica: "cuib măr primăvară acuarelă",
  hora: "dans popular miri port popular",
  spice: "cununie civilă grădină verighete",
  suvita: "moț aniversare 1 an tăviță",
  cununa: "cununie și botez dublu 2 în 1",
};

export function dorSearchTerms(id: string) {
  return isDor(id)
    ? `dor românesc românească românești tradițional popular național ${motifs[id]}`
    : "";
}
