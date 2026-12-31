# Patches — DSi Camera (HNIP, EU) Facebook revival

Alle adressen zijn RAM-adressen in de gedecomprimeerde main ARM9
(load base `0x02004000`, Thumb). Alleen getest op HNIP EU baseline,
SHA256 `d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b`
(4.471.808 bytes). Gedecomprimeerde ARM9 SHA256:
`4c06a8fb1705d59b1a3adadf50d040a430f4ed240a7e54255d1df9c66e697d87`
(1.530.560 bytes). Andere regio/versie = andere offsets; onbekende
hash betekent stoppen, niet gokken.

## Waarom patchen nodig is

Stock DSi Camera praat met `fb.t.app.nintendowifi.net` via een
Ubiquitous SSL-stack: TLS 1.0, geen SNI, 12 ingebouwde roots, alleen
MD2/MD5/SHA1-handtekeningen in de keten. Moderne certificaten worden
geweigerd (`certificate_unknown`, error **369014** op de DSi). Er is
geen stock-route zonder een oude SHA1-keten plus bijbehorende private
key. De patches hieronder zetten TLS-verificatie in de Camera-app uit
voor deze sessie/kopie, zodat een eigen revival-server geaccepteerd
wordt. Gebruik alleen op een vertrouwd netwerk met je eigen DNS/server.

## Base patches

### fb TLS verify callback — `0x020FC39C` → return 1

- Origineel eerste bytes: `f0 b5 f3 b0 18 68 00 91`.
- Patch: `01 20 70 47` (`movs r0,#1; bx lr`).
- **Succes is 1, falen is 0** in deze callback (error-bitmask in
  `[sp,#8]`; geen errors → 1). Een vroege versie patchte return 0 en
  deed dus precies het verkeerde.
- Patch de **entry**, niet alleen de final return-load op
  `0x020FC78A` (`02 98` = `ldr r0,[sp,#8]`): de callback heeft side
  effects, alleen de return overschrijven was niet genoeg. Wij patchen
  beide: entry → 1 en `0x020FC78A` → `01 20` (`movs r0,#1`).
- Resultaat: eerste echte HTTP `GET /fb_files/key.bin`; error verandert
  van 369014 naar 360000 (volgende fase faalt nog).

### NAS TLS verify callback — `0x0206B3C4` → return 0

- NAS = Nintendo Authentication Server (`nas.nintendowifi.net`),
  DWChttp-stack, andere SSL-stack dan fb.
- Origineel cleart alleen bit `0x8000` uit het verify-bitmask en geeft
  de rest terug; andere cert-errors lieten de DSi na ServerHello zwijgen
  (geen ClientKeyExchange, geen POST `/ac`).
- Patch: `00 20 70 47` (`movs r0,#0; bx lr`); 0 = geen error-bits.
- Resultaat: NAS SSL3/RC4-handshake compleet, POST `/ac` gaat eruit.

## Group A — error-setters uit + HTTP-process branches

| Adres | Patch | Uitleg |
|---|---|---|
| `0x02065134` | `70 47` (`bx lr`) | error-setter 1 uit |
| `0x0206510C` | `70 47` (`bx lr`) | error-setter 2 uit |
| `0x020648B0` | `02 E0` (`b +4`) | HTTP-process: error-check overslaan |
| `0x020647D2` | `01 E0` (`b +2`) | idem, **E001 niet E002** |

De `E002`-variant op `0x020647D2` springt te ver en slaat
`adds r1,#0x14` over, waardoor hetzelfde error-veld opnieuw gelezen
wordt in plaats van het volgende veld. `E001` is correct.

Error-setters uitzetten was de doorbraak naar de echte upload-prompt
("Do you want to upload this photo to Facebook?") op hardware.

## Group B — bundle-helpers + NAS-parse skip

| Adres | Patch | Uitleg |
|---|---|---|
| `0x020664A4` | return 1 | zoekt `NintendoCA-G2` in gedownloade bundle, zet root CA; forceer succes |
| `0x02070D30` | return 0 | bundle-helper, return <0 is falen; forceer 0 |
| `0x02065484` | return 0 (cheat) / code cave (ROM) | NAS-response parse overslaan |

Met group B wordt na `key.bin` (519 bytes) ook `cert.bin` (565 bytes)
opgehaald. Container-formaat van die bestanden: u32 LE count (1..8),
daarna per item u32 LE lengte + blob, totaal ≤ `0x20000`.

**Valkuil:** NAS-parse skippen betekent dat de client de config-tekst
(`service:` / `secret:` / `api:` / `ssl_api:` / `use_ssl:`) niet
verwerkt en de API-URL-buffers leeg blijven. Zonder extra fix: wel
upload-prompt, maar geen `auth.createToken` / `auth.Login` /
`photos.upload`, en na Upload error 360000. Zie URL-buffers hieronder.

## Group C — cleanups

| Adres | Patch | Uitleg |
|---|---|---|
| `0x020649A4` | return 1 | cleanup moet nonzero teruggeven |
| `0x02064940` | return 1 | cleanup moet nonzero teruggeven |

## URL-buffers (de eigenlijke upload-fix)

- API-buffer: `0x0217A634`, SSL-API-buffer: `0x0217A734`.
- Beide vullen met `https://fb.t.app.nintendowifi.net/restserver.php\0`
  (49 bytes inclusief NUL).
- `use_ssl`-flag: `0x0217A880` = 1.
- Cheat-route: 27 type-0 32-bit writes (cheat draait elke frame, dus
  continu overschrijven; bewezen op HNIP hardware).
- ROM-route: code cave op `0x02065484` (dode NAS-parse functie wordt
  vervangen door 113 bytes Thumb-init die beide buffers kopieert,
  `use_ssl=1` zet en 0 teruggeeft). Zie `scripts/make_patched_rom.py`.

Nettere toekomstige fix: server levert echte config-tekst in
NAS-antwoord/key.bin zodat de client de buffers zelf vult en de
parse-skip eruit kan. Niet nodig voor de werkende route.

## Wat expliciet NIET patchen (geleerde lessen)

- **Parser-force** (`0x02065574` → 1): blob-arrays blijven leeg,
  crash (data abort) na login.
- **HTTP-process-force** (`0x020648A4` → 1): breekt ook de API-fase,
  objecten ongeïnitialiseerd, geen netwerk.
- **Bundle-skip** (`0x02030B48` → 1): haalt login/netwerkflow weg.
- **Upload-check-force** (`0x02064330` → 1): DSi zegt "The photo has
  been uploaded" zonder netwerkicoon en zonder serververkeer. Fake
  succes telt niet; altijd serverlogs controleren.
- **Done-inversie** (`0x020648BE`): slaat key.bin-completion over.

## Cheat-codes v27 abc-url (46 codes)

ROM-ID `HNIP-F1DDDD92` (gamecode + NOT-CRC32 van eerste `0x200`
header-bytes). Gegenereerd door `scripts/make_usrcheat.py`.

```
120FC39C 00002001  120FC39E 00004770  120FC78A 00002001
1206B3C4 00002000  1206B3C6 00004770
12065134 00004770  1206510C 00004770
120648B0 0000E002  120647D2 0000E001
120664A4 00002001  120664A6 00004770
12070D30 00002000  12070D32 00004770
12065484 00002000  12065486 00004770
120649A4 00002001  120649A6 00004770
12064940 00002001  12064942 00004770
+ 27 type-0 writes: URL op 0x0217A634 en 0x0217A734, 0x0217A880=1
```

Hashes (verificatie, geen bestanden meegeleverd):

- `usrcheat-v27-abc.dat` (520 B, controle zonder URL):
  `38b990d0265f364091a2c23e5628d1222c2fecfabacc3de4922c0af1cbf64049`
- `usrcheat-v27-abc-url.dat` (744 B, werkend op echte DSi):
  `77abca0e6d5831940ca41836c0edc8d1fdf6e779c954ac1bd7d171959319b435`

## Patched ROM v2 — BLZ-les

- Main ARM9 is BLZ-gecomprimeerd in de title (offset `0x4000`,
  gecomprimeerd `0x1023E4` bytes, entry `0x02004800`, RAM `0x02004000`).
- **Eerste `0x4000` bytes (crt0 + decompressor) moeten on-gecomprimeerd
  blijven** (ndspy: `isArm9=True`). Alles comprimeren (onze v1) geeft
  Unlaunch zwart scherm en TWiLight wit scherm/uit.
- Totale ARM9-grootte exact origineel houden (`0x1023E4`): crt0 wijst
  naar vast RAM-eindadres voor de BLZ-footer; header, offsets en
  modcrypt-secties (ARM9i/ARM7i) blijven byte-identiek aan baseline.
- Gepatchte data greedy comprimeren komt ~20 bytes te groot uit.
  Oplossing: optimal-parse BLZ (`scripts/blz_opt.c`) plus passthrough-
  prefix verhogen tot totale grootte exact matcht (bij ons `P=0xB644`).
- Verificatie: decompress-roundtrip exact, crt0-prefix identiek,
  in-place decompressie-simulatie (achterwaarts in één RAM-buffer zoals
  crt0) exact zonder ongelezen bron te overschrijven.
- Resultaat-hash ter verificatie (ROM zelf niet meegeleverd, bevat
  Nintendo-code uit eigen dump):
  `a139fdd4e7acc6610dea56e3d4bb32751b9eb62cc0e8f6e0dd11619434e76c18`
  (4.471.808 bytes, zelfde grootte als baseline).
- v1-hash (kapot, niet gebruiken):
  `f4feac3eb8b9301bf6526e6ab7ad967094b51e6eb906653b1c1e8a6e5249c7cf`

## Flow na patches (wat je op de server moet zien)

1. `conntest.nintendowifi.net` OK.
2. NAS: SSL3/RC4 handshake, POST `/ac` (acctcreate), antwoord geaccepteerd.
3. fb TLS: `GET /fb_files/key.bin` (519 B), `GET /fb_files/cert.bin` (565 B).
4. API: `auth.createToken`, `auth.Login`, `grantExtendedPermission`,
   album-query/create, `photos.upload` (JPEG-body, tientallen KB).
5. DSi toont "The photo has been uploaded" **met** netwerkicoon en
   serververkeer. Zonder serververkeer is het geen upload.
