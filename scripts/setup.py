#!/usr/bin/env python3
"""Setup: venv + publieke dependencies ophalen (PyPI of GitHub).

Usage:
    python3 scripts/setup.py              # venv + pinned PyPI versies
    python3 scripts/setup.py --from-github  # instagrapi vanaf GitHub
    python3 scripts/setup.py --dry-run    # alleen tonen wat er zou gebeuren
    python3 scripts/setup.py --venv .venv --python python3.12

Haalt alleen publieke Python-dependencies op:
  - instagrapi (Instagram private API wrapper, backend)
  - ndspy      (DS ROM decompressie-verificatie, patcher)
  - capstone   (disassembly, alleen voor onderzoek/debug)
  - cryptography (RSA-decrypt in NAS SSL3/RC4 terminator)

Geen Nintendo-bestanden, geen credentials, geen session. Die maak je
zelf, lokaal, met je eigen dump en eigen login. Stdlib only, zodat dit
script draait voordat er iets geïnstalleerd is. Cross-platform
(Linux/macOS/Windows/Termux); op Termux print het instructies in
plaats van zelf sudo/pkg te draaien.
"""
import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

# Geteste/pinned versies. instagrapi 3.2.26 is de versie waarmee de
# volledige keten (photo_upload share_to_facebook=True) bewezen is.
PINNED = [
    "instagrapi==3.2.26",
    "ndspy>=4.0",
    "capstone>=5.0",
    "cryptography>=42",  # NAS SSL3/RC4 RSA decrypt (ssl3_rc4.py)
]
INSTAGRAPI_GITHUB = "git+https://github.com/subzeroid/instagrapi.git"
MIN_PYTHON = (3, 10)


def is_termux() -> bool:
    return "com.termux" in os.environ.get("PREFIX", "") or \
        Path("/data/data/com.termux").exists()


def venv_python(venv: Path) -> Path:
    if os.name == "nt":
        return venv / "Scripts" / "python.exe"
    return venv / "bin" / "python"


def run(cmd, dry_run=False):
    print("+", " ".join(str(c) for c in cmd))
    if dry_run:
        return 0
    return subprocess.call([str(c) for c in cmd])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--venv", type=Path, default=Path(".venv"),
                   help="venv-map (standaard .venv)")
    p.add_argument("--python", default=sys.executable,
                   help="python-interpreter om venv mee te maken")
    p.add_argument("--from-github", action="store_true",
                   help="installeer instagrapi van GitHub "
                        "(subzeroid/instagrapi) in plaats van PyPI")
    p.add_argument("--dry-run", action="store_true",
                   help="alleen commando's printen, niets installeren")
    p.add_argument("--skip-venv", action="store_true",
                   help="installeer in huidige interpreter (bijv. Termux)")
    args = p.parse_args(argv)

    print(f"python {platform.python_version()} ({sys.executable})")
    if sys.version_info < MIN_PYTHON:
        print(f"STOP: Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ nodig, "
              f"je draait {platform.python_version()}")
        return 1

    if is_termux():
        print("Termux gedetecteerd. Zorg eerst zelf voor basis-pakketten:")
        print("  pkg update && pkg install python git clang libjpeg-turbo")
        print("  pip install --upgrade pip")
        print("Venv kan in Termux, maar --skip-venv is vaak simpeler.")
        print("Wake lock: termux-wake-lock (zie ANDROID-HOSTING.md).")

    packages = list(PINNED)
    if args.from_github:
        packages[0] = INSTAGRAPI_GITHUB
        print("instagrapi vanaf GitHub:", INSTAGRAPI_GITHUB)
        print("Let op: GitHub-versie kan afwijken van geteste 3.2.26; "
              "bij problemen terug naar PyPI-pin.")

    if args.skip_venv:
        py = Path(args.python)
    else:
        py = venv_python(args.venv)
        if not py.exists():
            rc = run([args.python, "-m", "venv", str(args.venv)],
                     dry_run=args.dry_run)
            if rc != 0:
                print("venv maken mislukt. Op Debian/Ubuntu vaak: "
                      "sudo apt install python3-venv")
                return rc
        else:
            print(f"venv bestaat al: {args.venv}")

    rc = run([py, "-m", "pip", "install", "--upgrade", "pip"],
             dry_run=args.dry_run)
    if rc != 0:
        return rc
    rc = run([py, "-m", "pip", "install", *packages], dry_run=args.dry_run)
    if rc != 0:
        print("pip install mislukt. Controleer internet, compiler "
              "(capstone/pillow wheels) en probeer opnieuw. "
              "Op Termux: pkg install clang libjpeg-turbo")
        return rc

    if not args.dry_run:
        check = (
            "import instagrapi, ndspy, capstone; "
            "print('instagrapi', getattr(instagrapi, '__version__', '?')); "
            "print('ndspy ok'); "
            "print('capstone', capstone.__version__)"
        )
        rc = run([py, "-c", check])
        if rc != 0:
            print("Installatie klaar maar import-check faalt; zie hierboven.")
            return rc
    else:
        print("(dry-run: import-check overgeslagen)")

    print()
    print("Klaar. Volgende stappen:")
    print(f"  {py} scripts/make_patched_rom.py --rom camera-baseline.nds "
          "--out camera-fb-patched.nds   # zie BUILD.md")
    print(f"  {py} scripts/instagram_backend.py --make-session"
          "   # zelf doen, eigen terminal, zie SELF-HOSTING.md")
    print("Geen Nintendo-bestanden of credentials opgehaald; "
          "alleen publieke dependencies.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
