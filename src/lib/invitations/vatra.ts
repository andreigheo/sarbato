import { examples } from "./programme";
export const vatra = {
  moara: {
    event: "wedding",
    name: "Vânt de seară",
    description: "Nuntă la Sibiu · Moară de vânt pictată în ulei",
    action: "Pornește moara",
    names: "Irina & Vlad",
    eyebrow: "Nunta noastră în Dumbrava Sibiului",
    button: "Venim la nuntă",
    agenda: "Seara pe mal",
    accent: "#FFE0A0",
    background: "#102047",
    surface: "#101D3D",
    text: "#FFF6E5",
    foil: "#F5BD72",
  },
  liliac: {
    event: "wedding",
    name: "Aleea cu liliac",
    description: "Cununie civilă la București · Pastel cu fundă de mătase",
    action: "Dezleagă funda",
    names: "Mara & Dan",
    eyebrow: "Spunem da în grădină",
    button: "Vin la cununie",
    agenda: "După-amiaza noastră",
    accent: "#79365A",
    background: "#48233F",
    surface: "#FFF1F2",
    text: "#3D243B",
    foil: "#713B66",
  },
  cazanele: {
    event: "wedding",
    name: "Soare peste Cazane",
    description: "Nuntă în Clisura Dunării · Afiș retro de călătorie",
    action: "Coboară soarele",
    names: "Dora & Mircea",
    eyebrow: "Nunta noastră pe Dunăre",
    button: "Vin pe mal",
    agenda: "Traseul zilei",
    accent: "#10485A",
    background: "#073F50",
    surface: "#FCEAC7",
    text: "#173746",
    foil: "#913519",
  },
  brosa: {
    event: "wedding",
    name: "Argint de Biertan",
    description: "Nuntă în Transilvania · Broșă săsească pe catifea verde",
    action: "Deschide broșa",
    names: "Ada & Victor",
    eyebrow: "Vă invităm la nunta noastră",
    button: "Confirm participarea",
    agenda: "Cununia și balul",
    accent: "#FBE4BA",
    background: "#06302B",
    surface: "#0B3531",
    text: "#FFF7E4",
    foil: "#E7DCCA",
  },
  salina: {
    event: "wedding",
    name: "Fațete de lumină",
    description: "Nuntă la Turda · Cristal de sare și reflexii argintii",
    action: "Aprinde cristalul",
    names: "Ina & Radu",
    eyebrow: "Cununie la Turda",
    button: "Venim la cină",
    agenda: "Orele întâlnirii",
    accent: "#28486D",
    background: "#152034",
    surface: "#EFF5FC",
    text: "#192C43",
    foil: "#415978",
  },
  ursulet: {
    event: "baptism",
    name: "Miere pentru Matei",
    description: "Botez la Brașov · Ursuleț în vestă brodată din fetru",
    action: "Cheamă albinuțele",
    names: "Matei",
    eyebrow: "Botezul băiețelului nostru",
    button: "Vin la botez",
    agenda: "Ziua lui Matei",
    accent: "#743708",
    background: "#5A3014",
    surface: "#FFF1CB",
    text: "#402917",
    foil: "#743E0F",
  },
  marama: {
    event: "baptism",
    name: "Stele pe maramă",
    description: "Botez în Muscel · Borangic alb cu fir de aur",
    action: "Ridică marama",
    names: "Teodora",
    eyebrow: "Sfântul Botez al fetiței noastre",
    button: "Vin să o cunosc",
    agenda: "Slujba și masa",
    accent: "#244872",
    background: "#203D61",
    surface: "#EBF5FD",
    text: "#1B3348",
    foil: "#705121",
  },
  morarita: {
    event: "baptism",
    name: "Rățușca de la moară",
    description: "Botez în Banat · Guașă cu rățuște și moară de apă",
    action: "Fă valuri",
    names: "Ilinca",
    eyebrow: "Vă invităm la botezul Ilincăi",
    button: "Vin cu drag",
    agenda: "Povestea zilei",
    accent: "#186052",
    background: "#154E47",
    surface: "#E3F4E4",
    text: "#183B34",
    foil: "#873A20",
  },
  opinci: {
    event: "baptism",
    name: "Opincuțe de Alba",
    description: "Botez în Apuseni · Piele lucrată manual și pânză de casă",
    action: "Desfă nojițele",
    names: "Tudor",
    eyebrow: "Botez în Țara Moților",
    button: "Venim la botez",
    agenda: "Rânduiala zilei",
    accent: "#613718",
    background: "#452718",
    surface: "#FAF0D8",
    text: "#34261B",
    foil: "#74401C",
  },
  licurici: {
    event: "baptism",
    name: "Felinare de licurici",
    description: "Botez de vară la Piatra Neamț · Pădure din hârtie decupată",
    action: "Eliberează licuricii",
    names: "Iris",
    eyebrow: "Botezul micuței noastre",
    button: "Vin în poiană",
    agenda: "Seara lui Iris",
    accent: "#FFEA87",
    background: "#23153D",
    surface: "#211438",
    text: "#FFF7E9",
    foil: "#F8E799",
  },
} as const;
export type Vatra = keyof typeof vatra;
export function isVatra(id: string): id is Vatra {
  return Object.hasOwn(vatra, id);
}
export const vatraDates = {
  moara: { date: "5 iunie 2027", iso: "2027-06-05", deadline: "5 mai 2027" },
  liliac: {
    date: "15 mai 2027",
    iso: "2027-05-15",
    deadline: "25 aprilie 2027",
  },
  cazanele: {
    date: "28 august 2027",
    iso: "2027-08-28",
    deadline: "28 iulie 2027",
  },
  brosa: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "11 august 2027",
  },
  salina: {
    date: "17 iulie 2027",
    iso: "2027-07-17",
    deadline: "17 iunie 2027",
  },
  ursulet: {
    date: "12 iunie 2027",
    iso: "2027-06-12",
    deadline: "29 mai 2027",
  },
  marama: { date: "22 mai 2027", iso: "2027-05-22", deadline: "8 mai 2027" },
  morarita: {
    date: "10 iulie 2027",
    iso: "2027-07-10",
    deadline: "26 iunie 2027",
  },
  opinci: {
    date: "18 septembrie 2027",
    iso: "2027-09-18",
    deadline: "4 septembrie 2027",
  },
  licurici: {
    date: "24 iulie 2027",
    iso: "2027-07-24",
    deadline: "10 iulie 2027",
  },
} satisfies Record<Vatra, { date: string; iso: string; deadline: string }>;
export const vatraCopy = {
  moara: examples({
    story: [
      "Pe banca de lângă moară",
      "La prima întâlnire am făcut de trei ori turul lacului. Ne tot spuneam că la următoarea bancă ne oprim. La a patra plimbare, Vlad a venit cu inelul.",
      "Alături de părinți și de nașii noștri, Ana și Paul, vă așteptăm la cununie.",
    ],
    countdown: "Până aprindem felinarele",
    scheduleTitle: "Din cetate în Dumbravă",
    schedule: [
      ["15:00", "Cununia religioasă", "Biserica din cetate"],
      ["17:00", "Plimbare pe mal", "Ne vedem la ponton"],
      ["18:00", "Masa de nuntă", "Pe terasa hanului"],
      ["20:30", "Valsul nostru", "Sub ghirlandele de lumini"],
    ],
    places: [
      ["Biserica din cetate", "Strada Cetății 9, Sibiu"],
      ["Hanul de pe lac", "Calea Dumbrăvii 128, Sibiu"],
    ],
    rsvp: [
      "Vă păstrăm loc la ponton?",
      "Spuneți-ne câți veniți la masă și dacă vă întoarceți în oraș cu noi.",
    ],
    dress: [
      "O seară în aer liber",
      "Luați o jachetă pentru mai târziu și pantofi comozi pentru alei.",
      ["#183458", "#C58541", "#F9D593", "#708270"],
    ],
    questions: [
      [
        "Avem transport la han?",
        "Un microbuz pleacă la 16:30 din fața bisericii.",
      ],
      [
        "La ce oră ne întoarcem?",
        "Prima cursă spre centru pleacă la miezul nopții.",
      ],
    ],
  }),
  liliac: examples({
    story: [
      "În fiecare mai",
      "Păstrăm între filele unei cărți o floare de liliac de la prima noastră plimbare prin Cotroceni. Acum mai avem o pagină de umplut, cu o fotografie în care să încăpem cu toții.",
      "Veniți să ne fiți martori la cununia civilă și să ciocnim un pahar în grădină.",
    ],
    countdown: "Până la primul nostru da",
    scheduleTitle: "De la semnătură la tort",
    schedule: [
      ["13:30", "Primirea invitaților", "La intrarea în grădină"],
      ["14:00", "Cununia civilă", "Sub bolta de liliac"],
      ["14:30", "Un pahar de prosecco", "În foișor"],
      ["16:00", "Prânzul festiv", "La pavilion"],
    ],
    places: [
      ["Grădina cu Liliac", "Strada Doctor Lister 8, București"],
      ["Pavilionul de sticlă", "Aleea din spatele grădinii, București"],
    ],
    rsvp: [
      "Ne vedem sub boltă?",
      "Treceți în răspuns și numele persoanei care vă însoțește la prânz.",
    ],
    dress: [
      "Pastel de mai",
      "O ținută lejeră de zi, într-o nuanță care vă place. Păstrăm albul pentru mireasă.",
      ["#956EA5", "#EBC1D5", "#93AB8C", "#F4DAAF"],
    ],
    questions: [
      ["Dacă plouă?", "Ceremonia se mută în pavilion, la aceeași oră."],
      [
        "Venim cu flori?",
        "Ne-ar bucura o floare presată pentru albumul nostru.",
      ],
    ],
  }),
  cazanele: examples({
    story: [
      "Între două maluri",
      "Eu am crescut la Orșova, Mircea la Dubova. În fiecare duminică luam drumul de pe lângă apă, pe rând, ca să ne vedem. Acum facem drumul împreună.",
      "Împreună cu nașii Iulia și Sorin, vă invităm la nunta noastră în Clisură.",
    ],
    countdown: "Până la îmbarcare",
    scheduleTitle: "O zi pe fluviu",
    schedule: [
      ["14:00", "Cununia religioasă", "Biserica din Orșova"],
      ["16:30", "Îmbarcarea", "Pontonul din Dubova"],
      ["17:00", "Croazieră la Cazane", "O oră pe Dunăre"],
      ["19:00", "Petrecerea", "Terasa de pe mal"],
    ],
    places: [
      ["Biserica din Orșova", "Strada Eroilor 5, Orșova"],
      ["Ponton și terasă", "Strada Dunării 24, Dubova"],
    ],
    rsvp: [
      "Cine urcă la bord?",
      "Confirmați locurile la masă și spuneți-ne separat câți veniți în croazieră.",
    ],
    dress: [
      "Culori de apus",
      "In, eșarfe colorate și încălțăminte cu talpă joasă pentru ponton.",
      ["#12637A", "#F07540", "#EAB049", "#23514E"],
    ],
    questions: [
      [
        "Putem veni doar la petrecere?",
        "Sigur. Vă așteptăm la terasă de la 18:30.",
      ],
      [
        "Ce facem dacă bate vântul tare?",
        "Rămânem la terasă pentru aperitive și muzică live.",
      ],
    ],
  }),
  brosa: examples({
    story: [
      "Ceva împrumutat",
      "Bunica a scos din cutiuța de lemn broșa pe care o purtase în ziua nunții ei. Mi-a prins-o la rochie, s-a uitat în oglindă peste umărul meu și a spus că e rândul meu să o port.",
      "Cu binecuvântarea părinților și alături de nașii Dora și Mihai, vă poftim la Biertan.",
    ],
    countdown: "Până răsună clopotele",
    scheduleTitle: "În jurul cetății",
    schedule: [
      ["15:30", "Cununia", "La biserica din sat"],
      ["16:30", "Portrete de familie", "Pe scările cetății"],
      ["18:00", "Cina", "În curtea casei săsești"],
      ["20:00", "Balul", "În sala cu arcade"],
    ],
    places: [
      ["Biserica din sat", "Piața 1 Decembrie 1, Biertan"],
      ["Casa cu Arcade", "Strada Nucului 7, Biertan"],
    ],
    rsvp: [
      "Veniți la bal?",
      "Lăsați-ne numele celor care vin și spuneți-ne dacă rămâneți peste noapte.",
    ],
    dress: [
      "Catifea și argint",
      "Ținută de seară. Pentru curtea pietruită vă recomandăm un toc lat.",
      ["#16483F", "#772440", "#C6C9C4", "#DFBF86"],
    ],
    questions: [
      [
        "Unde lăsăm mașina?",
        "Parcarea este în piață, la câteva minute de mers pe jos.",
      ],
      [
        "Există camere în sat?",
        "Am rezervat camere la două case de oaspeți de lângă piață.",
      ],
    ],
  }),
  salina: examples({
    story: [
      "O lumină pe apă",
      "Din prima excursie la Turda avem o singură fotografie. Se văd luminile pe lac și, într-un colț, mâinile noastre pe aceeași vâslă. De aici ne-a venit ideea pentru masa lungă cu lumânări.",
      "Vă invităm la cununie și la o cină între prieteni, în orașul în care am făcut fotografia.",
    ],
    countdown: "Până la cununie",
    scheduleTitle: "O seară la Turda",
    schedule: [
      ["16:00", "Cununia civilă", "La casa căsătoriilor"],
      ["16:45", "Fotografie de grup", "Pe treptele din piață"],
      ["18:00", "Cina la lumina lumânărilor", "Salonul Cristal"],
      ["21:00", "Primul dans", "În atrium"],
    ],
    places: [
      ["Casa căsătoriilor", "Piața Republicii 12, Turda"],
      ["Salonul Cristal", "Strada Salinelor 28, Turda"],
    ],
    rsvp: [
      "Luăm cina împreună?",
      "Spuneți-ne câte locuri rezervăm și dacă doriți meniu vegetarian.",
    ],
    dress: [
      "Reflexe reci",
      "O croială simplă, în tonuri de albastru sau gri, și un detaliu metalic.",
      ["#243B5E", "#819EB4", "#C4CDD9", "#474A52"],
    ],
    questions: [
      [
        "Coborâm în salină?",
        "Petrecerea are loc în oraș. Duminică mergem în vizită la salină cu cei care mai rămân.",
      ],
      ["Există parcare la salon?", "Da, accesul este prin curtea din spate."],
    ],
  }),
  ursulet: examples({
    story: [
      "Buzunarul cu miere",
      "Ursulețul lui Matei are o vestă ca a bunicului. În buzunarul ei am găsit un bilețel scris de sora lui mai mare. Pe el scria, cu litere mari, „Bine ai venit acasă!”.",
      "Noi, Ioana și Călin, împreună cu nașii Mara și George, vă invităm la Sfântul Botez.",
    ],
    countdown: "Până ne cunoaștem",
    scheduleTitle: "De la biserică la prisacă",
    schedule: [
      ["11:00", "Botezul lui Matei", "În Șchei"],
      ["12:00", "Poze cu nașii", "În curtea bisericii"],
      ["13:00", "Masa de botez", "La Casa Stuparului"],
      ["16:00", "Tortul cu ursuleți", "În grădină"],
    ],
    places: [
      ["Biserica din Șchei", "Piața Unirii 3, Brașov"],
      ["Casa Stuparului", "Strada Fagurului 6, Brașov"],
    ],
    rsvp: [
      "Câți ursuleți vin la masă?",
      "Spuneți-ne câți adulți și câți copii veniți, ca să pregătim și scăunelele.",
    ],
    dress: [
      "Galben de miere",
      "Haine comode pentru joacă în iarbă și ceva de pus pe umeri spre seară.",
      ["#D99429", "#814621", "#97A566", "#FFF1B3"],
    ],
    questions: [
      ["Este loc de joacă?", "În livadă avem pături și un cort cu jucării."],
      [
        "Putem încălzi laptele?",
        "Da, în camera de lângă salon găsiți un încălzitor.",
      ],
    ],
  }),
  marama: examples({
    story: [
      "Firul de la bunica",
      "În dimineața în care am adus-o pe Teodora acasă, bunica ne-a întins marama la fereastră. Lumina a trecut prin ea și a umplut camera de steluțe.",
      "Noi, Ilinca și Bogdan, alături de nașii Ana și Matei, vă așteptăm la botez în Muscel.",
    ],
    countdown: "Până la prima ei sărbătoare",
    scheduleTitle: "Acasă la bunici",
    schedule: [
      ["12:00", "Sfântul Botez", "Biserica din centru"],
      ["13:00", "Fotografia de familie", "Pe treptele bisericii"],
      ["14:00", "Prânzul", "La conacul din livadă"],
      ["17:00", "Tortul Teodorei", "În salonul albastru"],
    ],
    places: [
      ["Biserica din centru", "Strada Negru Vodă 22, Câmpulung"],
      ["Conacul din livadă", "Strada Măgurii 10, Câmpulung"],
    ],
    rsvp: [
      "Ne sunteți alături?",
      "Spuneți-ne cine vine la prânz și dacă aveți nevoie de un pătuț pentru cel mic.",
    ],
    dress: [
      "Albastru de Muscel",
      "Ne-ar plăcea să purtați o ie sau un detaliu cusut de mână, dacă aveți unul drag.",
      ["#89B8DA", "#E2C27B", "#EAF3F8", "#36537C"],
    ],
    questions: [
      [
        "Unde putem schimba bebelușii?",
        "Am pregătit o cameră la parterul conacului.",
      ],
      [
        "Cât durează drumul la conac?",
        "Din centru facem cam zece minute cu mașina.",
      ],
    ],
  }),
  morarita: examples({
    story: [
      "O rățușcă în plus",
      "La Rudăria, în drum spre moară, număram în fiecare vară rățuștele de pe apă. De data asta o luăm și pe Ilinca în brațe, să le arătăm și ei.",
      "Noi, Diana și Doru, împreună cu nașii Claudia și Filip, vă poftim la botezul fetiței noastre.",
    ],
    countdown: "Până ne vedem la râu",
    scheduleTitle: "Pe malul Rudăriei",
    schedule: [
      ["11:30", "Botezul", "La biserica din sat"],
      ["12:45", "Plimbare la moară", "Pornim din piață"],
      ["13:30", "Prânzul în familie", "Pe prispa pensiunii"],
      ["16:30", "Tortul cu rățuște", "În curte"],
    ],
    places: [
      ["Biserica din sat", "Strada Principală 7, Eftimie Murgu"],
      ["Pensiunea Morăriței", "Valea Rudăriei 18, Eftimie Murgu"],
    ],
    rsvp: [
      "Cine vine la moară?",
      "Lăsați-ne numele celor care vin și vârsta copiilor, ca să alegem jocurile.",
    ],
    dress: [
      "Sâmbătă la sat",
      "O rochie cu buline, o cămașă de in sau orice ținută bună de plimbare.",
      ["#EABB42", "#A53929", "#589E8A", "#BFE3CE"],
    ],
    questions: [
      ["Putem sări peste plimbare?", "Da, terasa e deschisă de la 12:30."],
      [
        "Unde lăsăm căruciorul?",
        "La pensiune avem o prispă acoperită cu acces din curte.",
      ],
    ],
  }),
  opinci: examples({
    story: [
      "Cei mai mici pași",
      "Bunicul i-a făcut lui Tudor o pereche de opincuțe cât palma. Le-am așezat lângă ale lui, pe laviță. Acolo le găsiți și voi când veniți la noi.",
      "Cu drag, părinții Oana și Liviu și nașii Florina și Teodor vă invită la Sfântul Botez.",
    ],
    countdown: "Până ajungem în Apuseni",
    scheduleTitle: "De la slujbă la joc",
    schedule: [
      ["12:30", "Botezul lui Tudor", "În biserica de lemn"],
      ["14:00", "Primirea la han", "Cu plăcinte moțești"],
      ["15:00", "Masa de botez", "În sala cu grinzi"],
      ["17:30", "Joc în curte", "Cu ceterașii din sat"],
    ],
    places: [
      ["Biserica de lemn", "Strada Bisericii 4, Arieșeni, Alba"],
      ["Hanul Moților", "Strada Principală 38, Arieșeni, Alba"],
    ],
    rsvp: [
      "Vă punem un loc la masă?",
      "Spuneți-ne câți veniți și dacă vă trebuie o cameră la han pentru sâmbătă seara.",
    ],
    dress: [
      "Pânză și piele",
      "Purtați cu drag cămașa de sărbătoare. Seara, în curte, prinde bine un cojocel.",
      ["#36281D", "#A0693B", "#E3C799", "#F4EEDD"],
    ],
    questions: [
      [
        "Putem ajunge de vineri?",
        "Da, camerele se pot lua în primire de vineri după ora 16.",
      ],
      [
        "Se poate veni direct la masă?",
        "Sigur. Vă așteptăm cu plăcinte calde de la ora 14.",
      ],
    ],
  }),
  licurici: examples({
    story: [
      "Luminița din fereastră",
      "În camera lui Iris e o veioză mică, făcută de tatăl ei dintr-un borcan și un șir de luminițe. Înainte de culcare le numărăm împreună, până îi cad ochii de somn.",
      "Noi, Anca și Ștefan, împreună cu nașii Raluca și Dan, vă așteptăm să o cunoașteți pe Iris la botez.",
    ],
    countdown: "Până se aprind luminile",
    scheduleTitle: "Din oraș în poiană",
    schedule: [
      ["15:00", "Sfântul Botez", "La biserica de sub munte"],
      ["16:30", "Gustări în grădină", "La cabană"],
      ["18:00", "Masa în familie", "În salonul cu ferestre mari"],
      ["20:30", "Tortul lui Iris", "La lumina felinarelor"],
    ],
    places: [
      ["Biserica de sub munte", "Strada Ștefan cel Mare 8, Piatra Neamț"],
      ["Cabana din Poiană", "Strada Cozla 16, Piatra Neamț"],
    ],
    rsvp: [
      "Ne vedem la felinare?",
      "Confirmați pentru toată familia și spuneți-ne dacă veniți cu microbuzul până la cabană.",
    ],
    dress: [
      "O seară la munte",
      "Alegeți ceva comod pentru grădină. Un pulover va prinde bine după apus.",
      ["#41265E", "#857FB3", "#F7D85D", "#93BB79"],
    ],
    questions: [
      [
        "Cum ajungem la cabană?",
        "Microbuzul vă ia de lângă biserică la ora 16.",
      ],
      [
        "Avem o cameră pentru somnul copiilor?",
        "Da, am păstrat două camere la etaj, departe de muzică.",
      ],
    ],
  }),
} satisfies Record<Vatra, ReturnType<typeof examples>>;
const keywords: Record<Vatra, string> = {
  moara: "Sibiu Dumbrava lac felinare moară vânt",
  liliac: "flori romantic grădină pastel liliac roz cununie civilă",
  cazanele: "Orșova Clisură Dunăre croazieră vapor apus",
  brosa: "Biertan săsesc argint bijuterie Transilvania verde",
  salina: "Turda sare cristale minimalist argintiu",
  ursulet: "băiețel urs miere albine Brașov fetru",
  marama: "fetiță borangic Muscel maramă aur albastru",
  morarita: "rățușcă Banat moară apă verde mentă",
  opinci: "băiețel tradițional Apuseni opinci moți",
  licurici: "fetiță pădure Moldova licurici mov",
};
export function vatraSearchTerms(id: string) {
  return isVatra(id)
    ? `românesc românească românești România ${keywords[id]}`
    : "";
}
