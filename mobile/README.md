# Sarbato pe Android și iOS

[Documentație](../docs/mobile/README.md) · [Registru](../docs/mobile/ECRANE.md) · [Raport M001](design-qa.md)

Etapa activă este exclusiv Android. Sigla face tranziția automată spre Bun venit. Versiunea 0.1.0 este retrasă. Pentru progres, vezi [GOAL](../docs/mobile/GOAL.md). Varianta de test folosește identificatorul provizoriu ro.sarbato.mobile.debug. Cele două aplicații nu depind de Node, site sau server pentru compilare ori rulare. Folosesc aceeași resursă grafică de 280 × 280 px, exportată din planșa de lansare. Grafica de producție la densități mari necesită verificare separată.

## Android

Kotlin, Android SDK, minimum API 30. Folosește JDK 17, SDK 37 și Gradle Wrapper din proiect. Pe acest laptop configurează JAVA_HOME și ANDROID_HOME în shell înainte de compilare. Comenzile pornesc din rădăcina depozitului. Alege un emulator de test dedicat prin ANDROID_SERIAL.

```bash
export JAVA_HOME="$HOME/.local/share/ferm-dev/jdk"
export ANDROID_HOME="$HOME/Android/Sdk"
export PATH="$ANDROID_HOME/platform-tools:$PATH"
(cd mobile/android && ~/.local/bin/agent-heavy --build ./gradlew --no-daemon --max-workers=1 assembleDebug)
adb -s "${ANDROID_SERIAL:?}" install -r mobile/android/build/outputs/apk/debug/Sarbato-debug.apk
adb -s "$ANDROID_SERIAL" shell am start -W -S -n ro.sarbato.mobile.debug/ro.sarbato.mobile.LaunchActivity
adb -s "$ANDROID_SERIAL" exec-out screencap -p > /tmp/sarbato-android.png
```

Pentru referința exactă folosește pe un emulator dedicat `adb -s "$ANDROID_SERIAL" shell wm size 500x1055` și `adb -s "$ANDROID_SERIAL" shell wm density 200` înainte de lansare. După test revino cu `wm size reset` și `wm density reset`. Pentru alte mașini fără coada locală folosește Gradle Wrapper din android cu aceleași opțiuni.

### Testele Android pentru crearea contului

`localQa` are propriul identificator și folosește portul 4000 de pe emulator. Testele pentru M003 acceptă numai AVD-ul Sarbato pe `emulator-5580`, la rezoluția implicită 720 × 1560 și 320 dpi. Folosește dispozitivul de test offline, fără mapare existentă pentru portul 4000. Conectarea prin `adb reverse` este temporară. Rulează testele pe rând.

```bash
(cd mobile/android && ~/.local/bin/agent-heavy --build ./gradlew --no-daemon --max-workers=1 assembleDebug assembleLocalQa)
~/.local/bin/agent-heavy mobile/qa/android-registration.sh form
~/.local/bin/agent-heavy mobile/qa/android-registration.sh ime layout accessibility links errors
~/.local/bin/agent-heavy mobile/qa/android-registration.sh rotation api limit
~/.local/bin/agent-heavy mobile/qa/android-registration.sh roles roles-layout roles-accessibility intents-lock
~/.local/bin/agent-heavy mobile/qa/android-registration.sh password password-layout password-accessibility
~/.local/bin/agent-heavy mobile/qa/android-registration.sh password-compact password-submit
```

Prima comandă de test instalează APK-ul și scrie capturile într-un director temporar nou, afișat la pornire. Datele din concept sunt folosite exclusiv pentru captură. Testele `rotation` și `api` creează conturi sintetice diferite pe NestJS local, cu worker activ și Mailpit local pe 8025. Testul `limit` folosește clasele deja compilate din `apps/api/dist` într-un proces NestJS separat, cu limita de cereri în memorie și fără acces la operații de cont. Testul `links` verifică destinațiile trimise către Android și revenirea din aplicația externă.

Pentru [roluri](qa/M004/raport.md), `intents-lock` verifică trimiterea intențiilor pe aceleași servicii locale. Pentru [parolă](qa/M005/raport.md) se verifică pragurile, confirmarea și revenirea după recreare. Probele de tastatură folosesc Gboard, iar probele de accesibilitate activează temporar TalkBack pe emulatorul dedicat. Pentru a compara același build, verifică amprenta APK din jurnal la fiecare serie.

### Confirmarea emailului pe Android

După instalarea `localQa`, pornește cu emulatorul offline și fără mapare pe portul 4000, la fel ca pentru M003. Primele probe deschid [M006](qa/M006/raport.md) din avertismentul de conexiune, prin „Am primit codul”. Capturile folosesc doar adresa din concept. Pentru livrare și confirmare, probele de integrare folosesc adrese distincte pe NestJS și Mailpit locale.

```bash
~/.local/bin/agent-heavy mobile/qa/android-registration.sh verify verify-layout verify-actions verify-accessibility
~/.local/bin/agent-heavy mobile/qa/android-registration.sh verify-recover verify-limits
~/.local/bin/agent-heavy mobile/qa/android-registration.sh api verify-resend verify-login
python3 -B mobile/qa/check-series.py M001 M002 M003 M004 M005 M006
```

`verify-actions` deschide aplicația de email de pe emulator, fără trimitere. `verify-recover` închide procesul localQa aflat în fundal și verifică recuperarea în aceeași sarcină Android. `verify-limits` folosește instanța NestJS izolată fără acces la serviciul de email. `verify-resend` așteaptă expirarea reală a pauzei de 60 de secunde și verifică atât codul respins, cât și pe cel nou. Verificarea documentară de la final nu acordă aprobări vizuale.

## iOS · amânat

SwiftUI, iPhone, minimum iOS 16. Pe macOS deschide [Sarbato.xcodeproj](ios/Sarbato.xcodeproj), selectează ținta Sarbato și rulează pe un simulator iPhone. Pentru capturi reproductibile folosește identificatorul unui simulator deja pornit, exportat în SIMULATOR_UDID.

```bash
cd mobile/ios
xcodebuild -project Sarbato.xcodeproj -scheme Sarbato -configuration Debug -jobs 2 \
  -destination "platform=iOS Simulator,id=${SIMULATOR_UDID:?}" -derivedDataPath DerivedData build
xcrun simctl install "$SIMULATOR_UDID" DerivedData/Build/Products/Debug-iphonesimulator/Sarbato.app
xcrun simctl launch "$SIMULATOR_UDID" ro.sarbato.mobile.debug
xcrun simctl io "$SIMULATOR_UDID" screenshot /tmp/sarbato-ios.png
```

Verifică trecerea din LaunchScreen.storyboard în LaunchView, inclusiv după reinstalare pentru evitarea cache-ului de lansare. Compară fără deformare, la rezoluția simulatorului.

## Comparația vizuală

Pentru cadrul curent, de exemplu M003, `mobile/qa/reference.sh M003` verifică indexul față de PDF-ul proiectului și copiază PNG-ul original dacă lipsește. Directorul albumului poate fi indicat prin `SARBATO_ALBUM`. O referință diferită este semnalată și păstrată. După documentarea rezultatelor, `python3 -B mobile/qa/check-evidence.py M003` verifică fișierele și linkurile. Verdictul vizual se consemnează separat.

Instrumentul de analiză separat folosește Node 22+ și sharp din dependențele locale. Nu intră în executabile. Din rădăcina depozitului, pentru două PNG-uri de aceeași dimensiune, rulează

```bash
./mobile/qa/compare.sh docs/mobile/referinte/M001.png /tmp/sarbato-android.png /tmp/sarbato-qa
```

Păstrează capturile brute, comparația stânga/dreapta, detaliul, suprapunerea, diferența amplificată de opt ori și măsurătorile. Pentru alte proporții verifică pozițiile și raportul elementelor separat. Salvează decizia în raport după [procedura de control](../docs/mobile/VISUAL-QA.md).
