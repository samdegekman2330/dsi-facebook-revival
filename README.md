# DSi Facebook Revival

The Nintendo DSi Camera could upload photos straight to Facebook from
firmware 1.4 until Nintendo discontinued the feature on 30 January 2014.
The blue **f** button is still there. This project brings it back to life
with a local replacement server: press the button, and the photo lands on
your own machine instead of a dead service.

## Status

Phase 1: protocol discovery. We log which hostnames the DSi asks for when
the Facebook button is pressed, then implement those endpoints.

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

Unofficial project, not affiliated with Nintendo or Meta.
