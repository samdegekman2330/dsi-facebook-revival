# Setup (simple version)

You need: a Nintendo DSi, wifi the DSi can join (WPA2, 2.4 GHz),
and any computer that can run Python 3: a Raspberry Pi, NAS, old laptop
or VPS. The server and DSi must be reachable from each other.

## 1. Run the server

    git clone https://github.com/samdegekman2330/dsi-facebook-revival
    cd dsi-facebook-revival
    python3 server.py --answer-ip <IP-OF-THIS-COMPUTER>

`<IP-OF-THIS-COMPUTER>` is the LAN IP of the machine running the server,
for example `192.168.1.50`. Leave this terminal open. Photos land in
`captures/`.

## 2. Point the DSi at it

On the DSi: System Settings -> Internet -> Connection Settings ->
Advanced Setup -> your wifi network. Set DNS to manual and enter the
same IP as above. Save and run the connection test.

## 3. Upload a photo

Open Nintendo DSi Camera, pick a photo, press the blue Facebook button.
If it asks for email/password, type anything dummy, for example
`dsi@example.com` / `dsi`. Never type a real password: the server only
checks it locally and redacts it from logs.

## 4. Choose where photos go

Default: photos are saved in `captures/` on your computer.

Optional backends, pick one:

- **Your own script:** start the server with
  `--on-photo /path/to/your-script`. It runs for every photo with the
  photo path as first argument. Post it wherever you like.
- **Facebook Page:** create a free Facebook Page, get a Page access
  token once via Meta's developer tools, and post with the official
  Graph API from your script.
- **WhatsApp Status -> Facebook Story:** link the server as a WhatsApp
  linked device (QR code) and enable "Always share to Facebook Story"
  in WhatsApp Status privacy. Photos appear as a 24-hour Story.

## About unofficial posting tools

Some third-party tools pretend to be the Instagram/Facebook app and can
cross-post to a personal profile. This project does not ship or require
them, and never asks for your password. If you plug one in yourself via
`--on-photo`, understand: Meta may challenge, restrict or ban the
account, and a throwaway account linked to your real Facebook profile
does not protect that profile. Use at your own risk.

## Troubleshooting

- Connection test fails: wrong DNS IP, or server not running.
- DSi cannot join wifi: use 2.4 GHz WPA2, not WPA3-only.
- No photo in `captures/`: check the server terminal for log lines and
  open an issue with them (passwords are redacted automatically).

## Certificate (self-hosting)

The DSi rejects self-signed certificates. Use your own Wii dump:
extract the client certificate/key (`nwc.crt`, `nwc.key`) from your own
Wii NAND backup, then run:

    python3 make-cert.py nwc.crt nwc.key

No Wii? Use the public server instead: only set the DSi DNS to the
public server address, no certificate needed on your side.
