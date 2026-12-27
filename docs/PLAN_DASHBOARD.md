# Sarbato · Plan de lucru pentru dashboard

Obiectivul este ca fiecare acțiune promisă să aibă efectul indicat, verificabil după reîncărcare. Inventarul inițial cuprinde 41 de pagini de organizator, 10 de furnizor, 14 de administrator și 5 destinații asociate. Etapele 1–6 sunt implementate și verificate local. Limitele verificărilor sunt descrise la fiecare etapă. [Auditul final în cele trei motoare](#audit-final) reunește rezultatele ulterioare.

## 1. Planificare, activitate și căutare · P1

- [x] Plan și După eveniment. Parcurge toate paginile, inclusiv după actualizare. Creează peste 50 de sarcini, caută ultima, deschide-o prin link, schimbă starea și verifică după reîncărcare.
- [x] Activitate. Păstrează istoricul accesibil dincolo de prima pagină. Explică actualizarea asincronă. Combină categoria, persoana și textul. Compară datele afișate cu fișierul CSV, inclusiv pentru eticheta Sistem, care grupează două coduri.
- [x] Căutare globală. Deschide obiectul identificat, inclusiv la schimbări de rezultat pe aceeași pagină. Verifică invitați, gospodării, campanii, meniuri, alergii, cazare și celelalte destinații ale căutării. Tratează obiectele care nu mai sunt disponibile.
- [x] Controlează regresiile cu teste automate pe date izolate și consemnează rezultatele mai jos.

## 2. Marketplace și relația cu furnizorii · P1–P2

- [x] Aplică plafonul ales înainte de paginare. Verifică două bugete și un furnizor eligibil abia pe pagina a doua.
- [x] Păstrează furnizorul și serviciul în ciorna cererii. Încarcă listele complete. Verifică redeschiderea cererii 51 și comparația cu profilul 51.
- [x] Clarifică mesajul direct, duplicarea, analiza AI și PDF-ul. Implementează acțiunile susținute sau elimină promisiunile indisponibile.
- [x] Urmărește cererea din ambele conturi până la ofertă, negociere, acceptare, contract, avans și buget. Verifică anularea și evitarea dublării sumelor.

## 3. Studio, invitații și RSVP · P1–P2

- [x] Transferă conceptul în ciornă cu previzualizare și protecție pentru modificările nesalvate. Verifică versiunea publicată înainte și după transfer.
- [x] Importă o familie, publică două variante și verifică separat destinatarii, linkurile, livrarea și răspunsurile.
- [x] Schimbă răspunsul unui invitat și verifică masa, alergiile, meniul, transportul și cazarea. Folosește date coerente între paginile demo.

## 4. Ziua evenimentului, Momente și Arhivă · P1–P2

- [x] Dintr-un eveniment nou creează prima listă și deschide sesiunea de check-in. Confirmă un invitat de pe pagina a doua și verifică manifestul.
- [x] Creează o galerie, moderează o fotografie, publică și retrage. Verifică accesul invitatului în fiecare stare.
- [x] Închide evenimentul după verificarea restanțelor. Aliniază căutarea, restaurarea și accesul la arhivă cu posibilitățile reale.

## 5. Automatizări, riscuri și AI · P2

- [x] Introdu condiții și acțiuni multiple cu aprobare explicită. Testează simularea, activarea, pauza, reîncercarea și prevenirea efectelor duplicate.
- [x] Afișează sursa propunerilor și diferențele față de planul curent. Testează cu serviciul extern oprit și cu date de test permise.
- [x] Leagă riscurile de măsuri și Plan B. Verifică diferența dintre simulare, aprobare și activare.

## 6. Furnizori, administrare și setări · P1–P3

- [x] Înaintea vânzării unui abonament furnizor, separă simularea de confirmarea reală. Testează abandon, eroare, confirmare și repetarea notificării. Păstrează distinct Paddle pentru organizator.
- [x] Permite corectarea catalogului și disponibilității. Verifică modificările și ștergerile cu rezervări existente.
- [x] Uniformizează explicațiile despre plan și rol pe mobil și desktop. Verifică accesul doar pentru citire și folosește câmpuri mascate la reconfirmare.
- [x] Completează suportul, configurările și retenția. Delimitează operațiile permise de cele doar informative pentru incidente, securitate, servicii, copii, restaurări și lansări. Verifică istoricul fiecărei operații.
- [x] Prezintă corect disponibilitatea limbii, autentificării în doi pași, jurnalului și canalelor externe.

## Reguli de validare

P1 indică rezultate greșite sau blocaje. P2 indică funcții parțiale. P3 indică îmbunătățiri de claritate. La fiecare etapă verificăm traseul principal, datele goale, limitele de plan și rol relevante, persistența și erorile. Testele locale folosesc date izolate. Consemnăm separat serviciile externe nevalidate.

## Dovezi pentru etapa 1

### Verificări funcționale locale

- Într-un eveniment nou am creat 51 de sarcini pentru perioada de după eveniment. Am găsit sarcina 51, am deschis-o din paletă, am finalizat-o, am reîncărcat și am redeschis-o din lista de după eveniment.
- Am trecut de 100 de înregistrări în Activitate. Cele trei rânduri din Sistem au ajuns în CSV, inclusiv evenimentele din configurare. Combinarea modulului, persoanei și textului a returnat un singur rând. Linkul din istoric a deschis sarcina corespunzătoare.
- Cu două conturi am verificat că exportul pentru partener exclude sarcina creată de organizator. API-ul rezolvă numele, iar procesul de export păstrează accesul limitat la date. Interfața limitează o selecție la 10.000 de rânduri pentru un CSV.
- În Chromium am verificat gospodăria, invitatul selectat din paletă, campania, meniul și camera de cazare. Rezultatele care nu au un editor propriu pot fi evidențiate în listă sau prezentate într-o fișă de consultare.

### Teste de regresie

Scenariile sunt în `tests/e2e/slice-1.spec.ts`, `slice-2b.spec.ts`, `slice-3.spec.ts` și `slice-4.spec.ts`. Verificările pentru cursoare și linkuri sunt în `src/lib/api/collect-pages.test.ts` și `src/lib/activity-links.test.ts`.

### Rezultate locale

| Verificare                                  | Rezultat                                                                |
| ------------------------------------------- | ----------------------------------------------------------------------- |
| Compilare contracte, API, worker și Next.js | Reușită                                                                 |
| TypeScript pentru aplicația web             | Fără erori                                                              |
| ESLint pentru src                           | 0 erori, 20 de avertismente privind navigarea cu window.location.assign |
| Teste unitare web, worker, API              | 123 + 32 + 278 trecute                                                  |
| Teste de integrare                          | 42 din 42 trecute                                                       |
| Rute pe build                               | 69 din 69 trecute                                                       |
| Playwright Chromium, inclusiv scenarii API  | 266 din 266 trecute                                                     |

Testele au rulat în mediul local izolat, cu câte un proces Playwright. Acoperirea include problemele reproduse la audit. Unele combinații de tip de rezultat și permisiuni rămân fără un scenariu separat. Nu s-au rulat Firefox, WebKit sau tranzacții externe în această etapă. Nu s-a făcut publicare în producție.

## Dovezi pentru etapa 2

### Ce se schimbă pentru organizator și furnizor

- În Marketplace, „În bugetul meu” permite un plafon în moneda evenimentului. Filtrul compară prețurile publice de pornire în aceeași monedă. Un câmp gol lasă plafonul deschis. API-ul verifică eligibilitatea în loturi și întoarce cursorul ultimului profil afișat. „Mai mulți furnizori” continuă lista.
- Se pot compara direct până la trei profiluri. Listele scurte încarcă membrii după identificator. Profilurile retrase se pot elimina. Favoritele noi păstrează prețul și disponibilitatea la salvare. Comparația disponibilității are sens doar dacă data evenimentului a rămas aceeași. Pentru favoritele anterioare migrării lipsește istoricul inițial.
- Din fila Servicii se deschide o cerere pentru serviciul ales. Un brief comun poate avea până la 50 de destinatari. Ciorna salvează lista în ordine, în aceeași tranzacție, fără livrare. Duplicarea cere un termen nou. Termenul din formular este ora 18 în fusul evenimentului.
- Furnizorul vede termenul și disponibilitatea în cerere. Lista ofertelor folosește rezumate paginate și încarcă detaliile la deschidere. Organizatorul poate compara totalul, avansul, serviciile, opțiunile excluse și condițiile de anulare pentru aceeași cerere. Revizia se trimite explicit.
- Mesajele se schimbă în negocierea ofertei. Am eliminat butoanele inactive pentru chat direct, AI și PDF de ofertă. PDF-ul contractului rămâne disponibil. Acceptarea operațională și semnarea prin furnizor sunt pași separați.
- Plata externă preia legăturile cu rezervarea și contractul. Registrul deschide poziția bugetară și permite atașarea dovezilor prin fluxul de documente cu scanare. Anularea arată impactul înainte de confirmare. Se eliberează intervalul și angajamentul bugetar, se anulează scadențele viitoare integral neachitate și se păstrează plățile confirmate până la înregistrarea unei corecții. Anularea nu rambursează bani și nu reziliază automat contractul.

### Verificare locală

Scenariile sunt în [slice-5.spec.ts](../tests/e2e/slice-5.spec.ts). Folosesc conturi și date izolate, cu servicii locale pentru notificări și semnare. Cele trei migrări adaugă datele inițiale ale favoritelor, ordinea destinatarilor, sincronizarea programării cu disponibilitatea furnizorului și interogarea stării pe zi. Organizatorul nu primește intervalele private sau notițele din calendar.

- Într-un catalog de 51 de profiluri, plafoanele de 499,99 lei, 500 lei și 1.000 lei dau respectiv zero, unul și 51 de rezultate. Profilul 51 este singurul din Brașov. Acesta apare și în comparația listei scurte. Ciorna cu serviciu se redeschide după crearea altor 50 de cereri.
- Două organizații primesc o cerere. Ciorna rămâne privată, iar termenul de vară din Chișinău se salvează la ora 15 UTC. Ofertele se compară și se negociază. Repetarea acceptării cu aceeași cheie produce o singură rezervare, un singur contract și o singură poziție bugetară.
- La o ofertă de 1.450 lei, confirmarea avansului de 500 lei lasă 950 lei de plată. Un alt traseu verifică anularea după plata unui avans de 500 lei. Rezervarea nu mai blochează calendarul, avansul rămâne în registru, iar celelalte angajamente rămân neschimbate.

### Rezultatele etapei 2

| Verificare                               | Rezultat                                                                                                                                                                                       |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Build local pentru producție             | API, worker și Next.js trecute                                                                                                                                                                 |
| Teste unitare                            | 123 web, 32 worker și 278 API trecute                                                                                                                                                          |
| Integrare API                            | 42 din 42 trecute                                                                                                                                                                              |
| TypeScript și ESLint                     | Verificare TypeScript trecută, lint API trecut, lint web fără erori. Unul dintre cele 15 avertismente a fost corectat și reverificat punctual, celelalte 14 sunt în afara paginilor modificate |
| Mediu local                              | 3 migrări aplicate. API, Redis și worker disponibile. OpenAPI confirmă 718 operații pe 559 de căi, fără contracte lipsă                                                                        |
| Chromium și API pe buildul de verificare | 62 din 62 scenarii comerciale și 7 din 7 verificări de roluri trecute                                                                                                                          |

În rularea completă inițială au trecut 254 din 268 de teste. Două au eșuat, iar 12 au fost omise din cauza ordinii de execuție. Testul pentru Favorite a descoperit că organizatorul primea mereu disponibilitate necunoscută. După corecție, profilul 51 apare inclusiv la filtrarea după dată, iar în Favorite apar schimbările de preț și disponibilitate. Am verificat și că o reprogramare în conflict este respinsă, că o programare validă actualizează calendarul și că anularea o elimină.

Al doilea eșec a fost la mutarea din tastatură a unei sarcini. Testul așteaptă acum ca tabla să semnaleze preluarea sarcinii și coloana vizată înainte să confirme mutarea. Toate cele 15 teste de planificare au trecut la reluare, inclusiv verificarea stării salvate în API. Împreună, rularea inițială și reluările acoperă cu succes toate cele 268 de scenarii active. Nu s-a repetat întreaga suită într-o singură rulare după corecții.

După testele în browser am extras verificarea termenului într-o funcție și am folosit identificatorul cererii curente la curățarea filtrului din Marketplace. Nu am repetat testele în browser după aceste refactorizări.

Testele etapei 2 au folosit Chromium și API-ul local. Nu au fost rulate Firefox sau WebKit în această etapă. Nu au fost trimise invitații reale, nu au fost procesate transferuri bancare și nu s-a publicat în producție.

## Dovezi pentru etapa 3

### Studio și invitații

- Studio salvează conceptul înainte de transfer. Editorul verifică spațiul și versiunea, compară paletele, permite alegerea accentului și arată variantele care moștenesc paleta. Se importă între 2 și 12 culori distincte. Titlul și descrierea conceptului rămân în Studio. Publicarea este separată de salvarea ciornei.
- Studio și Moodboarduri combină modificările independente din file diferite. Un conflict pe aceeași valoare cere o alegere. Dacă se schimbă versiunea în timpul salvării, serverul refuză suprascrierea și modificările locale rămân disponibile.
- Selecția de invitați se păstrează la filtrare și încărcare. Reamintirea afișează persoanele selectate, accesurile comune și adresele excluse. Distribuirea arată canalul și data linkurilor active. Istoricul separă coada, acceptarea de către furnizor, livrarea și deschiderea. WhatsApp rămâne manual.

### RSVP și logistică

- După salvare, invitatul vede schimbările pe persoane și poate reveni la invitație. Un eșec la recitirea datelor după salvare cere reîncărcarea paginii. Organizatorul vede efectele corecției înainte să o confirme.
- Corecțiile manuale pornesc sincronizarea la fel ca răspunsurile publice. Transportul se calculează pe eveniment, cazarea pe persoană. Retragerea ultimei confirmări dezactivează meniul și cererile RSVP. Alergiile rămân în profil, iar locul la masă este semnalat pentru verificare.
- Citirile repetate păstrează alocările, versiunile și intervențiile manuale. Camerele și locurile deja alocate se verifică separat înainte de eliberare. Recomandările nu rezervă camere. Data preluării rezultatelor externe apare în Cazare.
- Înainte de publicarea meselor, lista de conflicte permite accesul la invitat și masă. Meniurile includ toate paginile de selecții și numărul invitaților confirmați fără meniu. Comparația cantităților folosește ultimul export descărcat în același browser și spațiu. Se păstrează local doar identificatorii meniurilor și cantitățile.
- Paginile demo folosesc aceeași familie fictivă, fără scrieri în date reale.

### Validare locală

Scenariile sunt în `tests/e2e/slice-3.spec.ts`, `tests/e2e/slice-4.spec.ts` și `tests/e2e/slice-2b.spec.ts`. Livrarea se verifică prin Mailpit și evenimente simulate local. Nu se trimit mesaje externe.

- În Chromium, testul 20 compară ciorna înainte și după renunțare, apoi verifică accentul, paleta și publicarea după salvare și reîncărcare. Testul 21 verifică două persoane importate în aceeași familie, două variante publicate, patru linkuri manuale și WhatsApp, două e-mailuri și două confirmări de livrare simulate.
- Același scenariu verifică separat răspunsurile familiilor, transportul la două evenimente și o singură cerere de cazare. Urmărește procesarea în fundal până la final, compară versiunea alocării după două citiri și verifică efectele unei corecții asupra mesei, meniului, alergiilor, transportului și cazării.
- Prima rulare de integrare a scos la iveală două regresii. Am restabilit dezactivarea meniului anterior când noul formular ascunde alegerea și am păstrat ultima confirmare a familiei pentru logistică până la primirea unui nou răspuns. Toate cele 42 de teste au trecut la reluare.

| Verificare                        | Rezultat                                                                                    |
| --------------------------------- | ------------------------------------------------------------------------------------------- |
| Teste unitare                     | 435 trecute, dintre care 125 web, 278 API și 32 worker                                      |
| Integrare locală                  | 42 din 42 trecute                                                                           |
| Scenarii Chromium pentru etapa 3  | 61 din 61 trecute, incluse și în suita completă                                             |
| Regresie completă Chromium și API | 270 din 270 trecute la ultima rulare                                                        |
| Build local                       | Pachetul de bază de date, API, worker și Next.js au trecut                                  |
| TypeScript și ESLint              | TypeScript trecut. Lint fără erori, cu 4 avertismente de navigare în afara paginilor etapei |
| Servicii locale                   | API pregătit, PostgreSQL și Redis conectate, worker sănătos                                 |

La prima rulare completă, 268 din 270 de teste au trecut. Am stabilizat ordinea răspunsurilor și a selecțiilor RSVP și am făcut verificarea de contrast după animația de deschidere a dialogului, cu aceleași praguri de accesibilitate. Am repetat integrarea și întreaga suită Chromium pe versiunea corectată.

Rezultatele sunt locale, pe date izolate. Nu am validat în această etapă Firefox, Safari/WebKit, livrarea printr-un furnizor real, trimiterea efectivă prin WhatsApp sau disponibilitatea camerelor la proprietăți. Nu am publicat în producție.

## Implementare și verificări · Etapa 4

- **Ziua evenimentului**. Crearea planului folosește fusul orar al evenimentului. Organizatorul poate crea liste și verificări, le poate finaliza sau redeschide și poate pregăti, deschide, suspenda, relua și închide accesul. Căutarea manuală parcurge toate paginile de invitați. Manifestul include invitații activi, ultimul RSVP și prezența pentru evenimentul ales.
- **Momente**. Organizatorul moderează și ordonează fotografiile în ciornă, alege toate familiile sau un grup și confirmă publicarea și retragerea. Serverul verifică din nou selecția la publicare. Pagina invitatului afișează imaginile procesate. Retragerea oprește emiterea de noi linkuri pentru vizitatorii galeriei. Un link semnat emis anterior poate funcționa până la expirarea lui, cel mult 60 de secunde. Autorul păstrează accesul separat la propriile încărcări.
- **După eveniment**. Organizatorul confirmă închiderea unui plan live sau în pauză. Verificările nefinalizate, incidentele active, sesiunile deschise ori suspendate și sarcinile post-eveniment restante blochează finalizarea inclusiv în API. Plățile, actele și galeriile au în continuare propriul ciclu de lucru.
- **Arhivă**. Indexul permite căutarea în planuri închise, documente și secțiunile permise. Restaurarea fișierelor șterse nu este disponibilă în backend. Am eliminat promisiunea de restaurare și din demo.

### Validare locală

În `tests/e2e/slice-8.spec.ts`, scenariul 30 încarcă o fotografie și o aprobă din dashboard. O fotografie ascunsă între salvarea selecției și publicare blochează publicarea cu HTTP 409. După restabilire, testul verifică galeria pentru două familii, încărcarea imaginii în browser pentru familia aleasă și refuzul accesului la previzualizare după retragere.

Scenariul 31 creează un eveniment cu 105 invitați. Verifică absența invitatului 105 de pe prima pagină, îl înregistrează prin căutare manuală și citește starea din CSV-ul descărcat. Verifică blocarea închiderii din interfață și API, rezolvă restanțele, închide planul, verifică refuzul redeschiderii unei verificări și caută planul în arhivă înainte și după reîncărcare.

| Verificare                              | Rezultat                                                             |
| --------------------------------------- | -------------------------------------------------------------------- |
| Teste unitare                           | 435 trecute, dintre care 125 web, 278 API și 32 worker               |
| Integrare API                           | 42 din 42 trecute                                                    |
| Scenarii Chromium și API pentru etapa 4 | 31 din 31 trecute                                                    |
| Regresie completă Chromium și API       | 272 din 272 trecute, inclusiv cele 31 ale etapei 4                   |
| Build local                             | API, worker și Next.js au trecut                                     |
| TypeScript și ESLint                    | TypeScript trecut. Lint fără erori, cu 4 avertismente în alte pagini |
| Servicii locale                         | API pregătit, PostgreSQL și Redis conectate, worker sănătos          |

Testele au folosit date izolate și stocare locală. În etapa 4 nu am rulat Firefox, Safari/WebKit sau teste în producție. Nu am făcut deploy.

## Dovezi pentru etapa 5

### Automatizări

- Editorul permite până la 20 de condiții și 20 de acțiuni ordonate. Toate condițiile trebuie îndeplinite. Acțiunile din editor creează notificări, sarcini, riscuri sau evenimente în calendar.
- Simularea afișează pașii configurați și nu scrie în plan. Activarea și pauza folosesc permisiuni distincte. Regulile declanșate de schimbarea datelor nu pot fi forțate manual. Detectarea întârzierii și apropierea unui reper se verifică la evenimentele de modificare, fără execuție periodică. Fereastra pentru repere este de șapte zile.
- Regulile noi care modifică date cer aprobare. O regulă care trimite exclusiv notificări poate rula fără aprobare dacă autorul alege explicit acest lucru. Un membru cu drept de aprobare poate aproba sau respinge. Istoricul indică decizia și, cu acces la echipă, numele persoanei. Reîncercarea păstrează identitatea execuției și a pașilor.

### Riscuri și Plan B

- Registrul încarcă toate paginile. Fișa arată datele declanșatoare înregistrate la detectare, sursa, responsabilul propus și diferența față de evaluarea precedentă. Sugestia pornește de la responsabilul sarcinii sau de la membrul care analizează riscul. Desemnarea necesită confirmare.
- Dintr-o măsură se poate crea o sarcină cu responsabil și termen. Fișa trimite la sarcina din plan și la planurile alternative asociate.
- Lista de planuri alternative indică riscul și ultima simulare. Simularea verifică acțiunile fără să creeze sarcini. Aprobarea și activarea sunt comenzi distincte. Confirmarea activării enumeră acțiunile și precizează că notificarea este adresată persoanei care activează planul.

### Plan și Copilot

- Înainte de aplicare, organizatorul vede metoda de generare, furnizorul, modelul disponibil, versiunea datelor de pornire și regulile. Comparația arată ce se adaugă, ce se exclude și sarcinile existente păstrate. Titlurile identice sunt semnalate. Decizia de excludere aparține organizatorului.
- Copilot indică proveniența răspunsului și utilizarea regulilor locale când serviciul configurat nu a furnizat un rezultat utilizabil.

### Verificare locală

În `tests/e2e/slice-2b.spec.ts`, testul de aplicare compară ID-ul, versiunea, starea și titlul unei sarcini existente înainte și după aplicarea propunerii.

În `tests/e2e/slice-9.spec.ts`, scenariile 31–33 verifică următoarele fluxuri.

1. Un termen depășit produce un risc cu dovezi. Organizatorul desemnează responsabilul, creează o măsură, o transformă într-o singură sarcină și reevaluează scorul. Pentru Plan B se verifică absența sarcinilor noi la simulare și la aprobare, apoi apariția unei singure sarcini după confirmarea activării.
2. O regulă cu două condiții și două acțiuni este simulată, activată și declanșată printr-o schimbare a nivelului de risc. În pauză, aprobarea este blocată. După reluare, aprobarea repetată nu dublează efectele.
3. Două cereri manuale simultane cu aceeași cheie creează o singură execuție. Se verifică respingerea și o execuție separată în care al doilea pas eșuează. Primul pas este anulat tranzacțional. După remedierea cauzei, reîncercarea produce exact o sarcină.

Pentru testele izolate Copilot se rulează numai scenariul `Copilot provider boundary`, cu `SARBATO_E2E_COPILOT=off` și apoi `SARBATO_E2E_COPILOT=local`. În primul caz nu pleacă nicio cerere. În al doilea, un server de test pe interfața locală primește date fictive, întoarce o propunere fără efecte automate, apoi răspunde cu HTTP 503 pentru verificarea răspunsului local de rezervă.

| Verificare                                  | Rezultat                                                                        |
| ------------------------------------------- | ------------------------------------------------------------------------------- |
| Integrare API                               | 42 din 42 trecute                                                               |
| Planificare și inteligență, Chromium și API | 54 din 54 trecute                                                               |
| Copilot cu furnizor oprit și furnizor local | 2 din 2 trecute separat                                                         |
| Regresie completă Chromium și API           | 275 din 275 trecute, incluzând cele 54 de scenarii dedicate                     |
| Unitare                                     | 435 din 435 trecute, dintre care 125 web, 278 API și 32 worker                  |
| Build local                                 | Next.js, API și worker au trecut                                                |
| TypeScript și ESLint                        | TypeScript trecut. Lint fără erori, cu 4 avertismente existente în afara etapei |
| Servicii locale                             | API pregătit, PostgreSQL și Redis conectate, worker sănătos                     |

După regresia completă, am corectat ordinea declarațiilor în fișa riscului pentru React Compiler. Am repetat buildul web, cele 54 de scenarii dedicate, TypeScript și ESLint.

Verificările au folosit date de test, Chromium și servicii locale. Nu am testat Firefox, Safari/WebKit sau un model AI extern real în această etapă. Nu am făcut deploy.

## Etapa 6 · Furnizori, administrare și setări

### Abonamente și catalog

- Fluxul organizatorului rămâne separat în Paddle. În zona furnizorului, numai simularea solicitată explicit în dezvoltare sau test poate activa local planul. Crearea unei sesiuni obișnuite păstrează planul și drepturile existente.
- Pentru procesatorul configurat, redirecționarea folosește HTTPS. Confirmarea necesită un eveniment semnat pentru client și sesiune, cu identificatorul abonamentului. Integrarea trebuie să transmită `customerId`, `subscriptionId` și fie `checkoutId`, fie `providerCheckoutId`. O sesiune înlocuită, anulată, eșuată sau expirată nu poate activa planul. Notificările repetate nu dublează istoricul.
- Serviciile, pachetele și intervalele manuale pot fi editate sau șterse cu verificarea versiunii. Reactivarea unui serviciu verifică aceeași limită de plan ca la creare. Un serviciu cu pachete necesită mai întâi eliminarea lor. Intervalele generate de rezervări se modifică prin rezervare. Condițiile acceptate rămân în istoricul comercial.
- Panoul furnizorului afișează termenele, iar erorile unei statistici nu împiedică afișarea celorlalte. Profilul are previzualizare din formular, ofertele se încarcă pe pagini, rezervările indică suprapunerile și acordurile afișează versiunile. Plățile continuă direct între părți. Rezultatul moderării actualizează și contestația.

### Administrare

- Panoul principal folosește indicatorii agregați și trimite către listele secundare. Istoricul unei secțiuni include până la 100 de operații recente din mediul curent, cu acces separat la audit. Reconfirmările folosesc câmpuri mascate.
- Suportul include creare, fișă, note interne, preluare, schimbare de stare și închidere motivată. Moderarea separă probele și motivarea de catalogul de abonamente.
- Opțiunile booleene permit configurare globală sau pe o țintă, cu previzualizarea înlocuirii regulilor. Oprirea de urgență păstrează regulile pentru reactivare. Pentru celelalte tipuri sunt disponibile consultarea și oprirea sau reluarea.
- Confidențialitatea include cereri, tranziții, excepții, perioada de grație și execuția ștergerii. Simularea retenției este distinctă de execuție. Programele de backup pot fi modificate, oprite sau reluate.
- Incidentele, alertele, configurația serviciilor, restaurările și lansările sunt pentru consultare. Configurația nu certifică disponibilitatea serviciului extern. Pentru restaurare, operatorul autorizat verifică integritatea copiei și destinația izolată, obține aprobarea și reconfirmă operația prin `POST /api/v1/platform/restores`. Înregistrarea cererii nu certifică recuperarea. Verificarea rezultatului și trecerea pe datele restaurate rămân în procedura operațională. Lansarea și revenirea se execută prin procedura de livrare.

### Echipă și setări

- La schimbarea rolului, administratorul vede ce permisiuni sunt adăugate și retrase. Planul limitează funcțiile comune ale evenimentului. Rolul stabilește accesul individual pe mobil și desktop.
- Interfața indică disponibilitatea limbii, densității, intervalului fără alerte, autentificării în doi pași, jurnalului și canalelor externe. Cererea de ștergere a contului are formular cu motiv și confirmare.

### Verificare locală · 27 decembrie 2026

- Build de producție Next.js, compilarea API și worker, TypeScript și ESLint au trecut. Această rulare a raportat două avertismente de navigare internă în `src/app/start/page.tsx` și `src/lib/api/workspace-context.tsx`.
- Au trecut 435 de teste unitare, dintre care 125 web, 278 API și 32 worker. Toate cele 42 de teste de integrare API au trecut și la repetarea după modificarea limitei de servicii.
- Au trecut 130 de scenarii dedicate în Chromium și apoi toate cele 281 de scenarii active din regresia completă. Cele 130 sunt incluse în total. Configurația proiectului exclude cele 21 de scenarii marcate `inactive-vendor-payments`.
- În `tests/e2e/slice-5.spec.ts` am verificat sesiunea abandonată, anulată, expirată sau eșuată, notificarea semnată și repetată, catalogul după reîncărcare, modificările concurente cu versiune veche, limitele planului gratuit, protecția rezervării și închiderea contestației.
- În `tests/e2e/slice-10.spec.ts` am verificat cazuri și note, închidere și jurnal, refuzul accesului neautorizat, câmpurile mascate, înrolarea TOTP, reconfirmarea cu coduri de recuperare și oprirea sau reluarea unei opțiuni pentru un utilizator. Configurația E2E are `FEATURE_MFA_ENABLED=false`. Interfața a parcurs reconfirmarea reală cu date de test. Obligativitatea ei pe server în producție nu este demonstrată de acest test.
- În `tests/e2e/role-matrix.spec.ts` am verificat rolurile de organizator și furnizor, previzualizarea accesului la 390 și 1280 px și opțiunile indisponibile din setări.
- Verificarea HTTP extinsă a dat 200 pentru toate cele 81 de rute active. Scriptul generic a marcat suplimentar `/admin/beta` drept eroare deoarece aștepta 200. Răspunsul 404 este intenționat în producție, conform `src/proxy.ts` și testului dedicat din `tests/e2e/route-surface.spec.ts`. Verificarea rezultatelor după această regulă a confirmat 82 din 82 de răspunsuri așteptate.
- API-ul local a raportat baza de date și Redis conectate și workerul sănătos. Verificarea a folosit date izolate, procesator local și Chromium. Nu s-au efectuat încasări reale, livrări externe, restaurări de producție sau lansări. Firefox și WebKit nu au fost rulate în această etapă. Nu s-a făcut deploy.

<a id="audit-final"></a>

## Audit final al celor șase etape · 27 decembrie 2026

Rezultatele de mai sus descriu fiecare etapă la momentul implementării. Auditul final reia împreună fluxurile active pe date locale izolate. Scenariile combină acțiuni în browser, apeluri API și verificări ale efectelor persistate.

| Etapa | Fluxuri urmărite                                                                                              |
| ----- | ------------------------------------------------------------------------------------------------------------- |
| 1     | Sarcini și căutare dincolo de prima pagină, navigare rapidă, filtre de activitate și conținutul CSV descărcat |
| 2     | Buget și paginare în Marketplace, ciornă, cerere, negociere, contract și efectul rezervării asupra bugetului  |
| 3     | Studio, ciornă și versiune publicată, campanii, deschiderea invitației, RSVP și actualizarea logisticii       |
| 4     | Listă și check-in pe pagina a doua, export, moderare și retragere din galerie, închidere și arhivă            |
| 5     | Automatizări, riscuri și Plan B, persistența conversațiilor și indisponibilitatea serviciului AI              |
| 6     | Profil și catalog, schimbarea organizației, abonamente, moderare, suport, permisiuni și setări                |

### Corecții și acoperire suplimentară

- Am extins auditul autentificat la 390 × 844 px pentru 37 de rute de organizator, 10 de furnizor și 14 de administrator. Pe lângă verificarea desktop, testele urmăresc depășirea lățimii, erorile JavaScript și HTTP 5xx, redirecționările la autentificare și problemele grave sau critice raportate de axe. Separat, sunt verificate 21 de intrări publice și răspunsul 404 pentru patru rute beta.
- În Firefox, linkurile lungi din invitații încap acum pe ecrane înguste. Butoanele afișate doar prin pictograme păstrează numele accesibil în Documente, Studio și Moodboards. Instrumentele folosesc o structură validă pentru descrieri.
- În WebKit, exportul de activitate descarcă fișierul prin API-ul autentificat. Descărcările locale păstrează temporar URL-ul fișierului pentru ca browserul să poată începe transferul. Am limitat preîncărcarea linkurilor din navigare și carduri după erori la trecerea rapidă din sumar în plan.
- Alegerea organizației furnizorului se păstrează în URL. La schimbare, formularul și detaliile se reinițializează. Testul deschide un profil completat, trece la o organizație fără profil și revine la prima pentru a verifica datele salvate.
- În Echipă, Firefox a surprins contrastul butonului „Invită membru” la 3,19 la 1 în timpul activării. Am crescut opacitatea fundalului inițial al butoanelor principale în ambele teme.
- În WebKit pe Linux, procesul grafic se oprea la deschiderea plicului. Am simplificat filtrele suprapuse ale sigiliului și umbra, păstrând efectul de deschidere. Toate cele 21 de scenarii din `slice-3.spec.ts` au trecut la repetarea dedicată, inclusiv verificarea mișcării scrisorii, intrarea în RSVP și modificarea răspunsurilor.
- Pentru un cont obișnuit care deschide administrarea, testul urmărește acum răspunsul HTTP 403, redirecționarea la `/access-denied`, titlul și linkul de revenire. Mesajul temporar putea dispărea înainte de prima afișare și era comun cu o eroare de serviciu.

### Reproducerea verificărilor

Cu serviciile de test pregătite și buildul E2E disponibil, se setează `SARBATO_E2E_CROSS_BROWSER=1` și `WEDDINGOS_E2E_REUSE_BUILD=true`. Se rulează separat `pnpm exec playwright test --workers=1 --project=webkit`, apoi cu `--project=firefox` și `--project=chromium`. Pe acest laptop fiecare rulare trece prin `~/.local/bin/agent-heavy`, iar buildul prin `~/.local/bin/agent-heavy --build`. Pe Linux configurația Playwright activează randarea CPU Skia doar la lansarea WebKit. Fără opțiunea pentru mai multe motoare, configurația implicită rămâne Chromium.

### Rezultatele finale

| Motor Playwright | Scenarii trecute | Eșuate | Omise din suita activă |
| ---------------- | ---------------: | -----: | ---------------------: |
| Chromium         |              285 |      0 |                      0 |
| Firefox          |              285 |      0 |                      0 |
| WebKit pe Linux  |              285 |      0 |                      0 |

În total au trecut 855 de execuții ale acelorași 285 de scenarii, cu un singur worker și fără reîncercări automate. Cele patru scenarii adăugate față de etapa 6 sunt cele trei inventare mobile și schimbarea organizației furnizorului. Rulările de diagnostic și repetările dedicate nu se adună la acest total.

- Au trecut 435 de teste unitare (125 web, 278 API și 32 worker), 42 de teste de integrare API și două scenarii separate pentru Copilot, cu serviciul extern dezactivat și cu un serviciu local care simulează succesul și indisponibilitatea.
- Buildul de producție Next.js pentru E2E, TypeScript și ESLint au trecut. Această rulare a raportat două avertismente ESLint legate de navigarea cu `window.location.assign` la intrarea prin link de invitație și la deconectare.
- Testele au rulat într-o copie de lucru izolată cu schimbările de dashboard. Modificările paralele de marketing din proiectul principal și suitele dedicate landing page-ului nu fac parte din această regresie. Rutele beta dezactivate și cele 21 de scenarii de plăți pentru furnizori fără plan eligibil rămân în afara suitei active.
- WebKit folosește profilul Desktop Safari pe Linux. Safari nativ pe macOS și iOS rămâne de verificat pe dispozitive Apple. Lățimile mobile au fost simulate. Verificarea automată de accesibilitate acoperă regulile axe selectate.
- Datele, procesatorii de plată și semnătură și livrarea emailurilor au fost locale sau simulate. Configurația E2E nu impune MFA global. Auditul nu confirmă integrarea cu furnizorii reali în producție. Nu s-au efectuat încasări reale, restaurări de producție sau deploy.

### Verificare înainte de publicarea în Git · 27 decembrie 2026

Am rezolvat cele două avertismente ESLint. Pagina de pornire validează originea, destinația și tokenul înainte de navigarea prin `router.push`. Deconectarea folosește `router.replace` și `router.refresh` pentru întoarcerea la autentificare și reîmprospătarea datelor sesiunii.

- În proiectul complet au trecut buildul, verificările TypeScript și ESLint, cu zero erori și zero avertismente ESLint. Au trecut cele 125 de teste unitare web, testul de izolare Redis și verificarea HTTP a celor 69 de rute din scriptul smoke.
- Cele două teste noi din `route-surface.spec.ts` au trecut în Chromium, Firefox și WebKit. Acoperă linkuri respinse, cele două destinații acceptate, revenirea în istoric și ștergerea cookie-ului inclusiv când cererea de deconectare eșuează. Cele șase execuții sunt o verificare țintită după auditul complet consemnat mai sus.
