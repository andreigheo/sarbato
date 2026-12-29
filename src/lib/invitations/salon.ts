import { meleag, meleagCopy, meleagDates } from "./meleag";
import { vatra, vatraCopy, vatraDates } from "./vatra";
import { tinda, tindaCopy, tindaDates } from "./tinda";
import { sezatoare, sezatoareCopy, sezatoareDates } from "./sezatoare";
import { ulita, ulitaCopy, ulitaDates } from "./ulita";
import { colina, colinaCopy, colinaDates } from "./colina";
import { poiana, poianaCopy, poianaDates } from "./poiana";
import { livret, livretCopy, livretDates } from "./livret";
import { merinde, merindeCopy, merindeDates } from "./merinde";
import { gusturi, gusturiCopy, gusturiDates } from "./gusturi";
import { obste, obsteCopy, obsteDates } from "./obste";
import { puls, pulsCopy, pulsDates } from "./puls";
import { orizonturi, orizonturiCopy, orizonturiDates } from "./orizonturi";
import { datini, datiniCopy, datiniDates } from "./datini";
import { rost, rostCopy, rostDates } from "./rost";
import { dor, dorCopy, dorDates } from "./dor";
import { onda, ondaCopy, ondaDates } from "./onda";
import { gala, galaCopy, galaDates } from "./gala";
import { prism, prismCopy, prismDates } from "./prism";
import { ritm, ritmCopy, ritmDates } from "./ritm";
import { suita, suitaCopy, suitaDates } from "./suita";
import { scena, scenaCopy, scenaDates } from "./scena";
import { cent, centCopy, centDates } from "./cent";
import { atlas, atlasCopy, atlasDates } from "./atlas";
import { encore, encoreCopy, encoreDates } from "./encore";
import { examples } from "./programme";

export const salon = {
  decou: {
    event: "wedding",
    name: "Salonul de smarald",
    description: "Nuntă de seară · Malachit și alamă Art Deco",
    action: "Deschide salonul",
    names: "Diana & Andrei",
    eyebrow: "Vă invităm la nunta noastră",
    button: "Vin la nuntă",
    agenda: "Programul serii",
    accent: "#ECC982",
    background: "#071B16",
    surface: "#0D3228",
    text: "#FFF4DA",
    foil: "#DAB267",
  },
  maramures: {
    event: "wedding",
    name: "Zestrea din Maramureș",
    description: "Nuntă în Maramureș · Lemn sculptat și gravură",
    action: "Deschide lada",
    names: "Ileana & Ioan",
    eyebrow: "Nuntă pe Valea Izei",
    button: "Vin cu drag",
    agenda: "Rânduiala nunții",
    accent: "#73391B",
    background: "#B38354",
    surface: "#F6E6CB",
    text: "#4D2B19",
    foil: "#92552A",
  },
  lavanda: {
    event: "wedding",
    name: "Ora lavandei",
    description: "Nuntă în Provence · Pictură în ulei și mătase lila",
    action: "Descoperă Provence",
    names: "Irina & Vlad",
    eyebrow: "Cununie la apus",
    button: "Voi fi acolo",
    agenda: "Programul nunții",
    accent: "#533E74",
    background: "#C2B4CF",
    surface: "#F1EAF8",
    text: "#3E3058",
    foil: "#76538D",
  },
  ploaie: {
    event: "wedding",
    name: "Sub aceeași umbrelă",
    description: "Cununie civilă · Tuș negru și roșu stacojiu",
    action: "Ridică umbrela",
    names: "Ada & Radu",
    eyebrow: "Semnăm la starea civilă",
    button: "Vin la cununie",
    agenda: "Planul zilei",
    accent: "#A42125",
    background: "#202124",
    surface: "#F8F3E9",
    text: "#252123",
    foil: "#B42929",
  },
  safir: {
    event: "private_party",
    name: "Seara de logodnă",
    description: "Logodnă · Safir și diamante pe catifea",
    action: "Deschide cutia",
    names: "Eliza & Filip",
    eyebrow: "Sărbătorim logodna",
    button: "Vin la cină",
    agenda: "Detaliile serii",
    accent: "#D9E5FB",
    background: "#070E21",
    surface: "#0B1731",
    text: "#F1F5FF",
    foil: "#B2C8ED",
  },
  casmir: {
    event: "baptism",
    name: "Primii papucei",
    description: "Botez · Cașmir și lumină de dimineață",
    action: "Descoperă leagănul",
    names: "Matei",
    eyebrow: "Vă invităm la botezul lui",
    button: "Venim cu drag",
    agenda: "Programul zilei",
    accent: "#704B2E",
    background: "#CEBDA9",
    surface: "#F9EFDE",
    text: "#573923",
    foil: "#9A6937",
  },
  portelan: {
    event: "baptism",
    name: "Cuib de porțelan",
    description: "Botez · Porțelan pictat și flori de măr",
    action: "Deschide caseta",
    names: "Sofia",
    eyebrow: "Botezul fiicei noastre",
    button: "Vom fi acolo",
    agenda: "Ziua botezului",
    accent: "#814658",
    background: "#DDBDC4",
    surface: "#FBF0EE",
    text: "#603140",
    foil: "#A26950",
  },
  lauri: {
    event: "other",
    name: "Coroana de lauri",
    description: "Absolvire universitară · Gravură academică și aur",
    action: "Intră în aulă",
    names: "Promoția 2027",
    eyebrow: "Ceremonia de absolvire",
    button: "Confirm participarea",
    agenda: "Ordinea festivității",
    accent: "#153553",
    background: "#081F36",
    surface: "#F7EEDC",
    text: "#162D45",
    foil: "#946429",
  },
  vernissage: {
    event: "other",
    name: "Forma luminii",
    description: "Vernisaj de sculptură · Ultramarin și travertin",
    action: "Dezvelește lucrarea",
    names: "Contur",
    eyebrow: "Vernisaj de sculptură",
    button: "Rezerv un loc",
    agenda: "Tururile expoziției",
    accent: "#1C36A0",
    background: "#191F6A",
    surface: "#F7F3E9",
    text: "#172155",
    foil: "#9F482C",
  },
  forum: {
    event: "corporate",
    name: "Orașe vii",
    description: "Forum de afaceri · Arhitectură din sticlă și vegetație",
    action: "Descoperă atriul",
    names: "Orașe vii",
    eyebrow: "Forum de dezvoltare urbană",
    button: "Confirm participarea",
    agenda: "Agenda forumului",
    accent: "#9AE4CD",
    background: "#091E29",
    surface: "#0C2A36",
    text: "#E9FAFF",
    foil: "#80CEBE",
  },
  ...encore,
  ...atlas,
  ...cent,
  ...scena,
  ...suita,
  ...ritm,
  ...prism,
  ...gala,
  ...onda,
  ...dor,
  ...rost,
  ...datini,
  ...meleag,
  ...vatra,
  ...tinda,
  ...sezatoare,
  ...ulita,
  ...colina,
  ...poiana,
  ...livret,
  ...merinde,
  ...gusturi,
  ...obste,
  ...puls,
  ...orizonturi,
} as const;
export type Salon = keyof typeof salon;
export function isSalon(id: string): id is Salon {
  return Object.hasOwn(salon, id);
}

// Dates belong to the demonstration only. The editor keeps a host's own dates.
export const sampleDates: Partial<
  Record<Salon, { date: string; iso: string; deadline: string }>
> = {
  ...encoreDates,
  ...atlasDates,
  ...centDates,
  ...scenaDates,
  ...suitaDates,
  ...ritmDates,
  ...prismDates,
  ...galaDates,
  ...ondaDates,
  ...dorDates,
  ...rostDates,
  ...datiniDates,
  ...meleagDates,
  ...vatraDates,
  ...tindaDates,
  ...sezatoareDates,
  ...ulitaDates,
  ...colinaDates,
  ...poianaDates,
  ...livretDates,
  ...merindeDates,
  ...gusturiDates,
  ...obsteDates,
  ...pulsDates,
  ...orizonturiDates,
  lavanda: {
    date: "3 iulie 2027",
    iso: "2027-07-03",
    deadline: "3 iunie 2027",
  },
  ploaie: {
    date: "11 septembrie 2027",
    iso: "2027-09-11",
    deadline: "12 august 2027",
  },
  lauri: {
    date: "25 iunie 2027",
    iso: "2027-06-25",
    deadline: "11 iunie 2027",
  },
  vernissage: {
    date: "16 septembrie 2027",
    iso: "2027-09-16",
    deadline: "10 septembrie 2027",
  },
  forum: {
    date: "23 septembrie 2027",
    iso: "2027-09-23",
    deadline: "16 septembrie 2027",
  },
};
export const salonCopy = {
  ...encoreCopy,
  ...atlasCopy,
  ...centCopy,
  ...scenaCopy,
  ...suitaCopy,
  ...ritmCopy,
  ...prismCopy,
  ...galaCopy,
  ...ondaCopy,
  ...dorCopy,
  ...rostCopy,
  ...datiniCopy,
  ...meleagCopy,
  ...vatraCopy,
  ...tindaCopy,
  ...sezatoareCopy,
  ...ulitaCopy,
  ...colinaCopy,
  ...poianaCopy,
  ...livretCopy,
  ...merindeCopy,
  ...gusturiCopy,
  ...obsteCopy,
  ...pulsCopy,
  ...orizonturiCopy,
  decou: examples({
    story: [
      "Un dans în doi",
      "Am ales sala în care am luat prima lecție de dans. Când s-au aprins luminile în seara aceea, am văzut că rămăseserăm singuri pe ring.",
      "La nuntă vrem să dansăm cu voi până dimineață.",
    ],
    countdown: "Până la întâlnirea în salon",
    scheduleTitle: "Seara în salon",
    schedule: [
      ["18:30", "Cocktail de bun venit", "În foaierul hotelului"],
      ["19:15", "Primul dans", "Sub arcadele salonului"],
      ["19:30", "Cina de nuntă", "La mesele de lângă ring"],
      ["21:00", "Orchestra", "Primul set de swing"],
      ["23:30", "Tortul", "Pe terasa de la etaj"],
    ],
    places: [["Salonul de smarald", "Calea Victoriei, București"]],
    rsvp: [
      "Vă păstrăm loc la masă?",
      "Lăsați-ne numele celor care vin și o melodie pe care ați vrea să dansăm.",
    ],
    dress: [
      "Black tie",
      "Smoching sau rochie lungă, cu un detaliu de seară în tonuri de smarald sau șampanie.",
      ["#08281F", "#145A49", "#C7A365", "#E9D8AF", "#1B1917"],
    ],
    questions: [
      [
        "Cununia are loc în aceeași zi?",
        "Ceremonia va avea loc în familie, în ajun. Duminică ne vedem direct la hotel.",
      ],
      [
        "Putem rămâne peste noapte?",
        "Da. Am rezervat câteva camere pentru invitați. Scrieți-ne la confirmare dacă doriți una.",
      ],
    ],
  }),
  maramures: examples({
    story: [
      "Din casa bunicilor",
      "În lada de zestre a bunicii am găsit ștergarele pe care le-a țesut pentru ziua nunții noastre. Le vom pune la loc de cinste, în capul mesei.",
      "Vă așteptăm acasă, pe Valea Izei.",
    ],
    countdown: "Până la nuntă",
    scheduleTitle: "Din sat la masa mare",
    schedule: [
      ["12:00", "La casa miresei", "Ne întâlnim cu nașii și ceterașii"],
      ["13:00", "Cununia religioasă", "În biserica de lemn"],
      ["14:30", "Jocul din curte", "Hora de lângă șură"],
      ["16:00", "Masa mare", "În șura împodobită cu ștergare"],
    ],
    places: [
      ["Biserica de lemn", "Ieud, Maramureș"],
      ["Șura familiei", "Valea Izei, Ieud"],
    ],
    rsvp: [
      "Câți veniți la nuntă?",
      "Spuneți-ne dacă ajungeți de sâmbătă și câte locuri de cazare să căutăm în sat.",
    ],
    dress: [
      "Straie de sărbătoare",
      "Dacă aveți o ie sau o cămașă cu broderie, purtați-o cu drag. Pe uliță veți avea nevoie de încălțăminte comodă.",
      ["#683821", "#A0422C", "#B6823F", "#304937", "#F2DFBC"],
    ],
    questions: [
      [
        "Unde lăsăm mașina?",
        "La intrarea în sat vă așteaptă un văr de-al nostru care vă va îndruma spre parcare.",
      ],
      [
        "Cât mergem pe jos?",
        "De la biserică până la șură sunt zece minute. Pentru bunici am pregătit o mașină.",
      ],
    ],
  }),
  lavanda: examples({
    story: [
      "Într-o seară de iulie",
      "În prima noastră călătorie în Provence, am luat-o pe un drum de țară doar ca să vedem unde duce. La capăt era o casă de piatră cu o terasă spre câmp.",
      "Acolo vom rosti jurămintele, puțin înainte de apus.",
    ],
    countdown: "Până ne vedem în Provence",
    scheduleTitle: "Pe terasă, la apus",
    schedule: [
      ["17:30", "Sosirea la fermă", "Limonadă în curtea de piatră"],
      ["18:15", "Ceremonia", "La marginea câmpului"],
      ["19:00", "Fotografii", "Pe aleea de lavandă"],
      ["20:00", "Cina", "La masa lungă de pe terasă"],
    ],
    places: [["Casa de piatră", "Valensole, Provence, Franța"]],
    rsvp: [
      "Veniți în Provence?",
      "Lăsați-ne localitatea în care vă cazați și ora sosirii, ca să organizăm transportul spre fermă.",
    ],
    dress: [
      "Ținută de vară",
      "In, mătase și culori stinse. După apus, pe terasă prinde bine o jachetă subțire.",
      ["#4D3D69", "#917FB0", "#C4ADC9", "#E9B2A2", "#899274"],
    ],
    questions: [
      [
        "La ce oră pleacă microbuzul?",
        "La 17:00 din centrul satului. Vă comunicăm locul exact înainte de nuntă.",
      ],
      [
        "Cum citim orele din program?",
        "Toate orele sunt cele locale din Franța.",
      ],
    ],
  }),
  ploaie: examples({
    story: [
      "Ploua și atunci",
      "În ziua în care ne-am întâlnit, Radu avea o umbrelă roșie și eu aveam de mers trei stații pe jos. Am trecut de strada mea fără să observ.",
      "De data asta ne oprim la primărie.",
    ],
    countdown: "Până ne vedem în piață",
    scheduleTitle: "Planul de sâmbătă",
    schedule: [
      ["11:15", "În piață", "Ne găsiți sub umbrela roșie"],
      ["11:30", "Cununia civilă", "La etajul întâi al primăriei"],
      ["12:00", "Fotografii", "Pe străzile din centru"],
      ["13:00", "Prânz în familie", "La bistroul din pasaj"],
    ],
    places: [
      ["Primăria", "Piața Unirii, Oradea"],
      ["Bistroul din pasaj", "Pasajul Vulturul Negru, Oradea"],
    ],
    rsvp: [
      "Veniți și la prânz?",
      "Spuneți-ne dacă ajungeți la cununie, la bistro sau la amândouă.",
    ],
    dress: [
      "Un accent roșu",
      "O batistă, o eșarfă sau o pereche de pantofi roșii ar arăta minunat în fotografia de grup.",
      ["#171717", "#5D5B58", "#B9B4AF", "#F3EDE2", "#BC2529"],
    ],
    questions: [
      [
        "Unde ne vedem dacă plouă?",
        "În pasajul acoperit de lângă piață, la intrarea dinspre primărie.",
      ],
      ["Până la ce oră stăm?", "Am rezervat bistroul până la 16:00."],
    ],
  }),
  safir: examples({
    story: [
      "Am spus da",
      "Filip a ascuns inelul în buzunarul hainei și a așteptat până am rămas singuri pe terasă. A doua zi am sunat la restaurant să rezervăm masa cea mare.",
      "Voi sunteți primii cu care vrem să sărbătorim.",
    ],
    countdown: "Până la seara de logodnă",
    scheduleTitle: "O seară în familie",
    schedule: [
      ["18:00", "Aperitiv", "Pe terasa cu vedere spre parc"],
      ["18:45", "Un toast", "Alături de părinți"],
      ["19:00", "Cina", "În salonul mic"],
      ["21:00", "Desert și cafea", "În bibliotecă"],
    ],
    places: [["Salonul de lângă parc", "Strada Paris, București"]],
    rsvp: [
      "Vă așteptăm la cină",
      "Spuneți-ne cine vine și ce restricții alimentare să transmitem bucătarului.",
    ],
    dress: [
      "Albastru de seară",
      "Ținută de cocktail, în tonuri de albastru adânc, gri perlat și argintiu.",
      ["#0A1836", "#213D7D", "#6077AA", "#B3C1D5", "#E8F0FB"],
    ],
    questions: [
      [
        "Ați ales data nunții?",
        "Avem în minte o lună și un loc. Vă povestim la cină.",
      ],
      [
        "Aducem ceva?",
        "Ne-ar bucura o fotografie cu voi din ziua logodnei sau a nunții voastre.",
      ],
    ],
  }),
  casmir: examples({
    story: [
      "Un fir de cașmir",
      "Cât l-am așteptat pe Matei, mama a tricotat o pereche de papucei atât de mici încât încăpeau în palma mea. I-am păstrat pentru ziua botezului.",
      "Vă invităm să-l cunoașteți și să ne fiți aproape la biserică.",
    ],
    countdown: "Până ne întâlnim la biserică",
    scheduleTitle: "Duminica lui Matei",
    schedule: [
      ["10:45", "Întâlnirea cu nașii", "În curtea bisericii"],
      ["11:00", "Slujba de botez", "În biserica din cartier"],
      ["12:00", "Fotografii", "La umbra castanilor"],
      ["13:00", "Prânz în familie", "În sera încălzită"],
    ],
    places: [
      ["Biserica din cartier", "Strada Lungă, Brașov"],
      ["Sera cu castani", "Strada Grădinarilor, Brașov"],
    ],
    rsvp: [
      "Cine vine la prânz?",
      "Spuneți-ne câți adulți și copii vin și dacă să păstrăm loc pentru un cărucior.",
    ],
    dress: [
      "În culori calde",
      "Pentru o duminică în familie am ales ținute de zi în tonuri de miere, ovăz și scorțișoară.",
      ["#644126", "#AB7746", "#CBA676", "#E9DAC1", "#FBF3E6"],
    ],
    questions: [
      [
        "Este un loc pentru somnul copiilor?",
        "Da, camera de lângă seră este liniștită și are două pătuțuri.",
      ],
      ["La ce oră servim tortul?", "În jurul orei 15:00, după prânz."],
    ],
  }),
  portelan: examples({
    story: [
      "Prima ei amintire",
      "Nașa Sofiei a pictat două rândunele pe o casetă de porțelan. În ea vom pune brățara de la maternitate și câteva rânduri din ziua botezului.",
      "Scrieți-i și voi un gând pe care să-l citească atunci când va fi mare.",
    ],
    countdown: "Până la botez",
    scheduleTitle: "În ziua botezului",
    schedule: [
      ["12:00", "Sfântul Botez", "La biserica din centru"],
      ["13:00", "Fotografia de familie", "În curtea bisericii"],
      ["14:00", "Prânzul", "Pe veranda casei"],
      ["16:00", "Scrisori pentru Sofia", "La masa cu porțelanuri"],
    ],
    places: [
      ["Biserica din centru", "Piața Sfatului, Brașov"],
      ["Casa cu verandă", "Strada Castelului, Brașov"],
    ],
    rsvp: [
      "Ne vedem duminică?",
      "Vă rugăm să ne spuneți câte locuri rezervăm și vârsta copiilor care vin cu voi.",
    ],
    dress: [
      "Roz și verde pal",
      "Am ales culorile de pe caseta Sofiei pentru masa de prânz. Vă invităm să le purtați dacă vă plac.",
      ["#803E58", "#D3A0A8", "#F2DDDB", "#9BAE99", "#C6A36B"],
    ],
    questions: [
      [
        "Cum îi lăsăm o scrisoare?",
        "Veți găsi hârtie și plicuri pe verandă, lângă caseta de porțelan.",
      ],
      [
        "Este accesibilă terasa cu căruciorul?",
        "Da, pe aleea laterală se ajunge pe verandă fără trepte.",
      ],
    ],
  }),
  lauri: examples({
    story: [
      "Ultimul curs",
      "Ne întoarcem în aula în care am deschis anul întâi. De data aceasta, locurile din primele rânduri sunt pentru părinții, profesorii și prietenii care ne-au însoțit până aici.",
      "Vă invităm la festivitatea de absolvire a promoției noastre.",
    ],
    countdown: "Până la primirea familiilor",
    scheduleTitle: "Festivitatea de absolvire",
    schedule: [
      ["09:00", "Primirea familiilor", "Acces prin intrarea principală"],
      ["10:00", "Deschiderea festivității", "Mesajul decanului"],
      ["10:30", "Apelul absolvenților", "În ordinea grupelor"],
      ["12:00", "Fotografia promoției", "Pe treptele facultății"],
    ],
    places: [["Aula universității", "Strada Mihail Kogălniceanu, Cluj-Napoca"]],
    rsvp: [
      "Rezervați locurile familiei",
      "Scrieți numele absolventului și numărul de invitați care vor lua loc în aulă.",
    ],
    dress: [
      "Ținută festivă",
      "Absolvenții ridică roba și toca din foaier. Pentru invitați recomandăm o ținută de zi elegantă.",
      ["#0F223E", "#284A70", "#A88D54", "#D9BB73", "#F3E8D0"],
    ],
    questions: [
      [
        "Când se ridică roba?",
        "Între 08:30 și 09:30, de la masa grupei din foaier.",
      ],
      [
        "Unde putem face fotografii?",
        "După fotografia promoției, curtea interioară rămâne deschisă pentru familii.",
      ],
    ],
  }),
  vernissage: examples({
    story: [
      "Piatra și golul",
      "Punctul de plecare al expoziției a fost o bucată de travertin străpunsă de apă. În jurul acelui gol au apărut primele trei sculpturi din serie.",
      "Vă invităm la o plimbare printre lucrări, împreună cu artista.",
    ],
    countdown: "Până la vernisaj",
    scheduleTitle: "Seara deschiderii",
    schedule: [
      ["18:00", "Deschiderea galeriei", "Intrarea prin curte"],
      ["18:30", "Cuvântul curatoarei", "În sala mare"],
      ["19:00", "Primul tur", "Fiecare lucrare, de la schiță la piatră"],
      ["20:00", "Al doilea tur", "Întrebări în atelier"],
    ],
    places: [["Galeria din curte", "Strada Pictor Arthur Verona, București"]],
    rsvp: [
      "Alegeți un tur",
      "Lăsați în mesaj ora turului la care doriți să participați și numărul de locuri.",
    ],
    dress: [
      "Ținută de galerie",
      "Vă recomandăm pantofi comozi pentru turul în picioare. Podeaua atelierului este din piatră.",
      ["#13268E", "#364ECC", "#C9603B", "#CFA783", "#EFE6D3"],
    ],
    questions: [
      [
        "Pot vizita expoziția fără tur?",
        "Da. Galeria rămâne deschisă până la ora 21:00.",
      ],
      [
        "Pot fotografia lucrările?",
        "Puteți fotografia fără bliț. Lăsați, vă rugăm, trepiedul la garderobă.",
      ],
    ],
  }),
  forum: examples({
    story: [
      "Cum măsurăm un cartier bun?",
      "La aceeași masă se întâlnesc dezvoltatori, investitori și administratori de spații publice. Vom analiza trei proiecte prin costurile de întreținere, accesul pietonal și suprafața de umbră.",
      "La final, fiecare grup va propune o investiție pentru cartierul studiat.",
    ],
    countdown: "Până la forum",
    scheduleTitle: "Agenda întâlnirii",
    schedule: [
      ["08:30", "Înregistrare și cafea", "În atriul central"],
      [
        "09:15",
        "Studiile de caz",
        "Prezentări susținute de echipele de proiect",
      ],
      ["10:30", "Mese de lucru", "Finanțare, mobilitate și spații verzi"],
      ["12:00", "Concluzii", "Propunerile grupurilor"],
      ["12:30", "Prânz și discuții", "Pe terasa de la etaj"],
    ],
    places: [["Centrul de conferințe", "Calea Floreasca, București"]],
    rsvp: [
      "Înscriere la forum",
      "Indicați organizația și masa de lucru la care doriți să participați.",
    ],
    dress: [
      "Ținută de afaceri",
      "Recomandăm o ținută business casual pentru prezentări și discuțiile în grupuri mici.",
      ["#0A2233", "#205262", "#4D827D", "#9BD9C8", "#D8E8E9"],
    ],
    questions: [
      [
        "Pot schimba masa de lucru?",
        "Da, la înregistrare, în limita locurilor disponibile.",
      ],
      [
        "Cum primesc materialele?",
        "În foaier veți găsi un cod de acces la studiile de caz și la fișele de lucru.",
      ],
    ],
  }),
} satisfies Record<Salon, ReturnType<typeof examples>>;
