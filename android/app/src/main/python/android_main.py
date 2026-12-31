"""Android entrypoint: generate own certs if needed, run DNS/HTTP + TLS + backend watch."""
import hashlib, os, sys, threading, datetime
from pathlib import Path

def _certs(base):
    certs = base / "certs"; certs.mkdir(parents=True, exist_ok=True)
    if (certs/"key.bin").exists() and (certs/"cert.bin").exists():
        return certs
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    def make(cn, ca):
        key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(1)
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
            .sign(key, hashes.SHA1()))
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

def run_servers(files_dir, email, pass_hash, caption):
    base = Path(files_dir); certs = _certs(base)
    inbox = base / "inbox"; inbox.mkdir(exist_ok=True)
    os.environ["DSI_ALLOWED_EMAIL"] = email
    os.environ["DSI_ALLOWED_PASSWORD_SHA256"] = pass_hash
    os.environ["INSTA_CAPTION_TEMPLATE"] = caption
    os.environ["INSTA_SESSION_FILE"] = str(base / "private" / "instagram-session.json")
    import server, server_tls, instagram_backend
    def dns_http():
        sys.argv = ["server.py","--bind","0.0.0.0","--dns-port","53","--http-port","80",
                    "--inbox-dir",str(inbox),"--capture-dir",str(base/"captures"),
                    "--log",str(base/"dns.log")]
        # server.py runs at import guard; exec its main block via runpy
        import runpy; runpy.run_module("server", run_name="__main__")
    def tls():
        sys.argv = ["server_tls.py","--bind","0.0.0.0","--port","443",
                    "--cert",str(certs/"server.chain.crt"),"--key",str(certs/"server.key"),
                    "--key-bin",str(certs/"key.bin"),"--cert-bin",str(certs/"cert.bin"),
                    "--inbox-dir",str(inbox)]
        server_tls.main()
    def backend():
        instagram_backend.main(["--watch-dir", str(inbox)])
    threads = [threading.Thread(target=f, daemon=True) for f in (dns_http, tls, backend)]
    for t in threads: t.start()
    for t in threads: t.join()

def make_session(files_dir, user, password):
    base = Path(files_dir); private = base / "private"; private.mkdir(exist_ok=True)
    os.environ["INSTA_SESSION_FILE"] = str(private / "instagram-session.json")
    from instagrapi import Client
    client = Client(); client.login(user, password)
    client.dump_settings(str(private / "instagram-session.json"))
    return "Instagram session opgeslagen in private app storage"
