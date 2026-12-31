"""Android entrypoint: generate own certs if needed, run DNS/HTTP + TLS + backend watch."""
import hashlib, io, os, sys, threading, datetime, zipfile
from pathlib import Path

def _ensure_native_libs(files_dir, apk_path):
    """Extract ctypes .so files from the APK's Chaquopy requirements imy.

    Chaquopy extractPackages extracts .py files (and extension modules
    with PyInit, e.g. pydantic_core/_cffi_backend) to
    files/chaquopy/AssetFinder/requirements/, but Cryptodome's native
    libs are plain ctypes libraries without PyInit and are filtered
    out. Cryptodome's loader looks for e.g. _SHA256.so next to its
    __file__ on the filesystem, so copy every .so from the imy into
    the extracted package dirs before instagrapi is imported.
    Only packages that are already extracted (have __init__.py) get
    their .so files; creating a bare dir for a package that loads
    from the imy (PIL, curl_cffi, cryptography) could shadow it.
    """
    if not apk_path:
        return
    dest_root = Path(files_dir) / "chaquopy" / "AssetFinder" / "requirements"
    try:
        with zipfile.ZipFile(apk_path) as apk:
            imys = [n for n in apk.namelist()
                    if n.startswith("assets/chaquopy/requirements-")
                    and n.endswith(".imy")]
            extracted = 0
            for imy_name in imys:
                with zipfile.ZipFile(io.BytesIO(apk.read(imy_name))) as imy:
                    for info in imy.infolist():
                        if not info.filename.endswith(".so"):
                            continue
                        top = info.filename.split("/", 1)[0]
                        if top != "Cryptodome" and not (
                                dest_root / top / "__init__.py").exists():
                            continue
                        dest = dest_root / info.filename
                        if dest.exists() and dest.stat().st_size == info.file_size:
                            continue
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_bytes(imy.read(info.filename))
                        os.chmod(dest, 0o755)
                        extracted += 1
            if extracted:
                print(f"native libs extracted: {extracted}", flush=True)
    except Exception as e:
        # instagrapi import will surface the real error if this failed.
        print(f"native lib extraction failed: {e}", flush=True)

def _certs(base):
    certs = base / "certs"; certs.mkdir(parents=True, exist_ok=True)
    if (certs/"key.bin").exists() and (certs/"cert.bin").exists():
        return certs
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    def der_len(n):
        if n < 128: return bytes([n])
        b = n.to_bytes((n.bit_length()+7)//8, "big")
        return bytes([128+len(b)]) + b
    def tlv(tag, value): return bytes([tag]) + der_len(len(value)) + value
    def seq(*parts): return tlv(0x30, b"".join(parts))
    def make(cn, ca):
        # Chaquopy cryptography rejects SHA1 x509 signing; build SHA1WithRSA cert manually for DSi.
        from cryptography.hazmat.primitives.asymmetric import padding
        key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        alg = seq(tlv(0x06, bytes.fromhex("2a864886f70d010105")), tlv(0x05, b""))
        name = seq(tlv(0x31, seq(tlv(0x06, bytes.fromhex("550403")), tlv(0x0c, cn.encode()))))
        now = datetime.datetime.now(datetime.timezone.utc)
        fmt = lambda d: tlv(0x17, d.strftime("%y%m%d%H%M%SZ").encode())
        validity = seq(fmt(now-datetime.timedelta(days=1)), fmt(now+datetime.timedelta(days=3650)))
        spki = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        bc_value = seq(tlv(0x01, b"\xff")) if ca else seq()
        ext = seq(tlv(0x06, bytes.fromhex("551d13")), tlv(0x01, b"\xff"), tlv(0x04, bc_value))
        extensions = tlv(0xa3, seq(ext))
        tbs = seq(tlv(0xa0, tlv(0x02, b"\x02")), tlv(0x02, b"\x01"), alg, name, validity, name, spki, extensions)
        sig = key.sign(tbs, padding.PKCS1v15(), hashes.SHA1())
        der = seq(tbs, alg, tlv(0x03, b"\x00"+sig))
        cert = x509.load_der_x509_certificate(der)
        return key, cert
    ca_key, ca_cert = make("NintendoCA-G2", True)
    leaf_key, leaf_cert = make("fb.t.app.nintendowifi.net", False)
    (certs/"server.key").write_bytes(leaf_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption()))
    (certs/"server.chain.crt").write_bytes(
        leaf_cert.public_bytes(serialization.Encoding.PEM) +
        ca_cert.public_bytes(serialization.Encoding.PEM))
    import make_containers
    (certs/"key.bin").write_bytes(make_containers.container(
        [ca_cert.public_bytes(serialization.Encoding.DER)]))
    (certs/"cert.bin").write_bytes(make_containers.container(
        [leaf_cert.public_bytes(serialization.Encoding.DER)]))
    return certs

_backend_started=False
def run_servers(files_dir, email, pass_hash, caption, apk_path=None):
    global _backend_started
    _ensure_native_libs(files_dir, apk_path)
    base = Path(files_dir); certs = _certs(base)
    inbox = base / "inbox"; inbox.mkdir(exist_ok=True)
    os.environ["DSI_ALLOWED_EMAIL"] = email
    os.environ["DSI_ALLOWED_PASSWORD_SHA256"] = pass_hash
    os.environ["INSTA_CAPTION_TEMPLATE"] = caption
    os.environ["INSTA_SESSION_FILE"] = str(base / "private" / "instagram-session.json")
    import server, server_tls, instagram_backend
    import socket
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80)); answer_ip = probe.getsockname()[0]
    except OSError:
        answer_ip = "127.0.0.1"
    finally:
        probe.close()
    def dns_http():
        server.main(["--bind","0.0.0.0","--dns-port","8053","--http-port","8080",
                    "--answer-ip",answer_ip,
                    "--inbox-dir",str(inbox),"--capture-dir",str(base/"captures"),
                    "--log",str(base/"dns.log")])
    def tls():
        server_tls.main(["--bind","0.0.0.0","--port","8443",
                    "--cert",str(certs/"server.chain.crt"),"--key",str(certs/"server.key"),
                    "--key-bin",str(certs/"key.bin"),"--cert-bin",str(certs/"cert.bin"),
                    "--inbox-dir",str(inbox)])
    def backend():
        global _backend_started
        if _backend_started: return
        _backend_started=True
        instagram_backend.main(["--watch-dir", str(inbox)])
    threads = [threading.Thread(target=f, daemon=True) for f in (dns_http, tls, backend)]
    for t in threads: t.start()
    for t in threads: t.join()

def make_session(files_dir, user, password, apk_path=None):
    _ensure_native_libs(files_dir, apk_path)
    base = Path(files_dir); private = base / "private"; private.mkdir(exist_ok=True)
    os.environ["INSTA_SESSION_FILE"] = str(private / "instagram-session.json")
    from instagrapi import Client
    client = Client(); client.login(user, password)
    client.dump_settings(str(private / "instagram-session.json"))
    return "Instagram session opgeslagen in private app storage"
