# Sarbato mobil · Organizator de evenimente

**Exclusiv repararea ecranelor Android · 31 decembrie 2026.** Andrei a oprit dezvoltarea obișnuită până la corectarea și verificarea tuturor celor 288 de cadre. Nu adăuga funcții sau conținut. La reluare urmează [etapa activă](GOAL.md) și [verificarea vizuală](VISUAL-QA.md). Instrucțiunile mai vechi de dezvoltare și livrare rămân suspendate.

**[GOAL de execuție integrală Android](GOAL.md)** · Verifică [starea reală și dovezile](../../mobile/design-qa.md) la fiecare reluare.

**Obiectivul produsului** este ca o persoană sau o echipă să poată crea un eveniment, să știe ce are de făcut, cu cine, până când și cu ce costuri, să coordoneze ziua și să încheie proiectul. Un eveniment poate funcționa de la început până la arhivare fără o invitație digitală.

[Revizie Android și lecții din testare](REVIEW-ANDROID.md) · [Predarea actuală](HANDOFF-ANDROID.md) · [Rezultate pe funcții](../../mobile/qa/STADIU-ANDROID.md)

## De unde începi

1. Citește [arhitectura nativă](NATIV.md), [traseele și regulile produsului](PRODUS.md) și [harta platformei web](HARTA.md).
2. Deschide [registrul de lucru](ECRANE.md). M001 este prima pagină. Codul M corespunde paginii din [albumul de referință](referinte/Ecrane.pdf). Planșa din albumul mare este un identificator separat.
3. Urmează [obiectivele și contractele](OBIECTIVE.md) și [regulile de integrare](BACKEND.md). Verifică întâi dacă operația necesară există, ce primește, ce persistă și cum răspunde la repetare.
4. Folosește [Visual QA](VISUAL-QA.md) și [fișa de control](FISA.md) la fiecare stare. Pentru M001 vezi [raportul nativ](../../mobile/design-qa.md).
5. Verifică [ordinea și condițiile de livrare](LIVRARE.md). Paginile lipsă se adaugă în registru cu identificator nou. Păstrează numerele deja publicate.

## Stare și limite

- Inventarul inițial cuprinde 288 de cadre în 96 de planșe. Include erori, succes, exemple, pași interni și versiuni alternative ale aceleiași pagini. Primele 114 provin din cele două seturi aprobate. Restul sunt completări acceptate ca punct de plecare. Aprobarea unei imagini nu certifică implementarea.
- Etapa curentă este exclusiv Android nativ. iOS este amânat și nu blochează nicio verificare sau livrare Android. Un ecran lipsă rămâne explicit fără referință. Nu îl implementăm prin analogie fără validarea conceptului.
- Codul aplicației mobile este separat în [mobile](../../mobile). Android folosește Kotlin și Android SDK. iOS folosește Swift și SwiftUI. Proiectele au interfețe, navigare și executabile native independente. Singurele resurse comune sunt grafica, specificațiile și contractele API. Alegerea tehnică inițială nu stabilește numele comerciale sau conturile din magazine.
- Baza documentară este checkout-ul Sarbato la 92e0692 plus fișierele locale existente la inventariere. Revalidăm metodele și permisiunile în sursa curentă înainte de fiecare obiectiv. Fișierele web aflate în lucru nu sunt rezultate ale etapei mobile.

## Regula care oprește lucrul

O pagină se închide doar după comparația cu imaginea stabilită, remedierea diferențelor, retestare, confirmarea vizuală documentată și verificarea rezultatului funcțional. Fiecare decizie se aplică platformei testate. Un build reușit nu constituie confirmare vizuală. Fără dovadă sau în caz de dezacord, marchează pagina BLOCAT și continuă doar pe problemele ei.
