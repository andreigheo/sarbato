# Cum se organizează un eveniment

## Contextul activ

Contul poate avea mai multe spații și roluri. Fiecare spațiu al organizatorului corespunde unui eveniment. Afișează titlul real, tipul, data sau „Data nu e stabilită”, locul dacă există și stadiul pregătirii. Schimbarea evenimentului închide panourile și căutările vechi, oprește cererile și izolează documentele, istoricul și schițele. Nu afișa nici măcar temporar datele celui anterior.

**Acasă** răspunde la „Ce urmează?”. În ordine, arată o problemă urgentă din ziua evenimentului, reluarea configurării, o scadență sau sarcină prioritară, apoi acțiunile săptămânii. După încheiere arată sarcinile rămase și arhiva. Un card cu invitație apare numai dacă aceasta este acțiunea relevantă. Nu impune o copertă florală, un plic sau un cuplu altor evenimente. M049 este exemplul unei singure stări.

| Filă | Motivul intrării | Destinații |
|---|---|---|
| Acasă | Reiau ce este important acum | Schimbare eveniment, căutare, notificări, asistent, intervenții urgente |
| Plan | Văd progresul și organizez timpul | Etape, sarcini, calendar, program, dependențe, responsabili |
| Invitați sau Participanți | Gestionez persoanele și răspunsurile | Grupuri, import, invitații opționale, confirmări, mese, meniuri, transport, cazare și prezență |
| Buget | Urmăresc angajamentele și plățile | Categorii, estimări, cheltuieli, scadențe, documente |
| Mai mult | Ajung la instrumentele specializate | Furnizori, inspirație, echipă, activitate, automatizări, riscuri, ziua evenimentului, închidere și setări |

Intrarea din căutare, notificare sau scurtătură deschide aceeași resursă. Înapoi revine la fila, poziția și filtrele precedente. Ecranele de detaliu au înapoi și acțiunea principală la îndemână. Un dialog se închide înaintea paginii. Protejează modificările nesalvate. Un link public funcționează fără cont de organizator. Furnizorii și administratorii folosesc meniuri proprii după alegerea contextului.

## Configurare fără presupuneri

Selectează explicit un tip din [schema existentă](../../packages/contracts/src/index.ts). Trimite întotdeauna `eventType` deoarece valoarea implicită din API este `wedding`. Trimite `title`, `eventDate` când este cunoscută, `location`, `organizerName`, moneda, fusul și limba când sunt disponibile. Numele partenerilor se folosesc doar când sunt relevante. Nu seta o dată fictivă. Păstrează câmpurile tehnice istorice la granița API.

| Tip API | Exemplu de obiectiv și vocabular | Ce verificăm în primul traseu |
|---|---|---|
| wedding | Nuntă, parteneri, ceremonie | Plan, locație, invitați, mese, avans și program |
| baptism | Botez, familie, gazde | Titlu liber, ceremonie și masă, fără doi parteneri obligatorii |
| birthday | Aniversare personală, gazdă | Dată, activități, grupuri, tort și cost pe persoană |
| corporate | Eveniment de companie, echipă | Responsabili, furnizori, buget și participanți fără relații de familie |
| conference | Conferință, sesiuni și participanți | Program, sală, prezență și sarcini fără invitație creată |
| anniversary | Aniversare, ocazie | Titlul și anul sunt libere, fără obligația unei ceremonii |
| private_party | Petrecere privată | Listă simplă, preferințe, muzică și program |
| festival | Festival, echipe, acces | Momente, logistică, plan de ploaie și incidente |
| fundraiser | Strângere de fonduri, voluntari | Sarcini și costuri. Nu presupune colectarea donațiilor în aplicație |
| other | Alt eveniment, organizator | Titlu, data opțională, plan gol și prima sarcină manuală |

Configurația propusă reunește tipul, identitatea, locul, dimensiunea, bugetul, stilul, progresul și preferințele. Salvează secțiunile pe măsură ce sunt completate. Înainte de generare arată rezumatul. Acceptarea propunerii aplică numai sarcinile selectate. La revenire citește configurația salvată. Dacă un tip nu poate fi generat, păstrează-l și oferă planificare manuală. Nu transforma automat evenimentul în nuntă.

## Scenarii de acceptare pentru produs

1. **Conferință fără invitații**. Creează „Forumul de design”, adaugă o sarcină de rezervare a sălii, alocă un responsabil, introdu un cost, importă participanții și marchează sosirea. La redeschidere, bugetul și prezența corespund evenimentului. Niciun pas nu solicită miri, plic sau publicarea unei invitații.
2. **Eveniment de companie**. Un coordonator vede programul și echipa, dar fără permisiune de buget nu poate accesa costuri nici din căutare. Proprietarul compară ofertele și înregistrează avansul o singură dată.
3. **Festival**. Pregătește planul pentru ploaie, simulează-l, aprobă-l și activează-l. Verifică responsabilul fiecărei sarcini și absența notificărilor către public fără o acțiune explicită.
4. **Petrecere și nuntă**. Schimbă între ele în aceeași sesiune. Grupurile, stilul invitației și programul rămân separate. Când modifici răspunsul unei persoane, celelalte persoane din grup își păstrează alegerile.
5. **După eveniment**. Revizuiește documentele, cheltuielile și permisiunile foto. Mulțumirile sunt opționale. Un export sau o arhivare indisponibilă nu afișează succes.

Acestea sunt scenarii de produs care trebuie testate. Conceptul de conferință M243 arată doar editorul. Lipsesc în special paginile Acasă, configurare și program specifice altor tipuri, exemplele cu mai multe zile, înscriere cu capacitate, roluri de voluntari și sesiuni paralele. Specifică fiecare extensie separat înainte de a o promite sau implementa.
