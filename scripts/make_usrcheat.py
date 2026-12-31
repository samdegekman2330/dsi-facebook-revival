#!/usr/bin/env python3
"""Build usrcheat.dat (Action Replay format) for the DSi Camera Facebook patch.

Usage:
    python3 make_usrcheat.py --rom camera-baseline.nds --out usrcheat.dat
    python3 make_usrcheat.py --rom camera-baseline.nds --out usrcheat.dat --no-url

The ROM is YOUR OWN dump of the DSi Camera title (HNIP, EU). It is only
read to derive the cheat ROM-ID (gamecode + header CRC); nothing from it
is copied into the output. Unknown ROM hash -> stop, do not guess:
offsets differ per region/version. See PATCHES.md for every code.

Default variant is "abc-url" (proven on real hardware): base patches
(fb/NAS TLS verify) + group A/B/C + API URL buffers. --no-url builds
the "abc" control variant that reaches the upload prompt but does not
complete the API phase (URL buffers stay empty).
"""
import argparse
import hashlib
import struct
import sys
import zlib
from pathlib import Path

# Known-good baseline: HNIP (EU) DSi Camera title dump, 4,471,808 bytes.
ALLOWLIST = {
    "d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b":
        "HNIP EU baseline",
}

API_URL = b"https://fb.t.app.nintendowifi.net/restserver.php\x00"
URL_BUFFERS = (0x0217A634, 0x0217A734)  # api / ssl_api buffers
USE_SSL_FLAG = 0x0217A880


def w16(addr, val):
    """Action Replay type-1 (16-bit) write."""
    return [0x10000000 | (addr & 0x0FFFFFFF), val & 0xFFFF]


def w32(addr, val):
    """Action Replay type-0 (32-bit) write."""
    return [addr & 0x0FFFFFFF, val & 0xFFFFFFFF]


def ret(addr, value):
    """Patch Thumb function entry to `movs r0,#value; bx lr`."""
    return w16(addr, 0x2000 | value) + w16(addr + 2, 0x4770)


def build_codes(with_url=True):
    codes = []
    # Base: fb TLS verify callback -> success (1). Entry patch, not only
    # the final return: the callback has side effects. Plus final return.
    codes += ret(0x020FC39C, 1)
    codes += w16(0x020FC78A, 0x2001)
    # Base: NAS (DWChttp) verify callback -> no error bits (0).
    codes += ret(0x0206B3C4, 0)
    # Group A: error setters off (bx lr) + HTTP-process branches.
    codes += w16(0x02065134, 0x4770)
    codes += w16(0x0206510C, 0x4770)
    codes += w16(0x020648B0, 0xE002)
    codes += w16(0x020647D2, 0xE001)  # E001, not E002 (see PATCHES.md)
    # Group B: bundle helpers + NAS-response parse skip.
    codes += ret(0x020664A4, 1)
    codes += ret(0x02070D30, 0)
    codes += ret(0x02065484, 0)
    # Group C: cleanups must report success.
    codes += ret(0x020649A4, 1)
    codes += ret(0x02064940, 1)
    if with_url:
        # NAS-parse skip leaves API URL buffers empty; fill them directly.
        # Cheat runs every frame, so this is a continuous write. Proven on
        # real HNIP hardware; do not use on unknown versions.
        padded = API_URL + b"\x00" * ((-len(API_URL)) % 4)
        for buf in URL_BUFFERS:
            for i in range(0, len(padded), 4):
                codes += w32(buf + i, struct.unpack("<I", padded[i:i + 4])[0])
        codes += w32(USE_SSL_FLAG, 1)
    return codes


def build_dat(rom: bytes, codes, cheat_name: bytes) -> bytes:
    crc = (~zlib.crc32(rom[:0x200])) & 0xFFFFFFFF
    gamecode = rom[12:16]
    rom_id = f"{gamecode.decode()}-{crc:08X}"
    print("rom_id", rom_id)

    main = bytearray(0x100)
    main[0:0xC] = b"R4 CheatCode"
    main[0xD] = 1
    db_name = b"DSi Camera Facebook TLS patch"
    struct.pack_into(f"{len(db_name)}s", main, 0x10, db_name)
    struct.pack_into("<I", main, 0x4C, 0x594153D5)
    main[0x50] = 1

    gh = rom_id.encode()
    gh += b"\0" * (4 - len(gh) % 4)
    attr = bytearray(0x24)
    attr[0] = 1
    attr[8] = 1
    gh += attr

    hdr = cheat_name + b"\0"
    hdr += b"\0" * (4 - len(hdr) % 4)
    code = struct.pack("<%dI" % len(codes), *codes)
    hdr += struct.pack("<I", len(code) // 4)
    hdr = struct.pack("<I", (len(code) + len(hdr)) // 4) + hdr
    record = hdr + code

    pos = bytearray(0x10)
    struct.pack_into("<4sI", pos, 0, gamecode, crc)
    out = bytearray()
    out += main
    out += pos + bytes(0x10)
    struct.pack_into("<I", out, 0x100 + 8, len(out))
    out += gh
    out += record
    return bytes(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--rom", required=True, type=Path,
                   help="your own DSi Camera title dump (.nds/.app)")
    p.add_argument("--out", required=True, type=Path, help="output usrcheat.dat")
    p.add_argument("--no-url", action="store_true",
                   help="control variant without URL-buffer writes")
    p.add_argument("--allow-unknown", action="store_true",
                   help="DANGEROUS: build even if ROM hash is not allowlisted")
    args = p.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    print("rom sha256", digest)
    if digest not in ALLOWLIST:
        if not args.allow_unknown:
            print("STOP: onbekende ROM-hash. Offsets zijn per regio/versie "
                  "anders; niet gokken. Alleen HNIP EU baseline is getest:",
                  file=sys.stderr)
            for h, name in ALLOWLIST.items():
                print(f"  {h}  {name}", file=sys.stderr)
            return 1
        print("WAARSCHUWING: onbekende hash, toch bouwen (--allow-unknown)")

    codes = build_codes(with_url=not args.no_url)
    name = b"Facebook ABC v27" if args.no_url else b"Facebook ABC+URL v27exp"
    out = build_dat(rom, codes, name)
    args.out.write_bytes(out)
    print(args.out, len(out), "bytes, sha256",
          hashlib.sha256(out).hexdigest(), f"({len(codes) // 2} codes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
