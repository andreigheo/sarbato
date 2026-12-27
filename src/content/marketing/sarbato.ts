/** Conținutul public normativ pentru landing-ul Sarbato. */

export type Cta = {
  label: string;
  href: string;
  note?: string;
};

export const routes = {
  signIn: "/sign-in",
  createAccount: "/create-account",
  privacy: "/confidentialitate",
  terms: "/termeni",
  refunds: "/rambursari",
  cookies: "/cookies",
} as const;

export const primaryCta: Cta = {
  label: "Începe organizarea",
  href: routes.createAccount,
};

export const secondaryCta: Cta = {
  label: "Vezi produsul",
  href: "#produs",
};

export const signInCta: Cta = {
  label: "Autentificare",
  href: routes.signIn,
};

export const headerNav = [
  { label: "Produs", href: "/#produs" },
  { label: "Soluții", href: "/#solutii" },
  { label: "Prețuri", href: "/#abonamente" },
  { label: "Întrebări", href: "/#intrebari" },
  { label: "Despre noi", href: "/#despre" },
] as const;

export const heroInvitation = {
  label: "Invitație demonstrativă pentru The Assembly 2026",
  event: "The\nAssembly",
  recipient: "Pentru Mara",
  guest: "Mara",
  seeReply: "Vezi răspunsul în listă",
  open: "Deschide plicul",
  date: "16 octombrie 2026",
  venue: "Hala Atelier · București",
  schedule: "Programul serii",
  moments: [
    { time: "18:00", title: "Bun venit", scene: "arrival" },
    { time: "19:00", title: "Conversații", scene: "keynote" },
    { time: "20:30", title: "Cină", scene: "dinner" },
    { time: "22:00", title: "Concert live", scene: "performance" },
  ],
  respond: "Răspunde invitației",
  question: ["Mara,", "vii și tu?"],
  thanks: ["Te așteptăm,", "Mara!"],
  meeting: "16 octombrie, ora 18:00",
  yes: "Da, vin",
  reset: "Schimbă răspunsul",
  notice: "Demo Sarbato · Răspunsul nu se trimite",
} as const;

export const productFirstControlRoom = {
  name: "Product-first control room",
  category: "Sistem de operare pentru organizatori",
  title: "Tot evenimentul, într-un singur fir.",
  titleLines: ["Tot evenimentul,", "într-un singur fir."],
  lead: "Trimiți invitații, vezi cine vine și urmărești bugetul și programul în același loc.",
  previewLabel: "Previzualizare produs",
  aggregateLabel: "Date agregate · actualizare verificată",
  aggregateList: "Indicatori agregați",
  insufficientCohort: "Cohortă insuficientă",
  flowTitle: "Firul evenimentului",
  stages: [
    "Plan",
    "Invitații",
    "RSVP",
    "Logistică",
    "Furnizori",
    "Buget",
    "Ziua evenimentului",
  ],
  recommendedAction: {
    label: "Acțiune recomandată",
    title: "Trimite invitațiile",
    detail: "Încearcă invitația Marei și vezi unde apare răspunsul ei.",
    action: "Vezi invitația",
  },
  metricCards: [
    {
      key: "rsvp",
      proofKey: "rsvp",
      label: "RSVP",
      detail: "Răspunsuri primite",
      iconTone: "sage",
      barTone: "sage",
      action: "Vezi detalii",
      href: "#invitatii",
    },
    {
      key: "budget",
      proofKey: "procurement",
      aggregate: { label: "Rezervări", action: "Vezi ofertele", href: "#furnizori" },
      label: "Buget",
      detail: "Cheltuit până acum",
      iconTone: "ink",
      barTone: "sage",
      action: "Vezi bugetul",
      href: "#furnizori",
    },
    {
      key: "activities",
      proofKey: "planning",
      label: "Activități",
      detail: "De făcut astăzi",
      iconTone: "coral",
      barTone: "coral",
      action: "Vezi lista",
      href: "#planificare",
    },
    {
      key: "suppliers",
      proofKey: "wedding-day",
      aggregate: { label: "Eveniment", action: "Vezi programul", href: "#ziua-evenimentului" },
      label: "Furnizori",
      detail: "Confirmări în așteptare",
      iconTone: "ink",
      barTone: "sage",
      action: "Vezi furnizorii",
      href: "#furnizori",
    },
  ],
  solutionsIntro: {
    title: "De la plan la ziua evenimentului, fără rupturi.",
    lead: "Sarbato aduce planul, invitațiile, furnizorii, bugetul și coordonarea din ziua evenimentului într-un singur sistem. Încearcă exemplele de mai jos.",
  },
  example: "Exemplu",
  chapters: {
    planning: {
      id: "planificare",
      title: "Împarți sarcinile în echipă.",
      lead: "Stabilești cine se ocupă de fiecare sarcină și până când. O vezi și în calendar.",
      surfaceTitle: "Planul activităților",
      list: "Listă",
      calendar: "Calendar",
      month: "Octombrie",
      columns: ["Activitate", "Responsabil", "Termen", "Stare"],
      rows: [
        { task: "Trimite invitațiile", owner: "Comunicare", day: "1", status: "Finalizată", tone: "done" },
        { task: "Verifică răspunsurile", owner: "Coordonator", day: "9", status: "În progres", tone: "progress" },
        { task: "Finalizează meniul", owner: "Catering", day: "12", status: "De făcut", tone: "todo" },
        { task: "Confirmă transportul", owner: "Logistică", day: "14", status: "De făcut", tone: "todo" },
      ],
    },
    guests: {
      id: "invitatii",
      title: "Vezi cine a confirmat.",
      lead: "Invitații răspund fără cont. Lista ta se actualizează când primești un răspuns.",
      surfaceTitle: "Invitați",
      columns: ["Nume", "Segment", "Răspuns"],
      segment: "Echipă",
      waiting: "În așteptare",
      confirmed: "A confirmat",
      try: "Încearcă invitația Marei",
      back: "Înapoi la invitație",
      others: [
        { name: "Andrei", segment: "Parteneri", confirmed: true },
        { name: "Raluca", segment: "Clienți", confirmed: false },
        { name: "Vlad", segment: "Presă", confirmed: false },
      ],
    },
    commerce: {
      id: "furnizori",
      title: "De la ofertă la buget.",
      lead: "Compari ofertele și alegi furnizorul. Costul intră în buget, iar plata o faci direct către furnizor.",
      mobile: {
        lead: "Când accepți o ofertă, costul apare în buget. Plătești direct furnizorului.",
        showAll: "Vezi toate",
        collapse: "Restrânge",
        reserved: "Sumă rezervată",
        unreserved: "Nimic rezervat",
        contractAdded: "Adăugat",
        contractPending: "În așteptare",
        showBefore: "Vezi oferta inițială",
        showAfter: "Vezi oferta acceptată",
      },
      surfaceTitle: "Furnizori",
      availability: "Disponibilitate",
      rating: "Evaluare",
      paymentTerm: "Termen de plată",
      categoryFilter: "Categorie furnizori",
      allCategories: "Toate",
      previousVendor: "Furnizorul anterior",
      nextVendor: "Furnizorul următor",
      vendors: [
        { name: "Bright Vision", category: "Foto-video", availability: "Disponibil", stars: 4, term: "30 zile" },
        { name: "SoundPro", category: "Tehnic", availability: "Disponibil", stars: 5, term: "30 zile" },
        { name: "LightArt", category: "Lumini", availability: "Parțial", stars: 4, term: "15 zile" },
      ],
      starsLabel: "stele din 5",
      offer: "Ofertă",
      booking: "Rezervare",
      contract: "Contract",
      budget: "Buget",
      before: ["În analiză", "Neconfirmată", "Neasociat", "Fără angajament"],
      after: ["Acceptată", "Confirmată", "Asociat", "Sumă angajată"],
      showBefore: "Înainte de acceptare",
      showAfter: "După acceptare",
      venue: "Locație",
      stages: ["Planificat", "Rezervat", "Achitat"],
    },
    operations: {
      id: "ziua-evenimentului",
      title: "Știi ce se întâmplă acum și ce urmează.",
      lead: "Vezi programul serii, cine e online și ce furnizori au ajuns la locație.",
      now: "Acum",
      next: "Urmează",
      done: "Încheiat",
      collapse: "Restrânge",
      team: {
        title: "Echipă",
        expand: "Vezi toată echipa",
        summary: "Online",
        members: [
          { name: "Ioana Popescu", role: "Coordonare", photo: "ioana", status: "Online" },
          { name: "Radu Toma", role: "Logistică", photo: "radu", status: "Online" },
          { name: "Elena Dinu", role: "Catering", photo: "elena", status: "Online" },
          { name: "Andrei M.", role: "Tehnic", photo: "andrei", status: "Pe teren", away: true },
          { name: "Vlad M.", role: "Prezentator", photo: "vlad", status: "Pe teren", away: true },
        ],
      },
      suppliers: {
        title: "Furnizori",
        expand: "Vezi furnizorii",
        summary: "La locație",
        members: [
          { name: "Bright Vision", role: "Foto-video", status: "La locație" },
          { name: "SoundPro", role: "Tehnic", status: "La locație" },
          { name: "GastroPlus", role: "Catering", status: "Pe teren", away: true },
          { name: "City Events", role: "Transport", status: "Pe drum", away: true },
        ],
      },
      advance: "Vezi următorul moment",
      restart: "Reia programul",
    },
  },
  close: {
    title: "Un singur fir. Zero haos. Evenimente impecabile.",
  },
} as const;

export const assuranceItems = [
  {
    title: "Îl încerci fără presiune.",
    detail: "Plan gratuit, fără card.",
    accent: "coral",
  },
  {
    title: "Știi de la început.",
    detail: "Costul este clar înainte de plată.",
    accent: "sun",
  },
  {
    title: "Rămâi pentru că îți place.",
    detail: "Poți anula oricând.",
    accent: "sage",
  },
] as const;

export const serviceMarquee = [
  "Planificare",
  "Invitații",
  "RSVP",
  "Furnizori",
  "Buget",
  "Logistică",
  "Coordonare în timp real",
] as const;

export const hero = {
  title: "Fiecare eveniment are sute de detalii. Sarbato le ține împreună.",
  highlight: "Sarbato le ține împreună.",
  lead: "Creezi invitația, strângi confirmările, organizezi invitații, compari furnizorii, urmărești bugetul și coordonezi ziua evenimentului din același loc.",
  availability: "Disponibil acum pentru organizarea nunților",
  support:
    "Aceeași informație este folosită în modulele conectate, astfel încât fiecare decizie să aibă context.",
} as const;

export const showcaseStages = [
  {
    id: "plan",
    shortLabel: "Plan",
    navLabel: "Planificare",
    action: "Revizuiește următoarea etapă",
    detail:
      "Sarcinile, responsabilitățile și dependențele sunt pregătite pentru aprobare.",
    owner: "Organizator",
    deadline: "Termen: această săptămână",
    connected: ["Calendar", "Responsabili", "Plan B"],
    status: "Propunere pregătită",
    next: "Aprobă etapa",
  },
  {
    id: "rsvp",
    shortLabel: "RSVP",
    navLabel: "Invitați",
    action: "Verifică răspunsul primit",
    detail:
      "Preferințele declarate pot fi folosite pentru meniu, mese și logistică.",
    owner: "Organizator",
    deadline: "Termen: zilele acestea",
    connected: ["Meniuri", "Plan de mese", "Transport"],
    status: "Răspuns înregistrat",
    next: "Alocă la masă",
  },
  {
    id: "vendors",
    shortLabel: "Oferte",
    navLabel: "Furnizori",
    action: "Compară oferta revizuită",
    detail:
      "Versiunea ofertei păstrează contextul cererii, al rezervării și al bugetului.",
    owner: "Organizator",
    deadline: "Valabilitate: limitată",
    connected: ["Rezervare", "Contract", "Buget"],
    status: "Ofertă în revizuire",
    next: "Păstrează decizia",
  },
  {
    id: "event-day",
    shortLabel: "Acum",
    navLabel: "Ziua evenimentului",
    action: "Confirmă următorul moment",
    detail: "Echipa vede ce se întâmplă acum, ce urmează și ce trebuie pregătit.",
    owner: "Coordonator",
    deadline: "Stare: în desfășurare",
    connected: ["Desfășurător", "Echipă", "Incidente"],
    status: "Plan B confirmat",
    next: "Continuă desfășurătorul",
  },
] as const;

export const flow = {
  title: "Șapte etape. Un singur fir al deciziilor.",
  lead: "De la primul plan până la ultimul check-in, fiecare etapă preia contextul celei dinainte. Nu reconstruiești evenimentul în foi, liste și mesaje separate.",
  steps: [
    {
      id: "plan",
      label: "Plan",
      title: "Începi cu deciziile care dau direcție",
      description:
        "Prioritățile, responsabilul, termenul și dependențele rămân în aceeași etapă revizuită.",
      trigger: "Priorități definite",
      results: [
        "Calendarul primește termenele",
        "Echipa vede responsabilitățile",
        "Riscurile rămân lângă Planul B",
      ],
      next: "Planul aprobat pregătește informația care poate fi publicată",
    },
    {
      id: "invitation",
      label: "Invitație",
      title: "Transformi detaliile într-o experiență publică",
      description:
        "Alegi blocurile, imaginea, paleta și layoutul, apoi publici numai informația pregătită pentru invitați.",
      trigger: "Invitație publicată",
      results: [
        "Programul este ușor de găsit",
        "Detaliile logistice au un singur loc",
        "Formularul RSVP este pregătit",
      ],
      next: "Invitatul poate răspunde fără să își creeze cont",
    },
    {
      id: "rsvp",
      label: "RSVP",
      title: "Răspunsul devine logistică",
      description:
        "Confirmarea și preferințele intră în spațiul evenimentului fără liste paralele.",
      trigger: "RSVP primit",
      results: [
        "Starea invitatului se actualizează",
        "Meniul primește preferința",
        "Planul meselor cere alocarea",
        "Transportul primește cererea",
      ],
      next: "Următoarea acțiune: alocarea la masă",
    },
    {
      id: "logistics",
      label: "Logistică",
      title: "Cererea este vizibilă acolo unde se rezolvă",
      description:
        "Meniul, mesele, transportul și cazarea pornesc din răspunsurile primite, iar alocările rămân decizii explicite ale echipei.",
      trigger: "Preferințe colectate",
      results: [
        "Meniurile pot fi centralizate",
        "Mesele arată ce mai trebuie alocat",
        "Transportul și cazarea păstrează cererile",
      ],
      next: "Echipa vede excepțiile înainte să confirme furnizorii",
    },
    {
      id: "vendors",
      label: "Furnizori",
      title: "Oferta păstrează contextul",
      description:
        "Cererea, versiunea ofertei, rezervarea și impactul bugetar rămân legate.",
      trigger: "Ofertă revizuită",
      results: [
        "Rezervarea păstrează decizia",
        "Contractul rămâne asociat",
        "Bugetul urmărește angajamentul",
      ],
      next: "Oferta acceptată pregătește angajamentul de buget",
    },
    {
      id: "budget",
      label: "Buget",
      title: "Angajamentul rămâne lângă decizia care l-a creat",
      description:
        "Bugetul urmărește rezervările și documentele, fără ca Sarbato să încaseze sau să transfere plata către furnizor.",
      trigger: "Rezervare confirmată",
      results: [
        "Categoria păstrează angajamentul",
        "Documentul rămâne asociat",
        "Plata directă poate fi urmărită operațional",
      ],
      next: "Planul zilei folosește furnizorii și termenele confirmate",
    },
    {
      id: "event-day",
      label: "Ziua evenimentului",
      title: "Planul devine vedere operațională",
      description:
        "Desfășurătorul, check-in-ul, checklisturile și incidentele folosesc același context operațional.",
      trigger: "Moment confirmat",
      results: [
        "Acum și Urmează sunt clare",
        "Echipa vede ce trebuie pregătit",
        "Incidentul păstrează decizia",
      ],
      next: "Echipa continuă fără să reconstruiască planul",
    },
  ],
} as const;

export type ProductStory = {
  id: string;
  navLabel: string;
  title: string;
  lead: string;
  capabilities: readonly string[];
  stages: readonly string[];
  handoff: {
    input: string;
    output: string;
  };
  surface: "planning" | "guests" | "vendors" | "event-day";
  tone: "plain" | "coral" | "sun" | "plum";
};

export const productStories: readonly ProductStory[] = [
  {
    id: "planificare",
    navLabel: "Planificare",
    title: "Începi cu un plan pe care îl poți controla.",
    lead: "Sarbato transformă pregătirea într-o succesiune clară de sarcini, termene, responsabilități și decizii. Schimbările importante sunt revizuite înainte să intre în plan.",
    capabilities: [
      "Vezi ce urmează și de ce depinde",
      "Știi cine răspunde de fiecare acțiune",
      "Păstrezi riscurile și Planul B lângă decizie",
    ],
    stages: ["Plan", "Calendar", "Responsabili"],
    handoff: {
      input: "Priorități, termene și dependențe",
      output: "O etapă aprobată, gata să fie folosită mai departe",
    },
    surface: "planning",
    tone: "plain",
  },
  {
    id: "invitatii",
    navLabel: "Invitații și logistică",
    title: "Invitația arată ca evenimentul tău și lucrează pentru plan.",
    lead: "Alegi blocurile, imaginea, paleta și layoutul, apoi publici invitația, colectezi răspunsurile și folosești aceleași informații pentru meniuri, mese, transport și cazare.",
    capabilities: [
      "Construiești din blocuri reordonabile și controlezi fiecare secțiune",
      "Ajustezi imaginea hero, paleta, layoutul și previzualizarea",
      "Colectezi RSVP și preferințe fără cont de invitat",
    ],
    stages: ["Invitație", "RSVP", "Logistică"],
    handoff: {
      input: "Conținut publicat intenționat",
      output: "Răspunsuri și cereri pregătite pentru alocare",
    },
    surface: "guests",
    tone: "coral",
  },
  {
    id: "furnizori",
    navLabel: "Furnizori și buget",
    title: "Compari înainte să alegi. Vezi impactul înainte să te angajezi.",
    lead: "Cererea, oferta, negocierea, rezervarea, contractul și bugetul păstrează aceeași urmă operațională.",
    capabilities: [
      "Compari versiuni de ofertă în același context",
      "Păstrezi rezervarea și contractul asociate",
      "Urmărești angajamentele fără să intermediezi plata",
    ],
    stages: ["Cerere", "Ofertă", "Buget"],
    handoff: {
      input: "Cerințe și limite de buget",
      output: "Decizia păstrată lângă rezervare și contract",
    },
    surface: "vendors",
    tone: "sun",
  },
  {
    id: "ziua-evenimentului",
    navLabel: "Ziua evenimentului",
    title: "Când începe evenimentul, planul devine vedere operațională.",
    lead: "Echipa vede ce se întâmplă, ce urmează și ce trebuie pregătit, fără să reconstruiască planul din mesaje.",
    capabilities: [
      "Acum și Urmează într-o vedere comună",
      "Checklisturi și check-in pentru echipă",
      "Incidente cu stări clare și Plan B pregătit",
    ],
    stages: ["Desfășurător", "Check-in", "Plan B"],
    handoff: {
      input: "Planul aprobat și starea operațională",
      output: "Acum, Urmează și pregătirea următoarei tranziții",
    },
    surface: "event-day",
    tone: "plum",
  },
] as const;

export const pricing = {
  title: "Începi gratuit. Alegi mai mult când ai nevoie.",
  lead: "Începi cu planul gratuit, fără card. După ce creezi evenimentul, poți alege un alt plan din cont.",
  plans: [
    {
      name: "Gratuit",
      price: "0 €",
      cadence: "fără card",
      description: "Faci planul, urmărești bugetul și primești confirmări.",
      features: [
        "Plan, calendar, buget, invitație și RSVP",
        "Până la 50 de invitați și 2 colaboratori",
        "5 acțiuni AI și 250 MB de stocare",
        "10 credite de mesagerie pentru test",
      ],
      status: "Disponibil",
      cta: { label: "Începe gratuit", href: routes.createAccount },
      featured: false,
    },
    {
      name: "Plus",
      price: "27 €",
      cadence: "pe lună",
      description:
        "Organizezi mesele, transportul și cazarea. Compari ofertele furnizorilor.",
      features: [
        "Până la 200 de invitați și 5 colaboratori",
        "Mese, transport, cazare și documente",
        "5 automatizări, 30 acțiuni AI și 2 GB",
        "50 de credite de mesagerie pe lună",
      ],
      status: "Disponibil în cont",
      cta: { label: "Începe cu Plus", href: routes.createAccount },
      featured: true,
    },
    {
      name: "Pro",
      price: "59 €",
      cadence: "pe lună",
      description: "Gestionezi sosirile, programul zilei și Planul B.",
      features: [
        "Până la 500 de invitați și 15 colaboratori",
        "Riscuri, Plan B, check-in și ziua evenimentului",
        "25 automatizări, 150 acțiuni AI și 10 GB",
        "100 de credite de mesagerie pe lună",
      ],
      status: "Disponibil în cont",
      cta: { label: "Începe cu Pro", href: routes.createAccount },
      featured: false,
    },
  ],
  boundary:
    "Paddle procesează abonamentul și pachetele de credite Sarbato. Plățile dintre organizatori și furnizori rămân directe și separate.",
  checkoutNote:
    "Creezi evenimentul, apoi alegi sau schimbi planul din setările contului.",
} as const;

export const trust = {
  title: "Fiecare informație are o limită clară.",
  lead: "Planul de lucru rămâne în echipă, invitații văd numai ce publici, iar serviciile externe sunt delimitate de organizarea evenimentului.",
  principles: [
    {
      audience: "Echipă",
      title: "Spațiul echipei",
      description:
        "Planul, răspunsurile, bugetul și operațiunile rămân în workspace și în rolurile autorizate.",
    },
    {
      audience: "Invitat",
      title: "Vederea invitatului",
      description:
        "Invitații văd numai conținutul publicat pentru ei și pot răspunde fără acces la spațiul intern.",
    },
    {
      audience: "Decizie",
      title: "Decizii explicite",
      description:
        "Publicările, aprobările și tranzițiile importante cer o intenție clară înainte să schimbe starea.",
    },
    {
      audience: "Plată",
      title: "Limita plăților",
      description:
        "Paddle procesează abonamentul Sarbato; furnizorii evenimentului sunt plătiți direct prin metoda stabilită între părți.",
    },
  ],
} as const;

export const faqs = [
  {
    q: "Pentru ce tipuri de evenimente pot folosi Sarbato?",
    a: "Sarbato este construit pentru organizarea mai multor tipuri de evenimente. Aceeași structură conectează planul, oamenii, furnizorii, bugetul, logistica și ziua evenimentului într-un singur spațiu.",
  },
  {
    q: "Trebuie să instalez ceva?",
    a: "Nu. Sarbato funcționează direct în browser. Îți creezi contul, deschizi spațiul evenimentului și lucrezi de acolo.",
  },
  {
    q: "Cum rămân conectate toate modulele?",
    a: "Când un invitat confirmă, îi vezi răspunsul în listă. Dacă a cerut transport, găsești cererea când organizezi traseele. Tu alegi ruta și locul la masă.",
  },
  {
    q: "Invitații trebuie să își creeze cont?",
    a: "Nu. Invitații folosesc linkul primit pentru confirmare, meniu și informațiile logistice publicate pentru ei.",
  },
  {
    q: "Pot lucra împreună cu partenerul sau echipa?",
    a: "Da. Membrii echipei primesc acces potrivit rolului lor și lucrează din aceeași versiune a planului, cu responsabilități și stări vizibile în același spațiu.",
  },
  {
    q: "Ce informații văd invitații și furnizorii?",
    a: "Invitații văd detaliile pe care le publici pentru ei. Furnizorii au acces la informațiile permise de rolul lor. Planul intern și bugetul rămân accesibile doar persoanelor autorizate.",
  },
  {
    q: "Sarbato procesează plățile către furnizori?",
    a: "Nu. Sarbato nu deține fonduri și nu transferă bani între organizatori și furnizori. Plata se face direct prin metoda stabilită între părți.",
  },
] as const;

export const finalCta = {
  title: "Începe cu evenimentul tău. Sarbato leagă restul.",
  text: "Creează spațiul evenimentului, adună informația într-un singur loc și păstrează următorul pas clar.",
  assurances: [
    "Plan gratuit, fără card",
    "Invitații răspund fără cont",
    "Planul se schimbă din cont",
  ],
} as const;

export const footer = {
  title: "Tot evenimentul rămâne legat, până la ultimul detaliu.",
  tagline:
    "Planificare, invitații, furnizori, buget și coordonare într-un singur fir.",
  note: "Pentru orice eveniment. Direct în browser.",
  action: primaryCta,
  columns: [
    {
      title: "Explorează",
      links: [
        { label: "Produs", href: "/#produs" },
        { label: "Soluții", href: "/#solutii" },
        { label: "Prețuri", href: "/#abonamente" },
        { label: "Întrebări", href: "/#intrebari" },
        { label: "Despre noi", href: "/#despre" },
      ],
    },
    {
      title: "Capabilități",
      links: [
        { label: "Planificare", href: "/#planificare" },
        { label: "Invitații", href: "/#invitatii" },
        { label: "Furnizori și buget", href: "/#furnizori" },
        { label: "Ziua evenimentului", href: "/#ziua-evenimentului" },
      ],
    },
    {
      title: "În aplicație",
      links: [
        { label: "Plan", href: "/plan" },
        { label: "Invitații", href: "/invitations" },
        { label: "Buget", href: "/budget" },
        { label: "Marketplace", href: "/marketplace" },
      ],
    },
    {
      title: "Cont",
      links: [
        { label: primaryCta.label, href: primaryCta.href },
        { label: signInCta.label, href: signInCta.href },
      ],
    },
  ],
  legal: [
    { label: "Confidențialitate", href: routes.privacy },
    { label: "Termeni", href: routes.terms },
    { label: "Rambursări", href: routes.refunds },
    { label: "Cookie-uri", href: routes.cookies },
  ],
} as const;
