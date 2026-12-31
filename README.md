# DSi Facebook Revival

The Nintendo DSi Camera could upload photos straight to Facebook from
firmware 1.4 until Nintendo discontinued the feature on 30 January 2014.
The blue **f** button is still there. This project brings it back to life
with a local replacement server: press the button, and the photo lands on
your own machine instead of a dead service.

## Status

Working end to end on a real DSi (30-31 December 2026): patched Camera
copy on SD or cheat route, replacement NAS/Facebook server, login filter,
photo inbox, and an optional backend that crossposts to a Facebook profile
via Instagram. See `BUILD.md` for the full build instructions,
`PATCHES.md` for the client patches, `SELF-HOSTING.md` and
`ANDROID-HOSTING.md` for hosting, and `README-client.md` for the client
routes. This repo contains only our own scripts and documentation: no
Nintendo ROM, NAND, BIOS, certificate, key, session or dump. You supply
your own dump; unknown hashes stop the patcher instead of guessing.

## Quick start (discovery)

Run the DNS logger on a machine on your LAN (port 53 needs root/sudo):

```sh
sudo python3 server.py --dns-only --answer-ip 127.0.0.1
```

On the DSi: System Settings -> Internet -> Connection Settings ->
Advanced Setup, connect to your Wi-Fi, set DNS to manual and enter the
logger machine's IP address. Open DSi Camera, pick a photo, tap the blue
Facebook icon, and watch the log.

## Safety

- Captured HTTP bodies are saved for protocol analysis; passwords, tokens
  and email fields are redacted in logs and previews.
- Do not expose the capture server to the public internet except briefly
  for your own test, and never enter a real Facebook password into the DSi
  while testing: use a dummy value, the point is to see the protocol.

## Roadmap

1. Identify the hostnames and HTTP(S) endpoints the DSi uses.
2. Answer them locally and accept the photo upload.
3. Save photos to a local gallery / forward to a webhook.
4. Optional: post to a Facebook Page via the Graph API with a Page token
   (personal-profile posting via API was removed by Meta in 2018).

## About the email/password screen

The DSi asks for an email address and password. That old Facebook Connect
login no longer exists, and Meta offers no email/password API: only OAuth
in a browser, and photo posting only to Pages with a token.

So this server accepts the login locally instead. Run the server, point
the DSi DNS at it, type any email/password on the DSi (or a local account
from the config), and the photo is saved locally / sent to your webhook.
If you want it on real Facebook, do the one-time OAuth flow for a Page
token, put that token in the config, and uploads are forwarded to your Page.
Never type your real Facebook password into the DSi.

Unofficial project, not affiliated with Nintendo or Meta.

## Backends

The server hands each captured photo to a backend you choose:
local gallery (default), a webhook, a Facebook Page token, a WhatsApp
Status linked device, or any command via `--on-photo /path/to/script`.
The command receives the photo path as its first argument, so users can
plug in their own posting tool without this project handling passwords.

## Experiment: WhatsApp Status -> Facebook Story

WhatsApp can automatically share Status updates to Facebook Stories
(Accounts Center / Status privacy -> Always share to Facebook Story).
A whatsmeow linked device can post a Status (experimental upstream).
Open question: does a Status posted from a linked device trigger the
auto-share, or only Status created in the phone app, like Instagram
API posts not cross-posting to Facebook? To be tested with a real DSi
photo once the upload endpoint is captured. Note this lands as a
24-hour Story, not a permanent profile post/album.

## Protocol findings (2026-12-30, real DSi)

- Connection test: `conntest.nintendowifi.net` (still answered by Nintendo).
- Facebook upload host: `fb.t.app.nintendowifi.net`, HTTPS, TLS 1.0,
  old ciphers, no SNI.
- The DSi validates the certificate chain and rejects self-signed certs
  (`certificate_unknown` alert, error 369014 on screen).
- The nds-constrain't flaw (KaeruTeam) does NOT work here: certificates
  signed with a Wii NWC Prod 1 or Wii IOP client certificate from our own
  vWii dump were still rejected with `certificate_unknown`, including the
  exact Kaeru recipe, backdated validity for a 2016 console clock, v1
  cert without extensions, and a full chain including the Nintendo CA
  root. DSi Camera apparently uses a stricter/different SSL stack than
  DS games. This project does not ship Nintendo keys.
- Camera title dumped from our own homebrewed DSi and inspected
  (2026-12-30): it uses the Ubiquitous SSL stack (OpenSSL-derived) with
  a built-in root store of 12 roots: Baltimore CyberTrust, GlobalSign
  Root CA, GTE CyberTrust Global Root, GTE CyberTrust Root, GlobalSign
  Root CA - R2, Nintendo CA (NOA), Thawte Premium Server CA, Thawte
  Server CA, VeriSign Class 3 G2, VeriSign Class 3 G3, VeriSign
  Class 3, and RSA Secure Server CA. So the trust store is mostly old
  public roots, not only Nintendo's CA.
- The app first fetches `https://fb.t.app.nintendowifi.net/fb_files/key.bin`
  and `.../fb_files/cert.bin`, then talks to the old Facebook REST API
  (`facebook.auth.createToken`, `facebook.auth.Login`,
  `facebook.photos.upload`, etc.) with `ssl_api`/`use_ssl` parameters.
- Deeper audit of the verification code in our own dump
  (2026-12-30) corrected the hopeful reading above. The hostname
  check exists, but it only looks at the certificate's Common Name:
  a leaf certificate with no CN at all passes that check, while a
  CN that does not match is rejected. Subject Alternative Names are
  not consulted.
- That does not rescue the public-certificate route. Signature
  verification in the app only accepts RSA signatures made with
  MD2, MD5, or SHA1. Modern publicly issued chains use SHA-256 or
  stronger, so they fail verification in the DSi even when the
  chain ends at a trusted root and the leaf has no CN.
- Other checks are loose: the leaf's basicConstraints and the
  keyUsage / extended-key-usage extensions are not enforced, and
  an intermediate without basicConstraints passes that check. The
  expiry check appears to be behind a flag that may not be set,
  but that is unproven on real hardware and should not be relied
  on.
- Conclusion so far: no stock-DSi bypass has been found. A working
  stock setup would need a legitimate pre-2016 MD2/MD5/SHA1 chain
  (leaf plus intermediates, ending at one of the 12 built-in roots)
  together with the leaf's private key, which public CAs no longer
  issue. The realistic fallback is a homebrew patch on the console
  itself; that is being investigated separately and is not required
  for the server in this repo.

## Contact

Setup problems or questions: admin@ilovemonster.nl
