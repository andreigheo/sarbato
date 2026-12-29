import { examples } from "./programme";
export const obste = {
  capsuni: {
    event: "other",
    name: "Căpșuni la caserolă",
    description: "Cules în familie la o fermă din Halmeu · Serigrafie de vară",
    action: "Culege căpșuna",
    names: "Cules în familie",
    eyebrow: "Ferma Două Frunze vă invită",
    button: "Venim la cules",
    agenda: "Pe rânduri",
    accent: "#A12A34",
    background: "#78252F",
    surface: "#FFF0C9",
    text: "#42211A",
    foil: "#813729",
  },
  tractor: {
    event: "corporate",
    name: "Tractorul roșu",
    description:
      "Zi demonstrativă pentru fermieri în Bărăgan · Afiș agricol retro",
    action: "Pornește tractorul",
    names: "Ziua câmpului",
    eyebrow: "Cooperativa Grâul Nou vă invită",
    button: "Particip la demonstrații",
    agenda: "Loturile de probă",
    accent: "#8F2918",
    background: "#162E4B",
    surface: "#FFF1D6",
    text: "#192E42",
    foil: "#8A301B",
  },
  prisaca: {
    event: "other",
    name: "Picătura din prisacă",
    description:
      "Atelier de apicultură la o fermă din Buzău · Chihlimbar pe cărbune",
    action: "Lasă mierea să curgă",
    names: "O zi în prisacă",
    eyebrow: "Stupina de pe Deal își deschide porțile",
    button: "Vin la stupină",
    agenda: "Din fagure în borcan",
    accent: "#FFD482",
    background: "#2D1D10",
    surface: "#271D17",
    text: "#FFF1CF",
    foil: "#F1C373",
  },
  dalii: {
    event: "other",
    name: "Dalii la găleată",
    description: "Atelier de buchete la o fermă de flori din Hărman · Acuarelă",
    action: "Deschide dalia",
    names: "Grădina de dalii",
    eyebrow: "Te invităm să îți culegi buchetul",
    button: "Vin în grădină",
    agenda: "Printre flori",
    accent: "#922E50",
    background: "#6B2949",
    surface: "#FFF0E8",
    text: "#472336",
    foil: "#833349",
  },
  teasc: {
    event: "festival",
    name: "Mere la teasc",
    description:
      "Ziua sucului proaspăt la o fermă pomicolă din Voinești · Lemn pictat",
    action: "Rostogolește mărul",
    names: "La teasc",
    eyebrow: "Livada celor trei frați vă invită",
    button: "Venim la teasc",
    agenda: "Programul livezii",
    accent: "#84291F",
    background: "#193D31",
    surface: "#FAEFD8",
    text: "#25352A",
    foil: "#7C341F",
  },
  ghiozdan: {
    event: "fundraiser",
    name: "Un ghiozdan pentru școală",
    description: "Campanie ONG de rechizite la Iași · Aplicații din fetru",
    action: "Ridică ghiozdanul",
    names: "Primul ghiozdan",
    eyebrow: "Asociația Caietul Albastru te invită",
    button: "Ajut la împachetat",
    agenda: "Turele de voluntariat",
    accent: "#11554F",
    background: "#114841",
    surface: "#E3F7E6",
    text: "#19372F",
    foil: "#77411D",
  },
  puiet: {
    event: "other",
    name: "Pădurea de sâmbătă",
    description: "Plantare cu voluntari la Cluj · Relief din hârtie decupată",
    action: "Lasă stejarul să crească",
    names: "O mie de stejari",
    eyebrow: "Asociația Rădăcini vă invită",
    button: "Vin la plantare",
    agenda: "Traseu și echipe",
    accent: "#275330",
    background: "#1B4334",
    surface: "#E9F4DA",
    text: "#1C3829",
    foil: "#37551C",
  },
  culoar: {
    event: "fundraiser",
    name: "Lungimi pentru o cauză",
    description: "Maraton caritabil de înot la Oradea · Reflexe pe cobalt",
    action: "Intră pe culoar",
    names: "Înotăm pentru ei",
    eyebrow: "Fundația Pas Înainte dă startul",
    button: "Mă alătur echipei",
    agenda: "Seriile din bazin",
    accent: "#FFCA85",
    background: "#062A5C",
    surface: "#06295D",
    text: "#F3FAFF",
    foil: "#A5F0FF",
  },
  maluri: {
    event: "other",
    name: "Egreta de pe Someș",
    description:
      "Ecologizare cu voluntari la Satu Mare · Xilogravură în albastru",
    action: "Dă-i drumul în zbor",
    names: "Maluri curate",
    eyebrow: "ONG-ul Prietenii Someșului te invită",
    button: "Aleg o echipă",
    agenda: "Punctele de întâlnire",
    accent: "#15516A",
    background: "#114862",
    surface: "#E3F5F7",
    text: "#17374D",
    foil: "#16516B",
  },
  bibliobuz: {
    event: "fundraiser",
    name: "Biblioteca pe roți",
    description: "Donație de cărți pentru școli din Vaslui · Guașă de poveste",
    action: "Pornește bibliobuzul",
    names: "Cărți în drum",
    eyebrow: "Asociația Pagină cu Pagină te invită",
    button: "Aduc o carte",
    agenda: "Stațiile zilei",
    accent: "#8A301B",
    background: "#753126",
    surface: "#FFF0D7",
    text: "#3F2B20",
    foil: "#62421F",
  },
  adunare: {
    event: "conference",
    name: "La masa membrilor",
    description:
      "Adunarea generală a unei asociații la București · Geometrie Bauhaus",
    action: "Ia loc la masă",
    names: "Adunarea anuală",
    eyebrow: "Asociația Oraș Deschis convoacă membrii",
    button: "Confirm participarea",
    agenda: "Ordinea de zi",
    accent: "#193457",
    background: "#162E50",
    surface: "#FFF7E4",
    text: "#132F53",
    foil: "#86351E",
  },
  binoclu: {
    event: "other",
    name: "La numărat de păsări",
    description:
      "Ieșire a asociației ornitologice în lunca Dunării · Gravură de teren",
    action: "Privește prin binoclu",
    names: "Aripi pe Dunăre",
    eyebrow: "Clubul de ornitologie din Tulcea te invită",
    button: "Vin la observații",
    agenda: "Traseul de dimineață",
    accent: "#304E3C",
    background: "#344637",
    surface: "#F8ECCC",
    text: "#312F24",
    foil: "#71442B",
  },
  olarit: {
    event: "other",
    name: "Spirala de Horezu",
    description:
      "Demonstrație a asociației de olari vâlceni · Ceramică smălțuită",
    action: "Învârte farfuria",
    names: "La roata olarului",
    eyebrow: "Meșterii din Horezu vă invită",
    button: "Încerc și eu",
    agenda: "Din lut în cuptor",
    accent: "#733A21",
    background: "#69311F",
    surface: "#F9ECD5",
    text: "#3F271E",
    foil: "#295344",
  },
  fatada: {
    event: "fundraiser",
    name: "Ferestre de patrimoniu",
    description:
      "Tur de arhitectură și strângere de fonduri la București · Cianotipie tehnică",
    action: "Deschide obloanele",
    names: "Casa cu logie",
    eyebrow: "Asociația Case Vii vă invită",
    button: "Mă înscriu la tur",
    agenda: "O casă în detaliu",
    accent: "#D4EAFF",
    background: "#16385D",
    surface: "#12345A",
    text: "#F0F7FF",
    foil: "#BBDFFF",
  },
  scara: {
    event: "other",
    name: "Banca dintre blocuri",
    description:
      "Întâlnirea asociației de proprietari la Brașov · Machetă din lut",
    action: "Fă loc în curte",
    names: "Curtea noastră",
    eyebrow: "Asociația de proprietari Stejarul vă invită",
    button: "Vin cu o idee",
    agenda: "Pe scurt",
    accent: "#305547",
    background: "#624032",
    surface: "#FFE8D1",
    text: "#34332B",
    foil: "#743D2A",
  },
  reparatii: {
    event: "other",
    name: "Atelierul de reparat",
    description: "Reparații între vecini la Timișoara · Serigrafie industrială",
    action: "Rotește cheia",
    names: "Mai ține o tură",
    eyebrow: "Centrul de cartier te invită",
    button: "Înscriu un obiect",
    agenda: "La bancul de lucru",
    accent: "#9F310E",
    background: "#34271F",
    surface: "#F2EEE5",
    text: "#28251F",
    foil: "#7B341E",
  },
  seminte: {
    event: "other",
    name: "Plicul cu semințe",
    description:
      "Schimb comunitar de semințe la Bistrița · Cianotipie botanică",
    action: "Suflă în păpădie",
    names: "Semințe de acasă",
    eyebrow: "Grădina comunitară îți deschide poarta",
    button: "Vin la schimb",
    agenda: "Mesele grădinarilor",
    accent: "#BCF0FF",
    background: "#102960",
    surface: "#0C285B",
    text: "#EAF7FA",
    foil: "#ACECF7",
  },
  proiector: {
    event: "festival",
    name: "Filmul de pe pajiște",
    description:
      "Cinema în aer liber pentru cartier la Ploiești · Lumină pe peliculă",
    action: "Pornește proiectorul",
    names: "Cinema sub tei",
    eyebrow: "Seară de film făcută de vecini",
    button: "Îmi păstrez locul",
    agenda: "După apus",
    accent: "#FFD698",
    background: "#311D3D",
    surface: "#281931",
    text: "#FFF4DC",
    foil: "#FFD490",
  },
  troc: {
    event: "other",
    name: "Haina cu alt drum",
    description:
      "Schimb de haine între vecini la Arad · Denim și cusături colorate",
    action: "Dă haina mai departe",
    names: "Schimb de haine",
    eyebrow: "Comunitatea Fir cu Fir te invită",
    button: "Vin la schimb",
    agenda: "Cum facem schimbul",
    accent: "#702B54",
    background: "#59344F",
    surface: "#FBE3EC",
    text: "#3E2540",
    foil: "#6C3452",
  },
  vecini: {
    event: "festival",
    name: "Strada la masă",
    description: "Sărbătoarea vecinilor la Sibiu · Colaj în trei culori",
    action: "Desfă legătura",
    names: "La noi pe stradă",
    eyebrow: "Vecinii de pe Aleea Mică te invită",
    button: "Pun și eu ceva pe masă",
    agenda: "În capătul străzii",
    accent: "#942A22",
    background: "#853429",
    surface: "#FFF3D2",
    text: "#282F4C",
    foil: "#264485",
  },
} as const;
export type Obste = keyof typeof obste;
export function isObste(id: string): id is Obste {
  return Object.hasOwn(obste, id);
}
export const obsteDates = {
  capsuni: {
    date: "5 iunie 2027",
    iso: "2027-06-05",
    deadline: "2 iunie 2027",
  },
  tractor: {
    date: "8 iulie 2027",
    iso: "2027-07-08",
    deadline: "1 iulie 2027",
  },
  prisaca: { date: "22 mai 2027", iso: "2027-05-22", deadline: "17 mai 2027" },
  dalii: {
    date: "4 septembrie 2027",
    iso: "2027-09-04",
    deadline: "29 august 2027",
  },
  teasc: {
    date: "9 octombrie 2027",
    iso: "2027-10-09",
    deadline: "4 octombrie 2027",
  },
  ghiozdan: {
    date: "28 august 2027",
    iso: "2027-08-28",
    deadline: "23 august 2027",
  },
  puiet: {
    date: "27 martie 2027",
    iso: "2027-03-27",
    deadline: "20 martie 2027",
  },
  culoar: {
    date: "24 aprilie 2027",
    iso: "2027-04-24",
    deadline: "12 aprilie 2027",
  },
  maluri: {
    date: "17 aprilie 2027",
    iso: "2027-04-17",
    deadline: "13 aprilie 2027",
  },
  bibliobuz: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "8 septembrie 2027",
  },
  adunare: {
    date: "18 martie 2027",
    iso: "2027-03-18",
    deadline: "11 martie 2027",
  },
  binoclu: { date: "15 mai 2027", iso: "2027-05-15", deadline: "10 mai 2027" },
  olarit: {
    date: "17 iulie 2027",
    iso: "2027-07-17",
    deadline: "10 iulie 2027",
  },
  fatada: {
    date: "12 iunie 2027",
    iso: "2027-06-12",
    deadline: "6 iunie 2027",
  },
  scara: { date: "20 mai 2027", iso: "2027-05-20", deadline: "17 mai 2027" },
  reparatii: {
    date: "27 februarie 2027",
    iso: "2027-02-27",
    deadline: "23 februarie 2027",
  },
  seminte: {
    date: "13 martie 2027",
    iso: "2027-03-13",
    deadline: "9 martie 2027",
  },
  proiector: {
    date: "24 iulie 2027",
    iso: "2027-07-24",
    deadline: "20 iulie 2027",
  },
  troc: {
    date: "10 aprilie 2027",
    iso: "2027-04-10",
    deadline: "6 aprilie 2027",
  },
  vecini: {
    date: "21 august 2027",
    iso: "2027-08-21",
    deadline: "16 august 2027",
  },
} satisfies Record<Obste, { date: string; iso: string; deadline: string }>;
export const obsteCopy = {
  capsuni: examples({
    story: [
      "Primul rând e al copiilor",
      "Am lăsat un rând de căpșuni chiar lângă cărare, la îndemâna celor mici. Luați o caserolă de la șopron și căutați împreună fructele roșii până la codiță.",
      "La umbra nucului găsiți apă rece și o rețetă de dulceață.",
    ],
    countdown: "Până umplem prima caserolă",
    scheduleTitle: "Două ore în căpșunărie",
    schedule: [
      ["08:30", "Primirea la șopron", "Luăm caserolele"],
      ["08:45", "Cum culegem", "O probă cu gazdele"],
      ["09:00", "În căpșunărie", "Fiecare pe rândul lui"],
      ["10:30", "Cântărirea", "La masa de sub nuc"],
    ],
    places: [["Ferma Două Frunze", "Strada Livezilor 12, Halmeu, Satu Mare"]],
    rsvp: [
      "Câți culegători veniți?",
      "Scrieți-ne câți adulți și copii vin, ca să știm câte rânduri pregătim.",
    ],
    dress: [
      "Soare de iunie",
      "Puneți în bagaj pălării de soare și încălțăminte pe care se poate prinde puțin pământ.",
      ["#C93742", "#57723D", "#F6D56B", "#FFF6DA"],
    ],
    questions: [
      [
        "Cum se plătește?",
        "Intrarea este liberă. Plătiți doar căpșunile luate acasă, 18 lei pe kilogram.",
      ],
      [
        "Dacă plouă peste noapte?",
        "Verificăm terenul la prima oră și vă anunțăm înainte de plecare dacă mutăm culesul.",
      ],
    ],
  }),
  tractor: examples({
    story: [
      "Două parcele alăturate",
      "În toamnă am semănat același soi de grâu pe două loturi, cu pregătiri diferite ale solului. Înainte de recoltat, ieșim cu agronomul pe ambele parcele.",
      "Aduceți întrebările din fermele voastre.",
    ],
    countdown: "Până intrăm în câmp",
    scheduleTitle: "De la hală la parcele",
    schedule: [
      ["08:00", "Ridicarea ecusoanelor", "În hala mare"],
      ["08:30", "Turul culturilor", "Cele două loturi de grâu"],
      ["10:00", "Utilaje în lucru", "Pe terenul demonstrativ"],
      ["11:30", "Discuție cu agronomul", "În cortul cooperativei"],
    ],
    places: [
      ["Cooperativa Grâul Nou", "Șoseaua Călărași 24, Slobozia"],
      ["Transfer spre loturi", "Poarta de est a cooperativei, Slobozia"],
    ],
    rsvp: [
      "Vă rezervăm loc în microbuz?",
      "Lăsați numele fermei, numărul de participanți și utilajele pe care vreți să le vedeți.",
    ],
    dress: [
      "O dimineață pe teren",
      "Alegeți pantaloni lungi și încălțăminte închisă. Vestele de vizitator se ridică la intrare.",
      ["#1D405C", "#BC4125", "#D5A54C", "#EFE0BB"],
    ],
    questions: [
      [
        "Pot veni cu mașina direct la lot?",
        "Mașinile rămân în parcarea halei. De acolo mergem împreună cu microbuzul.",
      ],
      [
        "Participarea costă?",
        "Demonstrațiile și transferul sunt gratuite, pe bază de înscriere.",
      ],
    ],
  }),
  prisaca: examples({
    story: [
      "Cum ajunge mierea în borcan",
      "Începem în pavilion, lângă stupul de observație cu pereți de sticlă. Apoi Radu ne arată cum scoate căpăcelele de ceară și cum învârte centrifuga.",
      "Fiecare pleacă acasă cu un borcan mic de miere.",
    ],
    countdown: "Până deschidem pavilionul",
    scheduleTitle: "Dimineața apicultorului",
    schedule: [
      ["10:00", "Bun venit", "Ceai în foișor"],
      ["10:20", "Stupul de observație", "În pavilion"],
      ["11:00", "Extragerea mierii", "În atelier"],
      ["11:45", "Degustare", "Salcâm și polifloră"],
    ],
    places: [["Stupina de pe Deal", "Strada Salcâmilor 6, Berca, Buzău"]],
    rsvp: [
      "Îți păstrăm un loc?",
      "Spune-ne câți veniți și dacă alegeți doar atelierul de interior sau și turul pavilionului.",
    ],
    dress: [
      "La marginea livezii",
      "Pentru tur te rugăm să porți haine deschise la culoare și încălțăminte închisă.",
      ["#E3AA44", "#FFE1A0", "#956229", "#382314"],
    ],
    questions: [
      [
        "Deschidem stupii în timpul turului?",
        "Urmărim albinele prin geamul pavilionului. Lucrăm cu rame pregătite în atelier.",
      ],
      [
        "Cât costă atelierul?",
        "60 lei de persoană, cu degustarea și borcanul incluse. Plata se face la sosire.",
      ],
    ],
  }),
  dalii: examples({
    story: [
      "O floare de la care pornești",
      "Alege o dalie cât palma. Pornim de la culoarea ei și căutăm printre straturi încă două nuanțe, câteva fire de iarbă și ceva care miroase frumos.",
      "Legăm buchetele la masa lungă din seră.",
    ],
    countdown: "Până se deschid daliile",
    scheduleTitle: "O seară la fermă",
    schedule: [
      ["16:30", "Turul grădinii", "Ne întâlnim la seră"],
      ["17:00", "Culesul", "Cu foarfeca și găleata"],
      ["17:45", "Atelierul de buchete", "Tehnica în spirală"],
      ["18:30", "Fotografii", "Pe aleea de dalii"],
    ],
    places: [["Sera Frunza Roz", "Strada Câmpului 21, Hărman, Brașov"]],
    rsvp: [
      "Câte găleți pregătim?",
      "Confirmă câte persoane vin și dacă vrei să lucrăm împreună la un buchet pentru cineva drag.",
    ],
    dress: [
      "Pe alei înguste",
      "Alege pantofi comozi pentru iarbă și ia o jachetă pentru seară.",
      ["#A3375C", "#E89A8C", "#F6DABF", "#637457"],
    ],
    questions: [
      [
        "Ce e inclus în cei 140 de lei?",
        "Florile pentru un buchet, îndrumarea și toate materialele. Îți împrumutăm foarfeca și găleata.",
      ],
      [
        "Pot veni dacă nu am mai făcut buchete?",
        "Desigur. Arătăm fiecare pas, de la alegerea tulpinilor până la ultima fundă.",
      ],
    ],
  }),
  teasc: examples({
    story: [
      "Un coș, două soiuri",
      "Am pus deoparte mere dulci și mere acrișoare. Facem două presări și apoi fiecare familie își amestecă sucul după gust. La capătul mesei ne așteaptă o plăcintă caldă.",
      "Vă arătăm și teascul de lemn al bunicului.",
    ],
    countdown: "Până curge primul pahar",
    scheduleTitle: "Sâmbătă în livadă",
    schedule: [
      ["10:00", "Alegem merele", "La lăzile din șură"],
      ["10:30", "Prima presare", "Mere dulci"],
      ["11:15", "A doua presare", "Mere acrișoare"],
      ["12:00", "Gustăm amestecurile", "Sub merii bătrâni"],
    ],
    places: [
      ["Livada celor trei frați", "Strada Merilor 18, Voinești, Dâmbovița"],
    ],
    rsvp: [
      "Vă trecem la presare?",
      "Spuneți-ne câți veniți și dacă aduceți și mere din livada voastră. Pregătim câte o sticlă pentru fiecare familie.",
    ],
    dress: [
      "La vremea merelor",
      "Luați o haină pentru dimineață și cizme dacă a plouat.",
      ["#8D2E20", "#315538", "#C99843", "#EAD8B9"],
    ],
    questions: [
      [
        "Putem veni fără mere?",
        "Da, avem în livadă pentru toată lumea. Pentru cei care aduc de acasă e suficient un coș mic.",
      ],
      [
        "Unde parcăm?",
        "Pe pajiștea dinaintea porții de lemn. Intrarea în livadă se face pe jos.",
      ],
    ],
  }),
  ghiozdan: examples({
    story: [
      "Ce încape într-un ghiozdan",
      "Un caiet cu liniatură pentru clasa întâi, un penar și un mesaj de bun venit. Învățătorii ne-au trimis listele pentru 80 de elevi din trei sate ieșene.",
      "Vino să pregătim împreună câte un ghiozdan pentru fiecare.",
    ],
    countdown: "Până ne apucăm de împachetat",
    scheduleTitle: "Două ture la depozit",
    schedule: [
      ["09:00", "Preluarea donațiilor", "La ușa din curte"],
      ["09:30", "Prima tură", "Sortăm pe clase"],
      ["12:00", "A doua tură", "Umplem ghiozdanele"],
      ["14:00", "Ultima verificare", "Pregătim cutiile pentru școli"],
    ],
    places: [["Centrul Caietul Albastru", "Strada Păcurari 57, Iași"]],
    rsvp: [
      "În ce tură ne ajuți?",
      "Scrie-ne dacă poți veni la 09:30 sau la 12:00 și câte persoane veți fi. Poți veni și doar pentru a lăsa rechizite.",
    ],
    dress: [
      "O zi la depozit",
      "Alege haine comode și pantofi închiși. Ecusoanele sunt la intrare.",
      ["#1D756D", "#F5BB34", "#EA6348", "#A8D9CA"],
    ],
    questions: [
      [
        "Ce rechizite lipsesc?",
        "Mai avem nevoie de penare noi, creioane colorate și caiete tip I. Avem deja suficiente ghiozdane.",
      ],
      [
        "Pot ajuta fără să donez obiecte?",
        "Da. Mai avem nevoie de oameni la sortare și de câteva mâini pentru scris bilețele.",
      ],
    ],
  }),
  puiet: examples({
    story: [
      "Primii stejari de pe deal",
      "Pe un deal de lângă Cluj ne așteaptă o mie de puieți. Pădurarul ne împarte pe rânduri și ne arată cum așezăm rădăcinile. Revenim în toamnă să vedem câți s-au prins.",
      "Fiecare echipă primește o hartă cu parcela ei.",
    ],
    countdown: "Până punem mâna pe cazmale",
    scheduleTitle: "Dimineața pe deal",
    schedule: [
      ["08:00", "Plecarea autocarului", "Din Cluj-Napoca"],
      ["09:00", "Împărțirea pe echipe", "La cortul verde"],
      ["09:30", "Plantarea", "Cu pădurarul pe parcelă"],
      ["13:00", "Prânz la ceaun", "Întoarcerea la ora 14"],
    ],
    places: [
      ["Plecarea voluntarilor", "Piața Ștefan cel Mare, Cluj-Napoca"],
      ["Punctul de întâlnire", "Căminul Cultural, Feleacu, Cluj"],
    ],
    rsvp: [
      "Cu ce ajungi pe deal?",
      "Spune-ne câți veniți, câte locuri rezervăm în autocar și dacă preferi prânzul de post.",
    ],
    dress: [
      "Pregătiți pentru noroi",
      "Ia bocanci, haine în straturi și o sticlă cu apă. Noi aducem mănușile și uneltele.",
      ["#315740", "#86A55A", "#AE7844", "#E0C985"],
    ],
    questions: [
      [
        "Pot veni fără experiență?",
        "Da. Începem cu o demonstrație și lucrăm în echipe cu voluntari care au mai plantat.",
      ],
      [
        "Ce facem dacă pământul e înghețat?",
        "Pădurarul verifică terenul vineri. Dacă amânăm, te anunțăm în aceeași seară.",
      ],
    ],
  }),
  culoar: examples({
    story: [
      "Câte lungimi facem împreună",
      "Strângem fonduri pentru transportul copiilor din sate la centrul de recuperare. Echipele înoată pe rând câte o jumătate de oră. Voluntarii de pe margine numără lungimile.",
      "Poți fi în echipă și din tribună.",
    ],
    countdown: "Până se aude fluierul",
    scheduleTitle: "Trei ore la bazin",
    schedule: [
      ["09:00", "Validarea echipelor", "În holul bazinului"],
      ["09:30", "Ședința tehnică", "Cu arbitrii și căpitanii"],
      ["10:00", "Ștafetele", "Trei serii de câte 30 de minute"],
      ["12:00", "Rezultatul comun", "În tribună"],
    ],
    places: [["Bazinul Steaua Apei", "Aleea Sportivilor 4, Oradea"]],
    rsvp: [
      "Înoți, numeri sau încurajezi?",
      "Spune-ne ce rol alegi. Dacă înoți, trece și numele echipei ca să vă repartizăm pe același culoar.",
    ],
    dress: [
      "În apă sau în tribună",
      "Înotătorii aduc cască, costum și ochelari. Pentru galerie am ales portocaliu.",
      ["#073D8B", "#24BEE4", "#FF872B", "#F1FEFE"],
    ],
    questions: [
      [
        "Trebuie să am deja echipă?",
        "Îți putem găsi un loc dacă ne spui la confirmare că vii individual.",
      ],
      [
        "Pot susține cauza din tribună?",
        "Da. La standul fundației găsești proiectul, bugetul și modalitățile de donație.",
      ],
    ],
  }),
  maluri: examples({
    story: [
      "Un kilometru de mal",
      "La plimbarea de duminică am numărat șapte locuri în care se adună ambalaje. Sâmbătă le luăm pe rând, pe uscat, cu două echipe care pornesc de la capetele aleii.",
      "Avem nevoie și de oameni la punctul de cântărire.",
    ],
    countdown: "Până ne întâlnim pe dig",
    scheduleTitle: "Pe aleea de lângă râu",
    schedule: [
      ["09:00", "Primirea voluntarilor", "La cortul albastru"],
      ["09:20", "Împărțirea traseelor", "Cu ghizii de sector"],
      ["09:40", "Colectarea", "Pe aleea marcată"],
      ["11:30", "Cântărirea sacilor", "La punctul de preluare"],
    ],
    places: [
      ["Cortul de pe dig", "Podul Decebal, Satu Mare"],
      ["Punctul de preluare", "Parcul Liniștii, Satu Mare"],
    ],
    rsvp: [
      "Pe traseu sau la cort?",
      "Scrie câți voluntari veniți și unde vreți să ajutați. Dacă preferi o activitate pe scaun, avem loc la evidență.",
    ],
    dress: [
      "Pe teren",
      "Vino cu pantaloni lungi și încălțăminte închisă. Ridici mănușile și sacii de la cort.",
      ["#163F66", "#237C9E", "#68BAB6", "#E7F4F2"],
    ],
    questions: [
      [
        "Mai trebuie să aduc saci?",
        "Avem saci pe culori și clești de colectare pentru fiecare echipă.",
      ],
      [
        "Cine ridică deșeurile?",
        "La final, operatorul local preia sacii sortați de la punctul marcat pe hartă.",
      ],
    ],
  }),
  bibliobuz: examples({
    story: [
      "Ce carte ai fi citit la zece ani?",
      "Pregătim rafturile bibliobuzului care va opri în cinci sate. Căutăm povești, benzi desenate și atlase pentru cititori între 7 și 14 ani.",
      "Lasă între pagini un bilet pentru următorul cititor.",
    ],
    countdown: "Până pleacă biblioteca",
    scheduleTitle: "Înainte de prima cursă",
    schedule: [
      ["10:00", "Colectarea cărților", "În curtea bibliotecii"],
      ["11:00", "Sortarea", "Pe grupe de vârstă"],
      ["12:00", "Lectură cu voce tare", "Sub tei"],
      ["13:00", "Încărcarea rafturilor", "La bibliobuz"],
    ],
    places: [["Biblioteca din Livadă", "Strada Școlii 15, Vaslui"]],
    rsvp: [
      "Ce aduci la bibliobuz?",
      "Spune-ne cam câte volume aduci și dacă rămâi la sortare sau la citit.",
    ],
    dress: [
      "Culorile poveștilor",
      "Stăm în curte. Dacă vrei să citești pe iarbă, ia o pătură mică.",
      ["#E9AB30", "#CB5739", "#417A76", "#F9E6BF"],
    ],
    questions: [
      [
        "Primiți cărți folosite?",
        "Da, dacă sunt complete și curate. Manualele vechi și revistele nu intră în această colectă.",
      ],
      [
        "Pot veni doar la lectură?",
        "Cu drag. Te așteptăm la prânz lângă teiul din curte.",
      ],
    ],
  }),
  adunare: examples({
    story: [
      "Ce proiecte ducem mai departe",
      "Anul trecut am deschis două grădini de cartier și am amenajat o sală de lectură. La întâlnirea anuală discutăm cheltuielile și alegem împreună proiectele următoare.",
      "Membrii primesc raportul și propunerea de buget înainte de ședință.",
    ],
    countdown: "Până ne reunim",
    scheduleTitle: "Ordinea de zi",
    schedule: [
      ["17:30", "Înregistrarea membrilor", "La secretariat"],
      ["18:00", "Raportul de activitate", "Întrebări pentru consiliu"],
      ["18:45", "Bugetul anual", "Prezentare și vot"],
      ["19:30", "Proiectele noi", "Propuneri și calendar"],
    ],
    places: [["Sala Rotundă", "Strada Academiei 19, București"]],
    rsvp: [
      "Veți participa la ședință?",
      "Confirmați prezența în sală și precizați dacă doriți să prezentați o propunere la ultimul punct.",
    ],
    dress: [
      "O întâlnire de lucru",
      "Ținuta este la alegere. La intrare găsiți ecusoanele și dosarele de ședință.",
      ["#132F53", "#C94C30", "#E3C793", "#F9EEDA"],
    ],
    questions: [
      [
        "Cum trimit o întrebare pentru consiliu?",
        "O puteți lăsa în mesajul de confirmare. Secretariatul o va include în lista pentru discuții.",
      ],
      [
        "Există acces fără trepte?",
        "Da. Folosiți intrarea din curtea interioară și liftul până la etajul întâi.",
      ],
    ],
  }),
  binoclu: examples({
    story: [
      "O dimineață, trei puncte de observație",
      "Pornim înainte să se umple poteca de bicicliști. În fiecare loc stăm un sfert de oră, notăm ce vedem și comparăm la final listele cu cele de anul trecut.",
      "Un coleg cu experiență însoțește fiecare grup.",
    ],
    countdown: "Până ieșim în luncă",
    scheduleTitle: "Pe urmele prigoriilor",
    schedule: [
      ["06:30", "Întâlnirea", "La capătul falezei"],
      ["06:45", "Proba binoclurilor", "Pe platformă"],
      ["07:15", "Numărătoarea", "Trei opriri pe mal"],
      ["09:30", "Comparăm fișele", "În foișor"],
    ],
    places: [
      ["Punctul de plecare", "Faleza Ivan Patzaichin, Tulcea"],
      ["Foișorul clubului", "Strada Lacului 6, Tulcea"],
    ],
    rsvp: [
      "Ai nevoie de un binoclu?",
      "Spune-ne câți veniți, câte binocluri aduceți și dacă e prima voastră ieșire cu grupul.",
    ],
    dress: [
      "Culori de stuf",
      "Alege haine în tonuri discrete și încălțăminte pentru poteci. Ia cu tine apă și un creion.",
      ["#405541", "#9DAD79", "#C7874E", "#BFD3CA"],
    ],
    questions: [
      [
        "Pot veni ca începător?",
        "Da. Începem prin a regla binoclurile și a recunoaște câteva specii comune.",
      ],
      [
        "Cât mergem pe jos?",
        "Aproximativ trei kilometri pe potecă. Poți rămâne și la primul punct, lângă platformă.",
      ],
    ],
  }),
  olarit: examples({
    story: [
      "Cât încape într-o spirală",
      "Meșterii își aduc roțile în curtea atelierului. Urmărim cum se ridică marginea unui vas, apoi încercăm să tragem o linie de culoare până în centrul farfuriei.",
      "La sfârșit alegem împreună piesele pentru următoarea ardere.",
    ],
    countdown: "Până pornim roata",
    scheduleTitle: "Atelier deschis",
    schedule: [
      ["10:00", "Pregătirea lutului", "Pe prispa casei"],
      ["10:30", "Modelare la roată", "Demonstrația meșterilor"],
      ["11:15", "Decor cu cornul", "Lucrăm pe farfurii"],
      ["12:30", "Vizita la cuptor", "Cu echipa atelierului"],
    ],
    places: [["Casa Olarilor", "Strada Olari 28, Horezu, Vâlcea"]],
    rsvp: [
      "Priviți sau lucrați la masă?",
      "Vizita este liberă. Pentru partea practică avem 12 locuri. Precizați câte doriți să păstrăm.",
    ],
    dress: [
      "Un șorț bun",
      "Lutul ajunge uneori și pe mâneci. Veniți în haine de atelier, noi avem șorțuri.",
      ["#90492A", "#DCA963", "#375A46", "#F7E6C6"],
    ],
    questions: [
      [
        "Cum ridic farfuria decorată?",
        "După ardere vă anunțăm când puteți reveni la atelier. Putem trimite piesele și prin curier.",
      ],
      [
        "Ce costă atelierul practic?",
        "Taxa de 65 lei acoperă farfuria, culorile și arderea. Demonstrațiile sunt gratuite.",
      ],
    ],
  }),
  fatada: examples({
    story: [
      "O fereastră salvată",
      "În spatele obloanelor am găsit sub trei straturi de vopsea albastrul original al tâmplăriei. Arhitecta și restauratorul ne arată ce se păstrează și ce trebuie refăcut.",
      "Donațiile din această zi merg către restaurarea ferestrelor de la parter.",
    ],
    countdown: "Până deschidem poarta",
    scheduleTitle: "Două tururi ale casei",
    schedule: [
      ["10:00", "Primul grup", "Tur ghidat de arhitectă"],
      ["11:00", "La bancul de lucru", "Restauratorul arată feroneria"],
      ["12:00", "Al doilea grup", "Tur ghidat de arhitectă"],
      ["13:00", "Bugetul lucrărilor", "Discuție în curte"],
    ],
    places: [["Casa cu logie", "Strada Polonă 35, București"]],
    rsvp: [
      "La ce oră veniți?",
      "Alegeți turul de la 10 sau pe cel de la 12. Notați câți sunteți și dacă aveți nevoie de acces fără trepte.",
    ],
    dress: [
      "Plimbare prin casă",
      "Recomandăm încălțăminte joasă pentru curtea pietruită și pardoselile vechi.",
      ["#11345C", "#31658B", "#BDD9E9", "#E8E9DB"],
    ],
    questions: [
      [
        "Trebuie să donez pentru a participa?",
        "Vizita este gratuită. Cei care doresc să contribuie găsesc la intrare devizul și datele asociației.",
      ],
      [
        "Pot face fotografii?",
        "Puteți fotografia fațada și detaliile din curte. În interior vă rugăm să întrebați ghidul.",
      ],
    ],
  }),
  scara: examples({
    story: [
      "Unde punem banca?",
      "Avem o bancă nouă, două jardiniere și trei propuneri de amplasare. Ne plimbăm printre blocuri, vedem unde cade umbra și marcăm pe machetă locurile preferate.",
      "Sunt bineveniți și chiriașii, și copiii din bloc.",
    ],
    countdown: "Până coborâm în curte",
    scheduleTitle: "O oră între vecini",
    schedule: [
      ["18:00", "Ne strângem", "În fața scării B"],
      ["18:10", "Ocolul curții", "Cele trei variante"],
      ["18:30", "Lucrăm pe machetă", "Marcăm ideile"],
      ["18:50", "Echipa de amenajare", "Stabilim următoarea întâlnire"],
    ],
    places: [["Curtea blocului 12", "Strada Grădinarilor 12, Brașov"]],
    rsvp: [
      "Coborâți și voi?",
      "Scrieți-ne câți veniți și dacă vreți să aduceți o schiță. Putem citi și propunerile celor care lipsesc.",
    ],
    dress: [
      "Direct de la plimbare",
      "Ne vedem afară, în haine de zi. La lăsarea serii este răcoare între blocuri.",
      ["#526F58", "#D48C62", "#E5C593", "#944C36"],
    ],
    questions: [
      [
        "Se votează cheltuieli la această întâlnire?",
        "Întâlnirea este pentru idei. Administratorul va prezenta separat costurile și pașii următori.",
      ],
      [
        "Unde mergem dacă plouă?",
        "În sala comună de la parterul scării B, lângă camera bicicletelor.",
      ],
    ],
  }),
  reparatii: examples({
    story: [
      "Ce ai lăsat în dulap?",
      "O veioză care pâlpâie, un radio tăcut sau un rucsac cu fermoarul stricat. Adu un singur obiect și așază-te lângă voluntarul care se pricepe la el. Încercăm să îl reparăm împreună.",
      "Dacă lipsește o piesă, pleci cu numele ei scris pe o fișă.",
    ],
    countdown: "Până deschidem trusele",
    scheduleTitle: "Trei mese de lucru",
    schedule: [
      ["10:00", "Primirea obiectelor", "La intrare"],
      ["10:30", "Prima serie", "Textile și obiecte mici"],
      ["12:00", "A doua serie", "Lămpi și aparate audio"],
      ["13:30", "Ce am reparat", "Povești la cafea"],
    ],
    places: [["Atelierul de Cartier", "Strada Mureș 31, Timișoara"]],
    rsvp: [
      "Ce obiect aduci?",
      "Spune-ne ce s-a stricat și ce model ai. Dacă vrei să ajuți ca voluntar, scrie la ce te pricepi.",
    ],
    dress: [
      "Haine de atelier",
      "Vino cu mâneci ușor de suflecat. Avem șorțuri la fiecare masă.",
      ["#F07427", "#242322", "#C1B6A1", "#F3EEDF"],
    ],
    questions: [
      [
        "Cât costă reparația?",
        "Voluntarii oferă timpul lor gratuit. Dacă e nevoie de o piesă nouă, discutăm costul înainte.",
      ],
      [
        "Pot aduce un frigider?",
        "Lucrăm doar cu obiecte mici pe care le poți aduce în brațe. Avem un singur loc pentru fiecare înscriere.",
      ],
    ],
  }),
  seminte: examples({
    story: [
      "O roșie cu poveste",
      "Anul trecut, tanti Livia a venit cu șase plicuri de semințe de roșii inimă de bou. Azi le cultivă vecini de pe cinci străzi. Primăvara asta căutăm și fasole pestriță.",
      "Pe fiecare plic scrie soiul, anul și satul de unde îl ai.",
    ],
    countdown: "Până desfacem plicurile",
    scheduleTitle: "Înainte de semănat",
    schedule: [
      ["10:00", "Etichetăm plicurile", "La masa de la intrare"],
      ["10:30", "Schimbul de semințe", "Legume, flori și ierburi"],
      ["11:30", "Atelier de răsaduri", "Lângă solar"],
      ["12:15", "Ce plantăm împreună", "Planul straturilor"],
    ],
    places: [["Grădina Dintre Case", "Strada Primăverii 23, Bistrița"]],
    rsvp: [
      "Ce ai vrea să găsești?",
      "Scrie-ne ce soiuri aduci sau cauți și dacă îți păstrăm loc la atelierul de răsaduri.",
    ],
    dress: [
      "În grădină",
      "Alege haine pentru o dimineață rece și adu o sacoșă în care să încapă un ghiveci.",
      ["#122660", "#22648D", "#70C7D3", "#CEEFF3"],
    ],
    questions: [
      [
        "E primul meu an de grădinărit. Pot veni?",
        "Da, avem o cutie de semințe pentru cei care pornesc de la zero.",
      ],
      [
        "Cum împart semințele?",
        "Pune porții mici în plicuri de hârtie. Găsești la noi și plicuri goale, și creioane.",
      ],
    ],
  }),
  proiector: examples({
    story: [
      "Pe ecran, chiar strada noastră",
      "Șase vecini au filmat câte un colț al cartierului, de la atelierul de biciclete la chioșcul de ziare. Le vedem scurtmetrajele pe pajiște și apoi îi invităm la întrebări.",
      "Dacă recunoști un loc, spune-ne ce îți amintești despre el.",
    ],
    countdown: "Până se sting luminile",
    scheduleTitle: "Seara proiecției",
    schedule: [
      ["20:00", "Acces pe pajiște", "Alegem locurile"],
      ["20:40", "Facem cunoștință", "Cu autorii filmelor"],
      ["21:00", "Proiecția", "Șase filme scurte"],
      ["22:00", "Discuție cu vecinii", "Lângă ecran"],
    ],
    places: [["Pajiștea de lângă bibliotecă", "Strada Teiului 16, Ploiești"]],
    rsvp: [
      "Pe pătură sau pe scaun?",
      "Scrie-ne câți veniți și de câte scaune aveți nevoie. În primul rând păstrăm loc pentru pături.",
    ],
    dress: [
      "După apus",
      "Ia o bluză călduroasă și, dacă stai pe iarbă, o pătură sau o pernă.",
      ["#432852", "#875B80", "#EAB175", "#FFE3B3"],
    ],
    questions: [
      [
        "Avem nevoie de bilet?",
        "Proiecția este gratuită. Înscrierea ne ajută să pregătim scaunele.",
      ],
      [
        "Dacă începe ploaia?",
        "Mutăm proiecția în sala bibliotecii, cu intrare prin curtea din spate.",
      ],
    ],
  }),
  troc: examples({
    story: [
      "De când n-ai mai purtat-o?",
      "Geaca ta de blugi poate fi exact ce caută cineva din cartier. Alege până la cinci haine curate, în stare bună, și adu-le pe umeraș. Pentru fiecare primești un jeton.",
      "În buzunar poți lăsa un bilet pentru următorul proprietar.",
    ],
    countdown: "Până scoatem umerașele",
    scheduleTitle: "După-amiază în curte",
    schedule: [
      ["14:00", "Primim hainele", "La masa cu jetoane"],
      ["14:45", "Deschidem standurile", "Pe categorii și mărimi"],
      ["15:30", "Colțul de ajustări", "Nasturi și tivuri"],
      ["17:00", "Strângem împreună", "Sortăm ce a rămas"],
    ],
    places: [["Curtea Fir cu Fir", "Strada Crișan 11, Arad"]],
    rsvp: [
      "De câte umerașe ai nevoie?",
      "Spune-ne câte haine aduci și dacă vrei să ajuți o oră la primire sau la croitorie.",
    ],
    dress: [
      "Probe ușoare",
      "O bluză subțire ajută când probezi o jachetă. Adu și o sacoșă pentru ce iei acasă.",
      ["#334F86", "#E88CA9", "#DDB06B", "#F3E1DA"],
    ],
    questions: [
      [
        "Cum folosesc jetoanele?",
        "Un jeton îți dă dreptul să iei o piesă. La standuri nu se folosesc bani.",
      ],
      [
        "Ce se întâmplă cu hainele rămase?",
        "Le poți lua înapoi la ora 17 sau le poți lăsa pentru garderoba socială din cartier.",
      ],
    ],
  }),
  vecini: examples({
    story: [
      "De la o poartă la alta",
      "La numărul trei se coc plăcinte, la șapte se face limonadă, iar de la nouă vin mesele lungi. Punem totul în curtea comună și ne așezăm lângă cineva pe care încă nu îl cunoaștem.",
      "Cei noi pe stradă sunt invitații noștri de onoare.",
    ],
    countdown: "Până întindem fețele de masă",
    scheduleTitle: "Sâmbăta vecinilor",
    schedule: [
      ["16:00", "Pregătim curtea", "Așezăm mesele"],
      ["17:00", "Jocurile copiilor", "În colțul cu cretă"],
      ["18:00", "Masa comună", "Fiecare aduce ce poate"],
      ["20:00", "Fotografia străzii", "Sub stegulețe"],
    ],
    places: [["Curtea comună", "Aleea Mică 9, Sibiu"]],
    rsvp: [
      "Mai aducem un scaun?",
      "Spune-ne câți veniți, inclusiv copiii. Dacă aduci ceva de mâncare, lasă-ne și numele preparatului.",
    ],
    dress: [
      "Zi de vară",
      "Vino în haine de plimbare. Dacă vrei să intri în jocul culorilor, alege galben, roșu sau albastru.",
      ["#C73532", "#23468A", "#F3C542", "#F8EAC8"],
    ],
    questions: [
      [
        "Pot veni dacă nu gătesc?",
        "Sigur. Poți așeza farfuriile, aduce un joc sau pur și simplu sta la masă cu noi.",
      ],
      [
        "Cum aflăm ce conțin preparatele?",
        "Lângă fiecare platou, cel care l-a adus completează o fișă cu ingredientele.",
      ],
    ],
  }),
} satisfies Record<Obste, ReturnType<typeof examples>>;
const topics: Record<Obste, string> = {
  capsuni: "ferme fermă fructe cules copii căpșună plantație",
  tractor:
    "ferme fermă agricultură demonstrație tractoare utilaje câmp cooperativă fermieri",
  prisaca: "ferme fermă miere albine stupină apicultori atelier vizită",
  dalii: "ferme fermă flori buchete grădină florărie atelier cules",
  teasc: "ferme fermă recoltă mere cules livadă presă suc festival",
  ghiozdan: "ONG donații rechizite școală elevi ghiozdane voluntari",
  puiet:
    "ONG ONG-uri asociații voluntariat plantare împădurire copaci pădure voluntari",
  culoar: "ONG înot bazin maraton ștafetă sport copii",
  maluri:
    "ONG ONG-uri asociații voluntariat curățenie ecologizare deșeuri râu natură",
  bibliobuz: "ONG lectură donație cărți bibliotecă mobilă școală sate",
  adunare:
    "asociații asociație ONG adunare generală membri AGA ședință vot raport buget",
  binoclu: "asociații natură club păsări ornitologie excursie birdwatching",
  olarit: "asociații meșteri atelier lut ceramică artizani olari tradiție",
  fatada: "asociații arhitectură tur ghidat patrimoniu restaurare case",
  scara:
    "asociații asociație de proprietari locatari bloc cartier comunitate vecini întâlnire",
  reparatii:
    "comunitate cartier voluntari reparații atelier vecini repair cafe reciclare",
  seminte: "comunitate grădină urbană răsaduri schimb plic semințe",
  proiector: "comunitate film cinema proiecție parc familie",
  troc: "comunitate haine modă târg schimb troc reutilizare",
  vecini: "comunitate picnic petrecere stradă vecini cartier familie",
};
export function obsteSearchTerms(id: string) {
  return isObste(id) ? `obște ${topics[id]}` : "";
}
