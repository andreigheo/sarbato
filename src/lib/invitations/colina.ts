import { examples } from "./programme";
export const colina = {
  inima: {
    event: "wedding",
    name: "Inimă săsească",
    description: "Nuntă la Sibiu · Lemn albastru cu lalele pictate",
    action: "Deschide dulapul",
    names: "Clara & Radu",
    eyebrow: "Nunta noastră la Sibiu",
    button: "Vin la nuntă",
    agenda: "Prin Piața Mică",
    accent: "#153F71",
    background: "#102E5C",
    surface: "#FAECD4",
    text: "#262C41",
    foil: "#962B22",
  },
  gramofon: {
    event: "wedding",
    name: "Vals în Piața Unirii",
    description: "Nuntă în Timișoara · Gramofon de alamă pe catifea prună",
    action: "Pornește gramofonul",
    names: "Daria & Filip",
    eyebrow: "Vă invităm la primul nostru dans",
    button: "Vin la vals",
    agenda: "Programul de seară",
    accent: "#FFDA9D",
    background: "#2D102A",
    surface: "#2C1029",
    text: "#FFF5E9",
    foil: "#FFD99B",
  },
  ascensor: {
    event: "wedding",
    name: "Ultimul etaj",
    description: "Cununie în București · Ascensor Art Deco și orașul luminat",
    action: "Urcă pe terasă",
    names: "Ada & Vlad",
    eyebrow: "Cununie pe Calea Victoriei",
    button: "Vin pe terasă",
    agenda: "Orele serii",
    accent: "#22201C",
    background: "#191819",
    surface: "#FFF8E8",
    text: "#231F19",
    foil: "#75511F",
  },
  hortensii: {
    event: "wedding",
    name: "Hortensii de cerneală",
    description: "Nuntă la Cluj · Cianotipie botanică în alb și indigo",
    action: "Lasă lumina să intre",
    names: "Emilia & Dan",
    eyebrow: "Nunta noastră în grădină",
    button: "Vin în grădină",
    agenda: "Drumul spre seră",
    accent: "#F6FCFF",
    background: "#0C2B59",
    surface: "#0F3064",
    text: "#F2FBFF",
    foil: "#C7E9FF",
  },
  telecabina: {
    event: "wedding",
    name: "Sus la Bâlea",
    description: "Cununie în Făgăraș · Afiș de călătorie cu telecabină roșie",
    action: "Urcă la lac",
    names: "Ioana & Alex",
    eyebrow: "Ne spunem „da” la munte",
    button: "Vin la munte",
    agenda: "Planul zilei",
    accent: "#164856",
    background: "#123B48",
    surface: "#FFF0CE",
    text: "#142F37",
    foil: "#8D2E20",
  },
  cocosel: {
    event: "baptism",
    name: "Cocoșelul de Horezu",
    description: "Botez în Oltenia · Ceramică smălțuită și crăițe",
    action: "Rotește farfuria",
    names: "Toma",
    eyebrow: "Botezul băiețelului nostru",
    button: "Vin la botez",
    agenda: "Ziua lui Toma",
    accent: "#732D18",
    background: "#692B1A",
    surface: "#F9E5BB",
    text: "#3D2113",
    foil: "#174838",
  },
  lebada: {
    event: "baptism",
    name: "Lebăda din Cișmigiu",
    description: "Botez în București · Acuarelă roz cu foiță de aur",
    action: "Urmează lebăda",
    names: "Natalia",
    eyebrow: "Vă invităm la botezul Nataliei",
    button: "Vin să o cunosc",
    agenda: "Plimbarea prin parc",
    accent: "#793550",
    background: "#6B344C",
    surface: "#FFE9E5",
    text: "#452434",
    foil: "#6F4620",
  },
  motan: {
    event: "baptism",
    name: "Motanul cu ghem roșu",
    description: "Botez în Breb · Sat maramureșean modelat din lână",
    action: "Dă drumul ghemului",
    names: "Petru",
    eyebrow: "Botezul lui Petru",
    button: "Vin la Breb",
    agenda: "Rânduiala zilei",
    accent: "#10463F",
    background: "#0E3B37",
    surface: "#EAF2DB",
    text: "#16322E",
    foil: "#8E3022",
  },
  titirez: {
    event: "baptism",
    name: "Titirezul din Brașov",
    description: "Botez în Piața Sfatului · Oraș din cuburi de lemn",
    action: "Învârte titirezul",
    names: "Andrei",
    eyebrow: "Vă invităm la botezul lui Andrei",
    button: "Vin la petrecere",
    agenda: "Mersul trenulețului",
    accent: "#143852",
    background: "#1A3646",
    surface: "#FFEAB0",
    text: "#142D41",
    foil: "#822919",
  },
  aerostat: {
    event: "baptism",
    name: "Cu balonul peste Bucovina",
    description: "Botez la Gura Humorului · Peisaj din hârtie decupată",
    action: "Ridică balonul",
    names: "Sofia",
    eyebrow: "Botezul fetiței noastre",
    button: "Vin la botez",
    agenda: "Ziua Sofiei",
    accent: "#215444",
    background: "#204D48",
    surface: "#D8F1EB",
    text: "#153B35",
    foil: "#80382A",
  },
} as const;
export type Colina = keyof typeof colina;
export function isColina(id: string): id is Colina {
  return Object.hasOwn(colina, id);
}
export const colinaDates = {
  inima: {
    date: "29 mai 2027",
    iso: "2027-05-29",
    deadline: "29 aprilie 2027",
  },
  gramofon: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "11 august 2027",
  },
  ascensor: {
    date: "9 octombrie 2027",
    iso: "2027-10-09",
    deadline: "9 septembrie 2027",
  },
  hortensii: {
    date: "17 iulie 2027",
    iso: "2027-07-17",
    deadline: "17 iunie 2027",
  },
  telecabina: {
    date: "4 septembrie 2027",
    iso: "2027-09-04",
    deadline: "4 august 2027",
  },
  cocosel: {
    date: "10 iulie 2027",
    iso: "2027-07-10",
    deadline: "26 iunie 2027",
  },
  lebada: { date: "5 iunie 2027", iso: "2027-06-05", deadline: "22 mai 2027" },
  motan: {
    date: "25 septembrie 2027",
    iso: "2027-09-25",
    deadline: "11 septembrie 2027",
  },
  titirez: {
    date: "16 octombrie 2027",
    iso: "2027-10-16",
    deadline: "2 octombrie 2027",
  },
  aerostat: {
    date: "28 august 2027",
    iso: "2027-08-28",
    deadline: "14 august 2027",
  },
} satisfies Record<Colina, { date: string; iso: string; deadline: string }>;
export const colinaCopy = {
  inima: examples({
    story: [
      "În sertarul de sus",
      "Într-un dulap albastru din casa bunicii ținem bilete de tren, scrisori și cheia primei garsoniere. Am lăsat un loc liber și pentru fotografia noastră de nuntă.",
      "Cu părinții și cu nașii noștri, Oana și Cătălin, vă așteptăm în inima Sibiului.",
    ],
    countdown: "Până la fotografia de familie",
    scheduleTitle: "Din piață la petrecere",
    schedule: [
      ["14:30", "Cununia civilă", "În Piața Mare"],
      ["15:15", "Fotografie de familie", "La Podul Minciunilor"],
      ["16:00", "Lichiu și socată", "În curtea cu arcade"],
      ["18:00", "Cina și dansul", "În sala cu grinzi"],
    ],
    places: [
      ["Casa căsătoriilor", "Piața Mare 2, Sibiu"],
      ["Podul Minciunilor", "Piața Mică, Sibiu"],
      ["Casa Lalelelor", "Strada Turnului 12, Sibiu"],
    ],
    rsvp: [
      "Cine vine la Sibiu?",
      "Scrieți-ne câți veniți la cină și dacă păstrăm locuri pentru copii.",
    ],
    dress: [
      "Albastru și roșu de lalea",
      "O broderie pe manșetă sau o floare la rever se potrivesc de minune. Vom merge puțin pe piatră cubică.",
      ["#214F8B", "#A43029", "#E4B35B", "#567051"],
    ],
    questions: [
      [
        "Putem veni direct la petrecere?",
        "Da, după ora 16 ne găsiți în curte, la Casa Lalelelor.",
      ],
      [
        "Unde parcăm?",
        "Lăsați mașina în parcarea de la Sala Thalia și faceți o scurtă plimbare până în piață.",
      ],
    ],
  }),
  gramofon: examples({
    story: [
      "Trei pași prin sufragerie",
      "Bunicul ne-a învățat să dansăm mutând masa lângă perete și numărând tare până la trei. În seara nunții, după primul tur de ring, îl invităm să ne arate cum se face.",
      "Alături de părinți și de nașii noștri, Sonia și Matei, vă poftim la dans în Timișoara.",
    ],
    countdown: "Până începe valsul",
    scheduleTitle: "O seară în Banat",
    schedule: [
      ["16:00", "Cununia religioasă", "În biserica din piață"],
      ["17:15", "Aperitivul", "Pe terasa din colț"],
      ["19:00", "Primul dans", "În salonul mare"],
      ["22:30", "Tortul și dedicațiile", "La masa cu gramofon"],
    ],
    places: [
      ["Biserica din piață", "Piața Unirii, Timișoara"],
      ["Salonul cu Oglinzi", "Strada Mercy 6, Timișoara"],
    ],
    rsvp: [
      "Vă păstrăm loc la masă?",
      "Lăsați-ne numele celor care vin și titlul unei melodii care vă scoate la dans.",
    ],
    dress: [
      "Prună și șampanie",
      "Ținută de seară, cu un detaliu auriu dacă vă place. Alegeți pantofi cu care ați dansa până dimineață.",
      ["#592344", "#9E5168", "#C89C63", "#F2DEC1"],
    ],
    questions: [
      [
        "Unde lăsăm dedicațiile?",
        "Le puteți scrie la confirmare sau pe cartonașele de lângă gramofon.",
      ],
      [
        "Există o intrare fără trepte?",
        "Da, intrați prin curtea interioară de pe strada Mercy.",
      ],
    ],
  }),
  ascensor: examples({
    story: [
      "Bucureștiul de sus",
      "La a doua întâlnire am urcat pe o terasă și am încercat să găsim, printre acoperișuri, strada fiecăruia. Acum avem o singură adresă și două locuri preferate la aceeași masă.",
      "Vă invităm la cununia civilă, alături de martorii noștri, Mara și Teo.",
    ],
    countdown: "Până la apus",
    scheduleTitle: "De la parter la ultimul etaj",
    schedule: [
      ["16:00", "Cununia civilă", "În sala de la parter"],
      ["17:00", "Fotografii pe bulevard", "La intrarea principală"],
      ["18:15", "Un pahar la apus", "Pe terasa de la etajul opt"],
      ["19:30", "Cina", "În salonul panoramic"],
    ],
    places: [
      ["Sala de ceremonii", "Calea Victoriei 98, București"],
      ["Terasa Opt", "Calea Victoriei 54, București"],
    ],
    rsvp: [
      "Ne vedem sus?",
      "Spuneți-ne dacă veniți la ceremonie, la cină sau la amândouă. Putem pregăti și un meniu vegan.",
    ],
    dress: [
      "Negru, fildeș și aur",
      "Vă propunem o ținută de cocktail. Luați și un sacou pentru fotografiile în aer liber.",
      ["#212121", "#BE9754", "#E8D9BC", "#7D796F"],
    ],
    questions: [
      [
        "Cum ajungem pe terasă?",
        "Din hol, luați ascensorul din dreapta până la etajul opt.",
      ],
      [
        "Ce se întâmplă dacă plouă?",
        "Ne mutăm în salonul cu ferestre înalte de lângă terasă.",
      ],
    ],
  }),
  hortensii: examples({
    story: [
      "O zi la soare",
      "Pe balcon, într-o după-amiază de vară, am pus câteva frunze pe hârtie fotosensibilă. Am înrămat prima încercare, cu tot cu urma degetului lui Dan. Din albastrul ei am făcut invitația de azi.",
      "Împreună cu părinții și cu nașii noștri, Irina și Dinu, vă așteptăm la Cluj.",
    ],
    countdown: "Până înfloresc hortensiile",
    scheduleTitle: "Sâmbătă printre flori",
    schedule: [
      ["15:00", "Cununia religioasă", "În biserica de pe deal"],
      ["16:30", "Limonadă în grădină", "Pe aleea cu hortensii"],
      ["18:00", "Masa de nuntă", "În sera mare"],
      ["20:00", "Dansul mirilor", "Sub ghirlandele de lumini"],
    ],
    places: [
      ["Biserica de pe deal", "Strada Republicii 42, Cluj-Napoca"],
      ["Sera Albastră", "Strada Făgetului 18, Cluj-Napoca"],
    ],
    rsvp: [
      "Veniți la seră?",
      "Spuneți-ne câte persoane vin și câte locuri rezervăm în microbuz.",
    ],
    dress: [
      "Din paleta grădinii",
      "In, mătase și nuanțe de albastru. Pentru plimbarea pe alei vă recomandăm pantofi cu talpă joasă.",
      ["#183D76", "#4F82BB", "#98BBC9", "#E7EEF3"],
    ],
    questions: [
      [
        "De unde pleacă microbuzul?",
        "La 16:00, din parcarea de lângă biserică. La întoarcere avem curse la miezul nopții și la ora două.",
      ],
      [
        "Unde punem cadourile?",
        "La intrarea în seră, pe masa de lângă albumul de familie.",
      ],
    ],
  }),
  telecabina: examples({
    story: [
      "La capătul urcării",
      "Prima dată am ajuns la Bâlea pe ceață. Am stat la cabană cu două căni de ceai până când s-a văzut lacul. A doua oară, pe același mal, Alex a scos din rucsac un inel.",
      "Vă așteptăm cu drag la cununia noastră civilă, alături de martorii noștri, Anca și Mircea.",
    ],
    countdown: "Până pornim la drum",
    scheduleTitle: "Din Cârțișoara la lac",
    schedule: [
      ["11:00", "Cununia civilă", "La primărie"],
      ["12:00", "Plecarea spre lac", "Cu microbuzul din centru"],
      ["14:00", "Fotografie pe mal", "Lângă cabană"],
      ["15:00", "Prânzul de nuntă", "În sala cu șemineu"],
    ],
    places: [
      ["Primăria", "Strada Principală, Cârțișoara, Sibiu"],
      ["Cabana de la lac", "Bâlea Lac, Transfăgărășan"],
    ],
    rsvp: [
      "Cine urcă împreună cu noi?",
      "Scrieți-ne câte locuri vă păstrăm la prânz și dacă veniți cu microbuzul nostru.",
    ],
    dress: [
      "Culori de munte",
      "Luați ceva călduros și încălțăminte comodă. La cabană vă puteți schimba înainte de masă.",
      ["#19505B", "#D45436", "#E6A047", "#C6D9CE"],
    ],
    questions: [
      [
        "Trebuie să mergem pe traseu?",
        "Nu, fotografia o facem chiar lângă cabană. Dacă e ceață, ne strângem înăuntru.",
      ],
      [
        "Când coborâm?",
        "Microbuzul pleacă la 19:00 de la cabană și ne lasă în centrul comunei.",
      ],
    ],
  }),
  cocosel: examples({
    story: [
      "Diminețile lui Toma",
      "În casa bunicilor, pe perete, sunt douăsprezece farfurii cu cocoși. De când a venit Toma, toată lumea se trezește înaintea lor. Bunicul i-a făcut o farfurie numai a lui.",
      "Noi, Lavinia și Andrei, alături de nașii noștri, Lia și Bogdan, vă poftim la botez, la Horezu.",
    ],
    countdown: "Până ne adunăm în curte",
    scheduleTitle: "Sub vița de la bunici",
    schedule: [
      ["11:00", "Slujba de botez", "În biserica din târg"],
      ["12:30", "Fotografii în pridvor", "Acasă la bunici"],
      ["13:00", "Prânzul în familie", "La mesele de sub vie"],
      ["15:30", "Atelier de pictură", "Pentru copiii mai mari"],
    ],
    places: [
      ["Biserica din târg", "Strada Unirii 12, Horezu"],
      ["Casa bunicilor", "Strada Olari 22, Horezu"],
    ],
    rsvp: [
      "Cine vine la Toma?",
      "Lăsați-ne numele celor care vin și câți copii ar vrea să picteze câte o farfurie.",
    ],
    dress: [
      "Verde, lut și miere",
      "Purtați cu drag o ie sau o cămașă de in. Pentru micii pictori avem șorțulețe.",
      ["#295D43", "#A64928", "#D79B3B", "#ECD4A9"],
    ],
    questions: [
      [
        "Se poate veni cu căruciorul?",
        "Da, intrați pe poarta mare dinspre grădină.",
      ],
      [
        "Dacă plouă, se mai ține atelierul?",
        "Da, pregătim mesele de lucru în pridvorul închis.",
      ],
    ],
  }),
  lebada: examples({
    story: [
      "O pană între pagini",
      "La prima plimbare cu Natalia prin Cișmigiu, fratele ei a găsit lângă lac o pană albă. A pus-o în cartea din care îi citim seara. De atunci, fiecare poveste începe cu o lebădă.",
      "Noi, Iulia și Paul, împreună cu nașii Teodora și Rareș, vă așteptăm la biserică.",
    ],
    countdown: "Până ne vedem la lac",
    scheduleTitle: "O sâmbătă în Cișmigiu",
    schedule: [
      ["12:00", "Sfântul Botez", "La biserica de lângă parc"],
      ["13:15", "Poze la pod", "Pe aleea de lângă lac"],
      ["14:00", "Masa de botez", "În grădina restaurantului"],
      ["17:00", "Tortul Nataliei", "Pe terasa cu flori"],
    ],
    places: [
      ["Biserica de lângă parc", "Strada Schitu Măgureanu 8, București"],
      ["Grădina de la Lac", "Bulevardul Regina Elisabeta 40, București"],
    ],
    rsvp: [
      "Ne însoțiți la lac?",
      "Spuneți-ne dacă veniți la masă și dacă vă pregătim un scaun înalt pentru cel mic.",
    ],
    dress: [
      "Roz de nufăr",
      "Ținute lejere, în tonuri pudrate. De la biserică vom face o scurtă plimbare prin parc.",
      ["#B5687A", "#E9BABB", "#EFE3CB", "#879579"],
    ],
    questions: [
      [
        "Unde ne vedem dacă pierdem grupul?",
        "Veniți direct la restaurant. La ora 14 ne așezăm la masă.",
      ],
      [
        "Avem unde schimba bebelușii?",
        "Da, am rezervat o cameră liniștită lângă vestiar.",
      ],
    ],
  }),
  motan: examples({
    story: [
      "Cine păzește pătuțul",
      "În fiecare după-amiază, motanul bunicii se așază pe covor, chiar sub pătuțul lui Petru. Când îl aude că se foiește, vine după noi. N-a ratat încă nicio trezire.",
      "Noi, Ana și Vasile, cu nașii noștri, Măriuca și Ioan, vă invităm la botezul lui Petru, în Maramureș.",
    ],
    countdown: "Până ne vedem la poartă",
    scheduleTitle: "În sat, la Breb",
    schedule: [
      ["11:30", "Botezul lui Petru", "La biserica de lemn"],
      ["12:45", "Poza de familie", "La poarta sculptată"],
      ["13:30", "Masa de botez", "În șura cu ferestre mari"],
      ["16:00", "Gogoși calde", "În curte, lângă cuptor"],
    ],
    places: [
      ["Biserica de lemn", "Breb, Maramureș"],
      ["Casa cu Ghem", "Strada Principală 75, Breb, Maramureș"],
    ],
    rsvp: [
      "Câți veniți la Breb?",
      "Scrieți-ne câți sunteți și dacă vă ajutăm să găsiți o cameră în sat.",
    ],
    dress: [
      "Verde de brad și cărămiziu",
      "O cămașă cusută sau o vestă de lână sunt tare potrivite pentru toamna de la noi.",
      ["#185149", "#B63D2F", "#D08C44", "#DDE6C6"],
    ],
    questions: [
      [
        "Cum găsim casa?",
        "Pe poarta de lemn legăm trei gheme roșii. De la biserică mergem împreună.",
      ],
      [
        "Există o cameră pentru somnul de prânz?",
        "Da, am pregătit două pătuțuri în camera dinspre livadă.",
      ],
    ],
  }),
  titirez: examples({
    story: [
      "Orașul de pe covor",
      "Cu o lună înainte să se nască Andrei, sora lui a construit un oraș din cuburi. A pus gara lângă pătuț și un titirez în mijlocul pieței. Acum îi arată în fiecare zi pe unde trece trenul.",
      "Noi, Eliza și Mihai, alături de nașii Cristina și Luca, vă așteptăm la Brașov.",
    ],
    countdown: "Până sosește trenulețul",
    scheduleTitle: "Trei opriri și un tort",
    schedule: [
      ["12:00", "Slujba de botez", "La biserica din centru"],
      ["13:15", "Fotografii în piață", "Lângă Casa Sfatului"],
      ["14:00", "Prânzul", "La restaurantul din piață"],
      ["16:30", "Tortul trenuleț", "În sala de joacă"],
    ],
    places: [
      ["Biserica din centru", "Strada Mureșenilor 10, Brașov"],
      ["Casa Sfatului", "Piața Sfatului, Brașov"],
      ["Salonul cu Jucării", "Piața Sfatului 18, Brașov"],
    ],
    rsvp: [
      "Cine urcă în trenuleț?",
      "Spuneți-ne câți adulți și copii vin și pentru ce vârste pregătim jocurile.",
    ],
    dress: [
      "Culori de jucărie",
      "Alegeți o pată de roșu, galben sau albastru. Cei mici se pot juca pe covor, printre cuburi.",
      ["#BD3025", "#E7AB22", "#204767", "#70A79C"],
    ],
    questions: [
      [
        "Avem unde parca în piață?",
        "Piața este pietonală. Vă recomandăm parcarea de la Livada Poștei.",
      ],
      [
        "Se poate comanda un meniu pentru copii?",
        "Da, menționați la confirmare câte porții mici să pregătim.",
      ],
    ],
  }),
  aerostat: examples({
    story: [
      "Deasupra pătuțului",
      "Am decupat pe rând dealurile, brazii și un balon cât palma. Le-am prins cu ață de un cerc de lemn. Când deschidem fereastra, Sofia urmărește balonul cum trece peste casa bunicilor.",
      "Noi, Maria și Ștefan, împreună cu nașii Ilinca și David, vă invităm să ne fiți alături la botez.",
    ],
    countdown: "Până ne întâlnim pe deal",
    scheduleTitle: "La poalele Obcinelor",
    schedule: [
      ["10:30", "Sfântul Botez", "La biserica din oraș"],
      ["12:00", "Bun venit", "Pe prispa pensiunii"],
      ["13:00", "Masa de botez", "În salonul cu vedere spre dealuri"],
      ["16:00", "Tort și fotografii", "În grădină"],
    ],
    places: [
      ["Biserica din oraș", "Strada Mănăstirii 10, Gura Humorului"],
      ["Pensiunea de pe Deal", "Strada Voroneț 28, Gura Humorului"],
    ],
    rsvp: [
      "Vă vedem în Bucovina?",
      "Lăsați-ne numele celor care vin și spuneți-ne dacă aveți nevoie de cazare pentru sâmbătă seara.",
    ],
    dress: [
      "Caisă, mentă și crem",
      "Vă așteptăm în haine comode, în culorile verii. Luați și o jachetă pentru seara de pe deal.",
      ["#DC8060", "#F4CE8B", "#97C8B2", "#568065"],
    ],
    questions: [
      [
        "Cum ajungem de la biserică la pensiune?",
        "La 11:40 plecăm împreună cu microbuzul din fața bisericii.",
      ],
      [
        "Există loc de joacă?",
        "Da, copiii au un colț cu hârtie colorată și jucării în salon, lângă mesele părinților.",
      ],
    ],
  }),
} satisfies Record<Colina, ReturnType<typeof examples>>;
const motifs: Record<Colina, string> = {
  inima: "săsesc săsească Transilvania dulap inimioară lalea cobalt",
  gramofon: "muzică dans vals Banat retro disc vinil auriu",
  ascensor: "lift terasă oraș noapte Calea Victoriei negru auriu",
  hortensii: "flori albastre grădină seră Cluj-Napoca albastru",
  telecabina: "munte Transfăgărășan lac cabană drumeție",
  cocosel: "cocoș farfurie lut olar Oltenia băiețel",
  lebada: "lac prințesă coroniță roz nufăr fetiță",
  motan: "Maramureș pisoi pisică lână poartă sculptată",
  titirez: "trenuleț tren jucării lemn cuburi băiat",
  aerostat: "balon cu aer cald dealuri nori cer mentă fetiță",
};
export function colinaSearchTerms(id: string) {
  return isColina(id)
    ? `colinele românești românesc românească România ${motifs[id]}`
    : "";
}
