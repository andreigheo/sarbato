import { examples } from "./programme";
export const tinda = {
  cucuteni: {
    event: "wedding",
    name: "Spirale de Cucuteni",
    description: "Nuntă în Moldova · Lut ars, fildeș și spirale pictate",
    action: "Învârte strachina",
    names: "Oana & Filip",
    eyebrow: "Nunta noastră pe dealurile Iașului",
    button: "Venim la nuntă",
    agenda: "Programul nunții",
    accent: "#8A351B",
    background: "#4C2015",
    surface: "#F9EBD5",
    text: "#3F241B",
    foil: "#783A1F",
  },
  oradea: {
    event: "wedding",
    name: "Aripi peste Oradea",
    description: "Cununie în Bihor · Vitraliu Secession în albastru și aur",
    action: "Deschide aripile",
    names: "Clara & Dinu",
    eyebrow: "Cununia noastră la Oradea",
    button: "Vin la cununie",
    agenda: "Orele serii",
    accent: "#F7D48E",
    background: "#042F3F",
    surface: "#08323D",
    text: "#FFF6D9",
    foil: "#F9D89F",
  },
  bumbac: {
    event: "wedding",
    name: "Flori pe gherghef",
    description: "Nuntă la Cluj · Minimalism alb și broderie pe tul",
    action: "Ridică ghergheful",
    names: "Vera & Andrei",
    eyebrow: "Vă invităm la nunta din seră",
    button: "Confirm prezența",
    agenda: "În grădină",
    accent: "#355548",
    background: "#243B35",
    surface: "#FBF9F3",
    text: "#293B34",
    foil: "#506342",
  },
  mocanita: {
    event: "wedding",
    name: "Bilet pe Valea Vaserului",
    description: "Nuntă în Maramureș · Gravură de călătorie cu Mocănița",
    action: "Dă semnalul de plecare",
    names: "Ileana & Petru",
    eyebrow: "Nuntă la Vișeu de Sus",
    button: "Venim la Vișeu",
    agenda: "Opririle zilei",
    accent: "#8B2D1C",
    background: "#172D25",
    surface: "#FFF1D8",
    text: "#1F352C",
    foil: "#28533C",
  },
  magnolia: {
    event: "wedding",
    name: "Magnolii la asfințit",
    description: "Nuntă în Banat · Pictură în ulei pe fond de vin roșu",
    action: "Deschide bobocul",
    names: "Eva & Robert",
    eyebrow: "Nunta noastră în Timișoara",
    button: "Vin la nuntă",
    agenda: "Cununia și cina",
    accent: "#FFC9D2",
    background: "#310E24",
    surface: "#290D22",
    text: "#FFF0EA",
    foil: "#FFC5CE",
  },
  mioara: {
    event: "baptism",
    name: "Mieluț de lână",
    description:
      "Botez în Mărginimea Sibiului · Lână tricotată și motive de pe ie",
    action: "Leagănă mieluțul",
    names: "Radu",
    eyebrow: "Botezul băiețelului nostru",
    button: "Venim la botez",
    agenda: "Ziua lui Radu",
    accent: "#853529",
    background: "#432A20",
    surface: "#FAF1DB",
    text: "#38281E",
    foil: "#68371E",
  },
  velier: {
    event: "baptism",
    name: "Pânze la Sulina",
    description: "Botez în Delta Dunării · Bărcuță de lemn în acuarelă",
    action: "Ridică pânzele",
    names: "Luca",
    eyebrow: "Botezul lui Luca la Sulina",
    button: "Vin la Sulina",
    agenda: "Ziua botezului",
    accent: "#164B71",
    background: "#103854",
    surface: "#E6F7FB",
    text: "#15364B",
    foil: "#9B3325",
  },
  ghiocei: {
    event: "baptism",
    name: "Primul ghiocel",
    description: "Botez în Bucovina · Acuarelă botanică în verde și argintiu",
    action: "Scutură bruma",
    names: "Daria",
    eyebrow: "Botezul fetiței noastre",
    button: "Vin să o cunosc",
    agenda: "Slujba și prânzul",
    accent: "#214E3B",
    background: "#153B31",
    surface: "#F1F8EA",
    text: "#21392F",
    foil: "#3C5943",
  },
  veverita: {
    event: "baptism",
    name: "Aluna din Șchei",
    description: "Botez la Brașov · Veveriță în guașă și acoperișuri de toamnă",
    action: "Dă aluna de-a dura",
    names: "Sonia",
    eyebrow: "Vă invităm la botezul Soniei",
    button: "Vin cu drag",
    agenda: "O zi în Șchei",
    accent: "#8A3419",
    background: "#462817",
    surface: "#FFF0D5",
    text: "#432714",
    foil: "#73421C",
  },
  porumbel: {
    event: "baptism",
    name: "Ramură de măslin",
    description: "Botez la Suceava · Porumbel alb și foiță de aur pe sticlă",
    action: "Dă drumul porumbelului",
    names: "David",
    eyebrow: "Sfântul Botez al fiului nostru",
    button: "Confirm participarea",
    agenda: "Rânduiala botezului",
    accent: "#FFE4A5",
    background: "#102052",
    surface: "#12275D",
    text: "#FFFAE9",
    foil: "#FFDB88",
  },
} as const;
export type Tinda = keyof typeof tinda;
export function isTinda(id: string): id is Tinda {
  return Object.hasOwn(tinda, id);
}
export const tindaDates = {
  cucuteni: {
    date: "4 septembrie 2027",
    iso: "2027-09-04",
    deadline: "4 august 2027",
  },
  oradea: { date: "22 mai 2027", iso: "2027-05-22", deadline: "1 mai 2027" },
  bumbac: { date: "5 iunie 2027", iso: "2027-06-05", deadline: "5 mai 2027" },
  mocanita: {
    date: "2 octombrie 2027",
    iso: "2027-10-02",
    deadline: "2 septembrie 2027",
  },
  magnolia: {
    date: "10 aprilie 2027",
    iso: "2027-04-10",
    deadline: "10 martie 2027",
  },
  mioara: { date: "15 mai 2027", iso: "2027-05-15", deadline: "1 mai 2027" },
  velier: {
    date: "17 iulie 2027",
    iso: "2027-07-17",
    deadline: "17 iunie 2027",
  },
  ghiocei: {
    date: "6 martie 2027",
    iso: "2027-03-06",
    deadline: "20 februarie 2027",
  },
  veverita: {
    date: "9 octombrie 2027",
    iso: "2027-10-09",
    deadline: "25 septembrie 2027",
  },
  porumbel: {
    date: "21 august 2027",
    iso: "2027-08-21",
    deadline: "7 august 2027",
  },
} satisfies Record<Tinda, { date: string; iso: string; deadline: string }>;
export const tindaCopy = {
  cucuteni: examples({
    story: [
      "Patru mâini și puțin lut",
      "La primul nostru atelier de olărit, fiecare a făcut câte o strachină. A mea e puțin strâmbă, a lui Filip are o dungă în plus. Pe masa mirilor o să le recunoașteți ușor.",
      "Cu părinții aproape și cu nașii Irina și Mihai, vă poftim la nunta noastră.",
    ],
    countdown: "Până ne adunăm la masă",
    scheduleTitle: "Din sat până în vie",
    schedule: [
      ["15:00", "Cununia religioasă", "La biserica din sat"],
      ["16:30", "Fotografii cu nașii", "Sub nucul din curte"],
      ["18:00", "Cina pe deal", "La conacul dintre vii"],
      ["20:00", "Hora de deschidere", "Pe terasa mare"],
    ],
    places: [
      ["Biserica din sat", "Strada Bisericii 5, Cucuteni, Iași"],
      ["Conacul dintre Vii", "Drumul Viei 12, Cucuteni, Iași"],
    ],
    rsvp: [
      "Cu cine împărțim masa?",
      "Scrieți-ne numele celor care vin și câte porții de post să pregătim.",
    ],
    dress: [
      "Pământ ars și in",
      "O ie sau un sacou din in se potrivesc de minune cu o seară pe deal.",
      ["#9B492B", "#D8975D", "#E7DAC1", "#4F473F"],
    ],
    questions: [
      [
        "Putem veni din Iași fără mașină?",
        "Da, plecăm cu autocarul din fața gării la ora 13.",
      ],
      [
        "Unde lăsăm cadourile pentru miri?",
        "Am pregătit o masă lângă intrarea în salon.",
      ],
    ],
  }),
  oradea: examples({
    story: [
      "Sub Vulturul Negru",
      "Într-o după-amiază cu ploaie ne-am adăpostit în pasaj. Am rămas acolo până la închiderea cafenelei, deși afară ieșise de mult soarele. Tot acolo vrem să facem prima fotografie după cununie.",
      "Vă așteptăm la Oradea, împreună cu martorii noștri, Dora și Paul.",
    ],
    countdown: "Până răsună pașii în pasaj",
    scheduleTitle: "Prin centrul vechi",
    schedule: [
      ["14:30", "Cununia civilă", "La primărie"],
      ["15:15", "Fotografie de grup", "Sub vitraliul din pasaj"],
      ["16:00", "Cafea și prăjituri", "La cafeneaua din colț"],
      ["18:30", "Cină și dans", "În salonul de la etaj"],
    ],
    places: [
      ["Primăria Oradea", "Piața Unirii 1, Oradea"],
      ["Salonul din pasaj", "Strada Independenței 2, Oradea"],
    ],
    rsvp: [
      "Ne vedem în pasaj?",
      "Spuneți-ne dacă veniți la cununie, la cină sau la amândouă.",
    ],
    dress: [
      "O seară în oraș",
      "Ne-ar plăcea să vă vedem în ținute de cocktail, cu un detaliu auriu.",
      ["#074C63", "#23685D", "#D0A857", "#F9EBCE"],
    ],
    questions: [
      [
        "Avem timp să ne schimbăm?",
        "Da, între cafea și cină aveți la dispoziție două ore.",
      ],
      [
        "Se poate urca cu căruciorul?",
        "Da, intrarea cu lift este lângă cafenea.",
      ],
    ],
  }),
  bumbac: examples({
    story: [
      "Un colț de voal",
      "În iarnă, mama a început să brodeze cu alb pe alb. A cusut câte o floare pentru fiecare femeie din familie. În ziua nunții le voi purta pe marginea voalului.",
      "Împreună cu nașii Anca și Liviu, vă invităm la cununie și la o seară în grădină.",
    ],
    countdown: "Până înflorește sera",
    scheduleTitle: "Sâmbătă la Cluj",
    schedule: [
      ["15:30", "Cununia religioasă", "În biserica din cartier"],
      ["17:00", "Limonadă în grădină", "La intrarea în seră"],
      ["18:30", "Masa de nuntă", "Sub acoperișul de sticlă"],
      ["20:30", "Valsul", "În mijlocul serei"],
    ],
    places: [
      ["Biserica din Grigorescu", "Strada Fântânele 10, Cluj-Napoca"],
      ["Sera Albă", "Strada Făgetului 48, Cluj-Napoca"],
    ],
    rsvp: [
      "Vă rezervăm un loc în seră?",
      "Spuneți-ne cine vă însoțește și dacă aveți restricții alimentare.",
    ],
    dress: [
      "Verde de salvie",
      "Ținute în nuanțe naturale. Lăsăm albul pentru rochia miresei.",
      ["#A5B6A1", "#546F65", "#DBBFA3", "#EACDBE"],
    ],
    questions: [
      [
        "E cald în seră?",
        "Deschidem panourile dinspre livadă. Seara poate fi răcoare.",
      ],
      [
        "Unde putem parca?",
        "Folosiți parcarea de la capătul aleii, imediat după poartă.",
      ],
    ],
  }),
  mocanita: examples({
    story: [
      "Locul de la geam",
      "Prima dată am urcat în același vagon din întâmplare. Petru mi-a lăsat locul de la geam, iar la întoarcere ne-am împărțit un pachet de plăcinte. De atunci luăm mereu două bilete.",
      "Cu nașii noștri, Maria și Vasile, vă chemăm la nuntă în Maramureș.",
    ],
    countdown: "Până la prima oprire",
    scheduleTitle: "De la gară la horă",
    schedule: [
      ["12:00", "Întâlnirea la gară", "Fotografii lângă locomotivă"],
      ["14:00", "Cununia religioasă", "La biserica de lemn"],
      ["16:00", "Primirea la han", "Cu ceterașii din Vișeu"],
      ["18:00", "Jocul mirilor", "În șura mare"],
    ],
    places: [
      ["Gara Mocăniței", "Strada Cerbului 5, Vișeu de Sus"],
      ["Biserica de lemn", "Strada Florilor 11, Vișeu de Sus"],
      ["Hanul de pe Vale", "Strada Vaserului 32, Vișeu de Sus"],
    ],
    rsvp: [
      "Câte locuri păstrăm?",
      "Scrieți-ne și dacă vreți să veniți cu noi duminică la plimbarea cu trenul.",
    ],
    dress: [
      "Toamnă în Maramureș",
      "Haine de sărbătoare și un palton pentru fotografiile de afară.",
      ["#273E31", "#B34525", "#E8B764", "#8A6953"],
    ],
    questions: [
      [
        "Sâmbătă mergem cu trenul?",
        "Sâmbătă facem doar fotografii în gară. Plimbarea e duminică.",
      ],
      [
        "Cum ajungem de la biserică la han?",
        "La ora 15:30 pleacă microbuzul din parcare.",
      ],
    ],
  }),
  magnolia: examples({
    story: [
      "Copacul de la fereastră",
      "În prima primăvară petrecută împreună ne-am trezit într-o dimineață cu fereastra plină de flori roz. De atunci, în fiecare aprilie, facem o fotografie sub magnolie. Anul acesta venim în haine de miri.",
      "Alături de nașii noștri, Alice și Rareș, vă așteptăm cu drag la cununia civilă.",
    ],
    countdown: "Până ne întâlnim sub magnolie",
    scheduleTitle: "Prin piețele Timișoarei",
    schedule: [
      ["16:00", "Cununia civilă", "În sala de ceremonii"],
      ["17:00", "Portrete în familie", "În curtea cu magnolie"],
      ["18:30", "Cina festivă", "În salonul cu oglinzi"],
      ["21:00", "Dansul mirilor", "Lângă pian"],
    ],
    places: [
      ["Sala de ceremonii", "Strada Vasile Alecsandri 4, Timișoara"],
      ["Casa Magnoliei", "Strada Eugeniu de Savoya 9, Timișoara"],
    ],
    rsvp: [
      "Cine vine la cină?",
      "Lăsați-ne numele voastre și spuneți-ne dacă preferați meniul de post.",
    ],
    dress: [
      "Roz pudrat și vișiniu",
      "Ne-ar bucura o floare la rever sau un detaliu din satin.",
      ["#531731", "#A65070", "#EAB0BA", "#FFE2CD"],
    ],
    questions: [
      [
        "Unde ne vedem dacă plouă?",
        "Facem fotografiile în salonul cu oglinzi.",
      ],
      [
        "Pot veni cu cei mici?",
        "Da, le pregătim o masă cu jocuri și creioane colorate.",
      ],
    ],
  }),
  mioara: examples({
    story: [
      "Dintr-un singur ghem",
      "Din lâna rămasă de la prima păturică a lui Radu, bunica a tricotat un mieluț. I-a făcut urechile lungi, numai bune de prins cu mânuța înainte de culcare.",
      "Noi, Ada și Dan, împreună cu nașii Paula și Cătălin, vă invităm la botez în Rășinari.",
    ],
    countdown: "Până urcăm la bunici",
    scheduleTitle: "Sâmbătă în Mărginime",
    schedule: [
      ["11:00", "Sfântul Botez", "Biserica din vale"],
      ["12:30", "Bun venit la stână", "Cu pâine de casă și caș"],
      ["13:30", "Prânzul în familie", "În șura de lemn"],
      ["16:00", "Tortul lui Radu", "Pe prispă"],
    ],
    places: [
      ["Biserica din vale", "Strada Bisericii 4, Rășinari, Sibiu"],
      ["Stâna din Deal", "Strada Livezii 18, Rășinari, Sibiu"],
    ],
    rsvp: [
      "Ne întâlnim la prânz?",
      "Scrieți-ne câți sunteți și dacă vă trebuie un scaun înalt pentru cel mic.",
    ],
    dress: [
      "Lână și in",
      "Purtați ceva în care vă simțiți bine. Pentru prispă prinde bine o vestă.",
      ["#A83A2B", "#473127", "#E6CBA2", "#F9F1DF"],
    ],
    questions: [
      [
        "Putem veni cu căruciorul?",
        "Da, prin poarta laterală se ajunge pe aleea pavată.",
      ],
      [
        "Au copiii unde să doarmă?",
        "În casa bunicilor am pregătit o cameră liniștită cu două pătuțuri.",
      ],
    ],
  }),
  velier: examples({
    story: [
      "Bărcuța de pe pervaz",
      "Tatăl meu a meșterit o bărcuță din lemn și i-a pus o pânză roșie, să se vadă de departe. Acum stă la fereastra lui Luca, lângă fotografia cu farul din Sulina.",
      "Noi, Ana și Ilie, alături de nașii Iulia și Florin, vă așteptăm la botezul lui Luca.",
    ],
    countdown: "Până ne vedem pe chei",
    scheduleTitle: "O zi între fluviu și mare",
    schedule: [
      ["11:30", "Slujba de botez", "La biserica din oraș"],
      ["12:45", "Fotografii la far", "Pe aleea de la intrare"],
      ["13:30", "Prânzul", "Pe terasa de pe faleză"],
      ["16:30", "Tortul cu bărcuțe", "În pavilion"],
    ],
    places: [
      ["Biserica din oraș", "Strada a II-a 15, Sulina"],
      ["Terasa de pe faleză", "Strada I 28, Sulina"],
    ],
    rsvp: [
      "Câți veniți la Sulina?",
      "Spuneți-ne în ce zi sosiți și câte porții de pește doriți la prânz.",
    ],
    dress: [
      "Culorile farului",
      "Dungi albastre, cămăși albe sau un strop de roșu. Luați și o pălărie de soare.",
      ["#165275", "#E75C43", "#84C9DD", "#F4E7CE"],
    ],
    questions: [
      [
        "Când să ajungem în oraș?",
        "Vă așteptăm de vineri. Ne vedem la debarcader și mergem împreună la pensiune.",
      ],
      [
        "Aveți și meniu fără pește?",
        "Da, pregătim și pui la cuptor cu legume.",
      ],
    ],
  }),
  ghiocei: examples({
    story: [
      "Trei flori mici",
      "Când am adus-o pe Daria acasă, fratele ei ne aștepta la poartă cu trei ghiocei. Unul pentru mama, unul pentru sora lui și unul pentru el, fiindcă devenise frate mai mare.",
      "Noi, Alina și Șerban, împreună cu nașii Lia și Tudor, vă invităm la botez la Gura Humorului.",
    ],
    countdown: "Până la prima ei primăvară",
    scheduleTitle: "O dimineață în Bucovina",
    schedule: [
      ["10:30", "Botezul Dariei", "La biserica din centru"],
      ["11:45", "Fotografia cu nașii", "Pe pridvor"],
      ["12:30", "Masa în familie", "La casa cu grădină"],
      ["15:30", "Tortul cu ghiocei", "În salonul mic"],
    ],
    places: [
      ["Biserica din centru", "Strada Ștefan cel Mare 7, Gura Humorului"],
      ["Casa cu Grădină", "Strada Ariniș 12, Gura Humorului"],
    ],
    rsvp: [
      "Veniți s-o cunoașteți pe Daria?",
      "Lăsați-ne numele celor care vin și vârsta celor mici.",
    ],
    dress: [
      "Verde de martie",
      "Alegeți tonuri deschise și păstrați la îndemână ceva călduros pentru fotografii.",
      ["#5C806B", "#C9DCC9", "#DAE3E3", "#F8EFD8"],
    ],
    questions: [
      [
        "Ce facem dacă ninge?",
        "Mutăm fotografiile în salonul mic, lângă ferestre.",
      ],
      [
        "Putem ajunge direct la prânz?",
        "Sigur. Vă așteptăm la casă începând cu ora 12.",
      ],
    ],
  }),
  veverita: examples({
    story: [
      "Musafira din alun",
      "În fiecare dimineață, la prima plimbare cu Sonia, ne oprim lângă alunul din curte. De câteva săptămâni, pe aceeași creangă ne așteaptă o veveriță cu o ureche ciufulită.",
      "Cu drag, părinții Ioana și Matei și nașii Ruxandra și Vlad vă poftesc la Sfântul Botez.",
    ],
    countdown: "Până la întâlnirea din Șchei",
    scheduleTitle: "Prin cartierul copilăriei",
    schedule: [
      ["12:00", "Slujba de botez", "În Piața Unirii"],
      ["13:15", "Plimbare cu familia", "Pe aleea de sub Tâmpa"],
      ["14:00", "Masa de botez", "La casa din livadă"],
      ["17:00", "Tortul Soniei", "În foișorul închis"],
    ],
    places: [
      ["Biserica din Șchei", "Piața Unirii 3, Brașov"],
      ["Casa din Livadă", "Strada Măcinului 16, Brașov"],
    ],
    rsvp: [
      "Ne vedem în livadă?",
      "Anunțați-ne câți veniți și dacă trebuie să evităm anumite ingrediente la masă.",
    ],
    dress: [
      "Ruginiu de octombrie",
      "Un pulover moale sau o eșarfă colorată vor da bine în poza de familie.",
      ["#AE4724", "#E3A246", "#426151", "#D8B890"],
    ],
    questions: [
      [
        "Este un loc pentru joacă?",
        "În foișor avem cărți ilustrate și o masă pentru desen.",
      ],
      [
        "Cum ajungem cu mașina?",
        "Intrați prin poarta de lemn și urmați aleea până la parcare.",
      ],
    ],
  }),
  porumbel: examples({
    story: [
      "Un dar de la nași",
      "Nașii lui David ne-au adus o pictură pe sticlă, cu un porumbel alb pe fond albastru. Am așezat-o lângă pătuț. Dimineața, când intră soarele, frunzele aurii se văd și pe perete.",
      "Noi, Maria și Victor, împreună cu nașii Elena și Andrei, vă invităm la botezul lui David.",
    ],
    countdown: "Până se adună familia",
    scheduleTitle: "Sâmbăta lui David",
    schedule: [
      ["11:00", "Sfânta Taină a Botezului", "La biserica din oraș"],
      ["12:15", "Fotografii de familie", "În curtea bisericii"],
      ["13:30", "Masa de botez", "În salonul de la parter"],
      ["16:00", "Tortul lui David", "Pe terasa acoperită"],
    ],
    places: [
      ["Biserica din oraș", "Strada Mirăuților 17, Suceava"],
      ["Casa cu Tei", "Strada Cetății 9, Suceava"],
    ],
    rsvp: [
      "Ne sunteți alături la botez?",
      "Spuneți-ne dacă veniți la slujbă, la masă sau la amândouă.",
    ],
    dress: [
      "Albastru de Bucovina",
      "O cămașă cu broderie sau un accesoriu albastru sunt binevenite.",
      ["#17377A", "#B69753", "#FAE6B1", "#FFF8ED"],
    ],
    questions: [
      [
        "La ce oră să ajungem la biserică?",
        "Ne întâlnim în curte la 10:45, cu un sfert de oră înainte de slujbă.",
      ],
      [
        "Unde parcăm la prânz?",
        "Salonul are o parcare proprie cu intrare dinspre parc.",
      ],
    ],
  }),
} satisfies Record<Tinda, ReturnType<typeof examples>>;
const motifs: Record<Tinda, string> = {
  cucuteni: "ceramică lut spirale Cucuteni Iași Moldova teracotă",
  oradea: "Oradea Vulturul Negru vitraliu Art Nouveau Bihor",
  bumbac: "Cluj minimalist alb seră broderie voal gherghef",
  mocanita: "tren mocăniță Vișeu Vaser Maramureș toamnă",
  magnolia: "Timișoara Banat primăvară magnolie vișiniu flori",
  mioara: "mieluț lână tricotat tradițional Rășinari Sibiu băiețel",
  velier: "Sulina mare marin bărcuță băiat velier Deltă",
  ghiocei: "ghiocei fată primăvară verde Gura Humorului",
  veverita: "veveriță Brașov alună fată pădure toamnă",
  porumbel: "botez ortodox Bucovina Suceava porumbel sticlă albastru băiat",
};
export function tindaSearchTerms(id: string) {
  return isTinda(id)
    ? `tindă românesc românească românești România ${motifs[id]}`
    : "";
}
