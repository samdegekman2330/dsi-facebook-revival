# BUILD.md — van eigen DSi Camera-dump naar precies 1 werkende gepatchte ROM

Doel van dit document: je eindigt met **precies één werkende gepatchte
Nintendo DSi Camera ROM op je SD-kaart**, gebouwd uit je **eigen dump**
van je eigen DSi. Geen Nintendo-bestanden worden meegeleverd of
verspreid; dit repo bevat alleen eigen scripts, offsets, hashes en
instructies. De gebouwde ROM bevat Nintendo-code uit jouw dump: houd
hem privé, deel hem niet, zet hem niet in git.

Lees dit hele document eerst één keer door voordat je begint. Elke stap
heeft: wat je doet, het exacte commando, de verwachte output/hash, en
wat je doet als het afwijkt. Als een hash niet matcht: **stop**. Niet
gokken, niet "toch proberen". Offsets verschillen per regio/versie en
een verkeerde patch kan crashen of, erger, stilletjes iets anders doen.

Alleen getest op:

- Title: DSi Camera, gamecode **HNIP** (EU), title-ID `00030005-484e4950`
- Baseline ROM SHA256:
  `d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b`
- Baseline grootte: 4.471.808 bytes
- Gedecomprimeerde main ARM9 SHA256:
  `4c06a8fb1705d59b1a3adadf50d040a430f4ed240a7e54255d1df9c66e697d87`
- Verwachte gepatchte ROM SHA256:
  `a139fdd4e7acc6610dea56e3d4bb32751b9eb62cc0e8f6e0dd11619434e76c18`
- Verwachte gepatchte ROM grootte: 4.471.808 bytes (exact gelijk)

Andere regio (HNIE/HNIJ/…), andere versie, of een dump met andere hash:
deze build stopt bewust. Ondersteuning toevoegen betekent offsets
opnieuw vinden en testen voor die versie, niet de allowlist uitzetten.

---

## 0. Wat je nodig hebt

Hardware:

- Nintendo DSi (of DSi XL) met werkende camera's en wifi. De
  Facebook-knop zit in DSi Camera → Album.
- SD-kaart die in de DSi werkt, plus een manier om hem aan je computer
  te hangen (kaartlezer). Let op het write-lock schuifje op SD-adapters:
  staat dat verkeerd, dan is de kaart read-only en mislukt kopiëren
  met vage fouten. microSD zelf heeft geen lock; de adapter doet alsof.
- DSi aan de oplader tijdens dumpen/testen. Niet halverwege uitzetten.
- Een wifi-netwerk dat de DSi aankan. DSi-wifi in DSi-mode kan WPA2;
  DS-mode software is beperkt tot WEP/open. De Camera-title draait in
  DSi-mode, maar je homebrew-launcher moet dat ook doen (TWiLight
  Menu++ / nds-bootstrap doet dat). Gebruik een apart 2.4 GHz netwerk
  of gastnetwerk als je hoofdnetwerk te modern is (WPA3-only,
  5 GHz-only en sommige mesh-instellingen werken niet).
- Een eigen revival-server (zie SELF-HOSTING.md) of toegang tot een
  server van iemand die je vertrouwt. Zonder server doet de gepatchte
  ROM niets nuttigs: hij praat nog steeds met
  `fb.t.app.nintendowifi.net`, alleen accepteert hij nu jouw server.

Software op je computer:

- Python 3.10 of nieuwer
- `ndspy` (alleen voor decompressie-verificatie in het patch-script)
- Een C-compiler (`gcc` of `clang`) voor `scripts/blz_opt.c`
- `sha256sum` (Linux), `shasum -a 256` (macOS) of `Get-FileHash`
  (PowerShell)
- Homebrew op de DSi om te dumpen en te starten: Memory Pit (hoofdroute,
  werkt op elke DSi met werkende camera) of Flipnote Lenny (alleen als
  Flipnote Studio al op je DSi staat; het is niet meer te downloaden
  sinds de DSi Shop dicht is). Plus TWiLight Menu++ en GodMode9i op SD.

Wat je **niet** nodig hebt en ook niet moet downloaden: ROMs van
internet, NAND-dumps van anderen, BIOS/firmware-dumps, certificaten of
keys van Nintendo. Alles komt uit je eigen DSi.

Veiligheid vooraf, in één alinea: de patch zet TLS-verificatie in de
Camera-app uit. Dat betekent dat de DSi elke server accepteert die je
DNS hem voorschotelt. Doe dit alleen op een vertrouwd netwerk met je
eigen DNS/server. Typ **nooit** je echte Facebook- of
Instagram-wachtwoord op de DSi; gebruik een dummy-login die alleen op
jouw revival-server bestaat (zie stap 9). Deel je gebouwde ROM, NAND,
session-bestanden en wachtwoorden met niemand.

---

## 1. Homebrew starten zonder iets permanent te veranderen

Doel: tijdelijk homebrew draaien vanaf SD, NAND onaangeraakt, reboot =
weer stock. Dat is de hele filosofie van dit project voor mensen die
geen permanente homebrew willen.

### 1a. Memory Pit (hoofdroute)

Memory Pit is een exploit in DSi Camera zelf: een speciaal geprepareerd
foto-bestand (`pit.bin`) op SD dat bij het openen van het fotoalbum
code start (`boot.nds` op SD-root).

1. Zet `pit.bin` op de juiste plek op SD volgens de Memory Pit
   instructies voor jouw regio, en zet TWiLight Menu++ als `boot.nds`
   (of de launcher die de instructies voorschrijven) op SD-root.
2. SD in DSi, DSi aan, open **DSi Camera → Album**.
3. Verwacht: TWiLight Menu++ start in plaats van het album.
4. Klopt dat niet (gewoon album, of crash): controleer regio van
   `pit.bin`, bestandsnaam/plek, en of de SD FAT32 is. Niet verder
   gaan met dumpen tot dit betrouwbaar start.

Bekende Memory Pit beperkingen om rekening mee te houden: WRAM is
alleen open voor ARM7, Slot-1/DSP zijn geblokkeerd, en zolang
`pit.bin` op SD staat kun je SD-foto's niet in de stock Camera bekijken.
Een ROM-dump van DSi Camera gestart via TWiLight Menu++/nds-bootstrap
(v0.61.3 of nieuwer) kan SD-foto's wél bekijken; dat is precies onze
route.

### 1b. Flipnote Lenny (alleen alternatief)

Alleen als Flipnote Studio al geïnstalleerd is op jouw DSi:

1. Zet de `private`-map met de twee geprepareerde flipnotes plus
   `boot.nds` op SD volgens de Flipnote Lenny instructies.
2. Open Flipnote Studio → SD-flipnotes → regio-Lenny → Copy via het
   filmrol-menu → tweede, grotere Lenny → Paste. Dat triggert de bug en
   start `boot.nds`.
3. Niets wordt geïnstalleerd; SD eruit/reboot = stock. Verwijder
   `private` en `boot.nds` om alles weg te halen.

Heb je geen Flipnote Studio: gebruik Memory Pit. Probeer geen
"Flipnote Studio downloaden" routes; de DSi Shop is dicht.

### 1c. Unlaunch (alleen als je het al hebt)

Heb je al Unlaunch, dan kun je TWiLight/GodMode9i daarmee starten.
Dit project vereist Unlaunch **niet** en installeert het niet. De
gepatchte ROM vervangen in NAND zodat hij uit het echte DSi-menu start
kan alleen met Unlaunch (stock launcher weigert gepatchte titles op
RSA/TMD-handtekening), maar dat is een aparte, risicovolle stap met
brick-risico en valt buiten deze build. Doe het niet op basis van dit
document.

---

## 2. NAND-backup maken (eerst, altijd)

Voordat je iets dumpt of test: volledige NAND-backup van je eigen DSi.
Als er ooit iets misgaat met NAND (in deze build raken we NAND niet
aan, maar toch), is dit je enige redding.

1. Zet GodMode9i (`.nds`) op je SD, start het via TWiLight Menu++.
2. Maak een volledige NAND-backup naar SD volgens de GodMode9i
   documentatie voor jouw versie. Reken op een bestand van ongeveer
   240 MB (`nand.bin`, bij ons 251.658.304 bytes) plus eventueel
   `otp.bin`/`seeprom.bin` als je tool die meedumpt.
3. Wacht tot de dump 100% klaar is. DSi aan oplader, niet uitzetten,
   SD niet verwijderen tijdens het schrijven.
4. SD naar computer. Kopieer de backup naar **twee** plekken (computer
   + externe schijf/cloud die alleen jij ziet). Behandel NAND/OTP/
   SEEPROM als privé: er zitten console-unieke keys in. Niet delen,
   niet in git, niet in screenshots.
5. Verifieer dat de kopie compleet is:

   ```sh
   sha256sum nand.bin
   ls -l nand.bin
   ```

   Verwacht: grootte 251.658.304 bytes (kan per tool/regio licht
   afwijken; noteer jouw grootte en hash). Kopieer het bestand nog een
   keer en hash opnieuw: beide hashes moeten identiek zijn, anders is
   je kopie corrupt en begin je opnieuw.

Foutafhandeling: dump breekt af of bestand is veel kleiner → SD
controleren (FAT32, genoeg vrije ruimte, write-lock), opnieuw dumpen.
Ga niet verder zonder goede backup.

---

## 3. Eigen DSi Camera-title dumpen

Je hebt de Camera-title als los bestand nodig. Twee routes; route A is
het simpelst als je tool het ondersteunt.

### Route A: title direct dumpen met GodMode9i

1. Start GodMode9i, navigeer naar de NAND-titlelijst / TWLN.
2. Zoek de Camera-title: gamecode **HNIP**, title-ID
   `00030005-484e4950` (`484e4950` is ASCII "HNIP").
3. Dump/exporteer de title content (het `.app`-bestand, bij ons
   `00000003.app`) naar SD. Noteer exact welk bestand je tool schrijft.
4. SD naar computer, kopieer het bestand naar je werkmap als
   `camera-baseline.nds`. Bewaar het origineel ongewijzigd; werk altijd
   op kopieën.

### Route B: uit je NAND-backup extraheren (computer)

Als direct dumpen niet lukt, extraheer je de title uit je eigen
NAND-backup op de computer. Op hoog niveau:

1. Open `nand.bin` met een TWL NAND-tool die de DSi-partities kan lezen
   (bijv. ninfs in Python). De tool leest Console ID/CID uit de
   nocash-block in de dump zelf; print of deel die waarden niet.
2. Je ziet onder andere `twl_main.img` (FAT, OEM-ID `TWL`) en
   `twl_photo.img`.
3. In `twl_main.img` staat de Camera-title op:
   `/title/00030005/484e4950/content/00000003.app`
4. Extraheer dat bestand naar je werkmap als `camera-baseline.nds`.

Let op modcrypt: DSiWare titles zijn in NAND versleuteld met
console-gebonden modcrypt. Een correcte dump/export via GodMode9i of
een NAND-tool levert het bestand in de vorm die de launcher verwacht
(zoals de title op SD gestart wordt). Ga niet zelf met keys/IVs
rommelen en deel ze nooit; de tools doen dit lokaal met jouw dump.

### Verificatie van de dump (verplicht)

```sh
ls -l camera-baseline.nds
sha256sum camera-baseline.nds
```

Verwacht exact:

```
4471808 camera-baseline.nds
d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b  camera-baseline.nds
```

Klopt grootte of hash niet?

- Andere grootte: verkeerd bestand gedumpt (bijv. hele title-map,
  TMD/ticket in plaats van `.app`, of een andere title). Opnieuw
  dumpen, let op gamecode HNIP.
- Zelfde grootte, andere hash: andere regio/versie, of dump nog in
  modcrypt-vorm die je tool anders exporteert. Controleer regio van je
  DSi (EU = HNIP). Is het echt een andere versie, dan stopt deze build
  hier: offsets moeten voor die versie opnieuw gevonden en getest
  worden. Zet de allowlist niet uit om "toch te proberen".
- Hash wisselt per kopie: SD/kaartlezer corrupt. Andere kaartlezer,
  opnieuw kopiëren, opnieuw hashen.

Zet de baseline read-only zodra hij klopt, zodat je hem nooit per
ongeluk overschrijft:

```sh
chmod 444 camera-baseline.nds
```

---

## 4. Build-omgeving klaarzetten

```sh
git clone <repo-url> dsi-facebook-revival
cd dsi-facebook-revival
python3 --version        # verwacht 3.10 of nieuwer
gcc --version            # of: clang --version
python3 -m venv .venv
.venv/bin/pip install ndspy
.venv/bin/python -c "import ndspy.codeCompression; print('ndspy ok')"
```

Verwacht: `ndspy ok`. Fouten:

- `ModuleNotFoundError: No module named 'ndspy'` → je draait de
  systeem-python in plaats van `.venv/bin/python`, of pip install is
  mislukt. Controleer beide.
- Geen compiler → installeer gcc/clang via je pakketbeheerder
  (Linux: `build-essential`; macOS: Xcode Command Line Tools).
  `scripts/blz_opt.c` is één C-bestand zonder dependencies.
- Windows: gebruik WSL2 met Ubuntu voor deze build; paden en
  commando's hieronder zijn POSIX. Dat scheelt een hoop gedoe met
  compilers en hashing-tools.

Werkmap-indeling die we gebruiken (alles privé behalve de repo):

```
werkmap/
  camera-baseline.nds      # jouw dump, read-only, NOOIT delen/committen
  camera-fb-patched.nds    # output van de build, NOOIT delen/committen
  dsi-facebook-revival/     # deze repo (alleen eigen scripts/docs)
```

Controleer dat `.gitignore` in de repo `*.nds`, `*.bin`, `private/`,
session-bestanden en inbox-mappen negeert voordat je ooit iets
commit. Een per ongeluk gecommitte ROM of NAND is niet meer terug te
draaien uit git-geschiedenis zonder pijn.

---

## 5. Begrijpen wat de build doet (hoog niveau)

De Camera-title is een DSiWare `.app` met onder andere:

- Header (eerste `0x4000` bytes van het bestand bevat ook het begin van
  ARM9, zie hieronder)
- Main ARM9 op offset `0x4000`, gecomprimeerd `0x1023E4` bytes,
  entry `0x02004800`, RAM-load `0x02004000`
- ARM7, FNT, FAT
- DSi-extensies: ARM9i en ARM7i (modcrypt-secties)

De main ARM9 is **BLZ-gecomprimeerd**. De eerste `0x4000` bytes van de
gedecomprimeerde ARM9 zijn crt0 plus de ingebouwde decompressor; die
staan **on-gecomprimeerd** vooraan in het gecomprimeerde blok. Dat is
de belangrijkste les van onze v1: alles comprimeren (inclusief crt0)
geeft een ROM die niet start (Unlaunch zwart, TWiLight wit/uit).
ndspy noemt dit `isArm9=True`.

De build doet daarom:

1. Baseline-hash controleren tegen allowlist. Onbekend = stop.
2. ARM9-blok (`0x4000`, `0x1023E4` bytes) decomprimeren met ndspy.
3. Hash van gedecomprimeerde ARM9 controleren
   (`4c06a8fb…`, 1.530.560 bytes). Klopt niet = stop.
4. Patches toepassen op de gedecomprimeerde bytes (zie PATCHES.md):
   fb verify, NAS verify, group A/B/C, en de code cave die de
   API-URL-buffers vult.
5. Opnieuw comprimeren met optimal-parse BLZ (`scripts/blz_opt.c`) waarbij de
   on-gecomprimeerde prefix (minimaal `0x4000`, bij ons uiteindelijk
   `0xB644`) zo gekozen wordt dat de totale ARM9-grootte **exact**
   `0x1023E4` is. Exacte grootte is verplicht: crt0 wijst naar een vast
   RAM-eindadres voor de BLZ-footer, en header/offsets/modcrypt moeten
   byte-identiek aan baseline blijven.
6. Roundtrip-verificatie: opnieuw decomprimeren moet exact de
   gepatchte bytes geven; crt0-prefix moet identiek zijn; alles vóór en
   na het ARM9-blok moet byte-identiek aan baseline zijn.
7. Output schrijven met mode 600 en hash printen.

Waarom optimal-parse BLZ? Gepatchte data greedy comprimeren komt
ongeveer 20 bytes te groot uit voor het originele blok. De
optimal-parse encoder vindt een kleinere stream; daarna schuiven we de
passthrough-prefix op tot de totale grootte exact klopt. De
"ignorable cut" in de encoder zorgt dat in-place decompressie (crt0
decomprimeert achterwaarts in één RAM-buffer) veilig blijft: er wordt
nooit ongelezen bron overschreven. Dat is ook gesimuleerd en exact
bevonden.

---

## 6. De ROM bouwen

Vanuit je werkmap (pas paden aan naar jouw situatie):

```sh
cd werkmap
.venv/bin/python dsi-facebook-revival/scripts/make_patched_rom.py \
  --rom camera-baseline.nds \
  --out camera-fb-patched.nds
```

Verwachte output (exact, op de paden na):

```
rom sha256 d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b
arm9 decompressed 1530560 sha256 4c06a8fb1705d59b1a3adadf50d040a430f4ed240a7e54255d1df9c66e697d87
passthrough prefix 0xb644 total 1057764
camera-fb-patched.nds 4471808 bytes, sha256 a139fdd4e7acc6610dea56e3d4bb32751b9eb62cc0e8f6e0dd11619434e76c18
Let op: output bevat Nintendo-code uit je eigen dump. Niet verspreiden, alleen op je eigen SD gebruiken.
```

Controleer daarna zelf nog een keer, onafhankelijk van het script:

```sh
ls -l camera-baseline.nds camera-fb-patched.nds
sha256sum camera-baseline.nds camera-fb-patched.nds
```

Verwacht: beide 4.471.808 bytes; hashes zoals hierboven. De gepatchte
hash moet exact `a139fdd4…` zijn. Is hij anders, dan is er iets anders
gebeurd dan de geteste build (andere baseline, script aangepast,
compiler-verschil dat een andere maar even grote stream oplevert).
Een andere hash is niet automatisch kapot, maar het is niet de
bewezen build: ga dan niet testen op hardware alsof het dezelfde is.
Zoek eerst uit waarom hij afwijkt.

Foutafhandeling per melding:

- `STOP: onbekende ROM-hash` → zie stap 3 verificatie. Niet omzeilen.
- `STOP: gedecomprimeerde ARM9 matcht verwachte hash niet` → baseline
  hash klopte maar ARM9 niet; dat hoort onmogelijk te zijn, dus je
  bestand is onderweg veranderd of je leest een ander bestand. Opnieuw
  kopiëren vanaf SD en opnieuw hashen.
- `ndspy ontbreekt` → `.venv/bin/pip install ndspy` en script met
  `.venv/bin/python` draaien.
- Compiler-fout op `scripts/blz_opt.c` → gcc/clang ontbreekt of is te oud.
  Test los: `gcc -O2 -o /tmp/blz_opt scripts/blz_opt.c && echo ok`.
- `kon ARM9 niet exact op originele grootte krijgen` → hoort bij de
  allowlisted baseline niet te gebeuren. Meld het als bug met je
  Python/compiler-versies erbij; ga niet handmatig bytes knippen.
- `roundtrip mislukt` / `header veranderd` / `secties na ARM9
  veranderd` → build is onveilig, output niet gebruiken. Dit zijn
  asserts die precies voorkomen dat je een kapotte ROM op SD zet.

Bewaar baseline en gepatchte ROM apart en herkenbaar. Eén werkende ROM
is het doel; gooi mislukte varianten weg of hernoem ze met `.broken`
zodat je ze nooit per ongeluk start. Onze eigen v1
(`f4feac3e…`) startte niet; als jouw output die hash heeft, heb je een
oud script gebruikt.

---

## 7. Alternatief: cheat-route (korter, geen ROM-build)

Wil je geen ROM bouwen, dan kan dezelfde patch als Action Replay cheat
op de ongewijzigde baseline draaien via TWiLight Menu++:

```sh
.venv/bin/python dsi-facebook-revival/scripts/make_usrcheat.py \
  --rom camera-baseline.nds \
  --out usrcheat.dat
```

Verwachte output:

```
rom sha256 d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b
rom_id HNIP-F1DDDD92
usrcheat.dat 744 bytes, sha256 77abca0e6d5831940ca41836c0edc8d1fdf6e779c954ac1bd7d171959319b435 (46 codes)
```

Installatie:

1. **Backup eerst je bestaande cheat-bestand** op SD, overschrijf niets
   blind:
   `sd:/_nds/TWiLightMenu/extras/usrcheat.dat` kopiëren naar je
   computer als `usrcheat-backup.dat`. Bestaat het niet, noteer dat.
2. Kopieer de nieuwe `usrcheat.dat` naar
   `sd:/_nds/TWiLightMenu/extras/usrcheat.dat`.
3. Hash op SD controleren tegen `77abca0e…`, veilig uitwerpen.
4. DSi: TWiLight Menu++ → baseline Camera-ROM → Y (opties) → X
   (cheats) → cheat aanzetten → starten.

Let op: cheats draaien elke frame en schrijven continu de URL-buffers.
Dat is bewezen op HNIP hardware, maar de gepatchte ROM is de nettere
route (eenmalige init via code cave, geen cheat nodig). Kies één
route tegelijk; cheat én gepatchte ROM samen testen maakt foutzoeken
onnodig moeilijk. De `--no-url` controle-variant
(`38b990d0…`, 520 bytes) bereikt alleen de upload-prompt en uploadt
niet; alleen gebruiken als controle-experiment.

---

## 8. ROM op SD zetten en starten

1. Maak op SD een map, bijvoorbeeld `roms/dsi/`.
2. Kopieer **alleen** de gepatchte ROM daarheen:
   `camera-fb-patched.nds`. Baseline mag er ook bij als referentie,
   maar geef ze duidelijke namen zodat je ze nooit verwisselt.
3. Hash het bestand **op de SD-kaart** (niet alleen op je computer):

   ```sh
   sha256sum /pad/naar/sd/roms/dsi/camera-fb-patched.nds
   ```

   Verwacht: `a139fdd4e7acc6610dea56e3d4bb32751b9eb62cc0e8f6e0dd11619434e76c18`.
   Wijkt af → opnieuw kopiëren; controleer write-lock en kaartlezer.
4. SD veilig uitwerpen (niet zomaar eruit trekken; een "schijf niet
   juist verwijderd" melding betekent dat je dat net deed).
5. SD in DSi, homebrew starten (Memory Pit/Flipnote/Unlaunch),
   TWiLight Menu++ openen, `camera-fb-patched.nds` starten.
6. Verwacht: DSi Camera start normaal, album is te openen, foto's op
   SD zijn zichtbaar, Facebook-icoon (f) staat bij een geselecteerde
   foto.

Start hij niet (zwart/wit scherm, direct uit)? Dan is het vrijwel
zeker niet de bewezen build: controleer hash op SD, probeer baseline
ROM om te zien of TWiLight/nds-bootstrap zelf werkt, en controleer of
je niet per ongeluk een `.broken`/v1 bestand start. Baseline start wel
maar gepatcht niet + hash klopt = meld het met exacte TWiLight/
nds-bootstrap versies; ga niet zelf aan de ROM sleutelen.

Eerste start kan TWiLight/nds-bootstrap dingen aanmaken
(`pagefile.sys`, ram-dump ruimte). Laat dat rustig afmaken, zet de DSi
niet uit tijdens "please wait" schermen.

---

## 9. DNS, server en dummy-login

De gepatchte ROM praat nog steeds met Nintendo-hostnamen. Jouw
revival-server moet die namen beantwoorden via DNS die de DSi gebruikt.

1. Zet je server op volgens SELF-HOSTING.md (VPS, thuisserver, Pi of
   telefoon via Termux, zie ANDROID-HOSTING.md). De server moet
   conntest, NAS (SSL3/RC4) en fb (key.bin/cert.bin + API-mocks)
   afhandelen; dat is de serverkant van dit project, niet deze build.
2. Noteer het IP-adres van je DNS-server. Dat is het enige adres dat je
   op de DSi invult.
3. DSi: Systeeminstellingen → Internet → verbinding instellen/bewerken.
   Kies je wifi-netwerk, zet DNS op **handmatig** en vul het IP van je
   revival-DNS in als primaire DNS. Laat IP-adres op automatisch (DHCP)
   tenzij je netwerk anders vereist. Let op verbindingsslot: DSi-mode
   software gebruikt de normale slots; Advanced Setup slots zijn voor
   DS-mode beperkingen. Noteer welk slot je gebruikt.
4. Verbindingstest op de DSi moet slagen. Faalt hij: wifi-wachtwoord,
   WPA-modus, 2.4 GHz, DNS-IP typefout, server/DNS niet bereikbaar
   vanaf het DSi-netwerk (VLAN/gastnetwerk-isolatie is een klassieker).
5. Dummy-login: spreek met je server af welke e-mail/wachtwoord-
   combinatie de server accepteert als "goedgekeurde login". Dit is
   **geen** echt Facebook-account en **nooit** je echte wachtwoord.
   De server hoort alleen een hash van het dummy-wachtwoord te bewaren
   en foto's alleen te accepteren binnen een korte approved-window na
   een goede login. Verkeerde login hoort de oude Facebook error XML
   (`error_code 401`) te geven en niets te posten.
6. E-mailadres mag de DSi onthouden; wachtwoord typ je per sessie.
   Kies een dummy-wachtwoord dat je nergens anders gebruikt, want je
   typt het op een apparaat met uitgeschakelde TLS-verificatie.

Testprotocol (doe dit in deze volgorde, noteer exacte tijden en
error-codes):

1. **Baseline-controle (optioneel maar leerzaam):** start ongepatchte
   baseline, probeer upload. Verwacht error **369014** en op de server
   alleen DNS + TLS-handshake die geweigerd wordt
   (`certificate_unknown`), geen HTTP. Dat bewijst dat stock dood is en
   je DNS wél naar je server wijst.
2. **Gepatcht, verkeerde login:** start gepatchte ROM, kies een
   testfoto (geen persoonlijke foto), f-knop, verbind, log in met een
   bewust verkeerd dummy-wachtwoord. Verwacht: error op de DSi
   (360000 of login-fout), server logt login rejected, er wordt niets
   gepost.
3. **Gepatcht, goede login:** zelfde foto, juiste dummy-login.
   Verwacht op DSi: upload-prompt → Yes → "Uploading the photo…" →
   "The photo has been uploaded", mét netwerkicoon. Verwacht op
   server, in volgorde: conntest OK, NAS POST `/ac` geaccepteerd,
   `key.bin`, `cert.bin`, `auth.createToken`, `auth.Login` approved,
   album-query/create, `photos.upload` met JPEG-body (tientallen KB).
4. **Backend-controle:** foto verschijnt in server-inbox met approved
   sidecar, backend post naar Instagram met crosspost naar Facebook,
   wacht, verwijdert Instagram-post. Controleer Facebook-profiel
   (post staat er) en Instagram (post is weg). Zie SELF-HOSTING.md
   voor 429/thuis-IP problemen.
5. Herhaal één keer met een tweede testfoto om te zien dat het geen
   toevalstreffer/sessie-cache was. Disconnect/reconnect tussen tests
   als je login-gedrag wilt controleren; een nog verbonden sessie kan
   een verkeerde login maskeren.

Belangrijkste regel uit onze eigen tests: **"uploaded" op het scherm
zonder netwerkicoon en zonder serververkeer telt niet.** Er bestaan
patch-combinaties die dat faken. Vertrouw serverlogs, niet het scherm.

---

## 10. Error-codes en troubleshooting

| Symptoom | Betekenis | Controleer |
|---|---|---|
| 369014 | Stock TLS-weigering: certificaatketen niet geaccepteerd | Draai je wel de gepatchte ROM/cheat? Baseline geeft dit altijd. DNS wijst naar je server? |
| 360000 na key.bin | Volgende fase faalt: cert.bin, NAS of API | Serverlogs: kwam cert.bin? NAS POST geaccepteerd? URL-buffers/cave aanwezig (ROM v2 of abc-url cheat, niet abc)? |
| 360000 na upload-prompt, geen API op server | URL-buffers leeg (NAS-parse skip zonder fix) | Gebruik ROM v2 of abc-url cheat; abc-controle doet dit bewust |
| Upload-prompt, daarna niks, geen netwerkicoon | Fake succes of geen verbinding | Serverlogs zijn waarheid; wifi/DNS/slot controleren |
| Login wordt geweigerd ondanks juiste dummy | Server verwacht andere login, of sessie-cache | Disconnect/reconnect, server approved-login config, typefouten op DSi-toetsenbord |
| Verkeerde login "werkt" toch | Oude sessie nog verbonden, of server filter staat uit | Volledig disconnecten en opnieuw; server moet 401 XML geven en niets posten |
| Zwart scherm bij start ROM | v1-achtige build (crt0 gecomprimeerd) of corrupt bestand | Hash op SD = `a139fdd4…`? Baseline start wel? |
| Wit scherm / direct uit in TWiLight | Idem, of nds-bootstrap versie | Hash, TWiLight/nds-bootstrap updaten, baseline als controle |
| Crash (Guru Meditation/data abort) bij start/login | Verkeerde patch-combinatie of verkeerde ROM-versie | Alleen bewezen build/cheat gebruiken; geen parser/process-force varianten |
| SD read-only bij kopiëren | Write-lock schuifje adapter | Schuifje omzetten, opnieuw kopiëren, hash op SD |
| Foto's op SD niet zichtbaar in Camera | Memory Pit `pit.bin` aanwezig + stock Camera | Gebruik ROM-dump via TWiLight/nds-bootstrap, of verwijder pit.bin na homebrew-start volgens instructies |
| Instagram 429 bij backend-login | Rate limit, server-IP verdacht | Niet hameren; zie SELF-HOSTING.md thuis-IP opties |
| Facebook-post ontbreekt, Instagram-post wel geweest | Crosspost vlag/setting | `share_to_facebook=True` in backend, Accounts Center posts delen aan, wachttijd vóór delete |

Algemene foutzoek-regels:

- Verander één ding tegelijk en noteer exacte tijd + error-code.
  Serverlogs met tijdstip zijn goud waard.
- Vergelijk altijd met baseline-gedrag op dezelfde DNS/server.
- Testfoto's: gebruik een testbeeld/kat, geen persoonlijke foto's,
  zeker niet tijdens debuggen met logs aan.
- Raak Delete/Edit in het album niet aan tijdens navigatie-experimenten.
  Eén verkeerde tik en je testfoto is weg; houd backups van foto's die
  je wilt bewaren.
- Zet de DSi aan de oplader voor lange tests; een lege accu halverwege
  een upload lijkt op een netwerkbug.

---

## 11. Klaar — wat je nu hebt en wat niet

Je hebt nu precies één werkende gepatchte Camera ROM op SD
(`camera-fb-patched.nds`, hash `a139fdd4…`), gebouwd uit je eigen dump,
die via jouw server en dummy-login foto's uploadt alsof het 2012 is,
met Instagram-crosspost naar je Facebook-profiel als backend-route.

Wat je bewust **niet** hebt:

- Geen permanente homebrew en geen NAND-wijziging. Reboot/SD eruit =
  stock. Gepatchte ROM in NAND vervangen kan alleen met Unlaunch en
  eigen risico; niet nodig voor dit project.
- Geen Facebook-album "Photos from Nintendo DSi" op je profiel. Dat
  kan automatisch niet meer sinds Facebook `publish_actions` in 2018
  verwijderde; crosspost kent geen album-keuze. Zie README-client.md.
- Geen ondersteuning voor andere regio's/versies tot iemand die
  offsets vindt en test en ze aan de allowlist toevoegt met bewijs.
- Geen verspreidbare ROM. Deel scripts en instructies, nooit je dump,
  gepatchte ROM, NAND, session of dummy-wachtwoord.

Onderhoud: bewaar baseline + NAND-backup + deze hashes bij elkaar.
Als je server-IP verandert, hoef je alleen DNS op de DSi aan te passen;
de ROM hoeft niet opnieuw gebouwd te worden. Als Instagram je sessie
intrekt of 429 geeft, zie SELF-HOSTING.md; de DSi-kant blijft werken
zodra de backend weer kan posten.
