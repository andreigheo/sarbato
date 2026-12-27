# Sarbato · Verificarea demonstrațiilor din pagina publică

Capturile și jurnalele din `.local-dev/` sunt dovezi locale. Aceste fișiere sunt excluse din Git.

## Referință și rezultat

Comparația folosește prototipul mobil aprobat și pagina existentă pentru antet, Hero, firul dintre secțiuni și abonamente. Capturile sunt locale. Comenzile de test nu publică date.

| Stare                                      | Referință                                                                      | Implementare                                                                                                                                   |
| ------------------------------------------ | ------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Confirmare și lista organizatorului, mobil | [Prototip](.local-dev/plan-landing/Mobil.png)                                  | [Invitație](.local-dev/claritate/hero-390.png) · [Listă](.local-dev/claritate/lista-390.png)                                                   |
| Hero pe desktop                            | [Pagina inițială](.local-dev/plan-landing/capturi/03-invitatie.png)            | [Confirmare](.local-dev/claritate/hero-1280.png) · [Listă](.local-dev/claritate/lista-1280.png)                                                |
| Detaliul invitației                        | [Ecranul final inițial](.local-dev/plan-landing/capturi/invitation-thanks.png) | [Ecranul final actual](.local-dev/claritate/tests/landing-Hero-ul-trece-din--2413f-Sarbato-fără-salt-de-layout-chromium/invitation-thanks.png) |

Referința mobilă de 798 × 705 px conține două ferestre de 390 × 705 px CSS separate prin 18 px. Implementarea folosește două capturi de 390 × 705 px, la aceeași densitate de un pixel pe pixel CSS. Desktopul folosește 1280 × 900 px CSS și 1280 × 900 px în capturi. Am comparat la scara originală, fără redimensionare.

## Verificare vizuală și funcțională

- Am comparat împreună ambele cadre ale prototipului mobil și cele două capturi Chromium. După „Da, vin”, linkul apare sub telefon. Lista arată întâi rândul Marei, confirmarea și revenirea la invitație. Panoul foto-video rămâne lizibil pe o singură coloană. Pagina completă păstrează banda de beneficii sub Hero, omisă în prototipul scurt.
- Pe desktop, firul se termină sub telefon, deasupra linkului. În exemplul de invitați se văd și segmentele și alte rânduri. Bannerul de preferințe din capturile de desktop lasă acces la link și la rândul Marei.
- La nivel de detaliu, am comparat capturile de 228 × 424 px ale invitației pe mobil. Cele patru capturi Chromium pentru copertă, program, întrebare și confirmare dinainte și după implementare sunt identice la nivel de fișier.
- Am verificat în browserul integrat calendarul, comutarea stării ofertei, avansarea programului și revenirea la panoul din Hero. La 320 px informațiile esențiale încap pe rânduri separate. La 864 px panourile și textul păstrează ordinea alternantă. Consola verificată nu a semnalat erori.

## Istoricul corecțiilor

La prima verificare, schimbarea dimensiunii după confirmare lăsa programul parțial vizibil deasupra răspunsului. Am corectat poziția internă a invitației la redimensionare. La reverificare, controlul „Schimbă răspunsul” a rămas vizibil după întoarcerea din listă în ambele sensuri, de la 390 la 1280 px și invers. Revenirea la întrebare a readus starea „În așteptare”. Testele verifică și absența cererilor de modificare la API.

Nu au rămas diferențe vizuale care necesită corecție pentru această cerință. Verificarea folosește ferestre de browser redimensionate, fără dispozitive fizice și fără măsurarea conversiei.

## Verificări automate

Buildul izolat a trecut cu verificarea TypeScript și două procese de compilare. ESLint a trecut pentru fișierele verificate. [Verificarea rutelor](.local-dev/claritate/smoke.log) a trecut pentru 69 din 69 de rute.

Au trecut toate cele 105 cazuri din suita paginii publice, cu un singur proces de testare. [Chromium și Firefox](.local-dev/claritate/suite.log) au trecut câte 35. Lansarea inițială WebKit nu a găsit bibliotecile locale. [Rularea separată WebKit](.local-dev/claritate/webkit.log), folosind configurația locală a proiectului, a trecut 35 din 35.

## Furnizori și Ziua evenimentului

Am comparat panourile din conceptele alese cu secțiunile din buildul izolat. În planșele de mai jos, stânga arată referința, iar dreapta implementarea. Am normalizat lățimea pentru comparație. Conceptele sunt ilustrații ale interfeței, cu alte dimensiuni și cu unele titluri repetate. Capturile separate arată pagina la dimensiunile reale.

| Exemplu                      | Comparație desktop                                        | Comparație mobil                                         | Capturi din implementare                                                                                                                                                                |
| ---------------------------- | --------------------------------------------------------- | -------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Furnizori, ofertă acceptată  | [Varianta 1](.local-dev/panouri/qa-furnizori-desktop.png) | [Varianta 1](.local-dev/panouri/qa-furnizori-mobile.png) | [1440](.local-dev/panouri/furnizori-1440.png) · [864](.local-dev/panouri/furnizori-864.png) · [390](.local-dev/panouri/furnizori-390.png) · [320](.local-dev/panouri/furnizori-320.png) |
| Furnizori, ofertă în analiză | —                                                         | —                                                        | [1440](.local-dev/panouri/oferta-1440.png) · [390](.local-dev/panouri/oferta-390.png)                                                                                                   |
| Programul serii, ora 19:00   | [Varianta 2](.local-dev/panouri/qa-program-desktop.png)   | [Varianta 2](.local-dev/panouri/qa-program-mobile.png)   | [1440](.local-dev/panouri/program-1440.png) · [864](.local-dev/panouri/program-864.png) · [390](.local-dev/panouri/program-390.png) · [320](.local-dev/panouri/program-320.png)         |

### Rezultatul comparației

- În secțiunea Furnizori, oferta selectată și categoria din buget au aceeași evidențiere. Desktopul permite filtrarea pe categorie și selecția din tabel. Telefonul afișează câte o ofertă, cu două săgeți. Segmentele din buget arată stadii distincte. Acceptarea trece categoria din „Planificat” în „Rezervat”. Plata rămâne separată.
- Programul afișează cele patru ore din invitație. Momentul curent are marcaj verde, iar cele trecute au bifă. La 22:00 se păstrează „Concert live” din invitație. Listele complete sunt accesibile prin extindere. Am folosit fotografiile și avatarurile disponibile în proiect.
- La prima probă pe telefonul de 320 px, „Conversații” ocupa încă un rând pentru ultima literă. Am separat pe ecranele înguste orele de rezumatul „Acum” și „Urmează”. În captura finală la 320 px ambele denumiri sunt întregi. Măsurătorile făcute imediat la schimbarea dimensiunii au indicat depășiri temporare. După randare, la 320, 360, 390, 821, 864 și 1440 px, lățimea documentului a coincis cu lățimea vizibilă și cele două panouri s-au încadrat.

### Verificare finală

[Buildul cu setările proiectului](.local-dev/panouri/default-build.log) a trecut cu TypeScript. [Suita automatizată](.local-dev/panouri/final.log) a trecut toate cele 108 cazuri în Chromium, Firefox și WebKit, cu un singur proces. [Verificarea rutelor](.local-dev/panouri/smoke.log) a trecut 69 din 69. În prima rulare, configurația de build trimitea inclusiv verificarea stării serviciului de pe /checkout către un port inactiv, iar WebKit global nu găsea biblioteca libwoff2dec. Rularea completă a folosit configurația implicită de build și WebKit local, fără schimbări la checkout.

## Furnizori pe mobil

[Comparație cu schița aprobată](.local-dev/furnizori-mobil/qa.png) · [Înainte și acum la 390 px](.local-dev/furnizori-mobil/comparatie.png) · [Bugetul extins](.local-dev/furnizori-mobil/extins-390.png) · [Oferta în analiză la 320 px](.local-dev/furnizori-mobil/oferta-320.png)

Am păstrat alinierea secțiunilor din pagină și am lăsat săgeților câte 44 px pentru apăsare. Pe telefon, oferta și categoria ei din buget apar împreună. Celelalte categorii se deschid cu „Vezi toate”. Descrierea spune unde apare costul și cui îi plătești. „Sumă rezervată” și „Contract adăugat” înlocuiesc formulările din schiță. La 320 px, ambele variante ale butonului încap pe un rând.

La 864, 1214 și 1440 px, [comparația capturilor de desktop](.local-dev/furnizori-mobil/desktop.log) a găsit zero pixeli diferiți pentru fiecare dintre cele două stări ale ofertei. [Verificările de încadrare](.local-dev/furnizori-mobil/capture.log) au acoperit 19 lățimi între 320 și 1440 px.

[Buildul izolat](.local-dev/furnizori-mobil/build.log) a trecut. Au trecut [111 din 111 teste](.local-dev/furnizori-mobil/test.log) în Chromium, Firefox și WebKit, inclusiv deschiderea bugetului din tastatură și păstrarea selecției la schimbarea lățimii. [Verificarea rutelor](.local-dev/furnizori-mobil/smoke.log) a trecut pentru toate cele 69 de pagini.

final result: passed
