# Obiective de implementare

**Exclusiv repararea ecranelor Android · 31 decembrie 2026.** Andrei a oprit dezvoltarea obișnuită până la corectarea și verificarea tuturor celor 288 de cadre. Nu adăuga funcții sau conținut. La reluare urmează [etapa activă](GOAL.md) și [verificarea vizuală](VISUAL-QA.md). Instrucțiunile mai vechi de dezvoltare și livrare rămân suspendate.

Fiecare obiectiv grupează cadre din [registru](ECRANE.md). Ordinea de implementare este în [livrare](LIVRARE.md). Legăturile indică metodele clientului web folosite ca reper pentru rute și parametri. Confirmă schema și drepturile în server înainte de integrare. O metodă apropiată nu garantează toate acțiunile din imagine. Deschide separat lipsurile descrise la verificare. Etapa Android acoperă intrarea în aplicație prin G00, G01 și G02.

## G00

**Lansare locală** · Nicio cerere. Marca apare din resursele aplicației. Nu există un endpoint de splash.

[M001](referinte/Ecrane.pdf#page=1)

Fără dependențe de server.

**Verificare** — Lansarea pe Android deschide automat M002 fără a depinde de rețea. Verifică atingerea fiecărei acțiuni.

## G01

**Acces și recuperare** · Identifică sesiunea, gestionează autentificarea, expirarea și revenirea din email.

[M002](referinte/Ecrane.pdf#page=2) [M018](referinte/Ecrane.pdf#page=18) [M019](referinte/Ecrane.pdf#page=19) [M029](referinte/Ecrane.pdf#page=29) [M030](referinte/Ecrane.pdf#page=30) [M031](referinte/Ecrane.pdf#page=31) [M032](referinte/Ecrane.pdf#page=32) [M033](referinte/Ecrane.pdf#page=33) [M034](referinte/Ecrane.pdf#page=34) [M035](referinte/Ecrane.pdf#page=35) [M038](referinte/Ecrane.pdf#page=38) [M039](referinte/Ecrane.pdf#page=39) [M041](referinte/Ecrane.pdf#page=41) [M043](referinte/Ecrane.pdf#page=43) [M048](referinte/Ecrane.pdf#page=48)

[me](../../src/lib/api/client.ts#L1185) · [signIn](../../src/lib/api/client.ts#L1150) · [logout](../../src/lib/api/client.ts#L1156) · [requestPasswordReset](../../src/lib/api/client.ts#L1161) · [resetPassword](../../src/lib/api/client.ts#L1167) · [requestMagicLink](../../src/lib/api/client.ts#L1173) · [exchangeMagicLink](../../src/lib/api/client.ts#L1179)

**Verificare** — Dovedește relansarea după închidere și izolarea linkurilor expirate. Interfața de link depinde de configurare.

## G02

**Înregistrare** · Validează emailul, parola și acordurile, apoi confirmă emailul prin cod sau link.

[M003](referinte/Ecrane.pdf#page=3) [M004](referinte/Ecrane.pdf#page=4) [M005](referinte/Ecrane.pdf#page=5) [M006](referinte/Ecrane.pdf#page=6) [M007](referinte/Ecrane.pdf#page=7) [M008](referinte/Ecrane.pdf#page=8) [M036](referinte/Ecrane.pdf#page=36) [M037](referinte/Ecrane.pdf#page=37) [M046](referinte/Ecrane.pdf#page=46) [M047](referinte/Ecrane.pdf#page=47)

[register](../../src/lib/api/client.ts#L1135) · [requestEmailVerification](../../src/lib/api/client.ts#L1140) · [verifyEmail](../../src/lib/api/client.ts#L1145)

**Verificare** — Confirmarea emailului nu implică autentificare automată. Un cod greșit nu creează cont suplimentar.

## G03

**Context de lucru** · Selectează spațiul sau organizația și reintră în invitația care a pornit fluxul.

[M020](referinte/Ecrane.pdf#page=20) [M021](referinte/Ecrane.pdf#page=21) [M026](referinte/Ecrane.pdf#page=26) [M028](referinte/Ecrane.pdf#page=28) [M040](referinte/Ecrane.pdf#page=40)

[me](../../src/lib/api/client.ts#L1185) · [workspaces](../../src/lib/api/client.ts#L1209) · [workspaceBootstrap](../../src/lib/api/client.ts#L1219) · [invitation](../../src/lib/api/client.ts#L1305) · [acceptInvitation](../../src/lib/api/client.ts#L1313) · [declineInvitation](../../src/lib/api/client.ts#L1318) · [vendorInvitationPreview](../../src/lib/api/client.ts#L1326) · [acceptVendorInvitation](../../src/lib/api/client.ts#L1339) · [declineVendorInvitation](../../src/lib/api/client.ts#L1350)

**Verificare** — Testează două spații, un rol retras și alt cont conectat. Nu transfera schițele între ele.

## G04

**Creare și configurare** · Creează evenimentul, salvează cele opt secțiuni, cere planul și aplică selecția.

[M009](referinte/Ecrane.pdf#page=9) [M010](referinte/Ecrane.pdf#page=10) [M011](referinte/Ecrane.pdf#page=11) [M012](referinte/Ecrane.pdf#page=12) [M013](referinte/Ecrane.pdf#page=13) [M014](referinte/Ecrane.pdf#page=14) [M015](referinte/Ecrane.pdf#page=15) [M016](referinte/Ecrane.pdf#page=16) [M022](referinte/Ecrane.pdf#page=22) [M023](referinte/Ecrane.pdf#page=23) [M042](referinte/Ecrane.pdf#page=42) [M044](referinte/Ecrane.pdf#page=44) [M045](referinte/Ecrane.pdf#page=45)

[createWorkspace](../../src/lib/api/client.ts#L1210) · [updateWorkspace](../../src/lib/api/client.ts#L1278) · [onboarding](../../src/lib/api/client.ts#L1429) · [updateOnboarding](../../src/lib/api/client.ts#L1433) · [completeOnboarding](../../src/lib/api/client.ts#L1442) · [createPlanGeneration](../../src/lib/api/client.ts#L1457) · [planProposals](../../src/lib/api/client.ts#L1472) · [planProposal](../../src/lib/api/client.ts#L1477) · [updatePlanProposal](../../src/lib/api/client.ts#L1481) · [applyPlanProposal](../../src/lib/api/client.ts#L1501) · [job](../../src/lib/api/client.ts#L1380)

**Verificare** — La întrerupere reia după ID. Verifică fiecare tip și nu genera dubluri la repetare.

## G05

**Plan, Acasă și program** · Deschide starea reală, sarcinile și proiecțiile calendaristice. Modifică resursa sursă.

[M017](referinte/Ecrane.pdf#page=17) [M049](referinte/Ecrane.pdf#page=49) [M050](referinte/Ecrane.pdf#page=50) [M051](referinte/Ecrane.pdf#page=51) [M052](referinte/Ecrane.pdf#page=52) [M053](referinte/Ecrane.pdf#page=53) [M054](referinte/Ecrane.pdf#page=54) [M199](referinte/Ecrane.pdf#page=199) [M200](referinte/Ecrane.pdf#page=200) [M201](referinte/Ecrane.pdf#page=201)

[dashboard](../../src/lib/api/client.ts#L1746) · [tasks](../../src/lib/api/client.ts#L1517) · [task](../../src/lib/api/client.ts#L1524) · [createTask](../../src/lib/api/client.ts#L1528) · [updateTask](../../src/lib/api/client.ts#L1541) · [transitionTask](../../src/lib/api/client.ts#L1556) · [createSubtask](../../src/lib/api/client.ts#L1565) · [replaceTaskDependencies](../../src/lib/api/client.ts#L1612) · [calendar](../../src/lib/api/client.ts#L1627) · [createCalendarEvent](../../src/lib/api/client.ts#L1635) · [updateCalendarEvent](../../src/lib/api/client.ts#L1648) · [timeline](../../src/lib/api/client.ts#L1669) · [createMilestone](../../src/lib/api/client.ts#L1691) · [updateMilestone](../../src/lib/api/client.ts#L1710) · [recalculateTimeline](../../src/lib/api/client.ts#L1729)

**Verificare** — O modificare se reflectă în toate citirile. Confirmă în contract mementourile, fusul și mutarea în bloc.

## G06

**Căutare, asistent și colaborare** · Caută în context, cere acord pentru efecte, gestionează membrii și activitatea.

[M055](referinte/Ecrane.pdf#page=55) [M056](referinte/Ecrane.pdf#page=56) [M057](referinte/Ecrane.pdf#page=57) [M094](referinte/Ecrane.pdf#page=94) [M095](referinte/Ecrane.pdf#page=95) [M096](referinte/Ecrane.pdf#page=96) [M202](referinte/Ecrane.pdf#page=202) [M203](referinte/Ecrane.pdf#page=203) [M204](referinte/Ecrane.pdf#page=204)

[search](../../src/lib/api/client.ts#L1767) · [notifications](../../src/lib/api/client.ts#L1384) · [updateNotification](../../src/lib/api/client.ts#L1392) · [team](../../src/lib/api/client.ts#L1295) · [invite](../../src/lib/api/client.ts#L1297) · [updateMember](../../src/lib/api/client.ts#L1366) · [removeMember](../../src/lib/api/client.ts#L1375) · [revokeInvitation](../../src/lib/api/client.ts#L1361) · [activity](../../src/lib/api/client.ts#L1416) · [copilotConversations](../../src/lib/api/client.ts#L4525) · [sendCopilotMessage](../../src/lib/api/client.ts#L4603) · [reviewCopilotProposal](../../src/lib/api/client.ts#L4657) · [executeCopilotProposal](../../src/lib/api/client.ts#L4673)

**Verificare** — Niciun rezultat după revocare. Drepturile pe rând din concept se traduc numai în roluri și permisiuni disponibile.

## G07

**Experiența participantului** · Rezolvă tokenul public, evenimentele permise, răspunsul, traseul și fotografiile.

[M024](referinte/Ecrane.pdf#page=24) [M025](referinte/Ecrane.pdf#page=25) [M070](referinte/Ecrane.pdf#page=70) [M071](referinte/Ecrane.pdf#page=71) [M072](referinte/Ecrane.pdf#page=72) [M166](referinte/Ecrane.pdf#page=166) [M167](referinte/Ecrane.pdf#page=167) [M168](referinte/Ecrane.pdf#page=168) [M181](referinte/Ecrane.pdf#page=181) [M182](referinte/Ecrane.pdf#page=182) [M183](referinte/Ecrane.pdf#page=183) [M184](referinte/Ecrane.pdf#page=184) [M185](referinte/Ecrane.pdf#page=185) [M186](referinte/Ecrane.pdf#page=186) [M286](referinte/Ecrane.pdf#page=286) [M287](referinte/Ecrane.pdf#page=287) [M288](referinte/Ecrane.pdf#page=288)

[guestBootstrap](../../src/lib/api/client.ts#L4432) · [guestInvitation](../../src/lib/api/client.ts#L4436) · [guestRsvpBootstrap](../../src/lib/api/client.ts#L4440) · [markGuestInvitationOpen](../../src/lib/api/client.ts#L4444) · [guestRsvp](../../src/lib/api/client.ts#L4462) · [submitGuestRsvp](../../src/lib/api/client.ts#L4466) · [guestEventDayLive](../../src/lib/api/client.ts#L4471) · [guestGallery](../../src/lib/api/client.ts#L4507) · [createGuestMoment](../../src/lib/api/client.ts#L4483) · [completeGuestMoment](../../src/lib/api/client.ts#L4498)

**Verificare** — Testează token greșit, membru străin, termen închis și revenire. Verifică drepturile de publicare separat.

## G08

**Participanți și import** · Gestionează persoane, grupuri, selecții și importuri validate.

[M058](referinte/Ecrane.pdf#page=58) [M059](referinte/Ecrane.pdf#page=59) [M060](referinte/Ecrane.pdf#page=60) [M112](referinte/Ecrane.pdf#page=112) [M187](referinte/Ecrane.pdf#page=187) [M188](referinte/Ecrane.pdf#page=188) [M189](referinte/Ecrane.pdf#page=189) [M190](referinte/Ecrane.pdf#page=190) [M191](referinte/Ecrane.pdf#page=191) [M192](referinte/Ecrane.pdf#page=192)

[households](../../src/lib/api/client.ts#L2442) · [createHousehold](../../src/lib/api/client.ts#L2450) · [guests](../../src/lib/api/client.ts#L2485) · [guest](../../src/lib/api/client.ts#L2492) · [createGuest](../../src/lib/api/client.ts#L2506) · [updateGuest](../../src/lib/api/client.ts#L2553) · [bulkGuests](../../src/lib/api/client.ts#L2575) · [guestTags](../../src/lib/api/client.ts#L2515) · [uploadGuestImport](../../src/lib/api/client.ts#L2595) · [updateGuestImportMapping](../../src/lib/api/client.ts#L2611) · [guestImportRows](../../src/lib/api/client.ts#L2607) · [decideGuestImportRow](../../src/lib/api/client.ts#L2625) · [commitGuestImport](../../src/lib/api/client.ts#L2641) · [overrideRsvpSubmission](../../src/lib/api/client.ts#L2909)

**Verificare** — Test cu duplicate, email incomplet, lot repetat și depășirea cotei. Nu considera eticheta echivalentă cu familia.

## G09

**Studio opțional** · Editează local, serializează și recitește documentul. Separă versiunea publică de schiță.

[M061](referinte/Ecrane.pdf#page=61) [M062](referinte/Ecrane.pdf#page=62) [M063](referinte/Ecrane.pdf#page=63) [M115](referinte/Ecrane.pdf#page=115) [M116](referinte/Ecrane.pdf#page=116) [M117](referinte/Ecrane.pdf#page=117) [M118](referinte/Ecrane.pdf#page=118) [M119](referinte/Ecrane.pdf#page=119) [M120](referinte/Ecrane.pdf#page=120) [M121](referinte/Ecrane.pdf#page=121) [M122](referinte/Ecrane.pdf#page=122) [M123](referinte/Ecrane.pdf#page=123) [M124](referinte/Ecrane.pdf#page=124) [M125](referinte/Ecrane.pdf#page=125) [M126](referinte/Ecrane.pdf#page=126) [M127](referinte/Ecrane.pdf#page=127) [M128](referinte/Ecrane.pdf#page=128) [M129](referinte/Ecrane.pdf#page=129) [M130](referinte/Ecrane.pdf#page=130) [M131](referinte/Ecrane.pdf#page=131) [M132](referinte/Ecrane.pdf#page=132) [M133](referinte/Ecrane.pdf#page=133) [M134](referinte/Ecrane.pdf#page=134) [M135](referinte/Ecrane.pdf#page=135) [M136](referinte/Ecrane.pdf#page=136) [M137](referinte/Ecrane.pdf#page=137) [M138](referinte/Ecrane.pdf#page=138) [M139](referinte/Ecrane.pdf#page=139) [M140](referinte/Ecrane.pdf#page=140) [M141](referinte/Ecrane.pdf#page=141) [M142](referinte/Ecrane.pdf#page=142) [M143](referinte/Ecrane.pdf#page=143) [M144](referinte/Ecrane.pdf#page=144) [M145](referinte/Ecrane.pdf#page=145) [M146](referinte/Ecrane.pdf#page=146) [M147](referinte/Ecrane.pdf#page=147) [M148](referinte/Ecrane.pdf#page=148) [M149](referinte/Ecrane.pdf#page=149) [M150](referinte/Ecrane.pdf#page=150) [M151](referinte/Ecrane.pdf#page=151) [M152](referinte/Ecrane.pdf#page=152) [M153](referinte/Ecrane.pdf#page=153) [M157](referinte/Ecrane.pdf#page=157) [M158](referinte/Ecrane.pdf#page=158) [M159](referinte/Ecrane.pdf#page=159) [M160](referinte/Ecrane.pdf#page=160) [M161](referinte/Ecrane.pdf#page=161) [M162](referinte/Ecrane.pdf#page=162) [M163](referinte/Ecrane.pdf#page=163) [M164](referinte/Ecrane.pdf#page=164) [M165](referinte/Ecrane.pdf#page=165) [M241](referinte/Ecrane.pdf#page=241) [M242](referinte/Ecrane.pdf#page=242) [M243](referinte/Ecrane.pdf#page=243) [M244](referinte/Ecrane.pdf#page=244) [M245](referinte/Ecrane.pdf#page=245) [M246](referinte/Ecrane.pdf#page=246) [M283](referinte/Ecrane.pdf#page=283) [M284](referinte/Ecrane.pdf#page=284) [M285](referinte/Ecrane.pdf#page=285)

[invitationSite](../../src/lib/api/client.ts#L2660) · [saveInvitationDraft](../../src/lib/api/client.ts#L2792) · [invitationVersions](../../src/lib/api/client.ts#L2671) · [restoreInvitationVersion](../../src/lib/api/client.ts#L2675) · [invitationVariants](../../src/lib/api/client.ts#L2712) · [createInvitationVariant](../../src/lib/api/client.ts#L2716) · [saveInvitationVariantDraft](../../src/lib/api/client.ts#L2728) · [invitationSyncPreview](../../src/lib/api/client.ts#L2694) · [applyInvitationSync](../../src/lib/api/client.ts#L2698)

**Verificare** — Catalogul și comenzile locale nu cer API pe gest. Verifică ce câmpuri sunt păstrate. Rezolvarea offline completă este propunere.

## G10

**Agent creativ Pro** · Descriere și referință opțională, propuneri, comparație, aplicare selectivă, salvare.

[M064](referinte/Ecrane.pdf#page=64) [M065](referinte/Ecrane.pdf#page=65) [M066](referinte/Ecrane.pdf#page=66) [M114](referinte/Ecrane.pdf#page=114) [M154](referinte/Ecrane.pdf#page=154) [M155](referinte/Ecrane.pdf#page=155) [M156](referinte/Ecrane.pdf#page=156) [M280](referinte/Ecrane.pdf#page=280) [M281](referinte/Ecrane.pdf#page=281) [M282](referinte/Ecrane.pdf#page=282)

[workspaceBilling](../../src/lib/api/client.ts#L1223) · [invitationSite](../../src/lib/api/client.ts#L2660) · [saveInvitationDraft](../../src/lib/api/client.ts#L2792)

**Verificare** — Lipsește contractul demonstrat pentru generare grafică, progres, cost, oprire și recuperare. Nu reutiliza automat asistentul de planificare. Blochează generarea până la definirea lor.

## G11

**Publicare, formular și campanii** · Verifică, publică, selectează publicul, confirmă explicit și urmărește rezultatele.

[M067](referinte/Ecrane.pdf#page=67) [M068](referinte/Ecrane.pdf#page=68) [M069](referinte/Ecrane.pdf#page=69) [M113](referinte/Ecrane.pdf#page=113) [M169](referinte/Ecrane.pdf#page=169) [M170](referinte/Ecrane.pdf#page=170) [M171](referinte/Ecrane.pdf#page=171) [M172](referinte/Ecrane.pdf#page=172) [M173](referinte/Ecrane.pdf#page=173) [M174](referinte/Ecrane.pdf#page=174) [M175](referinte/Ecrane.pdf#page=175) [M176](referinte/Ecrane.pdf#page=176) [M177](referinte/Ecrane.pdf#page=177) [M178](referinte/Ecrane.pdf#page=178) [M179](referinte/Ecrane.pdf#page=179) [M180](referinte/Ecrane.pdf#page=180)

[rsvpForm](../../src/lib/api/client.ts#L2893) · [saveRsvpForm](../../src/lib/api/client.ts#L2928) · [publishRsvpForm](../../src/lib/api/client.ts#L2941) · [invitationPreflight](../../src/lib/api/client.ts#L2689) · [publishInvitation](../../src/lib/api/client.ts#L2805) · [invitationRecipients](../../src/lib/api/client.ts#L2664) · [createInvitationRecipients](../../src/lib/api/client.ts#L2766) · [recipientAccessLinks](../../src/lib/api/client.ts#L2757) · [downloadRecipientQr](../../src/lib/api/client.ts#L2784) · [campaigns](../../src/lib/api/client.ts#L2819) · [createCampaign](../../src/lib/api/client.ts#L2823) · [campaignAudiencePreview](../../src/lib/api/client.ts#L2855) · [transitionCampaign](../../src/lib/api/client.ts#L2876) · [campaignRecipients](../../src/lib/api/client.ts#L2865)

**Verificare** — Nu presupune întrebări arbitrare, dezactivare, programare sau retrimitere selectivă fără verificarea operației. Canalul extern nu confirmă livrarea.

## G12

**Logistică** · Alocă locuri, meniuri, transport și cazare, apoi publică planurile validate.

[M073](referinte/Ecrane.pdf#page=73) [M074](referinte/Ecrane.pdf#page=74) [M075](referinte/Ecrane.pdf#page=75) [M076](referinte/Ecrane.pdf#page=76) [M077](referinte/Ecrane.pdf#page=77) [M078](referinte/Ecrane.pdf#page=78) [M193](referinte/Ecrane.pdf#page=193) [M194](referinte/Ecrane.pdf#page=194) [M195](referinte/Ecrane.pdf#page=195) [M196](referinte/Ecrane.pdf#page=196) [M197](referinte/Ecrane.pdf#page=197) [M198](referinte/Ecrane.pdf#page=198)

[rsvpDashboard](../../src/lib/api/client.ts#L2897) · [seatingPlan](../../src/lib/api/client.ts#L1796) · [createSeatingTable](../../src/lib/api/client.ts#L1824) · [replaceSeatingAssignments](../../src/lib/api/client.ts#L1904) · [publishSeatingPlan](../../src/lib/api/client.ts#L2001) · [menus](../../src/lib/api/client.ts#L2951) · [setGuestMenuSelection](../../src/lib/api/client.ts#L2987) · [allergyIssues](../../src/lib/api/client.ts#L2996) · [transportPlan](../../src/lib/api/client.ts#L2046) · [updateTransportRoute](../../src/lib/api/client.ts#L2121) · [replaceTransportAssignments](../../src/lib/api/client.ts#L2142) · [publishTransportPlan](../../src/lib/api/client.ts#L2157) · [accommodationStay](../../src/lib/api/client.ts#L2365) · [replaceAccommodationAllocations](../../src/lib/api/client.ts#L2400) · [publishAccommodationStay](../../src/lib/api/client.ts#L2415)

**Verificare** — Testează capacitate, intervale, modificarea răspunsului și conflicte. Schița nu se expune public.

## G13

**Achiziții** · Caută, compară, solicită, negociază și rezervă un serviciu pentru eveniment.

[M079](referinte/Ecrane.pdf#page=79) [M080](referinte/Ecrane.pdf#page=80) [M081](referinte/Ecrane.pdf#page=81) [M082](referinte/Ecrane.pdf#page=82) [M083](referinte/Ecrane.pdf#page=83) [M084](referinte/Ecrane.pdf#page=84) [M208](referinte/Ecrane.pdf#page=208) [M209](referinte/Ecrane.pdf#page=209) [M210](referinte/Ecrane.pdf#page=210)

[marketplaceVendors](../../src/lib/api/client.ts#L3026) · [marketplaceVendor](../../src/lib/api/client.ts#L3034) · [setVendorFavorite](../../src/lib/api/client.ts#L3047) · [vendorShortlists](../../src/lib/api/client.ts#L3056) · [setShortlistVendor](../../src/lib/api/client.ts#L3087) · [createRfq](../../src/lib/api/client.ts#L3108) · [replaceRfqRecipients](../../src/lib/api/client.ts#L3123) · [transitionRfq](../../src/lib/api/client.ts#L3137) · [offerComparison](../../src/lib/api/client.ts#L3164) · [transitionOffer](../../src/lib/api/client.ts#L3168) · [sendNegotiationMessage](../../src/lib/api/client.ts#L3188) · [commercialBooking](../../src/lib/api/client.ts#L3201) · [transitionBooking](../../src/lib/api/client.ts#L3215)

**Verificare** — Verifică disponibilitatea, termenul și suma. Retragerea nu anulează tacit un contract.

## G14

**Buget, documente și simulări** · Asociază o cheltuială cu rezervarea, tranșele, plățile directe și documentele.

[M085](referinte/Ecrane.pdf#page=85) [M086](referinte/Ecrane.pdf#page=86) [M087](referinte/Ecrane.pdf#page=87) [M088](referinte/Ecrane.pdf#page=88) [M089](referinte/Ecrane.pdf#page=89) [M090](referinte/Ecrane.pdf#page=90) [M205](referinte/Ecrane.pdf#page=205) [M206](referinte/Ecrane.pdf#page=206) [M207](referinte/Ecrane.pdf#page=207) [M211](referinte/Ecrane.pdf#page=211) [M212](referinte/Ecrane.pdf#page=212) [M213](referinte/Ecrane.pdf#page=213) [M214](referinte/Ecrane.pdf#page=214) [M215](referinte/Ecrane.pdf#page=215) [M216](referinte/Ecrane.pdf#page=216)

[budget](../../src/lib/api/client.ts#L3279) · [upsertBudget](../../src/lib/api/client.ts#L3283) · [createBudgetItem](../../src/lib/api/client.ts#L3321) · [createExpense](../../src/lib/api/client.ts#L3345) · [createPaymentSchedule](../../src/lib/api/client.ts#L3369) · [createCommercialPayment](../../src/lib/api/client.ts#L3381) · [commercialContracts](../../src/lib/api/client.ts#L3231) · [documents](../../src/lib/api/client.ts#L3428) · [createUploadSession](../../src/lib/api/client.ts#L3436) · [putSignedUpload](../../src/lib/api/client.ts#L3484) · [completeUploadSession](../../src/lib/api/client.ts#L3486) · [createVaultDocument](../../src/lib/api/client.ts#L3504) · [createDocumentDownload](../../src/lib/api/client.ts#L3510) · [commercialExport](../../src/lib/api/client.ts#L3410) · [signerFakeAction](../../src/lib/api/client.ts#L3638) · [fakePaymentAction](../../src/lib/api/client.ts#L3680)

**Verificare** — Reconciliere la redeschidere. Scanarea este nativă, simulările sunt izolate. Nu activa încasarea între organizator și furnizor.

## G15

**Inspirație și decor** · Creează panou, salvează paleta și recitește rezultatul.

[M091](referinte/Ecrane.pdf#page=91) [M092](referinte/Ecrane.pdf#page=92) [M093](referinte/Ecrane.pdf#page=93) [M217](referinte/Ecrane.pdf#page=217) [M218](referinte/Ecrane.pdf#page=218) [M219](referinte/Ecrane.pdf#page=219)

[creativeState](../../src/lib/api/client.ts#L1750) · [updateCreativeState](../../src/lib/api/client.ts#L1754)

**Verificare** — Extracția culorilor este locală. Partajarea externă cere contract explicit de acces și revocare.

## G16

**Unelte și automatizări** · Calculează fără scriere, configurează regulile permise și inspectează execuțiile.

[M097](referinte/Ecrane.pdf#page=97) [M098](referinte/Ecrane.pdf#page=98) [M099](referinte/Ecrane.pdf#page=99)

[automationTemplates](../../src/lib/api/client.ts#L4846) · [automationRules](../../src/lib/api/client.ts#L4850) · [createAutomationRule](../../src/lib/api/client.ts#L4885) · [changeAutomation](../../src/lib/api/client.ts#L4858) · [executeAutomationRule](../../src/lib/api/client.ts#L4894) · [automationExecutions](../../src/lib/api/client.ts#L4908)

**Verificare** — Testează oprirea, repetarea și aprobarea. Nu executa o regulă doar prin afișare.

## G17

**Risc și ziua evenimentului** · Evaluează riscul, simulează și aprobă planul, înregistrează prezența și incidentele.

[M100](referinte/Ecrane.pdf#page=100) [M101](referinte/Ecrane.pdf#page=101) [M102](referinte/Ecrane.pdf#page=102) [M103](referinte/Ecrane.pdf#page=103) [M104](referinte/Ecrane.pdf#page=104) [M105](referinte/Ecrane.pdf#page=105) [M220](referinte/Ecrane.pdf#page=220) [M221](referinte/Ecrane.pdf#page=221) [M222](referinte/Ecrane.pdf#page=222) [M223](referinte/Ecrane.pdf#page=223) [M224](referinte/Ecrane.pdf#page=224) [M225](referinte/Ecrane.pdf#page=225)

[risks](../../src/lib/api/client.ts#L4691) · [risk](../../src/lib/api/client.ts#L4702) · [createRisk](../../src/lib/api/client.ts#L4706) · [contingencyPlan](../../src/lib/api/client.ts#L4791) · [createContingencyPlan](../../src/lib/api/client.ts#L4795) · [simulateContingencyPlan](../../src/lib/api/client.ts#L4807) · [approveContingencyPlan](../../src/lib/api/client.ts#L4816) · [activateContingencyPlan](../../src/lib/api/client.ts#L4831) · [eventDayCommandCenter](../../src/lib/api/client.ts#L4162) · [eventDayRunOfShow](../../src/lib/api/client.ts#L4199) · [checkInAttendance](../../src/lib/api/client.ts#L4361) · [manualGuestCheckIn](../../src/lib/api/client.ts#L4365) · [createEventDayIncident](../../src/lib/api/client.ts#L4243) · [transitionEventDayIncident](../../src/lib/api/client.ts#L4252) · [moderateGuestMoment](../../src/lib/api/client.ts#L4416)

**Verificare** — Verifică impactul înainte de activare, conflictul de sosire și vizibilitatea fotografiilor. Nu trimite anunțuri implicit.

## G18

**Închidere** · Finalizează lista, verifică dreptul de recenzie și urmărește exportul.

[M106](referinte/Ecrane.pdf#page=106) [M107](referinte/Ecrane.pdf#page=107) [M108](referinte/Ecrane.pdf#page=108) [M226](referinte/Ecrane.pdf#page=226) [M227](referinte/Ecrane.pdf#page=227) [M228](referinte/Ecrane.pdf#page=228)

[tasks](../../src/lib/api/client.ts#L1517) · [reviewEligibilities](../../src/lib/api/client.ts#L3932) · [createReview](../../src/lib/api/client.ts#L3940) · [publishReview](../../src/lib/api/client.ts#L3955) · [eventDayExport](../../src/lib/api/client.ts#L4403) · [requestWorkspaceDataExport](../../src/lib/api/client.ts#L1101) · [job](../../src/lib/api/client.ts#L1380) · [downloadJobArtifact](../../src/lib/api/client.ts#L1382)

**Verificare** — Arhivarea, mulțumirile și descărcarea organizată se verifică separat. Exportul nu înseamnă ștergere.

## G19

**Cont și pachet** · Actualizează profilul, preferințele, sesiunile, cererile de date și abonamentul spațiului.

[M109](referinte/Ecrane.pdf#page=109) [M110](referinte/Ecrane.pdf#page=110) [M111](referinte/Ecrane.pdf#page=111) [M229](referinte/Ecrane.pdf#page=229) [M230](referinte/Ecrane.pdf#page=230) [M231](referinte/Ecrane.pdf#page=231) [M232](referinte/Ecrane.pdf#page=232) [M233](referinte/Ecrane.pdf#page=233) [M234](referinte/Ecrane.pdf#page=234) [M235](referinte/Ecrane.pdf#page=235) [M236](referinte/Ecrane.pdf#page=236) [M237](referinte/Ecrane.pdf#page=237) [M277](referinte/Ecrane.pdf#page=277) [M278](referinte/Ecrane.pdf#page=278) [M279](referinte/Ecrane.pdf#page=279)

[me](../../src/lib/api/client.ts#L1185) · [updateProfile](../../src/lib/api/client.ts#L1186) · [preference](../../src/lib/api/client.ts#L1196) · [updatePreference](../../src/lib/api/client.ts#L1197) · [notificationPreference](../../src/lib/api/client.ts#L1202) · [updateNotificationPreference](../../src/lib/api/client.ts#L1204) · [sessions](../../src/lib/api/client.ts#L1191) · [revokeSession](../../src/lib/api/client.ts#L1192) · [privacyOverview](../../src/lib/api/client.ts#L1080) · [requestPersonalDataExport](../../src/lib/api/client.ts#L1090) · [requestAccountDeletion](../../src/lib/api/client.ts#L1095) · [workspaceBilling](../../src/lib/api/client.ts#L1223) · [startWorkspaceCheckout](../../src/lib/api/client.ts#L1230) · [workspaceBillingPortal](../../src/lib/api/client.ts#L1256)

**Verificare** — Testează plata abandonată, confirmarea întârziată și rolul fără drepturi. Verifică suportul real pentru schimbarea parolei și notificări native.

## G20

**Program beta** · Validează invitația, listează problemele și urmărește răspunsurile.

[M238](referinte/Ecrane.pdf#page=238) [M239](referinte/Ecrane.pdf#page=239) [M240](referinte/Ecrane.pdf#page=240)

[betaStatus](../../src/lib/api/client.ts#L772) · [acceptBetaInvitation](../../src/lib/api/client.ts#L773) · [betaFeedback](../../src/lib/api/client.ts#L794) · [createBetaFeedback](../../src/lib/api/client.ts#L796) · [betaFeedbackDetail](../../src/lib/api/client.ts#L802) · [addBetaFeedbackMessage](../../src/lib/api/client.ts#L809)

**Verificare** — Ascunde în absența accesului. Nu include tokenuri în capturi.

## G21

**Furnizor** · Selectează firma, configurează serviciile, răspunde la cereri și urmărește contractele.

[M027](referinte/Ecrane.pdf#page=27) [M247](referinte/Ecrane.pdf#page=247) [M248](referinte/Ecrane.pdf#page=248) [M249](referinte/Ecrane.pdf#page=249) [M250](referinte/Ecrane.pdf#page=250) [M251](referinte/Ecrane.pdf#page=251) [M252](referinte/Ecrane.pdf#page=252) [M253](referinte/Ecrane.pdf#page=253) [M254](referinte/Ecrane.pdf#page=254) [M255](referinte/Ecrane.pdf#page=255) [M256](referinte/Ecrane.pdf#page=256) [M257](referinte/Ecrane.pdf#page=257) [M258](referinte/Ecrane.pdf#page=258)

[vendorOrganizations](../../src/lib/api/client.ts#L3704) · [createVendorOrganization](../../src/lib/api/client.ts#L3706) · [vendorProfile](../../src/lib/api/client.ts#L3716) · [upsertVendorProfile](../../src/lib/api/client.ts#L3720) · [vendorServices](../../src/lib/api/client.ts#L3767) · [vendorAvailability](../../src/lib/api/client.ts#L3788) · [vendorRfqs](../../src/lib/api/client.ts#L3800) · [vendorCreateOffer](../../src/lib/api/client.ts#L3814) · [vendorSubmitOffer](../../src/lib/api/client.ts#L3841) · [vendorWithdrawOffer](../../src/lib/api/client.ts#L3855) · [vendorBookings](../../src/lib/api/client.ts#L3877) · [vendorContracts](../../src/lib/api/client.ts#L3897) · [vendorReviews](../../src/lib/api/client.ts#L3985) · [saveVendorReviewReply](../../src/lib/api/client.ts#L3989) · [publishVendorReviewReply](../../src/lib/api/client.ts#L4003) · [vendorSubscription](../../src/lib/api/client.ts#L4033)

**Verificare** — Separă clientul de organizație. Nu folosi soldul sau plățile simulate ca dovadă a unui transfer.

## G22

**Administrare internă** · Validează accesul suplimentar, afișează liste și istoric, cere motiv la decizii.

[M259](referinte/Ecrane.pdf#page=259) [M260](referinte/Ecrane.pdf#page=260) [M261](referinte/Ecrane.pdf#page=261) [M262](referinte/Ecrane.pdf#page=262) [M263](referinte/Ecrane.pdf#page=263) [M264](referinte/Ecrane.pdf#page=264) [M265](referinte/Ecrane.pdf#page=265) [M266](referinte/Ecrane.pdf#page=266) [M267](referinte/Ecrane.pdf#page=267) [M268](referinte/Ecrane.pdf#page=268) [M269](referinte/Ecrane.pdf#page=269) [M270](referinte/Ecrane.pdf#page=270) [M271](referinte/Ecrane.pdf#page=271) [M272](referinte/Ecrane.pdf#page=272) [M273](referinte/Ecrane.pdf#page=273) [M274](referinte/Ecrane.pdf#page=274) [M275](referinte/Ecrane.pdf#page=275) [M276](referinte/Ecrane.pdf#page=276)

[mfaStatus](../../src/lib/api/client.ts#L735) · [createAdminStepUp](../../src/lib/api/client.ts#L755) · [verifyAdminStepUp](../../src/lib/api/client.ts#L760) · [platformDashboard](../../src/lib/api/client.ts#L768) · [platformUsers](../../src/lib/api/client.ts#L893) · [platformWorkspaces](../../src/lib/api/client.ts#L895) · [platformVendors](../../src/lib/api/client.ts#L897) · [platformHistory](../../src/lib/api/client.ts#L899) · [platformModerationCase](../../src/lib/api/client.ts#L4118) · [platformModerationDecision](../../src/lib/api/client.ts#L4122) · [platformSubscriptionProducts](../../src/lib/api/client.ts#L4137) · [platformSupportCases](../../src/lib/api/client.ts#L929) · [platformIncidents](../../src/lib/api/client.ts#L931) · [platformSecurityAlerts](../../src/lib/api/client.ts#L933) · [platformSystemStatus](../../src/lib/api/client.ts#L770) · [platformFeatureFlags](../../src/lib/api/client.ts#L935) · [platformReleases](../../src/lib/api/client.ts#L1017) · [platformRetentionRuns](../../src/lib/api/client.ts#L941) · [platformBackups](../../src/lib/api/client.ts#L937) · [platformRestores](../../src/lib/api/client.ts#L1015) · [platformBetaPrograms](../../src/lib/api/client.ts#L823) · [triagePlatformBetaFeedback](../../src/lib/api/client.ts#L870)

**Verificare** — Test obligatoriu de refuz. Nu presupune că operațiile interne trebuie lansate public pe mobil.
