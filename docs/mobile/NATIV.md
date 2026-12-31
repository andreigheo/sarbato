# Android nativ · etapa activă

Deciziile despre iOS sunt păstrate pentru viitor. Se lucrează și se testează acum numai pe Android.

Decizia de produs este fermă. Android folosește Kotlin și Android SDK. iOS folosește Swift și SwiftUI. Nu se livrează site-ul într-un container. Niciun runtime web sau de interfață multiplatformă nu intră în aplicații. Nu se importă pagini React sau componente Next.js. Asocierea unei funcții cu o pagină din [inventar](HARTA.md) indică doar ce trebuie să poată face utilizatorul.

## Ce există în M001

| Parte | Android | iOS |
|---|---|---|
| Proiect | [Gradle](../../mobile/android/build.gradle), Kotlin, minimum API 30 | [Xcode](../../mobile/ios/Sarbato.xcodeproj/project.pbxproj), Swift, minimum iOS 16 |
| Lansare sistem | [Tema ferestrei](../../mobile/android/src/main/res/values/launch.xml) | [Storyboard](../../mobile/ios/LaunchScreen.storyboard) |
| Prima vedere | [LaunchActivity și LaunchView](../../mobile/android/src/main/java/ro/sarbato/mobile/LaunchActivity.kt) | [SarbatoApp și LaunchView](../../mobile/ios/SarbatoApp.swift) |
| Măsurare | Pixeli întregi pe latura scurtă | Puncte rotunjite la pixel fizic prin displayScale |
| Dovadă cerută | Captură ADB și raport | Captură de simulator sau iPhone și raport |

Versiunile minime și identificatorii sunt alegeri inițiale pentru prototip. Verifică dispozitivele țintă înainte de publicare. [Resursa comună](../../mobile/shared/res/drawable-nodpi/sarbato.png) este numai marca. Android o include ca drawable fără redimensionare automată. Xcode o copiază în pachetul aplicației. Nu se includ PDF-ul, capturile de test sau scripturile de verificare.

## Reguli pentru paginile viitoare

- Pe Android pornește din activitatea nativă, păstrează starea ecranului independent de recrearea vederii și tratează gestul sistemului pentru întoarcere. Pe iOS folosește stiva de navigare SwiftUI, foi native și gesturile de întoarcere. Păstrează separat istoricul fiecărei file. Codurile M identifică dovezile. Ele nu devin automat rute.
- Pentru fiecare control definește eticheta, valoarea, starea, acțiunea, focalizarea și rezultatul anunțat. Proiectează zone de atingere de cel puțin 48 dp pe Android și 44 pt pe iOS. Pictograma poate rămâne mai mică. Textul mărit se reașază, iar tastatura nu acoperă acțiunea principală.
- Mapează aceleași culori semantice și stiluri tipografice la resurse native. Notează pentru fiecare diferență dacă e element de sistem sau conținut Sarbato. Nu forța aspectul unei tastaturi, bare de sistem sau al unui dialog de permisiune de pe alt sistem.
- Clienții de rețea folosesc modelele locale ale aceleiași [scheme](BACKEND.md). Nicio dependență de cookie-urile browserului. Invocă un flux extern prin mecanismul de sistem doar când furnizorul îl cere și verifică rezultatul pe server la revenire. Legăturile aplicației se rezolvă la resursă după verificarea rolului.
- Folosește selectoarele native pentru fotografii, fișiere și distribuire. Cere drepturi la gestul care le necesită, explică refuzul și păstrează proiectul editabil. Pentru invitații afișează blocurile documentului prin componente native. Verifică fidelitatea separată între previzualizarea nativă și rezultatul public văzut de participant.
- Nu introduce încă infrastructura paginilor viitoare. Adaugă implementarea necesară fiecărui obiectiv după trecerea porții vizuale precedente.
