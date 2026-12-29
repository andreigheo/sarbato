import { examples } from "./programme";
export const poiana = {
  tramvai: {
    event: "wedding",
    name: "Tramvaiul din Iași",
    description: "Cununie în Moldova · Afiș retro în verde și roz",
    action: "Pornește tramvaiul",
    names: "Oana & Vlad",
    eyebrow: "Cununia noastră la Iași",
    button: "Vin la cununie",
    agenda: "Stațiile zilei",
    accent: "#10463F",
    background: "#12463F",
    surface: "#FFE8E6",
    text: "#1D3331",
    foil: "#863449",
  },
  clop: {
    event: "wedding",
    name: "Clop cu rozmarin",
    description: "Nuntă în Maramureș · Paie împletite și cusătură pe in",
    action: "Ridică clopul",
    names: "Ancuța & Ilie",
    eyebrow: "Nuntă la Bârsana",
    button: "Vin la joc",
    agenda: "De la poartă la joc",
    accent: "#872920",
    background: "#5D241B",
    surface: "#F7EBD1",
    text: "#30221A",
    foil: "#773228",
  },
  vioara: {
    event: "wedding",
    name: "Vioara din Reghin",
    description:
      "Nuntă în atelierul lutierului · Pictură în ulei la lumina lumânărilor",
    action: "Dă semnul de început",
    names: "Mara & Victor",
    eyebrow: "Vă invităm la nunta noastră",
    button: "Vin la nuntă",
    agenda: "Programul serii",
    accent: "#FFDA94",
    background: "#32160F",
    surface: "#2A140F",
    text: "#FFF2DE",
    foil: "#FBD397",
  },
  rasarit: {
    event: "wedding",
    name: "Soare în Bărăgan",
    description: "Nuntă la hambar · Xilogravură cu floarea-soarelui",
    action: "Întoarce floarea spre soare",
    names: "Lia & Matei",
    eyebrow: "Nunta noastră la câmpie",
    button: "Vin la hambar",
    agenda: "Orele întâlnirii",
    accent: "#18472E",
    background: "#133C2B",
    surface: "#FFF1CE",
    text: "#23311C",
    foil: "#7F3617",
  },
  floaredecolt: {
    event: "wedding",
    name: "Floare-de-colț",
    description: "Cununie la Zărnești · Broșă de argint și gravură alpină",
    action: "Descoperă creasta",
    names: "Eva & Silviu",
    eyebrow: "Cununie la poalele Pietrei Craiului",
    button: "Vin la munte",
    agenda: "Ziua noastră",
    accent: "#313639",
    background: "#27292A",
    surface: "#ECECE7",
    text: "#202528",
    foil: "#684C25",
  },
  ratusca: {
    event: "baptism",
    name: "Rățușca din Deltă",
    description: "Botez la Crișan · Guașă cu nuferi și stuf",
    action: "Pornește pe canal",
    names: "Luca",
    eyebrow: "Botezul băiețelului nostru",
    button: "Vin în Deltă",
    agenda: "Drumul pe apă",
    accent: "#124955",
    background: "#114455",
    surface: "#E1F4F4",
    text: "#16363B",
    foil: "#80501C",
  },
  papadie: {
    event: "baptism",
    name: "Puf de păpădie",
    description: "Botez la Câmpulung · Fotografie de aproape în lumină de vară",
    action: "Suflă în păpădie",
    names: "Sânziana",
    eyebrow: "Prima sărbătoare a Sânzianei",
    button: "Vin să o cunosc",
    agenda: "Ziua Sânzianei",
    accent: "#35492D",
    background: "#314329",
    surface: "#FFFAE9",
    text: "#303622",
    foil: "#654265",
  },
  delfin: {
    event: "baptism",
    name: "Delfinul de la Cazino",
    description: "Botez la Constanța · Valuri din hârtie în relief",
    action: "Urmărește delfinul",
    names: "Tudor",
    eyebrow: "Vă invităm la botezul lui Tudor",
    button: "Vin pe faleză",
    agenda: "Programul de pe mal",
    accent: "#A7EEE8",
    background: "#092E4B",
    surface: "#0B2C4E",
    text: "#F2FBFF",
    foil: "#FFB89C",
  },
  melc: {
    event: "baptism",
    name: "Melcul cu margaretă",
    description: "Botez la Vălenii de Munte · Pădure în miniatură din lut",
    action: "Urmează melcul",
    names: "Mia",
    eyebrow: "Botezul fetiței noastre",
    button: "Vin la botez",
    agenda: "În pas de melc",
    accent: "#5B3716",
    background: "#6C371E",
    surface: "#FFE4C8",
    text: "#432B1A",
    foil: "#1C5142",
  },
  puisor: {
    event: "baptism",
    name: "Puiul din oul încondeiat",
    description: "Botez în Bucovina · Aplicații textile cu motive de pe ouă",
    action: "Ridică coaja",
    names: "Ilinca",
    eyebrow: "Botezul micuței noastre",
    button: "Vin la botez",
    agenda: "Sărbătoarea Ilincăi",
    accent: "#81242C",
    background: "#601E27",
    surface: "#FAF0D8",
    text: "#35241C",
    foil: "#683D15",
  },
} as const;
export type Poiana = keyof typeof poiana;
export function isPoiana(id: string): id is Poiana {
  return Object.hasOwn(poiana, id);
}
export const poianaDates = {
  tramvai: {
    date: "22 mai 2027",
    iso: "2027-05-22",
    deadline: "22 aprilie 2027",
  },
  clop: {
    date: "21 august 2027",
    iso: "2027-08-21",
    deadline: "21 iulie 2027",
  },
  vioara: {
    date: "2 octombrie 2027",
    iso: "2027-10-02",
    deadline: "2 septembrie 2027",
  },
  rasarit: {
    date: "24 iulie 2027",
    iso: "2027-07-24",
    deadline: "24 iunie 2027",
  },
  floaredecolt: {
    date: "18 septembrie 2027",
    iso: "2027-09-18",
    deadline: "18 august 2027",
  },
  ratusca: { date: "5 iunie 2027", iso: "2027-06-05", deadline: "15 mai 2027" },
  papadie: { date: "29 mai 2027", iso: "2027-05-29", deadline: "15 mai 2027" },
  delfin: {
    date: "3 iulie 2027",
    iso: "2027-07-03",
    deadline: "19 iunie 2027",
  },
  melc: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "28 august 2027",
  },
  puisor: { date: "15 mai 2027", iso: "2027-05-15", deadline: "1 mai 2027" },
} satisfies Record<Poiana, { date: string; iso: string; deadline: string }>;
export const poianaCopy = {
  tramvai: examples({
    story: [
      "Două stații în plus",
      "Într-o joi, după cursuri, am trecut amândoi de stația la care trebuia să coborâm. Ne plăcea prea mult conversația. Am ajuns la Palat și am luat-o înapoi pe jos.",
      "Vă invităm la cununia noastră civilă, alături de martorii noștri, Raluca și Dan.",
    ],
    countdown: "Până ne vedem la Palat",
    scheduleTitle: "Sâmbătă în Iași",
    schedule: [
      ["14:00", "Cununia civilă", "La Starea Civilă"],
      ["15:15", "Poza de grup", "Pe esplanada Palatului"],
      ["16:00", "Gustări pe terasă", "În grădina restaurantului"],
      ["18:00", "Cina și dansul", "În salonul de la parter"],
    ],
    places: [
      ["Starea Civilă", "Strada Vasile Alecsandri 8, Iași"],
      ["Palatul Culturii", "Piața Ștefan cel Mare și Sfânt 1, Iași"],
      ["Salonul Verde", "Strada Palat 12, Iași"],
    ],
    rsvp: [
      "Cine vine cu noi?",
      "Lăsați-ne numele celor care vin la cină și spuneți-ne dacă aveți nevoie de un scaun pentru copil.",
    ],
    dress: [
      "Verde de tramvai și roz pal",
      "O ținută de zi și pantofi comozi pentru plimbarea de după cununie. Schimbăm strada cu ringul de dans la lăsarea serii.",
      ["#16594D", "#D17A84", "#F0BEB6", "#EAD9AA"],
    ],
    questions: [
      [
        "Mergem împreună de la cununie la Palat?",
        "Da, plecăm pe jos la 14:40. Dacă veniți direct la fotografii, ne găsiți în dreptul intrării principale.",
      ],
      [
        "Unde facem pozele dacă plouă?",
        "În salonul restaurantului, lângă ferestrele dinspre grădină.",
      ],
    ],
  }),
  clop: examples({
    story: [
      "În dimineața nunții",
      "În ziua nunții lui, bunicul și-a prins la clop o crenguță din rozmarinul bunicii. Anul trecut ne-a dat un fir pentru grădina noastră. Sâmbătă îl purtăm amândoi.",
      "Cu părinții aproape și cu nașii noștri, Ileana și Petre, vă poftim la nunta noastră în Maramureș.",
    ],
    countdown: "Până ne strângem la poartă",
    scheduleTitle: "În sat, la Bârsana",
    schedule: [
      ["13:00", "Primirea oaspeților", "În curtea miresei"],
      ["15:00", "Cununia religioasă", "La biserica din sat"],
      ["16:30", "Fotografii în livadă", "Lângă poarta sculptată"],
      ["18:00", "Masa și jocul", "În șura mare"],
    ],
    places: [
      ["Casa miresei", "Strada Principală 82, Bârsana"],
      ["Biserica din sat", "Strada Bisericii, Bârsana"],
      ["Șura dintre Meri", "Strada Principală 126, Bârsana"],
    ],
    rsvp: [
      "Veniți la nuntă?",
      "Scrieți-ne câte locuri păstrăm la masă și dacă vă căutăm gazdă în sat.",
    ],
    dress: [
      "In, roșu și negru",
      "Puteți veni în port popular sau în haine de sărbătoare. Aduceți încălțăminte bună de joc.",
      ["#A42B21", "#2D2721", "#E5CA98", "#68714A"],
    ],
    questions: [
      [
        "Pornim împreună spre biserică?",
        "Da, plecăm din curte la 14:30, cu ceterașii în frunte.",
      ],
      [
        "Putem lăsa bagajele înainte de nuntă?",
        "Da, gazdele vă primesc de la ora 11. Vă trimitem adresa după confirmare.",
      ],
    ],
  }),
  vioara: examples({
    story: [
      "Pe bancul de lucru",
      "Tatăl Marei ne-a făcut o cutiuță pentru verighete dintr-o bucată de arțar rămasă în atelier. Din cealaltă jumătate a ieșit spatele viorii la care va cânta fratele ei la nuntă.",
      "Împreună cu părinții și cu nașii noștri, Ana și Paul, vă așteptăm la Reghin.",
    ],
    countdown: "Până la primul acord",
    scheduleTitle: "O seară la Reghin",
    schedule: [
      ["15:30", "Cununia religioasă", "La biserica din centru"],
      ["17:00", "Un pahar de bun venit", "În curtea atelierului"],
      ["18:00", "Recital în familie", "Lângă ferestrele mari"],
      ["19:00", "Cina de nuntă", "În sala cu viori"],
    ],
    places: [
      ["Biserica din centru", "Piața Petru Maior, Reghin"],
      ["Atelierul de Arțar", "Strada Viorilor 6, Reghin"],
    ],
    rsvp: [
      "Ne sunteți alături?",
      "Spuneți-ne câți veniți la cină și dacă vă pregătim un meniu fără carne.",
    ],
    dress: [
      "Chihlimbar și mahon",
      "Vă propunem o ținută de seară, în tonuri calde. La intrarea în atelier avem garderobă.",
      ["#9A512A", "#E0AA64", "#6B2823", "#EAD4B3"],
    ],
    questions: [
      [
        "Putem veni direct la recital?",
        "Da, vă rugăm să ajungeți cu un sfert de oră înainte, până la 17:45.",
      ],
      [
        "Aveți transport spre Târgu Mureș?",
        "Da, după petrecere avem un microbuz la ora 01:00. Rezervați locuri la confirmare.",
      ],
    ],
  }),
  rasarit: examples({
    story: [
      "Pe drumul dintre lanuri",
      "În drum spre bunici opream mereu la același cot al șoselei, pentru o fotografie în lan. Anul acesta, în loc de un trepied, aducem o masă lungă și scaune pentru voi toți.",
      "Alături de părinți și de nașii noștri, Dora și Mihnea, vă așteptăm la nunta noastră în Bărăgan.",
    ],
    countdown: "Până ne prinde apusul",
    scheduleTitle: "Sub cerul de iulie",
    schedule: [
      ["16:00", "Cununia religioasă", "În biserica din comună"],
      ["17:30", "Răcoritoare la umbră", "Sub nucii din curte"],
      ["19:00", "Cina de nuntă", "În hambar"],
      ["20:30", "Fotografii la apus", "Pe aleea de lângă lan"],
    ],
    places: [
      ["Biserica din comună", "Strada Principală, Perieți, Ialomița"],
      ["Hambarul Galben", "Drumul Fermei 8, Perieți, Ialomița"],
    ],
    rsvp: [
      "Câte locuri păstrăm?",
      "Scrieți-ne cine vine și dacă aveți nevoie de transport din Slobozia.",
    ],
    dress: [
      "Galben, verde și lut ars",
      "Inul și bumbacul sunt numai bune pentru seara de vară. În curte e iarbă, alegeți încălțăminte cu talpă lată.",
      ["#E3AA24", "#305A37", "#C86338", "#E9D4A8"],
    ],
    questions: [
      [
        "De unde pleacă microbuzul?",
        "La 15:15, din fața gării din Slobozia. La întoarcere avem curse la miezul nopții și la ora două.",
      ],
      [
        "Unde stăm dacă plouă?",
        "Hambarul este acoperit. Mutăm și mesele de afară înăuntru.",
      ],
    ],
  }),
  floaredecolt: examples({
    story: [
      "Un munte cât o palmă",
      "Prima dată am văzut creasta din tren. Silviu a desenat-o pe spatele biletului, iar eu am păstrat biletul. Acum avem linia muntelui gravată pe interiorul verighetelor.",
      "Vă invităm la cununia noastră civilă, împreună cu martorii noștri, Ioana și Alex.",
    ],
    countdown: "Până ne întâlnim la munte",
    scheduleTitle: "Între oraș și creastă",
    schedule: [
      ["12:00", "Cununia civilă", "La primărie"],
      ["13:00", "Plecarea la cabană", "Din piața centrală"],
      ["14:00", "Prânzul în familie", "În salonul cu șemineu"],
      ["16:30", "Portrete cu muntele", "Pe terasa cabanei"],
    ],
    places: [
      ["Primăria", "Strada Mitropolit Ion Mețianu 1, Zărnești"],
      ["Cabana cu Mesteceni", "Strada Râului 44, Zărnești"],
    ],
    rsvp: [
      "Cine vine la cabană?",
      "Spuneți-ne câte locuri păstrăm la prânz și dacă rămâneți peste noapte.",
    ],
    dress: [
      "Argint și piatră",
      "Ținute de zi în culori neutre. Luați un pulover pentru fotografiile de pe terasă.",
      ["#505959", "#A7AAA5", "#DDDCD5", "#B09059"],
    ],
    questions: [
      [
        "Trebuie să urcăm pe jos?",
        "Nu, microbuzul oprește chiar la intrarea în cabană. Plecăm la ora 13 din piață.",
      ],
      [
        "Pot veni și copiii?",
        "Cu drag. Spuneți-ne vârstele lor ca să pregătim porțiile potrivite.",
      ],
    ],
  }),
  ratusca: examples({
    story: [
      "La capătul pontonului",
      "Prima jucărie care a făcut drumul până la bunici a fost o rățușcă galbenă. Bunicul i-a făcut o bărcuță din lemn. De atunci, Luca urmărește din brațele noastre fiecare tură pe apă.",
      "Noi, Irina și Dinu, împreună cu nașii Alina și Șerban, vă invităm la botezul lui Luca la Crișan.",
    ],
    countdown: "Până ne vedem pe mal",
    scheduleTitle: "Sâmbătă în Deltă",
    schedule: [
      ["09:30", "Plecarea din Tulcea", "De la pontonul pensiunii"],
      ["12:00", "Botezul lui Luca", "La biserica din Crișan"],
      ["13:30", "Prânzul pe mal", "Pe terasa acoperită"],
      ["16:00", "Tort și fotografii", "În grădină"],
    ],
    places: [
      ["Pontonul de plecare", "Faleza Ivan Patzaichin, Tulcea"],
      ["Biserica din sat", "Strada Principală, Crișan"],
      ["Pensiunea cu Nuferi", "Strada Principală 45, Crișan, Tulcea"],
    ],
    rsvp: [
      "Veniți cu noi pe apă?",
      "Lăsați-ne numele celor care vin și câte locuri rezervăm în barca din Tulcea.",
    ],
    dress: [
      "Galben și albastru de apă",
      "Alegeți haine ușoare și pantofi comozi. Luați o jachetă pentru întoarcerea pe apă.",
      ["#F2C149", "#428195", "#99C7C4", "#EAE3B5"],
    ],
    questions: [
      [
        "La ce oră ne întoarcem în Tulcea?",
        "Barca pleacă de la pensiune la 17:30. Cine rămâne peste noapte poate pleca duminică.",
      ],
      [
        "Există și meniu fără pește?",
        "Da, scrieți-ne la confirmare câte porții să pregătim.",
      ],
    ],
  }),
  papadie: examples({
    story: [
      "O sută de umbreluțe",
      "La prima plimbare în trei, o sămânță de păpădie s-a oprit pe păturica Sânzianei. Am pus-o între paginile albumului, acolo unde bunica scrie câte un rând după fiecare vizită.",
      "Noi, Elena și Mihai, alături de nașii Daria și Paul, vă așteptăm la botez în Muscel.",
    ],
    countdown: "Până înflorește grădina",
    scheduleTitle: "Din oraș în livadă",
    schedule: [
      ["11:00", "Slujba de botez", "La biserica din centru"],
      ["12:30", "Fotografii de familie", "La umbra merilor"],
      ["13:00", "Masa de botez", "În pavilion"],
      ["16:00", "Tortul Sânzianei", "Pe terasa din grădină"],
    ],
    places: [
      ["Biserica din centru", "Strada Negru Vodă, Câmpulung, Argeș"],
      ["Livada de Sus", "Strada Valea Româneștilor 16, Câmpulung, Argeș"],
    ],
    rsvp: [
      "Ne vedem în livadă?",
      "Scrieți-ne cine vine și de câte meniuri pentru copii este nevoie.",
    ],
    dress: [
      "Salvie și liliachiu",
      "Ne plac ținutele lejere, în culorile florilor de câmp. De la pavilion la meri mergem pe iarbă.",
      ["#63784D", "#B399BB", "#EAD5A0", "#F1EADA"],
    ],
    questions: [
      [
        "Putem veni cu căruciorul?",
        "Da, aleea pietruită din dreapta duce până la pavilion.",
      ],
      [
        "Unde pot dormi cei mici?",
        "Avem o cameră cu pătuțuri în casa din spatele pavilionului.",
      ],
    ],
  }),
  delfin: examples({
    story: [
      "Prima dimineață la mare",
      "În ziua în care l-am dus pe Tudor pe faleză, un domn de lângă noi a strigat „Delfini!”. Noi am văzut două spinări lucioase. Tudor a dormit până acasă.",
      "Noi, Carla și Andrei, împreună cu nașii Ruxandra și Matei, vă așteptăm la Constanța.",
    ],
    countdown: "Până ajungem pe faleză",
    scheduleTitle: "O zi cu miros de mare",
    schedule: [
      ["12:00", "Sfântul Botez", "La biserica din Peninsulă"],
      ["13:15", "Fotografii pe faleză", "În dreptul Cazinoului"],
      ["14:00", "Prânzul în familie", "În salonul cu vedere la mare"],
      ["17:00", "Tortul lui Tudor", "La masa cu delfini"],
    ],
    places: [
      ["Biserica din Peninsulă", "Strada Arhiepiscopiei, Constanța"],
      ["Cazinoul din Constanța", "Bulevardul Regina Elisabeta, Constanța"],
      ["Salonul Marin", "Strada Remus Opreanu 8, Constanța"],
    ],
    rsvp: [
      "Cine vine la malul mării?",
      "Spuneți-ne dacă veniți la biserică, la prânz sau la amândouă. Menționați eventualele alergii alimentare.",
    ],
    dress: [
      "Turcoaz, bleumarin și coral",
      "O cămașă de in sau o rochie de vară se potrivesc pe malul mării. Aduceți o pălărie pentru plimbare.",
      ["#164B6C", "#31B8BA", "#E67B64", "#F4ECD9"],
    ],
    questions: [
      [
        "Intrăm în Cazino pentru fotografii?",
        "Ne întâlnim afară, pe faleză. Dacă bate vântul tare, mergem direct la restaurant.",
      ],
      [
        "Unde lăsăm căruciorul?",
        "Personalul vă arată locul rezervat la intrarea în salon.",
      ],
    ],
  }),
  melc: examples({
    story: [
      "O căsuță în palmă",
      "În fiecare duminică, fratele Miei mai pune câte ceva lângă căsuța de lut făcută cu bunicul. Întâi o scară, apoi trei ghivece. Azi a adus și un melc cu o floare pe cochilie.",
      "Noi, Ioana și Radu, alături de nașii Maria și Vlad, vă poftim la botezul Miei.",
    ],
    countdown: "Până se umple grădina",
    scheduleTitle: "Sâmbătă la Văleni",
    schedule: [
      ["11:30", "Botezul Miei", "În biserica de pe deal"],
      ["13:00", "Masa de familie", "La terasa din grădină"],
      ["15:30", "Atelier de modelaj", "La masa celor mici"],
      ["16:30", "Tortul cu ciupercuțe", "În foișor"],
    ],
    places: [
      ["Biserica de pe deal", "Strada Bisericii, Vălenii de Munte"],
      ["Grădina cu Mesteceni", "Strada Brazilor 12, Vălenii de Munte"],
    ],
    rsvp: [
      "Veniți la Mia?",
      "Scrieți-ne câte persoane vin și câți copii ar vrea să modeleze figurine cu noi.",
    ],
    dress: [
      "Mentă și caisă",
      "Veniți în culori calde și haine comode. Copiii primesc șorțulețe pentru atelier.",
      ["#70A18A", "#EDA66F", "#C54B36", "#F6D79A"],
    ],
    questions: [
      [
        "Trebuie să aducem ceva la atelier?",
        "Pregătim noi lutul, formele și cutiuțele pentru figurine.",
      ],
      [
        "Unde ne strângem dacă plouă?",
        "În sala de lângă terasă. Atelierul și masa se pot ține și înăuntru.",
      ],
    ],
  }),
  puisor: examples({
    story: [
      "Primăvara Ilincăi",
      "Bunica a cusut pentru Ilinca un pui galben și două jumătăți de ou. Pe coajă a pus aceleași steluțe pe care le desenează cu ceară în fiecare primăvară. Jucăria vine și ea la botez.",
      "Noi, Anca și Ștefan, împreună cu nașii Lidia și Filip, vă așteptăm la Sucevița.",
    ],
    countdown: "Până ne întâlnim în Bucovina",
    scheduleTitle: "O zi la Sucevița",
    schedule: [
      ["10:30", "Sfântul Botez", "În biserica din sat"],
      ["12:00", "Fotografia de familie", "În curtea pensiunii"],
      ["12:30", "Prânz bucovinean", "În sala cu ștergare"],
      ["15:30", "Tortul Ilincăi", "Pe prispă"],
    ],
    places: [
      ["Biserica din sat", "Strada Principală, Sucevița"],
      ["Pensiunea cu Ștergare", "Strada Bercheza 14, Sucevița"],
    ],
    rsvp: [
      "Ne sunteți alături?",
      "Lăsați-ne numele celor care vin și spuneți-ne dacă aveți nevoie de cazare vineri seara.",
    ],
    dress: [
      "Roșu de ou încondeiat",
      "Vă poftim în haine de sărbătoare. Cine are o ie sau o cămașă cusută o poate purta cu drag.",
      ["#9A2531", "#E3A52E", "#332C27", "#F0E2C2"],
    ],
    questions: [
      [
        "La ce oră ne întâlnim la biserică?",
        "Ne vedem în curte la 10:15, cu un sfert de oră înainte de slujbă.",
      ],
      [
        "Unde pot schimba bebelușul?",
        "Am rezervat camera de la parter, chiar lângă sala de mese.",
      ],
    ],
  }),
} satisfies Record<Poiana, ReturnType<typeof examples>>;
const motifs: Record<Poiana, string> = {
  tramvai: "Palatul Culturii Iași oraș călătorie tramvai vintage primăvară",
  clop: "pălărie nuntă populară poartă Bârsana ceterași ie",
  vioara: "muzică vioară lutier instrument lemn arțar Transilvania",
  rasarit: "hambar floarea soarelui lan vară rustic galben",
  floaredecolt: "floare de colț munte Piatra Craiului Zărnești argint gravură",
  ratusca: "rață rățușcă Crișan Delta Dunării barcă băiețel",
  papadie: "flori de câmp Muscel păpădie fetiță primăvară verde",
  delfin: "mare marin valuri plajă litoral Marea Neagră băiat",
  melc: "ciupercă miniatură melc pădure jucării fetiță",
  puisor: "Paște pui ou Sucevița broderie primăvară fetiță",
};
export function poianaSearchTerms(id: string) {
  return isPoiana(id)
    ? `poienile românești românesc românească România ${motifs[id]}`
    : "";
}
