#!/usr/bin/env python3
"""Build a patched DSi Camera ROM copy (SD only, NAND untouched).

Usage:
    pip install ndspy
    python3 make_patched_rom.py --rom camera-baseline.nds \
        --out camera-fb-patched.nds

Input is YOUR OWN dump of the DSi Camera title (HNIP, EU). Unknown
hash -> stop. The output contains Nintendo code (your dump, patched):
keep it private, do not redistribute it. This script contains no
Nintendo data, only patch offsets/values (see PATCHES.md).

How it works / lessons baked in:
- Main ARM9 is BLZ-compressed in the title. The first 0x4000 bytes
  (crt0 + in-binary decompressor, entry 0x02004800) must stay
  UNcompressed (ndspy calls this isArm9=True). Compressing them too
  gives Unlaunch black screen / TWiLight white screen (our v1).
- Total ARM9 size stays exactly the original 0x1023E4: crt0 points at
  a fixed RAM end address for the BLZ footer, and the header, section
  offsets and modcrypt sections stay byte-identical to baseline.
- Patched data greedy-compresses slightly over size, so we use an
  optimal-parse BLZ encoder (blz_opt.c, compiled on the fly) and raise
  the uncompressed passthrough prefix until total size matches exactly.
- The NAS-response parse function is replaced by a small Thumb init
  (code cave) that fills the API/SSL-API URL buffers and use_ssl flag,
  because skipping the parse otherwise leaves those buffers empty.
"""
import argparse
import hashlib
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = 0x02004000          # ARM9 RAM load address
ARM9_OFFSET = 0x4000       # ARM9 offset inside the title file
ORIG_SIZE = 0x1023E4       # compressed ARM9 size in baseline

ALLOWLIST = {
    "d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b":
        "HNIP EU baseline",
}
# Decompressed main ARM9 of the allowlisted baseline (verification only).
ARM9_DEC_SHA256 = \
    "4c06a8fb1705d59b1a3adadf50d040a430f4ed240a7e54255d1df9c66e697d87"

API_URL = b"https://fb.t.app.nintendowifi.net/restserver.php\x00"


def patch(dec: bytearray, addr: int, hexbytes: str) -> None:
    off = addr - BASE
    dec[off:off + len(hexbytes) // 2] = bytes.fromhex(hexbytes)


def apply_patches(dec: bytearray) -> bytes:
    patch(dec, 0x020FC39C, "01207047")   # fb verify -> return 1
    patch(dec, 0x020FC78A, "0120")       # fb verify final return -> 1
    patch(dec, 0x0206B3C4, "00207047")   # NAS verify -> return 0
    patch(dec, 0x02065134, "7047")       # A: error setters off
    patch(dec, 0x0206510C, "7047")
    patch(dec, 0x020648B0, "02E0")       # A: HTTP-process branches
    patch(dec, 0x020647D2, "01E0")
    patch(dec, 0x020664A4, "01207047")   # B: bundle helper -> 1
    patch(dec, 0x02070D30, "00207047")   # B: bundle helper -> 0
    patch(dec, 0x020649A4, "01207047")   # C: cleanups -> 1
    patch(dec, 0x02064940, "01207047")

    # Code cave: NAS-parse entry (0x02065484) becomes URL-buffer init.
    # Thumb: copy API_URL to 0x0217A634 and 0x0217A734, set
    # use_ssl flag 0x0217A880 = 1, return 0. 113 bytes total.
    cave = 0x02065484
    code = struct.pack(
        "<22H",
        0x480A, 0x490B, 0x780A, 0x7002, 0x3101, 0x3001, 0x2A00, 0xD1F9,
        0x4808, 0x4909, 0x780A, 0x7002, 0x3101, 0x3001, 0x2A00, 0xD1F9,
        0x4806, 0x2101, 0x6001, 0x2000, 0x4770, 0x4600)
    lits = struct.pack("<5I", 0x0217A634, cave + 64,
                       0x0217A734, cave + 64, 0x0217A880)
    assert len(code + lits + API_URL) == 113
    patch(dec, cave, (code + lits + API_URL).hex())
    return bytes(dec)


def build_arm9(dec: bytes, blz_c: Path) -> bytes:
    """Recompress patched ARM9 to exactly ORIG_SIZE bytes."""
    with tempfile.TemporaryDirectory() as td:
        helper = Path(td) / "blz_opt"
        subprocess.check_call(["gcc", "-O2", "-o", str(helper), str(blz_c)])

        def build(prefix: int) -> bytes:
            rest = dec[prefix:]
            rev = Path(td) / "rev.bin"
            stream_path = Path(td) / "stream.bin"
            rev.write_bytes(rest[::-1])
            out = subprocess.check_output(
                [str(helper), str(rev), str(stream_path)], text=True)
            olen, idiff, icut = map(int, out.split())
            stream = stream_path.read_bytes()
            assert len(stream) == olen
            compressed = bytearray(reversed(stream))
            actual = len(compressed) - icut
            blob = bytearray(rest[:idiff]) + compressed[icut:]
            header_len = 8
            extra = len(rest) - len(blob)
            while len(blob) % 4:
                blob.append(0xFF)
                header_len += 1
            ptr = len(blob)
            blob.extend(b"\0" * 8)
            struct.pack_into("<I", blob, ptr, actual + header_len)
            blob[ptr + 3] = header_len
            struct.pack_into("<I", blob, ptr + 4, extra - header_len)
            return dec[:prefix] + bytes(blob)

        prefix, comp = 0x4000, build(0x4000)
        seen = {prefix: comp}
        for _ in range(6):
            if len(comp) == ORIG_SIZE:
                break
            prefix = max(0x4000, prefix + round((ORIG_SIZE - len(comp)) * 3.1))
            if prefix in seen:
                comp = seen[prefix]
                break
            comp = build(prefix)
            seen[prefix] = comp
        if len(comp) != ORIG_SIZE:
            base_p = min(seen, key=lambda p: abs(len(seen[p]) - ORIG_SIZE))
            for d in range(-400, 401):
                p = base_p + d
                if p < 0x4000 or p in seen:
                    continue
                c = build(p)
                seen[p] = c
                if len(c) == ORIG_SIZE:
                    prefix, comp = p, c
                    break
        print("passthrough prefix", hex(prefix), "total", len(comp))
        assert len(comp) == ORIG_SIZE, "kon ARM9 niet exact op originele grootte krijgen"
        assert comp[:0x4000] == dec[:0x4000], "crt0-prefix moet on-gecomprimeerd blijven"
        return comp


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--rom", required=True, type=Path,
                   help="your own DSi Camera title dump (.nds/.app)")
    p.add_argument("--out", required=True, type=Path,
                   help="patched ROM copy to write (keep private)")
    p.add_argument("--blz-opt", type=Path,
                   default=Path(__file__).resolve().parent / "blz_opt.c",
                   help="path to blz_opt.c (default: next to this script)")
    args = p.parse_args(argv)

    try:
        import ndspy.codeCompression as cc
    except ImportError:
        print("ndspy ontbreekt: pip install ndspy", file=sys.stderr)
        return 2

    rom = bytearray(args.rom.read_bytes())
    digest = hashlib.sha256(rom).hexdigest()
    print("rom sha256", digest)
    if digest not in ALLOWLIST:
        print("STOP: onbekende ROM-hash, niet gokken. Alleen getest:",
              file=sys.stderr)
        for h, name in ALLOWLIST.items():
            print(f"  {h}  {name}", file=sys.stderr)
        return 1

    arm9 = bytes(rom[ARM9_OFFSET:ARM9_OFFSET + ORIG_SIZE])
    dec = bytearray(cc.decompress(arm9))
    dec_digest = hashlib.sha256(dec).hexdigest()
    print("arm9 decompressed", len(dec), "sha256", dec_digest)
    if dec_digest != ARM9_DEC_SHA256:
        print("STOP: gedecomprimeerde ARM9 matcht verwachte hash niet",
              file=sys.stderr)
        return 1

    patched = apply_patches(dec)
    comp = build_arm9(patched, args.blz_opt)
    assert cc.decompress(comp) == patched, "roundtrip mislukt"

    baseline = bytes(rom)
    rom[ARM9_OFFSET:ARM9_OFFSET + ORIG_SIZE] = comp
    assert rom[:ARM9_OFFSET] == baseline[:ARM9_OFFSET], "header veranderd"
    assert rom[ARM9_OFFSET + ORIG_SIZE:] == baseline[ARM9_OFFSET + ORIG_SIZE:], \
        "secties na ARM9 veranderd (modcrypt moet onaangeraakt blijven)"

    args.out.write_bytes(rom)
    try:
        args.out.chmod(0o600)
    except OSError:
        pass
    print(args.out, len(rom), "bytes, sha256",
          hashlib.sha256(rom).hexdigest())
    print("Let op: output bevat Nintendo-code uit je eigen dump. "
          "Niet verspreiden, alleen op je eigen SD gebruiken.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
