# SELF-HOSTING.md — revival-server + Instagram-backend zelf hosten

Dit document beschrijft hoe je de serverkant en Instagram-backend zelf
host, en vooral: wat je doet als instagrapi niet wil inloggen vanaf je
server (HTTP **429**). Eerst dependencies:

```sh
python3 scripts/setup.py              # venv + pinned PyPI versies
python3 scripts/setup.py --from-github  # instagrapi vanaf GitHub
```

`scripts/setup.py` haalt alleen publieke dependencies op (instagrapi, ndspy,
capstone, cryptography), geen Nintendo-bestanden en geen credentials. Geteste
instagrapi-versie: **3.2.26**. GitHub-versie kan nieuwer zijn maar is
niet de bewezen combinatie; bij problemen terug naar de pin.

## Architectuur in het kort

```
DSi (gepatchte ROM/cheat, DNS -> jouw server)
  -> revival-server: conntest, NAS-auth, key.bin/cert.bin, API-mocks,
     login-filter, foto -> inbox/*.jpg + *.approved.json
  -> instagram_backend.py --watch-dir inbox
     -> instagrapi photo_upload(share_to_facebook=True)
     -> Instagram crosspost naar Facebook-profiel
     -> wacht 20s -> Instagram-post verwijderen
```

Server-entrypoints: `server.py` (DNS 53 + HTTP 80) en
`server_tls.py` (NAS SSL3/RC4 + fb HTTPS op 443, `key.bin`/`cert.bin`),
samen end-to-end; mocks gedeeld in `server_mocks.py`, SSL3-terminator
in `ssl3_rc4.py`. Eigen cert/key/containers maak je met `make-cert.py`
+ `scripts/make_containers.py` (of `--self-signed`, andere
container-groottes dan bewezen 519/565 B, ongetest). Configureer de dummy-
login via `DSI_ALLOWED_EMAIL` + `DSI_ALLOWED_PASSWORD_SHA256`
(alleen hash, zie `scripts/.env.example`); zonder config wordt elke
login geweigerd.

Server en backend kunnen op dezelfde machine staan (VPS, thuisserver,
Raspberry Pi, oude thin client, telefoon via Termux) of gesplitst:
server op VPS, backend thuis, of backend op VPS met thuis-IP via proxy
tunnel. De DSi hoeft alleen de server te bereiken via DNS; de backend
hoeft alleen Instagram te bereiken, bij voorkeur vanaf een thuis-IP.

## Waar hosten? Keuzes

### VPS

Voordelen: altijd aan, vast IP, DSi kan er vanaf elk netwerk bij als je
DNS daarheen wijst. Nadelen: Instagram vertrouwt datacenter-IP's niet;
eerste login geeft vaak 429/challenge. Oplossing is thuis-IP voor de
backend (opties A/B/D hieronder), niet harder proberen.

### Thuisserver / Raspberry Pi / thin client

Voordelen: thuis-IP voor Instagram, geen VPS-kosten, DSi en server op
hetzelfde LAN is simpel en snel. Nadelen: thuis-IP kan veranderen
(DNS op DSi aanpassen of dynamische DNS), stroom/internet thuis is je
uptime, en van buitenaf bereiken vraagt port-forwarding met risico's
(optie C).

### Telefoon

Zie ANDROID-HOSTING.md. Termux-route werkt nu al in principe en heeft
automatisch thuis-IP of hotspot-IP. APK is toekomstontwerp, geen
belofte.

Aanbevolen voor de meeste mensen: server op VPS of thuisserver,
backend met thuis-IP via reverse tunnel (optie A). Dat is de combinatie
waarmee de volledige keten bewezen is.

## DNS en poorten

De DSi vraagt DNS voor onder andere:

- `conntest.nintendowifi.net` (verbindingstest)
- `nas.nintendowifi.net` (NAS-auth, HTTPS met SSL3/RC4)
- `fb.t.app.nintendowifi.net` (key.bin/cert.bin + API, HTTPS)

Jouw DNS-server moet die namen naar je revival-server laten wijzen en
de rest normaal resolven of netjes afhandelen. Zet op de DSi handmatig
jouw DNS-IP als primaire DNS. Gebruik een apart wifi-netwerk/gastnetwerk
voor de DSi als je kunt, zodat alleen de DSi deze DNS gebruikt en je
rest van het huis normaal blijft werken.

Poorten (serverkant, afhankelijk van je server-implementatie):

- UDP/TCP 53 voor DNS (alleen bereikbaar voor je DSi/LAN of bewust
  beperkt; een open resolver voor het hele internet is vragen om
  misbruik als DNS-amplificatiebron — firewall dit).
- TCP 80 voor conntest/HTTP-capture indien je server dat gebruikt.
- TCP 443 voor NAS/fb HTTPS (`server_tls.py --bind <ip> --port 443`).
  Eerste bytes beslissen: SSL3 ClientHello = NAS via pure-Python RC4,
  anders OpenSSL AES256-SHA voor fb. Als 443 bezet is: hoge poort
  (bijv. `--port 18443`) plus firewall-redirect 443 -> 18443; de DSi
  belt altijd 443. Zet geen echte IP's in git.
- SSH alleen voor jezelf, bij voorkeur key-only, geen wachtwoord-login
  open naar internet.

Firewall-regels in woorden: DNS alleen vanaf DSi/LAN of jouw IP's,
HTTP/TLS alleen wat de DSi nodig heeft, backend-proxy alleen
localhost, Instagram-verkeer uitgaand vanaf backend. Test vanaf het
DSi-netwerk, niet alleen vanaf je laptop op een ander VLAN.

## systemd (generiek)

Voorbeelden staan in `systemd/` met placeholders zoals
`/opt/dsi-facebook`, `dsi-user` en `127.0.0.1:13128`. Pas paden,
gebruiker en poorten aan; zet geen echte IP's, wachtwoorden of
session-inhoud in unit-files of git.

Backend watch-service in het kort:

```ini
[Unit]
Description=DSi Instagram backend
After=network-online.target

[Service]
WorkingDirectory=/opt/dsi-facebook
Environment=INSTA_PROXY=http://127.0.0.1:13128
ExecStart=/opt/dsi-facebook/.venv/bin/python /opt/dsi-facebook/scripts/instagram_backend.py --watch-dir /opt/dsi-facebook/inbox
Restart=always
RestartSec=5
User=dsi-user

[Install]
WantedBy=multi-user.target
```

Installeren:

```sh
sudo cp systemd/dsi-instagram-backend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now dsi-instagram-backend.service
systemctl status dsi-instagram-backend.service
journalctl -u dsi-instagram-backend.service -f
```

Let op: `INSTA_PROXY` alleen zetten als je echt een proxy-tunnel hebt
(optie A). Zonder proxy die regel weghalen, anders faalt elke login op
een dode proxy.

Server-services (DNS/TLS/API) horen bij het serverdeel; draai ze ook
onder systemd met `Restart=always`, logs via journald, en capture/
inbox-mappen met mode 700. Foto's en captures kunnen persoonlijke
inhoud bevatten: mode 600, niet delen, opruimen wat je niet nodig hebt.

## Instagram-login: eerst Accounts Center

Voordat backend iets kan:

1. Instagram-app → Accounts Center → "Sharing across profiles".
2. Automatisch delen van **posts** naar je Facebook-profiel aanzetten.
   Stories/Reels mogen uit.
3. Handmatig testen: foto posten in Instagram-app, check Facebook,
   verwijder Instagram-post, check dat Facebook-kopie blijft staan.
4. Session aanmaken doe je zelf in je eigen terminal:

   ```sh
   .venv/bin/python scripts/instagram_backend.py --make-session
   ```

   Wachtwoord via verborgen prompt, wordt niet opgeslagen/gelogd.
   Alleen session-bestand blijft over (mode 600). Deel het nooit;
   wie het heeft kan als jou posten. Intrekken: Instagram →
   Beveiliging → actieve sessies.
5. Dry-run test zonder posten:

   ```sh
   .venv/bin/python scripts/instagram_backend.py --photo test.jpg --dry-run
   ```

Config via env, geen geheimen: zie `scripts/.env.example`.
Belangrijkste: `INSTA_SESSION_FILE`, `INSTA_CAPTION_TEMPLATE`
(standaard `📷 Nintendo DSi`), `INSTA_CROSSPOST_WAIT_SEC` (20),
`INSTA_DELETE_AFTER_POST` (1), `INSTA_PROXY` (optioneel).

## 429: instagrapi wil niet inloggen

Symptoom: login vanaf VPS geeft `PleaseWaitFewMinutes` / HTTP 429,
soms meteen bij de eerste poging. Dat is meestal **geen** 2FA-probleem
maar rate limiting + verdacht IP/apparaatprofiel: datacenter-IP, nieuw
Pixel-profiel uit instagrapi, geen geschiedenis op dat IP.

Regels:

- **Niet hameren.** Elke retry maakt de blokkade langer. Stop, wacht
  minstens 5-10 minuten, liever langer, en probeer dan één keer via
  een betere route (thuis-IP). Blijft 429 komen: uren wachten, niet
  scripts in een loop zetten.
- Challenge/2FA in de Instagram-app eerst afronden, daarna pas opnieuw.
- Gebruik bij voorkeur een account waar je dit risico op wilt lopen.
  Post niet in bulk; af en toe een DSi-foto is het doel.
- Session eenmaal goed aangemaakt betekent: daarna geen wachtwoord
  meer nodig, alleen session verversen. Maar posten vanaf verdacht IP
  kan alsnog challenge/429 geven; thuis-IP blijft beter.

### Optie A: reverse SSH tunnel + lokale proxy thuis (aanbevolen)

Idee: een thuisapparaat (thin client, Raspberry Pi, oude PC, NAS)
draait een HTTP-proxy die alleen op LAN/localhost luistert, en houdt
een reverse SSH-tunnel naar de VPS open. Backend op VPS praat tegen
`127.0.0.1:13128`, verkeer komt thuis naar buiten, Instagram ziet je
thuis-IP. Proxy is nooit publiek.

Thuis proxy installeren, voorbeeld tinyproxy:

```sh
# Debian/Ubuntu thuisapparaat
sudo apt install tinyproxy
# /etc/tinyproxy/tinyproxy.conf:
#   Port 3128
#   Listen 127.0.0.1        # of alleen LAN-IP als tunnel vanaf ander apparaat komt
#   Allow 127.0.0.1         # en eventueel alleen je LAN-subnet
sudo systemctl restart tinyproxy
curl -x http://127.0.0.1:3128 https://api.ipify.org; echo
```

Squid kan ook; principe is hetzelfde: alleen localhost/LAN, geen open
proxy voor internet. Test dat de proxy vanaf buiten je LAN **niet**
bereikbaar is.

Reverse tunnel vanaf thuisapparaat naar VPS:

```sh
ssh -N -R 127.0.0.1:13128:127.0.0.1:3128 user@jouw-vps.example
```

Als de proxy op een ander thuisapparaat draait dan de tunnel-host,
vervang de tweede `127.0.0.1:3128` door het LAN-adres van dat apparaat.
Zet dat LAN-adres alleen in je lokale config, niet in git.

Backend op VPS:

```sh
INSTA_PROXY=http://127.0.0.1:13128 \
  .venv/bin/python scripts/instagram_backend.py --make-session
```

En in de systemd-service dezelfde `Environment=INSTA_PROXY=...` regel.

Controleren zonder IP in repo/logs te zetten:

```sh
# op VPS, via tunnel:
curl -s -x http://127.0.0.1:13128 https://api.ipify.org; echo
# direct vanaf VPS:
curl -s https://api.ipify.org; echo
# Die twee moeten VERSCHILLEN. Print ze alleen voor jezelf,
# commit/log ze nergens.
```

Tunnel persistent maken met systemd user-service op het thuisapparaat:
zie `systemd/home-proxy-tunnel.service` en
`scripts/home-proxy-tunnel.sh`. Belangrijk:

- SSH-key van thuisapparaat op VPS autoriseren, bij voorkeur beperkt
  tot port-forwarding (`restrict,port-forwarding,permitlisten="127.0.0.1:13128"`
  in `authorized_keys`).
- `Restart=always` en `ServerAliveInterval` zodat de tunnel zichzelf
  herstelt.
- User-service zonder login laten draaien: `loginctl enable-linger`
  voor die gebruiker (kan sudo vragen; doe dat zelf bewust).
- Poort 13128 is een voorbeeld omdat 3128 op een VPS vaak al bezet kan
  zijn; kies een vrije localhost-poort en gebruik hem overal consistent.

### Optie B: Tailscale/WireGuard thuis als exit voor backend

Backend-verkeer via je thuisnetwerk routeren met Tailscale exit node
of WireGuard naar huis. Werkt, maar waarschuwingen:

- Alleen backend-verkeer zo routeren, niet per ongeluk al het
  VPS-verkeer of je hele thuisnetwerk openzetten.
- Exit node op thuisapparaat betekent dat dat apparaat altijd aan moet
  staan en je thuis-IP voor dat verkeer gebruikt wordt. Begrijp wat je
  aanzet; subnet-router/exit-node is een bewuste keuze, geen default.
- Test opnieuw dat Instagram-verkeer echt via thuis-IP gaat en dat
  andere services niet onbedoeld meeliften.

### Optie C: alles thuis hosten, geen VPS

Server + backend op Pi/thin client/thuisserver. Instagram ziet
thuis-IP, DSi en server op zelfde LAN.

Risico's:

- DSi alleen thuis gebruiken = simpelste en veiligste variant. DNS op
  DSi naar LAN-IP van je server, geen port-forwarding nodig.
- Van buitenaf DSi gebruiken vraagt port-forwarding voor DNS/HTTP/TLS
  naar je thuisserver. Dat opent diensten naar internet: firewall,
  updates, open-resolver misbruik en thuis-IP in DNS zijn echte
  risico's. Doe dit alleen als je weet wat je doet, beperk bron-IP's
  waar kan, en zet nooit proxy/session/inbox publiek.
- Thuis-IP verandert: DSi DNS opnieuw instellen of dynamische DNS
  gebruiken voor je eigen toegang; DSi zelf heeft een IP nodig voor
  DNS, geen hostname.

### Optie D: session thuis maken, backend op VPS zonder proxy

Maak session thuis aan (thuis-IP, minder 429-kans) en kopieer hem
veilig naar VPS:

```sh
# thuis:
.venv/bin/python scripts/instagram_backend.py --make-session
chmod 600 private/instagram-session.json
scp private/instagram-session.json user@jouw-vps.example:/opt/dsi-facebook/private/
# op VPS:
chmod 700 /opt/dsi-facebook/private
chmod 600 /opt/dsi-facebook/private/instagram-session.json
ls -l /opt/dsi-facebook/private/
```

Risico: posten vanaf VPS-IP kan alsnog 429/challenge geven en de
sessie kan geïnvalideerd worden. Dan niet in een loop opnieuw inloggen;
terug naar optie A of wachten. Session kopiëren alleen via SSH/scp,
nooit via chat, e-mail, git of gedeelde mappen.

## Troubleshooting

| Probleem | Wat doen |
|---|---|
| 429 PleaseWaitFewMinutes | Stoppen, wachten, één retry via thuis-IP. Niet hameren. |
| Challenge in Instagram-app | Eerst in app afronden, daarna één retry. |
| 2FA gevraagd | In app/ authenticator afronden; backend vraagt door waar instagrapi dat ondersteunt, anders session opnieuw maken. |
| Login OK, post faalt 429 | IP alsnog verdacht; optie A/B, wachten, minder frequent posten. |
| Facebook-post ontbreekt | Accounts Center posts delen aan? `share_to_facebook=True` in backend? Wachttijd 20s vóór delete niet inkorten tot 0. |
| Instagram-post blijft staan | `INSTA_DELETE_AFTER_POST=1`? Backend logs checken; handmatig verwijderen kan altijd. |
| Foto in `rejected/` | Geen approved sidecar: login-filter op server heeft foto niet goedgekeurd. Dummy-login en approved-window controleren. |
| Foto in `failed/` | Backend-fout, zie journal. Niet automatisch eindeloos retryen; oorzaak fixen, foto handmatig terugzetten als je hem opnieuw wilt proberen. |
| Proxy curl faalt op VPS | Tunnel thuis draait? Proxy thuis draait? Poort consistent? `ss -ltnp` op VPS voor 127.0.0.1:13128, journal op thuisapparaat. |
| DSi bereikt server niet | DNS-IP op DSi, wifi-slot/modus, firewall, VLAN-isolatie, server-services status. Baseline-test geeft 369014 als DNS goed wijst maar patch ontbreekt. |

## Veiligheid, samengevat

- Proxy nooit publiek: alleen localhost/LAN, firewall controleren.
- Session en dummy-wachtwoord nooit delen/committen/loggen.
- Geen persoonlijke foto's als default testmateriaal; testbeeld/kat
  tot je bewust een foto kiest.
- Inbox/captures mode 700/600, opruimen, niet in git.
- DNS-server niet als open resolver voor internet laten draaien.
- Updates bijhouden op VPS/thuisserver; instagrapi pin bewust updaten
  en daarna opnieuw testen met één testfoto.
