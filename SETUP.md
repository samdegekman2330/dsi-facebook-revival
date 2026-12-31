# Setup (short version)

Full instructions: [BUILD.md](BUILD.md) for the one working patched
ROM from your own dump, [SELF-HOSTING.md](SELF-HOSTING.md) for
hosting + Instagram backend + 429/home-IP options,
[ANDROID-HOSTING.md](ANDROID-HOSTING.md) for phone hosting.
This page is only the server quick start.

You need: a Nintendo DSi with the patched Camera ROM or cheat (see
BUILD.md; a stock DSi will fail with error 369014), wifi the DSi can
join (WPA2, 2.4 GHz), and any computer that can run Python 3.

## 1. Configure the dummy login

The DSi login is a dummy login you invent; never use a real password.
Only its SHA-256 hash goes in the config:

```sh
python3 -c "import hashlib,getpass;print(hashlib.sha256(getpass.getpass('dummy password: ').encode()).hexdigest())"
export DSI_ALLOWED_EMAIL="dsi@example.invalid"
export DSI_ALLOWED_PASSWORD_SHA256="<hash from above>"
```

Without this config every login is rejected and no photo reaches
the inbox. See `scripts/.env.example`.

## 2. Make your own TLS material

No certificates/keys ship in this repo. Proven route: sign a leaf
with your own Wii client cert, then build the containers:

```sh
python3 make-cert.py /path/to/your/nwc.crt /path/to/your/nwc.key
python3 scripts/make_containers.py --key-cert /path/to/your/nwc.crt \
    --cert certs/server.crt --out-dir certs
```

Or self-signed (patched Camera does not verify; stock still fails
369014; container sizes then differ from the proven 519/565 B and
are untested):

```sh
python3 scripts/make_containers.py --self-signed --out-dir certs
```

## 3. Run the server (two processes)

```sh
git clone https://github.com/samdegekman2330/dsi-facebook-revival
cd dsi-facebook-revival
python3 scripts/setup.py
python3 server.py --answer-ip <IP-OF-THIS-COMPUTER>        # DNS 53 + HTTP 80
python3 server_tls.py --bind <IP-OF-THIS-COMPUTER> --port 443  # NAS + fb TLS
```

`<IP-OF-THIS-COMPUTER>` is the address the DSi can reach this machine
at. Ports 53/80/443 need root/sudo or firewall redirects to high
ports (`--dns-port`, `--http-port`, `--port`; the DSi always dials
443, so a high TLS port needs a 443 redirect). There is no public
server to point your DSi at; self-hosting is the route.

## 4. Point the DSi at it

DSi: System Settings -> Internet -> Connection Settings ->
Advanced Setup -> your wifi. DNS manual, enter the server IP.
Save, run the connection test (conntest must pass).

## 5. Upload a photo

Patched Camera -> pick a test photo -> blue Facebook button ->
enter the dummy email/password from step 1. Wrong login returns
error 401 and the photo is rejected; if it still says "uploaded",
disconnect/reconnect wifi (session cache) and retest.

Approved photos land in `inbox/` with an `.approved.json` sidecar.
Optional backend that posts to Instagram and crossposts to your
Facebook profile: see SELF-HOSTING.md. `--on-photo /path/to/script`
runs your own command with the approved photo path as argument.

## Troubleshooting

- Error 369014: unpatched Camera or cheat off. See BUILD.md.
- Connection test fails: wrong DNS IP, server not running, firewall,
  wifi client isolation.
- DSi cannot join wifi: 2.4 GHz WPA2, Advanced Setup slot.
- No photo in `inbox/`: check server log for `auth.Login-approved`
  vs `auth.Login-rejected` / `upload-rejected` (credentials are
  redacted in logs; captures are mode 600).
- Instagram 429: stop retrying, use a home IP. See SELF-HOSTING.md.
