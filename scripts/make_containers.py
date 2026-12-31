#!/usr/bin/env python3
"""Build key.bin / cert.bin containers from YOUR OWN certificates.

The DSi Camera first fetches /fb_files/key.bin, then
/fb_files/cert.bin. Both are containers: u32le count (1..8), then
per item u32le length + blob. In the proven deployment key.bin was
519 bytes (one 511-byte CA certificate) and cert.bin 565 bytes
(one 557-byte leaf certificate). Sizes depend on your certificates;
this script warns when they differ from the proven sizes, because
other sizes are untested on hardware.

Typical flow with make-cert.py (signs a leaf with your own Wii
client cert; ships no Nintendo keys):

  python3 make-cert.py /path/to/your/nwc.crt /path/to/your/nwc.key
  python3 scripts/make_containers.py \
      --key-cert /path/to/your/nwc.crt \
      --cert certs/server.crt --out-dir certs

Self-signed alternative (patched Camera does not verify, stock
still fails with 369014):

  python3 scripts/make_containers.py --self-signed --out-dir certs

That generates certs/server.key + certs/server.chain.crt via
openssl (RSA 1024, SHA-1, CN=fb.t.app.nintendowifi.net) and builds
both containers from that one certificate. Untested size-wise;
the make-cert.py route matches the proven deployment.

Outputs are gitignored (*.bin, *.pem, *.key, certs/): never commit
your key or containers.
"""
import argparse, base64, os, struct, subprocess, sys

PROVEN = {"key.bin": 519, "cert.bin": 565}


def container(blobs):
    if not 1 <= len(blobs) <= 8:
        raise ValueError("container count must be 1..8")
    out = struct.pack("<I", len(blobs))
    for blob in blobs:
        out += struct.pack("<I", len(blob)) + blob
    return out


def parse_container(data):
    """Inverse of container(); used by tests and for verification."""
    if len(data) < 4:
        raise ValueError("too short")
    (count,) = struct.unpack_from("<I", data, 0)
    if not 1 <= count <= 8:
        raise ValueError("count must be 1..8")
    off, blobs = 4, []
    for _ in range(count):
        (length,) = struct.unpack_from("<I", data, off)
        off += 4
        blobs.append(data[off:off + length])
        if len(blobs[-1]) != length:
            raise ValueError("truncated blob")
        off += length
    if off != len(data):
        raise ValueError("trailing bytes")
    return blobs


def cert_der(path):
    """First certificate in a PEM file, or raw DER bytes."""
    data = open(path, "rb").read()
    if b"-----BEGIN CERTIFICATE-----" in data:
        body = data.split(b"-----BEGIN CERTIFICATE-----")[1]
        body = body.split(b"-----END CERTIFICATE-----")[0]
        return base64.b64decode(body)
    return data


def self_signed(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    key = os.path.join(out_dir, "server.key")
    crt = os.path.join(out_dir, "server.chain.crt")
    subprocess.run(["openssl", "genrsa", "-out", key, "1024"], check=True)
    os.chmod(key, 0o600)
    subprocess.run(["openssl", "req", "-new", "-x509", "-sha1",
                    "-key", key, "-out", crt, "-days", "9500",
                    "-subj", "/CN=fb.t.app.nintendowifi.net"], check=True)
    return crt


def write_container(name, blob, out_dir):
    data = container([blob])
    path = os.path.join(out_dir, name)
    with open(path, "wb") as f:
        f.write(data)
    note = "" if len(data) == PROVEN[name] else \
        f"  WARNING: proven deployment was {PROVEN[name]} B, this size is untested"
    print(f"{path}: {len(data)} B (blob {len(blob)} B){note}")
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--key-cert", help="CA cert for key.bin (PEM or DER)")
    ap.add_argument("--cert", help="leaf cert for cert.bin (PEM or DER)")
    ap.add_argument("--self-signed", action="store_true",
                    help="generate own RSA1024/SHA1 cert with openssl first")
    ap.add_argument("--out-dir", default="certs")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    if a.self_signed:
        crt = self_signed(a.out_dir)
        key_cert = cert = crt
    else:
        if not a.key_cert or not a.cert:
            sys.exit("need --key-cert and --cert, or --self-signed")
        key_cert, cert = a.key_cert, a.cert
    write_container("key.bin", cert_der(key_cert), a.out_dir)
    write_container("cert.bin", cert_der(cert), a.out_dir)


if __name__ == "__main__":
    main()
