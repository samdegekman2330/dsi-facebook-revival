#!/usr/bin/env python3
"""DSi Facebook-revival: Instagram-backend.

Flow: server ontvangt foto van DSi -> instagrapi photo_upload ->
Instagram crosspost automatisch naar Facebook-profiel (Accounts Center,
"Sharing across profiles" moet aan staan) -> media_delete op Instagram.

Veiligheid:
- Geen wachtwoord in code, env, chat of log. Alleen een session-file.
- Session-file staat standaard in private/ met mode 600, map mode 700.
- Echte login/post alleen expliciet via CLI; --dry-run raakt netwerk niet.
- Session aanmaken doe je zelf interactief:  --make-session
  (wachtwoord via getpass, wordt nergens gelogd of opgeslagen;
   alleen de sessie-instellingen van instagrapi worden bewaard.)
"""
from __future__ import annotations

import argparse
import getpass
import json
import logging
import os
import shutil
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
log = logging.getLogger("instagram_backend")


@dataclass
class Config:
    session_file: Path
    caption_template: str
    crosspost_wait_sec: float
    delete_after_post: bool
    proxy: str | None = None

    @classmethod
    def from_env(cls) -> "Config":
        session = os.environ.get(
            "INSTA_SESSION_FILE", str(BASE / "private" / "instagram-session.json")
        )
        return cls(
            session_file=Path(session).expanduser(),
            caption_template=os.environ.get(
                "INSTA_CAPTION_TEMPLATE", "📷 Nintendo DSi"
            ),
            crosspost_wait_sec=float(
                os.environ.get("INSTA_CROSSPOST_WAIT_SEC", "20")
            ),
            delete_after_post=os.environ.get("INSTA_DELETE_AFTER_POST", "1")
            not in ("0", "false", "False", ""),
            # Bijv. http://proxy-host:3128 (thuis-IP i.p.v. server-IP, tegen rate limits)
            proxy=os.environ.get("INSTA_PROXY") or None,
        )


def _secure_session_path(path: Path) -> None:
    """Zorg dat map 700 en bestaand session-bestand 600 is."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    if path.exists():
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def _save_session(client, path: Path) -> None:
    _secure_session_path(path)
    client.dump_settings(str(path))
    os.chmod(path, 0o600)


def _load_client(cfg: Config):
    """Laad instagrapi-client uit bestaande session. Nooit wachtwoord hier."""
    try:
        from instagrapi import Client
    except ImportError as e:
        raise RuntimeError(
            "instagrapi niet geïnstalleerd. Doe: pip install -r "
            "requirements.txt"
        ) from e
    if not cfg.session_file.exists():
        raise RuntimeError(
            f"Geen session-file: {cfg.session_file}. "
            "Maak er zelf een aan met: python3 instagram_backend.py --make-session"
        )
    _secure_session_path(cfg.session_file)
    client = Client()
    if cfg.proxy:
        client.set_proxy(cfg.proxy)
    client.load_settings(str(cfg.session_file))
    # Sessie valideren zonder iets te posten.
    client.get_timeline_feed()
    _save_session(client, cfg.session_file)  # ververste cookies bewaren
    return client


def make_session(cfg: Config) -> int:
    """Interactief, alleen door jezelf te draaien in eigen terminal."""
    try:
        from instagrapi import Client
    except ImportError:
        print("instagrapi niet geïnstalleerd: pip install -r requirements.txt")
        return 2
    if cfg.session_file.exists():
        antwoord = input(
            f"Session bestaat al ({cfg.session_file}). Overschrijven? [j/N] "
        ).strip().lower()
        if antwoord not in ("j", "ja", "y", "yes"):
            print("Afgebroken, bestaande session blijft staan.")
            return 1
    username = input("Instagram-gebruikersnaam: ").strip()
    password = getpass.getpass("Instagram-wachtwoord (wordt niet opgeslagen): ")
    client = Client()
    if cfg.proxy:
        client.set_proxy(cfg.proxy)
        print("Proxy aan (thuis-IP).")
    try:
        client.login(username, password)
    except Exception as e:  # o.a. 2FA/challenge: instagrapi vraagt zelf door
        print(f"Login mislukt: {type(e).__name__}: {e}")
        print("Bij 2FA/challenge: rond die eerst af in de Instagram-app, probeer opnieuw.")
        return 1
    finally:
        password = ""  # zo snel mogelijk uit geheugen halen
    _save_session(client, cfg.session_file)
    print(f"Session opgeslagen: {cfg.session_file} (mode 600). Deel dit bestand nooit.")
    return 0


def validate_photo(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Foto niet gevonden: {path}")
    data = path.read_bytes()[:3]
    if data[:2] != b"\xff\xd8":
        raise ValueError(f"Geen JPEG (DSi levert .jpg): {path}")
    size = path.stat().st_size
    if size == 0:
        raise ValueError(f"Leeg bestand: {path}")
    return {"path": str(path), "bytes": size}


def render_caption(template: str, photo: Path) -> str:
    return template.format(
        filename=photo.name,
        date=datetime.now().strftime("%d-%m-%Y"),
        time=datetime.now().strftime("%H:%M"),
    )


def process_photo(
    photo: Path,
    caption: str | None = None,
    dry_run: bool = False,
    cfg: Config | None = None,
    client=None,
) -> dict:
    """Upload één foto, wacht op crosspost, verwijder Instagram-post.

    dry_run=True: alleen valideren + caption tonen, geen netwerk/login.
    client= mag een mock zijn voor tests.
    """
    cfg = cfg or Config.from_env()
    info = validate_photo(photo)
    caption = caption if caption is not None else render_caption(
        cfg.caption_template, photo
    )
    result = {
        **info,
        "caption": caption,
        "dry_run": dry_run,
        "media_id": None,
        "deleted": False,
        "crosspost_wait_sec": cfg.crosspost_wait_sec,
    }
    if dry_run:
        log.info("DRY-RUN foto=%s bytes=%s caption=%r", photo.name, info["bytes"], caption)
        return result

    client = client or _load_client(cfg)
    try:
        media = client.photo_upload(str(photo), caption, share_to_facebook=True)
    except TypeError:
        # Oudere instagrapi (Android/Chaquopy, pydantic v1): extra_data route
        media = client.photo_upload(str(photo), caption, extra_data={"share_to_facebook": "1"})
    media_id = str(getattr(media, "id", media))
    result["media_id"] = media_id
    log.info("Geüpload media_id=%s, wacht %ss op Facebook-crosspost",
             media_id, cfg.crosspost_wait_sec)
    try:
        if cfg.crosspost_wait_sec > 0:
            time.sleep(cfg.crosspost_wait_sec)
    finally:
        # Ook als wachten wordt onderbroken: Instagram-post opruimen,
        # Facebook-kopie blijft staan (aparte kopie per platform).
        if cfg.delete_after_post:
            client.media_delete(media_id)
            result["deleted"] = True
            log.info("Instagram-post verwijderd media_id=%s", media_id)
    _save_session(client, cfg.session_file)
    return result


def watch_inbox(inbox: Path, dry_run: bool, cfg: Config, once: bool = False) -> int:
    """Server-hook: verwerk .jpg's die in inbox verschijnen.

    Geslaagd -> inbox/done/, mislukt -> inbox/failed/ (nooit weggooien).
    """
    inbox.mkdir(parents=True, exist_ok=True)
    done, failed = inbox / "done", inbox / "failed"
    rejected = inbox / "rejected"
    done.mkdir(exist_ok=True)
    failed.mkdir(exist_ok=True)
    rejected.mkdir(exist_ok=True)
    log.info("Watch inbox=%s dry_run=%s", inbox, dry_run)
    while True:
        for photo in sorted(inbox.glob("*.jpg")) + sorted(inbox.glob("*.JPG")):
            # Alleen foto's met goedgekeurde DSi-login (server zet .approved.json).
            sidecar = photo.with_suffix(".approved.json")
            approved = False
            try:
                approved = bool(json.loads(sidecar.read_text()).get("approved"))
            except Exception:
                approved = False
            if not approved:
                log.warning("AFGEWEZEN %s: geen goedgekeurde login", photo.name)
                shutil.move(str(photo), rejected / photo.name)
                if sidecar.exists():
                    shutil.move(str(sidecar), rejected / sidecar.name)
                continue
            try:
                res = process_photo(photo, dry_run=dry_run, cfg=cfg)
                log.info("OK %s -> %s", photo.name, json.dumps(res))
                shutil.move(str(photo), done / photo.name)
                shutil.move(str(sidecar), done / sidecar.name)
            except Exception as e:
                log.error("MISLUKT %s: %s: %s", photo.name, type(e).__name__, e)
                shutil.move(str(photo), failed / photo.name)
                if sidecar.exists():
                    shutil.move(str(sidecar), failed / sidecar.name)
        if once:
            return 0
        time.sleep(2)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="DSi -> Instagram -> Facebook backend")
    p.add_argument("--photo", type=Path, help="één JPEG uploaden")
    p.add_argument("--caption", help="caption (standaard uit INSTA_CAPTION_TEMPLATE)")
    p.add_argument("--dry-run", action="store_true",
                   help="alleen valideren, geen login/post")
    p.add_argument("--make-session", action="store_true",
                   help="interactief session aanmaken (alleen jijzelf, eigen terminal)")
    p.add_argument("--watch-dir", type=Path,
                   help="inbox-map bewaken op nieuwe .jpg's van de server")
    p.add_argument("--once", action="store_true", help="watch-dir één keer leegmaken")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    cfg = Config.from_env()

    if args.make_session:
        return make_session(cfg)
    if args.watch_dir:
        return watch_inbox(args.watch_dir, args.dry_run, cfg, once=args.once)
    if args.photo:
        res = process_photo(args.photo, caption=args.caption,
                            dry_run=args.dry_run, cfg=cfg)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
