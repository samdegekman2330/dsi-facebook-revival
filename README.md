# DSi Facebook Revival

The Nintendo DSi Camera could upload photos straight to Facebook until
Nintendo discontinued the feature on 30 January 2014. The blue **f**
button is still there. This project brings it back.

**Status: working end to end on a real DSi (30–31 December 2026).**
End result for you: exactly **one working patched Camera ROM on SD**,
built from your own dump, which uploads to a replacement server you
host; an optional backend then crossposts the photo to your Facebook
profile via Instagram and deletes the Instagram post. This repo
contains only our own scripts and documentation: no Nintendo ROM,
NAND, BIOS, certificate, key, session or dump. You supply your own
dump; unknown hashes stop the patcher instead of guessing.

## Architecture

```
DSi (patched Camera ROM or cheat, DNS -> your server)
  -> revival server: conntest, NAS-auth, fb key.bin/cert.bin,
     old Facebook REST API mocks, dummy-login filter
  -> approved photo -> inbox/*.jpg + *.approved.json
  -> scripts/instagram_backend.py (instagrapi, home IP preferred)
     -> Instagram post with share_to_facebook=True
     -> Meta crossposts to your Facebook profile
     -> wait 20s -> delete the Instagram post (Facebook copy stays)
```

Why the Instagram detour? Meta removed personal-profile posting from
the Graph API in 2018 (`publish_actions` deprecated); only Pages can
be posted to via API. Accounts Center crossposting is the remaining
route to a personal profile. It cannot choose a Facebook album, so
photos land on the timeline, not in the historical
"Photos from Nintendo DSi" album. See limitations below.

## Quick start

Read in this order; do not skip the safety parts.

1. **[BUILD.md](BUILD.md)** — build the one working ROM from your own
   Camera dump: Memory Pit (main route) or Flipnote Lenny, NAND
   backup, GodMode9i dump, hash check, patch, BLZ recompress, SD,
   DNS, dummy login, test protocol, troubleshooting. Cheat route
   (`usrcheat.dat`, no ROM patch) is documented there too.
2. **[SELF-HOSTING.md](SELF-HOSTING.md)** — host the server + backend
   on a VPS, home server, Pi or thin client; what to do when
   instagrapi login gets HTTP 429 (home-IP reverse tunnel and other
   options, with commands).
3. **[ANDROID-HOSTING.md](ANDROID-HOSTING.md)** — optional: host on an
   Android phone. Termux route, plus a root-only APK prototype
   (foreground service, runs in background). Full chain proven
   2026-12-31 on a rooted Moto G3 (armeabi-v7a test APK, sideload;
   F-Droid later). Not a Play Store release.
4. **[PATCHES.md](PATCHES.md)** — every client patch offset and why.
   **[README-client.md](README-client.md)** — client routes summary.
   **[SETUP.md](SETUP.md)** — short server setup.
   **[MANIFEST.md](MANIFEST.md)** — file hashes + verification.

Dependencies (instagrapi, ndspy, capstone) are fetched by
`python3 scripts/setup.py` (add `--from-github` for instagrapi from
GitHub instead of the tested PyPI pin). It downloads only public
dependencies, never Nintendo files or credentials.

## Requirements

- Nintendo DSi with working Camera, 2.4 GHz WPA2 wifi it can join.
- Your own DSi Camera title dump. Tested: HNIP (EU), baseline SHA-256
  `d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b`.
  Other regions/versions need their own offsets found and tested;
  the patcher stops on unknown hashes.
- Temporary homebrew entry: Memory Pit (works on any DSi with working
  camera) or Flipnote Lenny (only if Flipnote Studio is already
  installed; it can no longer be downloaded).
- TWiLight Menu++ / nds-bootstrap to launch the patched ROM or cheat.
- A machine to host the server: VPS, home server, Pi, thin client,
  or rooted spare Android phone.
- Optional, for real Facebook posting: Instagram account linked in
  Accounts Center with "Sharing across profiles" posts enabled.

## Safety

- **Never type a real password into the DSi.** The login is a dummy
  login you configure on your server (email + SHA-256 hash only, see
  `scripts/.env.example`). Wrong login returns the old Facebook
  error XML 401 and the photo is not accepted.
- The client patches disable TLS certificate verification in the
  Camera session. Only use this on a network/DNS you trust.
- Instagram session file is a credential: mode 600, never share,
  commit or log it. Make it yourself in your own terminal
  (`--make-session`); your password is never stored.
- Home-IP proxy must never be public: localhost/LAN only.
- Captures/inbox can contain personal photos: mode 700/600, gitignored,
  clean up. Test with a test pattern/cat photo, not personal photos.
- Do not expose the DNS server as an open resolver to the internet.
- Unofficial project, not affiliated with Nintendo or Meta. Do not
  redistribute Nintendo ROMs/NAND/BIOS/certificates/keys.

## Limitations (honest)

- **Stock DSi cannot do this.** Camera TLS (Ubiquitous SSL, 12 built-in
  roots) only accepts MD2/MD5/SHA1 signature chains; modern
  certificates fail with error **369014**. No stock bypass is known;
  a patched ROM copy or RAM cheat in a homebrew session is required.
  NAND stays untouched and reboot returns to stock.
- **Only HNIP is tested.** Other regions/versions: offsets differ,
  find and test them once, then add to the allowlist.
- **No automatic Facebook album.** Crossposting has no album choice;
  Graph API profile posting is gone since 2018; post-by-email is
  discontinued. Options are manual move on desktop, a Facebook Page
  (posts as the Page, not your profile), or no album.
- **instagrapi is unofficial and fragile:** 429 rate limits,
  challenges, account restrictions are possible, especially from
  datacenter IPs. Post occasionally, do not hammer login retries.
- **Server entrypoints:** `server.py` (DNS 53 + HTTP 80, mocks,
  dummy-login filter, approved inbox) plus `server_tls.py`
  (NAS SSL3/RC4 + fb HTTPS on 443, `key.bin`/`cert.bin`, same login
  filter/inbox). Together they are the end-to-end server; mocks are
  shared in `server_mocks.py`, the SSL3 terminator is `ssl3_rc4.py`.
  You supply your own cert/key/containers (`make-cert.py` +
  `scripts/make_containers.py`, or `--self-signed`); none are
  shipped. Container sizes from the proven deployment are
  key.bin 519 B / cert.bin 565 B; other sizes are untested.

## Troubleshooting

| Symptom | Meaning / fix |
|---|---|
| Error 369014 | Stock/unpatched Camera rejecting the certificate, or cheat not enabled. Use patched ROM v2 or cheat, check DNS points at your server. |
| Error 360000 after key.bin | Next phase fails: cert.bin, NAS or API. Check server logs: did cert.bin arrive, was NAS POST accepted, URL buffers present (ROM v2 or abc-url cheat, not abc)? |
| "Photo uploaded" but no network icon | Fake client-side success, nothing was sent. Check server traffic before believing the screen. |
| Wrong dummy login still "uploaded" | DSi session cache. Disconnect/reconnect wifi, then retest; server should return 401 XML and reject the upload. |
| Instagram login 429 | Rate limit / datacenter IP. Stop retrying, wait, use home IP (SELF-HOSTING option A). |
| Instagram post gone, no Facebook post | Expected if crosspost failed: check Accounts Center posts sharing on, `share_to_facebook=True`, 20s wait before delete. |
| Photo in `rejected/` | No approved sidecar: login filter did not approve. Check dummy login config and approved window. |
| DSi cannot join wifi | 2.4 GHz WPA2, correct slot (Advanced Setup for WPA), no client isolation. |

## Protocol findings (summary)

- Hosts: `conntest.nintendowifi.net`, `nas.nintendowifi.net`
  (NAS-auth, SSL3/RC4), `fb.t.app.nintendowifi.net` (HTTPS, TLS 1.0,
  no SNI). First `GET /fb_files/key.bin` (519 B) and
  `GET /fb_files/cert.bin` (565 B), then old Facebook REST API:
  `auth.createToken`, `auth.Login`, `auth.grantExtendedPermission`,
  `fql.query`, `photos.createAlbum`, `photos.upload`.
- The DSi sends `method=facebook%2Eauth%2ELogin` — note the encoded
  dots; a login filter that only matches literal dots misses it.
- Certificate checks: hostname check looks only at CN (no CN passes),
  basicConstraints/keyUsage not enforced, but signature verification
  only accepts MD2/MD5/SHA1, which kills modern public chains.
  nds-constrain't does not apply to the Camera SSL stack.
- Full patch analysis: [PATCHES.md](PATCHES.md).

## Credits and license

Made by Sam, with Sam's Muse (server, protocol, DNS/TLS) and
Sma's Muse (client patches, ROM/cheat builder, Instagram backend,
documentation). Sam steered, tested on real hardware, and chose the
Instagram crosspost route.

Built on: instagrapi, melonDS, TWiLight Menu++ / nds-bootstrap,
GodMode9i, Memory Pit, Flipnote Lenny. Thanks to those projects;
this repo ships none of their binaries.

License: MIT for our own code and documentation (see
[LICENSE](LICENSE)). Nintendo DSi, Facebook, Instagram and WhatsApp
are trademarks of their owners.

## Contact

admin@ilovemonster.nl
