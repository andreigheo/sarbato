import { examples } from "./programme";
export const rost = {
  colac: {
    event: "wedding",
    name: "Colacul mirilor",
    description: "Nuntă românească · Împletituri aurii și in natur",
    action: "Treci prin împletitură",
    names: "Lia & Pavel",
    eyebrow: "Vă poftim la nunta noastră",
    button: "Venim la nuntă",
    agenda: "Rânduiala nunții",
    accent: "#723917",
    background: "#412711",
    surface: "#FAF1DF",
    text: "#3C261C",
    foil: "#795022",
  },
  brancovenesc: {
    event: "wedding",
    name: "Pridvorul de la lac",
    description: "Nuntă la palat · Arcade brâncovenești în acuarelă",
    action: "Deschide porțile",
    names: "Teodora & Mihnea",
    eyebrow: "Ne cununăm la Mogoșoaia",
    button: "Voi fi acolo",
    agenda: "Cununia și cina",
    accent: "#30513C",
    background: "#193629",
    surface: "#FBF5E9",
    text: "#25362D",
    foil: "#803F2A",
  },
  naframa: {
    event: "wedding",
    name: "Năframa din Mărginime",
    description:
      "Nuntă în Mărginimea Sibiului · Gravură alb-negru și fir de aur",
    action: "Desfă năframa",
    names: "Oana & Radu",
    eyebrow: "Vă chemăm la joc în sat",
    button: "Venim la joc",
    agenda: "Din sat la șură",
    accent: "#F7D69A",
    background: "#19191A",
    surface: "#191A1A",
    text: "#FFF9EF",
    foil: "#E5C488",
  },
  lautari: {
    event: "wedding",
    name: "Vals pe Calea Victoriei",
    description: "Nuntă în București · Lăutari și catifea în stil interbelic",
    action: "Trage arcușul",
    names: "Clara & Filip",
    eyebrow: "O seară în Bucureștiul vechi",
    button: "Confirm prezența",
    agenda: "Seara noastră",
    accent: "#FFDC96",
    background: "#44101C",
    surface: "#4C1421",
    text: "#FFF3DA",
    foil: "#F6C781",
  },
  dunare: {
    event: "wedding",
    name: "Lotca de la apus",
    description:
      "Nuntă în Delta Dunării · Afiș de călătorie în turcoaz și caisă",
    action: "Dă drumul lotcii",
    names: "Irina & Luca",
    eyebrow: "Nunta noastră în Deltă",
    button: "Vin în Deltă",
    agenda: "Traversarea și nunta",
    accent: "#005355",
    background: "#063B43",
    surface: "#FFEAD7",
    text: "#183D40",
    foil: "#833C27",
  },
  ursitoare: {
    event: "baptism",
    name: "Cele trei ursitoare",
    description: "Botez de fetiță · Basm românesc în indigo și aur",
    action: "Aprinde steaua",
    names: "Ileana",
    eyebrow: "Botezul fetiței noastre",
    button: "Voi fi acolo",
    agenda: "Seara de poveste",
    accent: "#FFE29C",
    background: "#191339",
    surface: "#1B1745",
    text: "#FFF6E6",
    foil: "#EED198",
  },
  calut: {
    event: "baptism",
    name: "Căluțul din șură",
    description: "Botez de băiețel · Sat transilvănean din jucării de lemn",
    action: "Dă avânt căluțului",
    names: "Andrei",
    eyebrow: "Botezul băiețelului nostru",
    button: "Vin la botez",
    agenda: "Ziua lui Andrei",
    accent: "#225449",
    background: "#153934",
    surface: "#E3F7EC",
    text: "#193932",
    foil: "#89351C",
  },
  sanziene: {
    event: "baptism",
    name: "Coroană de sânziene",
    description: "Botez de vară · Ierbar românesc cu flori galbene",
    action: "Deschide coronița",
    names: "Ana",
    eyebrow: "Botezul micuței noastre",
    button: "Vin în grădină",
    agenda: "Ziua din grădină",
    accent: "#655014",
    background: "#433314",
    surface: "#FFFAE3",
    text: "#3A331B",
    foil: "#536029",
  },
  saniuta: {
    event: "baptism",
    name: "Săniuța din Carpați",
    description: "Botez de iarnă · Ursuleț în cojocel din lână împâslită",
    action: "Lasă fulgul să cadă",
    names: "Vlad",
    eyebrow: "Botezul nostru de iarnă",
    button: "Venim la cabană",
    agenda: "Programul de iarnă",
    accent: "#214F74",
    background: "#143456",
    surface: "#EAF6FF",
    text: "#1D344E",
    foil: "#80332B",
  },
  scalda: {
    event: "baptism",
    name: "Petale pentru prima scaldă",
    description: "Botez și băița de a doua zi · Pastel cu bujori și busuioc",
    action: "Presară petalele",
    names: "Sofia",
    eyebrow: "Două zile cu Sofia",
    button: "Confirm participarea",
    agenda: "Botezul și băița",
    accent: "#893547",
    background: "#542031",
    surface: "#FFF0EA",
    text: "#472532",
    foil: "#7F4245",
  },
} as const;
export type Rost = keyof typeof rost;
export function isRost(id: string): id is Rost {
  return Object.hasOwn(rost, id);
}
export const rostDates = {
  colac: {
    date: "10 iulie 2027",
    iso: "2027-07-10",
    deadline: "10 iunie 2027",
  },
  brancovenesc: {
    date: "4 septembrie 2027",
    iso: "2027-09-04",
    deadline: "4 august 2027",
  },
  naframa: {
    date: "18 septembrie 2027",
    iso: "2027-09-18",
    deadline: "18 august 2027",
  },
  lautari: {
    date: "2 octombrie 2027",
    iso: "2027-10-02",
    deadline: "2 septembrie 2027",
  },
  dunare: { date: "12 iunie 2027", iso: "2027-06-12", deadline: "12 mai 2027" },
  ursitoare: {
    date: "9 octombrie 2027",
    iso: "2027-10-09",
    deadline: "25 septembrie 2027",
  },
  calut: { date: "22 mai 2027", iso: "2027-05-22", deadline: "8 mai 2027" },
  sanziene: {
    date: "26 iunie 2027",
    iso: "2027-06-26",
    deadline: "12 iunie 2027",
  },
  saniuta: {
    date: "16 ianuarie 2027",
    iso: "2027-01-16",
    deadline: "5 ianuarie 2027",
  },
  scalda: { date: "29 mai 2027", iso: "2027-05-29", deadline: "15 mai 2027" },
} satisfies Record<Rost, { date: string; iso: string; deadline: string }>;
export const rostCopy = {
  colac: examples({
    story: [
      "De la cuptor la masa mare",
      "În ajunul nunții, mama și nașa vor pune împreună aluatul la dospit. Noi ne-am luat în grijă împletitura. Am făcut câteva încercări și, spre bucuria vecinilor, pe toate le-am împărțit peste gard.",
      "Vă așteptăm la Botoșani, împreună cu părinții și cu nașii noștri, Lidia și Costel.",
    ],
    countdown: "Până scoatem colacii din cuptor",
    scheduleTitle: "Sâmbăta noastră",
    schedule: [
      ["14:00", "Primirea nașilor", "În curtea părintească"],
      ["16:00", "Cununia religioasă", "Biserica din centru"],
      ["18:00", "Pâine și sare", "La intrarea în grădină"],
      ["19:30", "Masa mare", "Sub bolta de viță"],
    ],
    places: [
      ["Casa părinților", "Strada Livezii 12, Botoșani"],
      ["Biserica din centru", "Strada Marchian 8, Botoșani"],
      ["Grădina cu Nuci", "Strada Viilor 24, Botoșani"],
    ],
    rsvp: [
      "Vă păstrăm loc la masă?",
      "Lăsați-ne numele celor care vin și câte porții pentru copii să pregătim.",
    ],
    dress: [
      "Culori de vară",
      "Am ales in și bumbac pentru după-amiaza în grădină. Luați și ceva subțire pentru seară.",
      ["#814626", "#C49751", "#94A083", "#F7EBD1"],
    ],
    questions: [
      [
        "Putem veni direct la biserică?",
        "Sigur. Ne găsiți la intrare de la ora 15:45.",
      ],
      [
        "Unde se ține masa dacă plouă?",
        "În șura de lângă grădină, la aceeași adresă.",
      ],
    ],
  }),
  brancovenesc: examples({
    story: [
      "La capătul aleii",
      "Pe banca de lângă lac am desenat cândva pe spatele unui bilet cum ne-am dori să arate casa noastră. Fiecare a început cu altă cameră, dar amândoi i-am făcut pridvor.",
      "Cu nașii noștri, Ada și Sorin, vă invităm să ne fiți martori la cununia civilă.",
    ],
    countdown: "Până ne vedem sub arcade",
    scheduleTitle: "O după-amiază pe malul lacului",
    schedule: [
      ["15:30", "Limonadă în grădină", "La poarta verde"],
      ["16:00", "Cununia civilă", "Sub arcade"],
      ["17:00", "Fotografii", "Pe aleea de lângă lac"],
      ["19:00", "Cina și primul dans", "În salon"],
    ],
    places: [["Vila cu Arcade", "Strada Lacului 14, Mogoșoaia, Ilfov"]],
    rsvp: [
      "Ne vedem sub arcade?",
      "Spuneți-ne dacă veniți și la cununie și dacă doriți loc în microbuzul din București.",
    ],
    dress: [
      "Eleganță de grădină",
      "Ținută de cocktail și pantofi potriviți pentru aleile pietruite.",
      ["#315241", "#B46B4B", "#DAC098", "#FFF9ED"],
    ],
    questions: [
      [
        "De unde pleacă microbuzul?",
        "De la stația de metrou Străulești, ieșirea spre terminal, la ora 14:45.",
      ],
      [
        "Se schimbă locația după cununie?",
        "Rămânem în aceeași grădină. Salonul se află la câțiva pași.",
      ],
    ],
  }),
  naframa: examples({
    story: [
      "Un colț de năframă",
      "În fotografia de nuntă a bunicilor, mireasa ține într-o mână buchetul și în cealaltă o năframă. Am găsit-o călcată și împăturită între două fețe de masă. O voi purta la cununie.",
      "Ne sunt alături părinții, nașii Maria și Ilie și, sperăm, voi.",
    ],
    countdown: "Până ne întoarcem în sat",
    scheduleTitle: "Nunta de la Sibiel",
    schedule: [
      ["14:30", "Alaiul", "De la casa miresei"],
      ["15:00", "Cununia", "În biserica satului"],
      ["17:00", "Jocul de bun venit", "În curtea șurii"],
      ["18:30", "Cina", "La mesele lungi"],
    ],
    places: [
      ["Casa miresei", "Strada Principală 34, Sibiel"],
      ["Biserica satului", "Strada Bisericii 2, Sibiel"],
      ["Șura cu Mesteceni", "Strada Râului 7, Sibiel"],
    ],
    rsvp: [
      "Cine vine cu noi la Sibiel?",
      "Scrieți-ne câți sunteți și dacă vă căutăm o cameră la una dintre pensiunile din sat.",
    ],
    dress: [
      "Alb, negru și fir auriu",
      "Cine are o ie sau un pieptar de acasă e binevenit să le îmbrace. Portul popular e opțional.",
      ["#201F20", "#F9F5ED", "#BA965A", "#81807A"],
    ],
    questions: [
      [
        "Se merge mult pe jos?",
        "Alaiul merge încet, cam un sfert de oră. Puteți aștepta și la biserică.",
      ],
      [
        "Putem lăsa mașina la șură?",
        "Da, parcarea din spate rămâne deschisă până duminică la prânz.",
      ],
    ],
  }),
  lautari: examples({
    story: [
      "Trei pași la stânga",
      "În sufrageria noastră încap exact trei pași de vals până la bibliotecă. După o lună de repetiții, abia așteptăm să încercăm într-o sală adevărată.",
      "Alături de nașii Elena și Tudor, vă invităm la cununie și la o seară cu taraf.",
    ],
    countdown: "Până la primul vals",
    scheduleTitle: "De la biserică în sala de bal",
    schedule: [
      ["16:00", "Cununia religioasă", "Biserica Albă"],
      ["18:30", "Primirea oaspeților", "În foaier"],
      ["19:30", "Valsul mirilor", "Sub candelabru"],
      ["21:00", "Taraful", "Joc în sala mare"],
    ],
    places: [
      ["Biserica Albă", "Calea Victoriei 110, București"],
      ["Salonul Vechi", "Calea Victoriei 84, București"],
    ],
    rsvp: [
      "Cu cine împărțim ringul?",
      "Spuneți-ne cine vine și ce melodie v-ar ridica de la masă.",
    ],
    dress: [
      "Ținută de seară",
      "Un papion, o broșă sau o pereche de mănuși pot aduce un pic din farmecul anilor ’30.",
      ["#61192B", "#D6A75A", "#181516", "#FFF0D7"],
    ],
    questions: [
      [
        "Este loc de parcare la salon?",
        "Salonul nu are parcare proprie. Vă recomandăm să veniți cu taxiul.",
      ],
      [
        "Putem veni cu cei mici?",
        "Da, la etaj avem o cameră de joacă. Scrieți-ne câți copii vin.",
      ],
    ],
  }),
  dunare: examples({
    story: [
      "Pe același mal",
      "Luca a crescut la Dunăre, iar eu am văzut prima dată Delta din lotca tatălui lui. Ne întoarcem la Crișan, pe pontonul unde ne-am făcut prima fotografie împreună.",
      "Nașii noștri, Paula și Dan, vă așteaptă la debarcader. Noi vă întâmpinăm la celălalt capăt al drumului.",
    ],
    countdown: "Până ne vedem pe ponton",
    scheduleTitle: "De la Tulcea la Crișan",
    schedule: [
      ["12:00", "Întâlnirea în port", "La pontonul rezervat"],
      ["12:30", "Plecare cu barca", "Spre pensiune"],
      ["17:00", "Ceremonia simbolică", "Pe malul apei"],
      ["19:00", "Cina la apus", "Pe terasă"],
    ],
    places: [
      ["Pontonul de plecare", "Strada Portului 6, Tulcea"],
      ["Casa dintre Sălcii", "Strada Principală 42, Crișan, Tulcea"],
    ],
    rsvp: [
      "Câte locuri oprim în barcă?",
      "Scrieți-ne dacă veniți cu transferul din Tulcea, câte nopți rămâneți și dacă preferați un meniu fără pește.",
    ],
    dress: [
      "Pe malul Dunării",
      "Haine ușoare, încălțăminte cu talpă joasă și un șal pentru seara pe ponton.",
      ["#116565", "#F19272", "#FFE9B3", "#467D84"],
    ],
    questions: [
      [
        "Când ne întoarcem la Tulcea?",
        "Duminică la ora 11 pleacă barca de la pontonul pensiunii.",
      ],
      [
        "Putem veni de vineri?",
        "Da. Scrieți-ne înainte să rezervați transportul și verificăm camerele disponibile.",
      ],
    ],
  }),
  ursitoare: examples({
    story: [
      "Trei urări pentru Ileana",
      "De când s-a născut Ileana, bunica îi urează în fiecare seară să aibă mintea limpede, inima bună și curaj să plece în lume. Am scris cele trei urări pe prima pagină a albumului ei.",
      "Noi, Diana și Lucian, alături de nașii Adela și Victor, vă invităm să umpleți paginile următoare.",
    ],
    countdown: "Până la botezul Ilenei",
    scheduleTitle: "De la slujbă la ursitoare",
    schedule: [
      ["13:00", "Botezul Ilenei", "La biserica din parc"],
      ["15:00", "Masa de botez", "În salonul de la parter"],
      ["17:00", "Sosesc ursitoarele", "Poveste pentru cei mici"],
      ["18:00", "Tortul", "Lângă masa cu urări"],
    ],
    places: [
      ["Biserica din parc", "Strada Parcului 6, Piatra Neamț"],
      ["Salonul cu Stele", "Strada Florilor 15, Piatra Neamț"],
    ],
    rsvp: [
      "Cine vine la poveste?",
      "Scrieți-ne câte locuri rezervăm și vârstele celor mici, ca să le pregătim perne lângă scenă.",
    ],
    dress: [
      "O stea aurie",
      "Am ales pentru seară nuanțe de cer și mici detalii aurii. Purtați ce vă face plăcere.",
      ["#27214C", "#8075A9", "#E4BB62", "#FDF4D8"],
    ],
    questions: [
      [
        "Când putem scrie în album?",
        "Albumul va fi deschis de la ora 15, lângă intrarea în salon.",
      ],
      [
        "Avem loc pentru cărucior?",
        "Da, intrarea din curte are rampă și în hol este loc de parcare pentru cărucioare.",
      ],
    ],
  }),
  calut: examples({
    story: [
      "Dintr-o bucată de tei",
      "În șura bunicului, între două scaune de reparat, a apărut într-o iarnă un căluț de lemn. Nașa i-a pictat șaua în roșu, iar Andrei îi mângâie coama de fiecare dată când trecem pe lângă el.",
      "Raluca și Mircea, împreună cu nașii Iulia și Horia, vă cheamă la botezul lui Andrei.",
    ],
    countdown: "Până ajungem la bunici",
    scheduleTitle: "Sâmbătă în sat",
    schedule: [
      ["11:00", "Slujba de botez", "Biserica satului"],
      ["12:00", "Poza cu bunicii", "La poarta bisericii"],
      ["13:00", "Prânz în șură", "La Casa cu Tei"],
      ["15:30", "Joacă și tort", "În curte"],
    ],
    places: [
      ["Biserica satului", "Strada Principală 15, Cund, Mureș"],
      ["Casa cu Tei", "Strada Principală 53, Cund, Mureș"],
    ],
    rsvp: [
      "Vă așteptăm la prânz?",
      "Spuneți-ne câți veniți, câte scaune înalte să aducem și dacă sunt alergii de care să ținem cont.",
    ],
    dress: [
      "Haine de duminică",
      "Puteți veni în cămăși de in sau în rochii lejere. Pentru copii, luați și haine de joacă.",
      ["#397465", "#B8432A", "#CB9958", "#E6F4DB"],
    ],
    questions: [
      [
        "Ce fac copiii la prânz?",
        "Lângă mese au un covoraș de joacă și un sat din cuburi de lemn.",
      ],
      [
        "E loc pentru un pui de somn?",
        "Am păstrat camera de lângă prispă pentru bebeluși și părinți.",
      ],
    ],
  }),
  sanziene: examples({
    story: [
      "Florile de pe deal",
      "În fiecare iunie, bunica ne împletea coronițe din florile culese pe deal. Anul acesta a pregătit una mică de tot, să încapă lângă botoșeii Anei.",
      "Vă invităm la botez, noi, Sanda și Codrin, împreună cu nașii Ruxandra și Matei.",
    ],
    countdown: "Până înfloresc sânzienele",
    scheduleTitle: "O zi în Țara Făgărașului",
    schedule: [
      ["12:00", "Botezul Anei", "În biserica de lângă râu"],
      ["13:30", "Primirea în grădină", "La umbra merilor"],
      ["14:00", "Masa în familie", "În foișor"],
      ["16:00", "Împletim coronițe", "Cu bunica Ana"],
    ],
    places: [
      ["Biserica de lângă râu", "Strada Râului 7, Sâmbăta de Sus"],
      ["Grădina Bunicii", "Strada Livezii 18, Sâmbăta de Sus"],
    ],
    rsvp: [
      "Cine vine în grădină?",
      "Lăsați-ne numărul de adulți și copii și spuneți-ne dacă aveți nevoie de transport după slujbă.",
    ],
    dress: [
      "Galben de sânziene",
      "O panglică galbenă sau o floare la rever va arăta tare frumos la poza de familie.",
      ["#E8BB36", "#849654", "#F6DEA0", "#FFFCED"],
    ],
    questions: [
      [
        "Trebuie să aducem flori?",
        "Nu, bunica a pregătit flori și panglici pentru fiecare copil.",
      ],
      [
        "Unde ne adunăm dacă plouă?",
        "Foișorul are loc pentru toți și se poate închide pe laturi.",
      ],
    ],
  }),
  saniuta: examples({
    story: [
      "Un cojocel pe măsură",
      "Lui Vlad îi e încă mare cojocelul primit de la nași. Până îi vine bine, îl poartă cu multă seriozitate ursulețul lui, primul pasager al săniuței roșii.",
      "Cu drag, Mădălina și Bogdan, alături de nașii Otilia și Cezar, vă invită la botezul lui Vlad.",
    ],
    countdown: "Până la botezul lui Vlad",
    scheduleTitle: "Din sat la cabană",
    schedule: [
      ["11:30", "Botezul", "Biserica din centru"],
      ["12:30", "Întâlnire la microbuz", "În parcarea de la biserică"],
      ["13:00", "Prânzul", "La cabană, lângă sobă"],
      ["16:00", "Tort și mere coapte", "În salon"],
    ],
    places: [
      ["Biserica din centru", "Strada Bisericii 5, Fundata"],
      ["Cabana cu Brazi", "Strada Principală 26, Fundata"],
    ],
    rsvp: [
      "Vă luăm cu microbuzul?",
      "Trimiteți-ne numărul celor care vin la masă și câte locuri doriți pentru drumul la cabană.",
    ],
    dress: [
      "La căldura sobei",
      "Bocanci pentru zăpadă și încălțăminte de schimb pentru salonul încălzit.",
      ["#254F71", "#9FC8E7", "#A53930", "#F7FBFD"],
    ],
    questions: [
      [
        "Putem lăsa bagajele înainte de botez?",
        "Da, gazdele sunt la cabană de la ora 10.",
      ],
      [
        "Avem transport la întoarcere?",
        "Microbuzul coboară în sat la orele 17 și 19.",
      ],
    ],
  }),
  scalda: examples({
    story: [
      "Un bujor de la fiecare",
      "În grădina noastră cresc doi bujori, câte unul de la fiecare bunică. Am păstrat câteva petale pentru băița pe care nașa i-o va face Sofiei a doua zi după botez.",
      "Noi, Lavinia și Sebastian, împreună cu nașii Laura și Dinu, vă invităm să sărbătorim în familie.",
    ],
    countdown: "Până la botezul Sofiei",
    scheduleTitle: "Sâmbătă și duminică",
    schedule: [
      ["12:00", "Sâmbătă, 29 mai · Botezul", "Biserica din grădină"],
      ["14:00", "Prânzul de sâmbătă", "La Casa Rozelor"],
      ["17:00", "Tortul Sofiei", "Pe terasă"],
      ["11:00", "Duminică, 30 mai · Băița", "Acasă la Sofia"],
    ],
    places: [
      ["Biserica din grădină", "Strada Rozelor 9, Craiova"],
      ["Casa Rozelor", "Strada Parcului 27, Craiova"],
      ["Acasă la Sofia", "Strada Lalelelor 4, Craiova"],
    ],
    rsvp: [
      "În ce zile ne vedem?",
      "Spuneți-ne câți veniți sâmbătă la botez și cine rămâne și duminică la băiță.",
    ],
    dress: [
      "Roz de bujor",
      "Pentru fotografie am ales tonuri de piersică și roz. Duminică ne îmbrăcăm lejer.",
      ["#B55064", "#F5AAA3", "#E6BE96", "#FFF3EC"],
    ],
    questions: [
      [
        "Putem veni doar sâmbătă?",
        "Desigur. Băița de duminică este pentru cei care mai pot rămâne puțin.",
      ],
      [
        "Ce aducem la băiță?",
        "Nașa a pregătit totul. Vă așteptăm cu o urare pentru Sofia.",
      ],
    ],
  }),
} satisfies Record<Rost, ReturnType<typeof examples>>;

const motifs: Record<Rost, string> = {
  colac: "colaci pâine nași Moldova",
  brancovenesc: "cununie civilă Mogoșoaia grădină palat",
  naframa: "port popular Sibiu ie Sibiel Transilvania",
  lautari: "taraf vioară interbelic București",
  dunare: "lotcă barcă Crișan pelicani",
  ursitoare: "zâne stea ursit basm",
  calut: "căluț lemn jucării băiețel",
  sanziene: "flori galbene coroniță fetiță",
  saniuta: "ursuleț fulg de nea iarnă băiețel",
  scalda: "prima băiță a doua zi trandafiri fetiță",
};
export function rostSearchTerms(id: string) {
  return isRost(id)
    ? `rost românesc românească românești tradițional național ${motifs[id]}`
    : "";
}
