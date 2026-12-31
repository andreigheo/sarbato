# Visual QA obligatoriu pentru fiecare cadru

## Singura etapă activă din 31 decembrie 2026

Lucrăm exclusiv la aspectul ecranelor Android. [Decizia de lucru](GOAL.md) suspendă dezvoltarea funcțională până la terminarea corecțiilor. Cele 288 de cadre includ și stările alternative. Nu folosi verdictul unei versiuni vechi ca dovadă pentru cea redimensionată.

1. Deschide planșa originală și captura Android la aceeași rezoluție. Verifică de sus în jos antetul, textul, imaginile, obiectele, spațiile, comenzile și meniul cu cinci file. Respectă cererea de afișare compactă. Nu micșora interfața din setările telefonului pentru a ascunde problema.
2. Corectează numai aspectul. Păstrează funcțiile, datele reale, protecțiile și zonele de atingere. Verifică dacă sunt vizibile comenzile cu tastatura deschisă, după derulare și la text mărit, pe ecrane scurte și înalte.
3. Reia pe Android exact starea afectată. Păstrează în fișa proprie capturile, versiunea, diferențele observate și verdictul. Dacă o modificare comună afectează alte pagini, reverifică-le. Nu repeta probe neschimbate.
4. Marchează separat ce este comparat, ce necesită corecție, ce așteaptă retestare, ce este blocat și ce a fost acceptat vizual. Pentru suprafețe protejate păstrează protecția, documentează ce se poate inspecta legitim și lasă deschis ce nu se poate verifica.

[Albumul de comparații](../../mobile/qa/review-20261230/compact-024/comparatii.html) și [inventarul](../../mobile/qa/review-20261230/compact-024/dimensiuni.csv) arată dovezi disponibile, fără a exprima numărul paginilor terminate.

**Regula de oprire.** Nu începe pagina următoare dacă referința lipsește, dacă rămâne o diferență vizibilă neacceptată sau dacă lipsește verificarea pe Android. Nu schimba imaginea țintă ca să treacă testul. Păstrează decizia umană distinctă de rezultat.

## Procedură repetabilă

1. Fixează M, starea, limba, datele sintetice și pagina din [album](referinte/Ecrane.pdf). Pentru comparația fină folosește PNG-ul original fără compresie suplimentară. La conflict între variante, consemnează care e canonică. O eroare de text din concept cere corecție documentată.
2. Măsoară înainte de cod. Notează dimensiunea, ariile de sistem, marginile, spațiile verticale, grila, culorile, liniile de bază, greutatea literelor, pictogramele, colțurile, umbrele, decupajul fotografiilor și ordinea de focalizare. Convertește px în unități native după densitatea dispozitivului. Nu scala pagina întreagă ca fotografie.
3. Pornește aplicația reală din stare curată și la revenirea din fundal. Înregistrează buildul, modelul, sistemul, rezoluția, densitatea, tema, mărimea textului și starea datelor. Capturează PNG fără ramă prin adb sau simctl. Nu folosi randări web sau imagini generate drept dovadă nativă.
4. Compară la aceeași dimensiune, întâi alăturat, apoi suprapus și prin diferența absolută pe canale. Inspectează separat detaliile la 200–400%. La alt raport de aspect compară regiunile omoloage și spațiile disponibile. Nu întinde captura. Delimitează eventualele excluderi, doar pentru elemente dinamice de sistem, niciodată pentru conținut.
5. Înregistrează pentru fiecare diferență poziția, măsurarea, cauza, remedierea și noua captură. Repetă după fiecare schimbare. Orice decalaj de un pixel se investighează. Nicio medie a culorilor nu poate accepta singură o pagină.
6. Verifică Android pe telefon compact și înalt. Include decupaj, gesturi, ambele teme dacă se aplică, text mărit, contrast, TalkBack sau VoiceOver, reducerea mișcării, tastatură, revenire și pierderea rețelei. Derulează până la ultima acțiune. Verifică orientările permise. Pentru formulare acoperă încărcare, gol, succes, eroare, expirare, conflict și refuz. Motivează stările neaplicabile.
7. Actualizează [fișa](FISA.md), capturile și [registrul](ECRANE.md). P0 blochează accesul, expune date sau pierde informații. P1 include dovezi lipsă sau o compoziție incorectă. P2 indică diferențe locale de stil. P3 consemnează detalii minore. Orice diferență trebuie rezolvată sau acceptată explicit și documentată, indiferent de severitate.

## Identitate

Păstrează [direcția proiectului](../../DESIGN.md) și [tokenurile](../../src/app/globals.css). Fundal deschis #f7f7f3, text #19151d, brand #3b183f, accent #f06449, succes #1f6b53. Folosește Afacad Flux pentru titluri de sistem, Inter pentru interfața operațională și Fraunces doar în conținutul creativ al invitației. Marca ilustrată se păstrează ca resursă. Nu recrea sigla cu un font aproximativ. Un motiv specific lansării nu se extinde la toate suprafețele produsului.

## M001 · Lansare

[Original 500 × 1055](referinte/M001.png). Ecran integral în culoarea prunei, fără bară de navigare proprie, fără câmpuri sau butoane. Fundalul grafic are granulație fină în jurul #400f3c. Plicul crem cu sigiliu roșu, bifa, inscripția Sarbato și cele trei linii formează o singură marcă. Centrul optic este în jurul (249, 529). Zona grafică de 280 × 280 cu umbră începe la (110, 388). La alte formate centrăm pătratul cu latura 56% din dimensiunea scurtă și păstrăm proporțiile. Verifică muchiile pătratului, lizibilitatea și absența unui flash alb. O singură descriere accesibilă „Sarbato, organizator de evenimente”. După pornire verifică automat trecerea la M002 și fiecare acțiune vizibilă. Versiunea cu sigla permanentă a fost retrasă.

## După o întrerupere sau o diferență neașteptată

- Înainte de rulare citește ultima fișă și ultimul lot. Diferențiază defectul aplicației, eroarea probei, lipsa unui contract și întreruperea mediului. Notează motivul reluării.
- La 143 consemnează ultimul pas observat. Nu acorda verdict pentru pașii următori. Păstrează capturile și măsurătorile în dosarul versiunii, separat de rulările reușite. La 75 verifică memoria și reia prin coadă.
- Măsoară separat conturul și conținutul. Verifică diacriticele, extremitățile literelor înclinate, numele lungi, selecția, câmpul activ și ultimul buton cu tastatura afișată. La mărirea textului verifică din nou încadrarea după derulare.
- Pentru date private verifică inclusiv intervalul dintre revenire și răspunsul serviciului. Testează acces valabil, revocat, expirat și conexiune indisponibilă. Nu dezactiva protecția capturilor.
- Păstrează o singură stare activă. O constatare cu risc de expunere sau pierdere de date se investighează înaintea retușurilor. Notează punctul de întrerupere și revino la el fără să îi schimbi verdictul.
