# DSi Facebook-revival — client + Instagram-backend

**Eindresultaat: precies 1 werkende gepatchte DSi Camera ROM op je SD**,
gebouwd uit je eigen dump, waarmee je foto's vanaf je Nintendo DSi
uploadt naar je eigen revival-server, die ze via Instagram-crosspost op
je Facebook-profiel zet. Alsof het weer 2012 is, behalve het album
(daarover hieronder).

- **Bouwen:** [BUILD.md](BUILD.md) — extreem gedetailleerde stappen,
  commando's, verwachte hashes, foutafhandeling. Begin daar.
- **Patches uitgelegd:** [PATCHES.md](PATCHES.md)
- **Zelf hosten + Instagram 429/thuis-IP:** [SELF-HOSTING.md](SELF-HOSTING.md)
- **Hosten op Android-telefoon:** [ANDROID-HOSTING.md](ANDROID-HOSTING.md)

Dit deel van het project is de client-patcher (cheat + gepatchte ROM)
en de Instagram-backend. De revival-server zelf (DNS, NAS SSL3/RC4,
fb key.bin/cert.bin, API-mocks, login-filter) is het serverdeel; je
hebt een draaiende server nodig, van jezelf of iemand die je vertrouwt.

Geen Nintendo-bestanden in dit repo: geen ROM, NAND, BIOS, firmware,
certificaten, keys, dumps of sessions. Alleen eigen scripts, offsets,
hashes en instructies. Je dumpt je eigen Camera-title van je eigen DSi
en bouwt lokaal. De gebouwde ROM bevat Nintendo-code uit jouw dump:
niet verspreiden.

## Wat en waarom

DSi Camera had een Facebook-knop: foto selecteren, f-icoon, inloggen,
uploaden naar je Facebook-stream in album "Photos from Nintendo DSi"
(max 200 per album, daarna nieuw album). Nintendo sloot de dienst;
stock werkt het niet meer.

Waarom stock dood is: de Camera-app praat met
`fb.t.app.nintendowifi.net` via een Ubiquitous SSL-stack met TLS 1.0,
geen SNI, 12 ingebouwde roots en alleen MD2/MD5/SHA1-handtekeningen in
de certificaatketen. Elke moderne server wordt geweigerd met
`certificate_unknown`, error **369014** op de DSi. Er is geen
stock-route zonder oude SHA1-keten plus private key, en die heeft
niemand legitiem. Ook nds-constrain't helpt niet: dat is een andere
SSL-stack dan die van de Camera-title.

De oplossing in dit project, in drie lagen:

1. **Client-patch** (dit deel): TLS-verificatie in Camera uitzetten plus
   de flow-fixes die nodig zijn om NAS-auth, key.bin/cert.bin en de
   oude Facebook REST API te doorlopen. Als RAM-cheat of als gepatchte
   ROM-kopie op SD. NAND onaangeraakt, reboot = stock.
2. **Revival-server** (serverdeel): doet alsof het Nintendo/Facebook
   is — conntest, NAS-auth (SSL3/RC4), key.bin/cert.bin, API-mocks,
   login-filter met dummy-login, foto-inbox.
3. **Instagram-backend** (dit deel): post de ontvangen foto via
   instagrapi op Instagram met `share_to_facebook=True`, wacht op
   crosspost naar je Facebook-profiel, verwijdert de Instagram-post.
   Facebook-kopie blijft staan, Instagram blijft schoon.

Waarom via Instagram? Facebook Graph API kan sinds 2018, toen
`publish_actions` na Cambridge Analytica werd verwijderd, geen foto's
meer naar een persoonlijk profiel uploaden. Alleen Facebook Pages
kunnen via API posten. Instagram-crosspost naar je profiel is de
omweg die Meta zelf aanbiedt via Accounts Center.

## Album-beperking, eerlijk

In 2012 belandde je foto in album **"Photos from Nintendo DSi"**.
Dat kan automatisch niet meer:

- Graph API: profiel-album schrijven viel onder `publish_actions`,
  weg sinds 2018. Alleen Pages.
- Instagram-crosspost: stuurt alleen bestemming (profiel/Page), geen
  album-keuze. In instagrapi-code zit geen album-veld voor crosspost.
- Accounts Center / Business Suite / Threads / Groups / shared albums /
  WhatsApp: geen automatische profiel-album route gevonden.
- Email-upload naar Facebook: discontinued.
- "Instagram Photos" album hernoemen-truc: dat album bestaat bij
  moderne crosspost niet meer betrouwbaar.

Wat wel kan: caption instellen (standaard `📷 Nintendo DSi`), foto
handmatig op desktop verplaatsen naar een album ("Move to another
album" is computer-only), of posten naar een Facebook **Page** met
album via API in plaats van je profiel. Kies bewust; beloof geen album
dat Meta dichtgegooid heeft.

## Snelstart

```sh
python3 scripts/setup.py            # venv + instagrapi/ndspy/capstone
# of instagrapi vanaf GitHub:
python3 scripts/setup.py --from-github
```

Daarna BUILD.md volgen: NAND-backup, eigen Camera-dump, hash-check,
ROM bouwen, op SD, DNS instellen, dummy-login, upload-test.

Cheat-alternatief in het kort: `scripts/make_usrcheat.py` bouwt
`usrcheat.dat` voor TWiLight Menu++ op de ongewijzigde baseline.
Backup je bestaande `usrcheat.dat` eerst. Details in BUILD.md stap 7.

## Homebrew-route

Voor mensen die geen permanente homebrew willen: één SD-start,
gepatchte Camera-kopie, reboot = schoon, NAND onaangeraakt.

- **Memory Pit = hoofdroute.** Werkt op elke DSi met werkende camera.
  `pit.bin` + `boot.nds` op SD, DSi Camera → Album start homebrew.
  Beperkingen: WRAM alleen ARM7, Slot-1/DSP geblokkeerd, SD-foto's niet
  zichtbaar in stock Camera zolang `pit.bin` er staat. ROM-dump via
  TWiLight Menu++/nds-bootstrap kan SD-foto's wel bekijken.
- **Flipnote Lenny = alternatief**, alleen als Flipnote Studio al op je
  DSi staat (niet meer te downloaden). `private`-map + `boot.nds`,
  Copy/Paste-truc in Flipnote Studio. Niets geïnstalleerd.
- **Unlaunch** alleen als je het al hebt. Niet vereist, niet
  geïnstalleerd door dit project. Gepatchte ROM in NAND vervangen kan
  alleen met Unlaunch en eigen brick-risico; buiten scope.

Eigen Camera-dump: GodMode9i title-dump (HNIP,
`00030005-484e4950`, content `.app`) of extraheren uit je eigen
NAND-backup (`/title/00030005/484e4950/content/00000003.app` in
`twl_main.img`). Hash moet exact matchen met de allowlist in BUILD.md,
anders stoppen.

## DNS en dummy-login

- DSi DNS handmatig op het IP van je revival-server zetten
  (Systeeminstellingen → Internet → verbinding → DNS handmatig).
  Noteer verbindingsslot en wifi-modus; DSi-mode kan WPA2, DS-mode niet.
- Login op de DSi is een **dummy-login** die alleen op jouw server
  bestaat. Nooit je echte Facebook/Instagram-wachtwoord op de DSi
  typen: TLS-verificatie staat uit, dus vertrouw alleen je eigen
  netwerk/server. Server bewaart alleen een hash van het
  dummy-wachtwoord en accepteert foto's alleen kort na een goede login.
  Verkeerde login = oude Facebook error XML 401, niets gepost.
- Testprotocol en error-betekenis (369014 stock TLS-weigering, 360000
  volgende fase faalt) staan in BUILD.md stap 9-10. Regel: "uploaded"
  zonder netwerkicoon en zonder serververkeer telt niet.

## Veiligheid

- TLS-verificatie uit betekent: alleen vertrouwd netwerk, eigen
  DNS/server, geen vreemde wifi.
- Geen echte wachtwoorden op de DSi, geen persoonlijke foto's tijdens
  testen/debuggen, session-bestand en dummy-wachtwoord nooit delen of
  committen.
- Instagram-backend session is een inlogbewijs: mode 600, private map,
  intrekken via Instagram-beveiliging als hij lekt. instagrapi gebruikt
  de private API: fragiel, rate limits en challenges zijn normaal bij
  misbruik. Af en toe een DSi-foto is het doel, geen bulk.
- Proxy voor thuis-IP nooit publiek openzetten: alleen localhost/LAN.
  Zie SELF-HOSTING.md.
- Verspreid geen Nintendo-bestanden: geen ROM/dump/NAND/BIOS/cert/key/
  session. Scripts, offsets, hashes en instructies delen mag.

## Bestanden in dit pakket

- `BUILD.md` — volledige build naar 1 werkende ROM
- `PATCHES.md` — alle offsets/waarden met uitleg
- `SELF-HOSTING.md` — server, DNS, systemd, Instagram 429/thuis-IP
- `ANDROID-HOSTING.md` — Termux nu, APK-ontwerp later
- `scripts/setup.py` / `scripts/setup.sh` — dependencies ophalen
- `scripts/make_patched_rom.py` — ROM-patcher (eigen dump als input)
- `scripts/make_usrcheat.py` — cheat-builder
- `scripts/blz_opt.c` — optimal-parse BLZ-encoder
- `scripts/instagram_backend.py` — inbox → Instagram → Facebook
- `scripts/requirements.txt`, `scripts/.env.example`
- `systemd/` — generieke service-voorbeelden met placeholders
