import { examples } from "./programme";
export const livret = {
  berlina: {
    event: "wedding",
    name: "Dacia de nuntă",
    description:
      "Nuntă la Bran · Afiș retro cu o berlină albă și panglici roșii",
    action: "Pornește spre Bran",
    names: "Mira & Călin",
    eyebrow: "Vă invităm la nunta noastră",
    button: "Vin la Bran",
    agenda: "Traseul zilei",
    accent: "#124942",
    background: "#832D24",
    surface: "#FFF1D8",
    text: "#262F2A",
    foil: "#8D2F21",
  },
  lalele: {
    event: "wedding",
    name: "Simfonia lalelelor",
    description: "Cununie la Pitești · Buchet din hârtie creponată",
    action: "Desfă buchetul",
    names: "Anca & Răzvan",
    eyebrow: "Sâmbăta noastră în Pitești",
    button: "Vin în grădină",
    agenda: "Ziua noastră",
    accent: "#842544",
    background: "#76233D",
    surface: "#FCE3E5",
    text: "#3F2029",
    foil: "#36552D",
  },
  orologiu: {
    event: "wedding",
    name: "Ora albastră",
    description:
      "Nuntă în Brașov · Orologiu astronomic în aur pe albastru nocturn",
    action: "Întoarce ceasul",
    names: "Ina & Sebastian",
    eyebrow: "Nuntă în Piața Sfatului",
    button: "Vin la nuntă",
    agenda: "Orele serii",
    accent: "#FFDA90",
    background: "#091A40",
    surface: "#0A1B3E",
    text: "#FFF6E0",
    foil: "#F5CD7A",
  },
  paunita: {
    event: "wedding",
    name: "Pana de Năsăud",
    description: "Nuntă năsăudeană · Clop cu pene de păun și mărgele",
    action: "Deschide pana",
    names: "Ilinca & Andrei",
    eyebrow: "Vă poftim la joc în Năsăud",
    button: "Vin la joc",
    agenda: "Rânduiala nunții",
    accent: "#FFE4B2",
    background: "#072F30",
    surface: "#083335",
    text: "#FFF7E4",
    foil: "#A5E8CF",
  },
  glob: {
    event: "wedding",
    name: "Glob cu verighete",
    description: "Nuntă în Poiana Brașov · Sticlă, argint și fulgi de zăpadă",
    action: "Scutură globul",
    names: "Alina & Paul",
    eyebrow: "Nunta noastră de iarnă",
    button: "Vin la cabană",
    agenda: "Seara la munte",
    accent: "#234158",
    background: "#223B51",
    surface: "#E9F1F4",
    text: "#1C3040",
    foil: "#3A5041",
  },
  bufnita: {
    event: "baptism",
    name: "Bufnița din stejar",
    description: "Botez la Sighișoara · Pădure de toamnă cusută din fetru",
    action: "Trezește bufnița",
    names: "Sofia",
    eyebrow: "Vă invităm la botezul Sofiei",
    button: "Vin la botez",
    agenda: "Ziua Sofiei",
    accent: "#512B48",
    background: "#42213E",
    surface: "#FFF1D8",
    text: "#38212D",
    foil: "#74411D",
  },
  vidra: {
    event: "baptism",
    name: "Vidra cu nufăr",
    description: "Botez la Murighiol · Creion colorat și reflexii pe apă",
    action: "Plutește cu vidra",
    names: "Matei",
    eyebrow: "Botezul lui Matei în Deltă",
    button: "Vin la Murighiol",
    agenda: "Ziua pe mal",
    accent: "#124956",
    background: "#124453",
    surface: "#DEF4EF",
    text: "#10383B",
    foil: "#7A334C",
  },
  nucuta: {
    event: "baptism",
    name: "Bărcuța din nucă",
    description: "Botez în Apuseni · Miniatură cu pânză brodată pe apă verde",
    action: "Dă drumul bărcuței",
    names: "David",
    eyebrow: "Prima sărbătoare a lui David",
    button: "Vin la botez",
    agenda: "Pe malul Arieșului",
    accent: "#31452A",
    background: "#193925",
    surface: "#FCF0D8",
    text: "#302A1D",
    foil: "#82371F",
  },
  magarus: {
    event: "baptism",
    name: "Măgărușul de porțelan",
    description:
      "Botez în Oltenia · Sat de ceramică pictat cu albastru de cobalt",
    action: "Pornește prin sat",
    names: "Luca",
    eyebrow: "Vă invităm la botezul lui Luca",
    button: "Vin să îl cunosc",
    agenda: "Sâmbăta lui Luca",
    accent: "#1D4583",
    background: "#243F70",
    surface: "#FFF9ED",
    text: "#222D47",
    foil: "#765017",
  },
  morisca: {
    event: "baptism",
    name: "Morișca de pe plajă",
    description: "Botez la Eforie · Colaj de hârtie în culori de vară",
    action: "Învârte morișca",
    names: "Maya",
    eyebrow: "Botezul fetiței noastre",
    button: "Vin la mare",
    agenda: "Programul pe litoral",
    accent: "#13535D",
    background: "#174C55",
    surface: "#FFF2CD",
    text: "#153A42",
    foil: "#883927",
  },
} as const;
export type Livret = keyof typeof livret;
export function isLivret(id: string): id is Livret {
  return Object.hasOwn(livret, id);
}
export const livretDates = {
  berlina: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "11 august 2027",
  },
  lalele: {
    date: "24 aprilie 2027",
    iso: "2027-04-24",
    deadline: "24 martie 2027",
  },
  orologiu: {
    date: "16 octombrie 2027",
    iso: "2027-10-16",
    deadline: "16 septembrie 2027",
  },
  paunita: {
    date: "17 iulie 2027",
    iso: "2027-07-17",
    deadline: "17 iunie 2027",
  },
  glob: {
    date: "22 ianuarie 2028",
    iso: "2028-01-22",
    deadline: "15 decembrie 2027",
  },
  bufnita: {
    date: "9 octombrie 2027",
    iso: "2027-10-09",
    deadline: "25 septembrie 2027",
  },
  vidra: { date: "12 iunie 2027", iso: "2027-06-12", deadline: "29 mai 2027" },
  nucuta: {
    date: "28 august 2027",
    iso: "2027-08-28",
    deadline: "14 august 2027",
  },
  magarus: {
    date: "10 iulie 2027",
    iso: "2027-07-10",
    deadline: "26 iunie 2027",
  },
  morisca: {
    date: "26 iunie 2027",
    iso: "2027-06-26",
    deadline: "12 iunie 2027",
  },
} satisfies Record<Livret, { date: string; iso: string; deadline: string }>;
export const livretCopy = {
  berlina: examples({
    story: [
      "Cheile de la bunicul",
      "Cu Dacia asta au plecat părinții lui Călin în luna de miere. Am scos-o din garaj împreună cu bunicul și ne-a luat două veri s-o pregătim de drum. Pentru sâmbătă ne-au rămas de legat panglicile.",
      "Alături de părinți și de nașii noștri, Teo și Bogdan, vă poftim la nuntă la Bran.",
    ],
    countdown: "Până pornim la drum",
    scheduleTitle: "Din Brașov până la Bran",
    schedule: [
      ["14:00", "Cununia religioasă", "În biserica din Șchei"],
      ["15:30", "Plecarea spre Bran", "Din parcarea de la stadion"],
      ["17:00", "Fotografie cu Dacia", "În curtea conacului"],
      ["18:00", "Masa de nuntă", "În salonul de la parter"],
    ],
    places: [
      ["Biserica din Șchei", "Piața Unirii, Brașov"],
      ["Plecarea microbuzului", "Stadionul Tineretului, Brașov"],
      ["Conacul de sub Cetate", "Strada General Traian Moșoiu 18, Bran"],
    ],
    rsvp: [
      "Câți veniți la Bran?",
      "Lăsați-ne numele celor care vin și câte locuri rezervăm în microbuzul din Brașov.",
    ],
    dress: [
      "Coral și verde închis",
      "Vă invităm în ținute de sărbătoare. Păstrăm și câteva eșarfe colorate pentru fotografiile cu mașina.",
      ["#C74F39", "#245950", "#EAAF4A", "#F6E6C7"],
    ],
    questions: [
      [
        "Când pleacă microbuzul înapoi?",
        "Avem două plecări din fața conacului, la 00:30 și la 02:30.",
      ],
      [
        "Putem veni direct la Bran?",
        "Da, vă așteptăm în curte de la ora 16:30. Puteți parca în spatele conacului.",
      ],
    ],
  }),
  lalele: examples({
    story: [
      "Douăsprezece lalele",
      "Primul buchet de la Răzvan a venit într-o cutie de pantofi. Învățase de la sora lui cum să facă lalele din hârtie. Pe fiecare masă de la cununie veți găsi câteva făcute de noi doi.",
      "Vă invităm la cununia civilă, împreună cu martorii noștri, Iulia și Ștefan.",
    ],
    countdown: "Până se deschid lalelele",
    scheduleTitle: "O zi în orașul florilor",
    schedule: [
      ["12:00", "Cununia civilă", "În sala de ceremonii"],
      ["13:00", "Portrete în familie", "Pe aleea cu lalele"],
      ["14:00", "Prânzul", "În pavilionul de sticlă"],
      ["17:00", "Tortul și cafeaua", "La mesele din grădină"],
    ],
    places: [
      ["Sala de ceremonii", "Strada Victoriei 24, Pitești"],
      ["Parcul Lunca Argeșului", "Strada Depozitelor, Pitești"],
      ["Pavilionul Roz", "Calea București 18, Pitești"],
    ],
    rsvp: [
      "Veniți la prânz?",
      "Scrieți-ne câte persoane vin și dacă pregătim și meniuri de post.",
    ],
    dress: [
      "Roz, caisă și verde",
      "Ne-ar bucura ținutele de zi în culori de primăvară. Pentru plimbarea prin parc luați și un pardesiu.",
      ["#BC4260", "#EF9580", "#708952", "#F4CDCE"],
    ],
    questions: [
      [
        "Unde ne vedem dacă plouă?",
        "După cununie mergem direct la pavilion. Putem face fotografii și înăuntru.",
      ],
      [
        "Trebuie să aducem flori?",
        "Avem lalele cât pentru toată grădina. Ne-ar bucura o fotografie cu voi pentru album.",
      ],
    ],
  }),
  orologiu: examples({
    story: [
      "La șapte, sub ceas",
      "Așa se încheiau mesajele noastre în primele luni. Uneori prindeam lumina de seară, alteori ne găsea deja întunericul în piață. La nuntă ne-am păstrat aceeași oră pentru primul dans.",
      "Alături de familii și de nașii noștri, Paula și Mihnea, vă așteptăm în centrul Brașovului.",
    ],
    countdown: "Până la primul dans",
    scheduleTitle: "De la amiază la miezul nopții",
    schedule: [
      ["15:00", "Cununia religioasă", "În biserica din centru"],
      ["16:30", "Fotografii sub ceas", "În fața Casei Sfatului"],
      ["17:30", "Primirea invitaților", "În salonul de la etaj"],
      ["19:00", "Primul dans", "Pe ringul de lângă ferestre"],
    ],
    places: [
      ["Biserica din centru", "Strada Mureșenilor, Brașov"],
      ["Casa Sfatului", "Piața Sfatului, Brașov"],
      ["Salonul cu Stele", "Piața Sfatului 12, Brașov"],
    ],
    rsvp: [
      "Ne vedem sub ceas?",
      "Spuneți-ne dacă veniți la ceremonie, la petrecere sau la amândouă. Lăsați-ne și numele însoțitorilor.",
    ],
    dress: [
      "Albastru de seară și aur",
      "O ținută elegantă, cu un detaliu auriu dacă vă place. La intrarea în salon avem garderobă.",
      ["#112851", "#415480", "#CEA75D", "#F8E7BD"],
    ],
    questions: [
      [
        "De unde intrăm în salon?",
        "Treceți pe sub arcadă și luați ascensorul din curtea interioară până la primul etaj.",
      ],
      [
        "Unde oprim mașina?",
        "Piața este pietonală. Puteți veni pe jos din parcarea de la Livada Poștei.",
      ],
    ],
  }),
  paunita: examples({
    story: [
      "Pana din camera bună",
      "De câte ori mergeam la bunici, Andrei proba clopul din camera bună. Acum i se potrivește. În dimineața nunții, bunica îi va prinde la el pana pe care a purtat-o și tatăl lui.",
      "Împreună cu părinții și cu nașii noștri, Ioana și Vasile, vă așteptăm pe Valea Someșului.",
    ],
    countdown: "Până începe jocul",
    scheduleTitle: "O sâmbătă în Țara Năsăudului",
    schedule: [
      ["12:30", "Gătitul mirelui", "În curtea bunicilor"],
      ["14:00", "Alaiul de nuntă", "De la casa miresei"],
      ["15:00", "Cununia religioasă", "La biserica din centru"],
      ["17:30", "Masa și jocul", "În grădina de pe Someș"],
    ],
    places: [
      ["Casa bunicilor", "Strada Grănicerilor 18, Năsăud"],
      ["Casa miresei", "Strada Horea 6, Năsăud"],
      ["Biserica din centru", "Piața Unirii, Năsăud"],
      ["Grădina Someșului", "Strada Someșului 12, Năsăud"],
    ],
    rsvp: [
      "Cine vine la joc?",
      "Spuneți-ne câte locuri păstrăm la masă și dacă vă trebuie transport din Bistrița.",
    ],
    dress: [
      "Smarald, albastru și roșu",
      "Veniți în port popular sau în haine de sărbătoare. Cine vrea să joace să-și aducă pantofi comozi.",
      ["#14524D", "#27588C", "#AE3534", "#ECCA88"],
    ],
    questions: [
      [
        "Putem veni direct la biserică?",
        "Cu drag. Ne întâlnim în fața bisericii la 14:45.",
      ],
      [
        "Când pleacă microbuzul din Bistrița?",
        "La 11:30, din parcarea gării. Vă rugăm să ne anunțați la confirmare.",
      ],
    ],
  }),
  glob: examples({
    story: [
      "Prima ninsoare",
      "În fiecare iarnă aducem acasă un glob de sticlă din locul în care am văzut prima zăpadă. În cel de anul acesta am pus două verighete și o crenguță de brad.",
      "Cu părinții și cu nașii noștri, Daria și Rareș, vă invităm să petrecem împreună în Poiana Brașov.",
    ],
    countdown: "Până se aprind felinarele",
    scheduleTitle: "Pe lumină și la gura sobei",
    schedule: [
      ["14:30", "Cununia religioasă", "În biserica de lemn"],
      ["15:45", "Fotografie între brazi", "La intrarea în cabană"],
      ["16:30", "Cidru cald", "În salonul cu șemineu"],
      ["18:00", "Cina de nuntă", "Sub acoperișul de sticlă"],
    ],
    places: [
      ["Biserica de lemn", "Strada Valea Lungă, Poiana Brașov"],
      ["Cabana cu Felinare", "Strada Poiana Soarelui 10, Poiana Brașov"],
    ],
    rsvp: [
      "Ne vedem la zăpadă?",
      "Scrieți-ne cine vine și pentru câte persoane rezervăm cazare în noaptea nunții.",
    ],
    dress: [
      "Argint și albastru de brumă",
      "Aduceți încălțăminte pentru zăpadă. Vă puteți schimba la cabană, înainte de cină.",
      ["#456079", "#A2B9CB", "#E0E6E7", "#64786C"],
    ],
    questions: [
      [
        "Cum ajungem de la biserică la cabană?",
        "La 15:30 plecăm împreună cu microbuzul de la biserică.",
      ],
      [
        "La ce oră putem lua camerele?",
        "De la ora 13:00. Lăsați bagajele la recepție dacă ajungeți mai devreme.",
      ],
    ],
  }),
  bufnita: examples({
    story: [
      "O lumină în copac",
      "Tatăl Sofiei a cusut o bufniță pentru buzunarul de la pătuț. În fiecare seară îi inventăm câte o întâmplare. În cea de azi aprinde felinarele și își așteaptă prietenii la masă.",
      "Noi, Ada și Tudor, împreună cu nașii Mara și Filip, vă așteptăm la Sighișoara.",
    ],
    countdown: "Până aprindem felinarele",
    scheduleTitle: "Din cetate spre pădure",
    schedule: [
      ["12:00", "Botezul Sofiei", "La biserica din oraș"],
      ["13:15", "Poze la stejar", "În grădina pensiunii"],
      ["14:00", "Prânzul în familie", "În salonul cu ferestre mari"],
      ["16:30", "Povești și tort", "La masa de lângă bibliotecă"],
    ],
    places: [
      ["Biserica din oraș", "Strada Andrei Șaguna, Sighișoara"],
      ["Pensiunea cu Stejari", "Strada Stejarului 7, Sighișoara"],
    ],
    rsvp: [
      "Cine vine la povești?",
      "Spuneți-ne câți veniți la prânz și vârstele copiilor, ca să le alegem cărțile potrivite.",
    ],
    dress: [
      "Prună și arămiu",
      "O vestă tricotată sau o eșarfă de toamnă se potrivesc la fotografiile din grădină.",
      ["#66405D", "#C07E3D", "#8A7040", "#F6DFB9"],
    ],
    questions: [
      [
        "Avem unde culca bebelușii?",
        "Da, sunt două camere pregătite la parter, pe partea dinspre pădure.",
      ],
      [
        "Putem aduce o carte pentru Sofia?",
        "Ne-ar bucura mult. Scrieți-i și câteva cuvinte pe prima pagină.",
      ],
    ],
  }),
  vidra: examples({
    story: [
      "Un nufăr în brațe",
      "În prima vară a lui Matei, mătușa lui i-a desenat o vidră care ține un nufăr la piept. Am pus desenul lângă masa de înfășat. Acolo am prins și primul lui zâmbet în fotografie.",
      "Noi, Raluca și Dan, cu nașii Ioana și Alex, vă poftim la botezul lui Matei la Murighiol.",
    ],
    countdown: "Până ne vedem pe mal",
    scheduleTitle: "O sâmbătă între nuferi",
    schedule: [
      ["11:00", "Slujba de botez", "La biserica din sat"],
      ["12:30", "Primirea invitaților", "În curtea cu sălcii"],
      ["13:00", "Prânz dobrogean", "Pe terasa acoperită"],
      ["16:00", "Tortul lui Matei", "În foișor"],
    ],
    places: [
      ["Biserica din sat", "Strada Bisericii, Murighiol"],
      ["Casa cu Sălcii", "Strada Portului 16, Murighiol, Tulcea"],
    ],
    rsvp: [
      "Veniți la masa de botez?",
      "Scrieți-ne câte persoane vin și câte porții cu pește sau fără pește pregătim.",
    ],
    dress: [
      "Albastru de apă și roz de nufăr",
      "Veniți în haine lejere de vară. Terasa e la umbră, iar pe mal facem o plimbare scurtă.",
      ["#2B7583", "#9ACABC", "#DB8F9F", "#F1D6A0"],
    ],
    questions: [
      [
        "Avem nevoie de barcă pentru a ajunge?",
        "Nu, puteți ajunge cu mașina până la pensiune. Avem parcare în curte.",
      ],
      [
        "Există scaune pentru cei mici?",
        "Da, spuneți-ne la confirmare câte scaune înalte să păstrăm.",
      ],
    ],
  }),
  nucuta: examples({
    story: [
      "O flotă pe pervaz",
      "În iarna în care îl așteptam pe David, bunicul a desfăcut nucile cu mare grijă. Din fiecare coajă întreagă a ieșit o barcă. Bunica le-a cusut pânze dintr-o cămașă veche de in.",
      "Noi, Alina și Mircea, împreună cu nașii Ilinca și Victor, vă așteptăm la botez în Apuseni.",
    ],
    countdown: "Până lansăm bărcuțele",
    scheduleTitle: "O zi la Arieșeni",
    schedule: [
      ["11:30", "Sfântul Botez", "În biserica de lemn"],
      ["13:00", "Fotografie de familie", "Pe podețul de la moară"],
      ["13:30", "Masa de botez", "În sala de lângă apă"],
      ["16:00", "Regata celor mici", "În albia de lemn din curte"],
    ],
    places: [
      ["Biserica de lemn", "Arieșeni, Alba"],
      ["Moara dintre Brazi", "Strada Principală 58, Arieșeni, Alba"],
    ],
    rsvp: [
      "Cine vine la moară?",
      "Spuneți-ne câte locuri rezervăm la masă și câte bărcuțe pregătim pentru cei mici.",
    ],
    dress: [
      "Verde de mușchi și nuc",
      "Purtați ceva comod pentru grădină. Seara, pe lângă apă, prinde bine o haină mai groasă.",
      ["#405635", "#795134", "#B3442D", "#EBD6A7"],
    ],
    questions: [
      [
        "Unde se joacă cei mici cu bărcuțele?",
        "În curte, într-o albie de lemn pregătită de bunic, alături de părinți.",
      ],
      [
        "Se poate rămâne peste noapte?",
        "Da, am păstrat câteva camere la moară. Scrieți-ne la confirmare dacă rămâneți.",
      ],
    ],
  }),
  magarus: examples({
    story: [
      "Un sat pe raft",
      "În casa de la țară, bunica păstrează o colecție de căsuțe de porțelan. Pentru Luca a pictat un măgăruș cu flori albastre pe spinare. L-am pus în mijlocul satului, chiar lângă fântână.",
      "Noi, Elena și Mihai, alături de nașii Corina și Liviu, vă poftim la botez în Baia de Fier.",
    ],
    countdown: "Până ne întâlnim în pridvor",
    scheduleTitle: "În grădina bunicilor",
    schedule: [
      ["11:00", "Botezul lui Luca", "La biserica din sat"],
      ["12:30", "Primirea în pridvor", "La casa bunicilor"],
      ["13:00", "Prânzul în grădină", "Sub nucul cel mare"],
      ["16:00", "Tort și limonadă", "La masa cu porțelanuri"],
    ],
    places: [
      ["Biserica din sat", "Strada Principală, Baia de Fier, Gorj"],
      ["Casa cu Pridvor", "Strada Livezii 12, Baia de Fier, Gorj"],
    ],
    rsvp: [
      "Câte locuri să pregătim?",
      "Lăsați-ne numele celor care vin și spuneți-ne dacă aveți nevoie de scaune sau meniuri pentru copii.",
    ],
    dress: [
      "Alb, cobalt și galben",
      "Alegeți o ținută de vară cu un detaliu albastru. În grădină vom sta pe iarbă, la umbră.",
      ["#23478D", "#F2C34D", "#DAE3EF", "#688551"],
    ],
    questions: [
      [
        "Unde parcăm?",
        "Pe terenul din dreapta casei, la poarta cu panglici albastre.",
      ],
      [
        "Ce facem dacă plouă?",
        "Mutăm masa în pridvorul închis. Copiii au loc de joacă în camera de lângă el.",
      ],
    ],
  }),
  morisca: examples({
    story: [
      "Vântul din balcon",
      "În balconul nostru din Eforie avem trei moriști. Maya o urmărește mereu pe cea portocalie. Pentru botez, sora ei a împăturit câte una pentru fiecare masă.",
      "Noi, Oana și Dragoș, împreună cu nașii Ana și Matei, vă așteptăm la prima petrecere a Mayei.",
    ],
    countdown: "Până se ridică briza",
    scheduleTitle: "O zi la Eforie Nord",
    schedule: [
      ["12:00", "Slujba de botez", "La biserica din stațiune"],
      ["13:30", "Un pahar de limonadă", "Pe terasa cu stegulețe"],
      ["14:00", "Prânzul", "În salonul de la parter"],
      ["17:00", "Fotografii pe plajă", "Lângă căsuțele colorate"],
    ],
    places: [
      ["Biserica din stațiune", "Bulevardul Republicii, Eforie Nord"],
      ["Terasa cu Moriști", "Aleea Belona 8, Eforie Nord"],
    ],
    rsvp: [
      "Vă vedem la mare?",
      "Scrieți-ne câți veniți la masă și dacă vă pregătim un loc pentru cărucior.",
    ],
    dress: [
      "Caisă, mentă și galben",
      "O ținută ușoară de vară și o pălărie pentru fotografii. Aduceți sandale pentru plimbarea pe nisip.",
      ["#E47951", "#85BEAC", "#E9BA4B", "#387688"],
    ],
    questions: [
      [
        "Cum intrăm cu căruciorul?",
        "Pe aleea dinspre terasă, pe lângă stegulețe, ajungeți direct în salonul de la parter.",
      ],
      [
        "Unde facem poze dacă bate vântul tare?",
        "Rămânem pe terasa închisă, lângă peretele cu moriști.",
      ],
    ],
  }),
} satisfies Record<Livret, ReturnType<typeof examples>>;
const motifs: Record<Livret, string> = {
  berlina: "mașină Dacia 1300 automobil drum castel Bran Transilvania",
  lalele: "flori buchet hârtie Pitești primăvară roz grădină",
  orologiu: "stele noapte Brașov Piața Sfatului ceas lună",
  paunita: "păun clop Năsăud Bistrița pană port popular alai Someș",
  glob: "zăpadă iarnă munte cabană Poiana Brașov verighete",
  bufnita: "pădure Sighișoara toamnă bufniță ghindă cărți fetiță",
  vidra: "Delta Dunării barcă Murighiol nufăr vidră băiat",
  nucuta: "bărcuță nucă Apuseni Arieșeni moară lemn broderie băiețel",
  magarus: "măgăruș Gorj Baia de Fier ceramică sat Oltenia băiețel",
  morisca: "mare plajă moriști litoral Eforie vară fetiță",
};
export function livretSearchTerms(id: string) {
  return isLivret(id)
    ? `livret românesc românească românești România ${motifs[id]}`
    : "";
}
