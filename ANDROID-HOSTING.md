# ANDROID-HOSTING.md — server op Android-telefoon (root-only APK-ontwerp + Termux nu)

Kort en eerlijk: **nu** kan dit via Termux op een Android-telefoon.
Een echte APK-prototype staat in `android/` (Kotlin + Chaquopy
embedded Python, minSdk 26 Android 8.0 Oreo, targetSdk 34),
sideload/F-Droid route, geen Play Store plan. Debug APK is gebouwd (assembleDebug), niet getest op echte
geroote telefoon of met echte DSi; zie `android/README.md`. Besluit voor de APK/server op Android: **root-only** (Magisk).
Daarmee bindt de server direct DNS UDP 53, HTTP 80 en HTTPS 443, wijst
de DSi DNS naar het telefoon-IP, en zijn er geen VPN-trucs of hoge
poorten met redirects nodig. Zonder root start de APK-server niet;
hij weigert met een duidelijke melding in plaats van half te werken.

Dependencies ophalen in Termux-route:

```sh
python3 scripts/setup.py --skip-venv
# of instagrapi vanaf GitHub:
python3 scripts/setup.py --skip-venv --from-github
```

APK-route bakt dependencies bij build in (zie ontwerp hieronder);
runtime downloaden van code in een APK is bewust niet het plan.

## Waarom een telefoon aantrekkelijk is

- Thuis-IP automatisch als telefoon op thuis-wifi zit: minder Instagram
  429 dan een VPS. Via mobiele data/hotspot is het IP van je provider;
  dat kan ook werken, maar test het, providers doen CGNAT en
  rate limits bestaan overal.
- Hotspot-optie: telefoon maakt wifi-hotspot, DSi verbindt daarmee,
  DNS wijst naar telefoon. Handig onderweg of als je thuisnetwerk te
  modern is voor DSi-wifi. Let op: DSi heeft 2.4 GHz nodig en
  WPA2-compatibiliteit; hotspot op WPA3-only of 5 GHz-only werkt niet.
- Eén apparaat doet server + backend + inbox. Geen VPS nodig.

Nadelen: batterij, Android dat achtergrondprocessen doodt, poorten
onder 1024 vragen root, telefoon-IP verandert, en een geroote telefoon
als server is een veiligheidskeuze die je bewust moet maken.

## Root-waarschuwingen, niet overslaan

- **Alleen oude/spare telefoon aanbevolen.** Niet je main telefoon,
  geen banking-apps, geen hoofd-accounts op het server-toestel als je
  dat kunt vermijden. Root (Magisk) haalt Android's sandbox-muren
  deels weg; een bug of kwaadaardige app heeft dan veel meer macht.
- Root check bij start is verplicht in het ontwerp: geen root =
  weigeren te starten met duidelijke melding ("Root vereist voor
  poorten 53/80/443; dit toestel is niet geroot of Magisk gaf geen
  toestemming"). Geen stille fallback naar halve werking.
- Firewall: server alleen binden/bereikbaar maken op LAN/hotspot
  interface, niet op mobiele data naar buiten en niet als open DNS
  resolver voor internet. DNS-amplificatie misbruik is echt; beperk
  bronnen tot je DSi/LAN waar mogelijk.
- Altijd een zichtbare stop-knop en logs. Server die je niet kunt
  stoppen of inspecteren hoort niet op een geroot toestel te draaien.
- Session-bestand en dummy-wachtwoord blijven privé, ook op telefoon:
  private app storage / Android Keystore in APK-ontwerp, mode 600 in
  Termux, nooit delen of in git.

## Achtergrond draaien (vereist, geen nice-to-have)

De server moet blijven draaien met scherm uit, anders is telefoon-
hosting waardeloos zodra je hem weglegt. Android vereist daarvoor:

- **Foreground service met permanente notificatie.** Android eist een
  zichtbare notificatie zolang de service draait. Ontwerp: notificatie
  toont status (DNS/server/backend aan, laatste upload), met
  **Stop**- en **Start/Herstart**-knoppen en tik om logs te openen.
  Notificatie wegswipen mag de server niet stiekem blijven draaien
  zonder zichtbare staat; stop-knop stopt echt alle listeners.
- **Wake lock** zolang server aan staat, zodat CPU/netwerk niet
  wegvalt met scherm uit. Dat kost batterij: telefoon aan oplader
  tijdens gebruik is de eerlijke aanbeveling. Wake lock alleen houden
  als server aan staat, loslaten bij stop.
- **Batterij-optimalisatie whitelist vragen** bij eerste start
  (gebruiker moet zelf toestemming geven in Android-instellingen).
  Zonder whitelist kunnen Doze/App Standby de service alsnog
  bevriezen. Leg in de app uit waarom, vraag het één keer netjes,
  niet elke start opnieuw zeuren als gebruiker nee zegt — maar toon
  dan wel een waarschuwing dat achtergrond kan stoppen.
- **Auto-start bij boot optioneel**, standaard uit, alleen als
  gebruiker het aanzet: via `BOOT_COMPLETED` receiver in APK of
  Magisk `service.d` script voor root-variant. Auto-start alleen
  server starten als dat expliciet aan staat; logs moeten tonen dat
  hij door boot startte.
- **Logs bekijken** in app en als bestand in private storage, met
  rotatie zodat telefoon niet volloopt. Geen wachtwoorden, session-
  inhoud of thuis-IP in logs die je deelt voor bugreports; redactie
  als default.
- **Doze/App Standby valkuilen per merk:** Xiaomi/MIUI en Samsung
  (One UI) zijn berucht om agressief achtergrond-apps killen, ook met
  foreground service. Extra instellingen per merk kunnen nodig zijn:
  autostart toestaan, batterij op "geen beperkingen", app vastpinnen
  in recente apps waar dat helpt. Documenteer per merk wat getest is;
  beloof geen "werkt op elke Android".
- **Testprotocol achtergrond:** start server, scherm uit, wacht
  30 minuten zonder telefoon aan te raken, doe dan DSi-upload.
  Verwacht: notificatie nog aanwezig, DNS antwoordt, upload komt in
  inbox, backend post of logt nette fout. Faalt dit, dan is het geen
  werkende achtergrond-server, hoe goed hij met scherm aan ook werkt.
  Herhaal na reboot als auto-start aan staat.

Termux-equivalent nu: `termux-wake-lock`, batterij-optimalisatie voor
Termux uitzetten in Android-instellingen, Termux notificatie laten
staan, en dezelfde 30-minuten scherm-uit test doen.

## Route nu: Termux

### Root-variant (voorkeur, matcht APK-ontwerp)

Op geroote spare telefoon met Magisk + Termux:

```sh
pkg update
pkg install python git clang libjpeg-turbo tsu
termux-wake-lock
git clone <repo-url> dsi-facebook-revival
cd dsi-facebook-revival
python3 scripts/setup.py --skip-venv
```

Server/backend als root starten via `tsu`/`sudo` in Termux, zodat
poorten 53/80/443 direct binden:

```sh
sudo python3 server.py --answer-ip <telefoon-IP>   # DNS 53 + HTTP 80
sudo python3 server_tls.py --bind <telefoon-IP> --port 443  # NAS + fb TLS
python3 scripts/instagram_backend.py --watch-dir inbox
```

Backend zelf heeft geen root nodig; alleen de server-listeners op lage
poorten. Draai zo min mogelijk als root: server-listener root,
backend als normale Termux-gebruiker als je opzet dat toelaat.
Session aanmaken op telefoon zelf:

```sh
python3 scripts/instagram_backend.py --make-session
chmod 600 private/instagram-session.json
```

DSi instellen: wifi = thuisnetwerk of telefoon-hotspot, DNS handmatig
= LAN/hotspot-IP van telefoon. IP opzoeken in Android wifi-details of
`ip addr` in Termux; noteer het alleen lokaal, niet in git.

### Non-root fallback (hoge poorten)

Zonder root kan Termux alleen poorten >1024 binden. Dan moet DNS naar
een hoge poort wijzen of verkeer geredirect worden, en de DSi verwacht
standaard DNS/HTTP/HTTPS. Dat vraagt extra trucs (DNS-antwoorden die
naar hoge poorten sturen werkt niet voor alle stappen, redirects op
router, of VPN-service truc in APK). Daarom is non-root alleen een
fallback voor experimenten, niet de aanbevolen route. Als je dit
probeert: documenteer exact welke poorten/redirects, test conntest,
NAS en fb apart in serverlogs, en verwacht breekbaarheid.

### Termux praktische punten

- Batterij-optimalisatie voor Termux uitzetten, wake lock aan,
  telefoon aan oplader bij langere tests.
- Hotspot + server tegelijk kan warm worden en batterij vreten;
  test eerst thuis-wifi.
- Telefoon-IP verandert bij nieuwe wifi/hotspot: DSi DNS opnieuw
  instellen of vast IP reserveren in router (DHCP-reservering op
  MAC-adres van telefoon).
- Inbox/session in Termux private home, niet op gedeelde storage waar
  andere apps bij kunnen. Mode 600 waar mogelijk.
- Stoppen: Ctrl-C in Termux, wake lock loslaten (`termux-wake-unlock`),
  controleren dat poorten vrij zijn voordat je opnieuw start.

## APK-toekomstontwerp (niet gebouwd)

Doel: sideload APK op geroote spare telefoon, één tik server aan,
notificatie met stop-knop, DSi DNS naar telefoon-IP, klaar. Geen Play
Store belofte: root-eis, private API gebruik en server-listeners maken
Play Store onwaarschijnlijk; sideload is de eerlijke route.

Ontwerpkeuzes:

- **Root-only:** bij start root check via Magisk (`su` aanroepen,
  uid 0 verifiëren). Geen root of geweigerd = duidelijke melding en
  niet starten. Geen VPN-service truc, geen hoge poorten.
- **Listeners direct:** DNS UDP 53, HTTP 80, HTTPS 443 binden als root
  of via root-helper proces. Firewall-regels alleen LAN/hotspot
  interface, stop-knop verwijdert regels en sluit listeners.
- **Python meenemen:** Chaquopy/embedded Python in APK, of Kotlin-port
  van server/backend. Serverlogica inclusief NAS SSL3/RC4 pure-Python
  implementatie moet mee; dat is geen standaard Android TLS, dus
  testen op echte DSi blijft verplicht. instagrapi dependencies
  (pydantic, pillow, pycryptodomex, enz.) zijn het grootste risico:
  wheels voor Android/ARM, native code, grootte en breekbaarheid bij
  updates. Dependencies bij build inbakken met pinned versies, geen
  runtime download van code.
- **Backend in APK:** inbox-watch, approved sidecar check,
  `photo_upload(share_to_facebook=True)`, wachttijd, delete. Session
  in private app storage, versleuteld met Android Keystore waar
  mogelijk; nooit op gedeelde storage, nooit in logs.
- **Achtergrond:** foreground service + permanente notificatie met
  start/stop, wake lock alleen als server aan staat,
  batterij-whitelist vraag bij eerste start, optionele auto-start bij
  boot, logs in app met rotatie en redactie. Merk-specifieke
  kill-achtergrond instellingen documenteren na echte tests.
- **UI minimaal:** status (root ok, listeners aan, IP om op DSi in te
  vullen, laatste upload, backend-status), start/stop, logs, session
  aanmaken/verwijderen, dummy-login instellen (alleen hash bewaren).
  Geen account-wachtwoorden in UI-logs of screenshots.
- **Veiligheid:** alleen LAN/hotspot binden, DNS niet open naar
  internet, rate limiting op login-pogingen, approved-window voor
  uploads, geen persoonlijke foto's als default testmateriaal.

Wat wel/niet kan, eerlijk:

- Wel: server + backend op spare geroote telefoon, thuis-IP/hotspot,
  achtergrond met foreground service, DSi direct naar telefoon-DNS.
- Niet beloven: Play Store, non-root werking, elke Android-merk
  achtergrond-gedrag, Instagram die nooit 429/challenge geeft, album
  op Facebook-profiel, ondersteuning voor andere DSi-regio's zonder
  nieuwe offsets/tests.

Prototype-stappenplan:

1. Root check + weiger-zonder-root melding, foreground service skelet
   met notificatie start/stop en logs.
2. DNS UDP 53 antwoorden voor conntest/NAS/fb naar telefoon-IP,
   alleen LAN/hotspot, DSi verbindingstest groen.
3. HTTP conntest + HTTPS fb key.bin/cert.bin met bestaande
   serverlogica, echte DSi tot key/cert in logs.
4. NAS SSL3/RC4 pure-Python meenemen, echte DSi NAS-auth geaccepteerd.
5. API-mocks + login-filter + inbox met approved sidecar.
6. Backend instagrapi embedded, session via Keystore/private storage,
   één testfoto crosspost + delete.
7. Achtergrond-testprotocol: scherm uit 30 min, reboot auto-start
   optioneel, Xiaomi/Samsung kill-gedrag testen en documenteren.
8. Sideload APK met pinned dependencies, hashes publiceren, geen
   Nintendo-bestanden in APK, gebruiker bouwt ROM zelf via BUILD.md.

Tot die APK er is: Termux root-variant is de telefoon-route. Alles
daarboven is ontwerp, geen downloadlink.
