#!/usr/bin/env python3
"""TLS terminator: Nintendo NAS (SSL3/RC4) + fb HTTPS, one port.

This is the end-to-end entrypoint together with server.py:

  python3 server.py     --answer-ip <server-ip>          # DNS 53 + HTTP 80
  python3 server_tls.py --bind <server-ip> --port 443    # NAS + fb TLS

Both hostnames (nas.nintendowifi.net, fb.t.app.nintendowifi.net)
resolve via your DNS to this machine and connect to port 443.
The first bytes decide the protocol: an SSL3 ClientHello
(record version 0x0300) goes to the pure-Python RC4 terminator in
ssl3_rc4.py (NAS-auth); anything else goes to OpenSSL with
AES256-SHA, TLS up to 1.2, session tickets off (fb key.bin/cert.bin
and the old Facebook REST API).

Dummy-login filter and approved inbox extraction are shared with
server.py: configure DSI_ALLOWED_EMAIL +
DSI_ALLOWED_PASSWORD_SHA256 (hash only, see scripts/.env.example).
Without that config every login is rejected with the old Facebook
401 error XML and no photo reaches the inbox. Approved uploads land
in --inbox-dir as *.jpg + *.approved.json (mode 600) for
scripts/instagram_backend.py.

You supply your own certificate/key and key.bin/cert.bin containers
(see make-cert.py and scripts/make_containers.py); this repo ships
no certificates, keys or Nintendo material. The patched Camera
does not verify the certificate, so a self-signed cert works for
the patched client; it does NOT make a stock DSi accept you
(stock fails with error 369014).

If port 443 is taken on your host, run on a high port and redirect
443 -> that port with your firewall/NAT; the DSi always dials 443.
"""
import argparse, hashlib, json, os, re, socket, ssl, threading, time

from server import check_login, login_error, maybe_inbox
from server_mocks import mock_response, redact
from ssl3_rc4 import handle_ssl3


class Config:
    def __init__(self, args):
        self.bind = args.bind
        self.port = args.port
        self.cert = args.cert
        self.key = args.key
        self.key_bin = args.key_bin
        self.cert_bin = args.cert_bin
        self.inbox_dir = args.inbox_dir
        self.capture_dir = args.capture_dir  # None = captures off


def is_login(body):
    b = body.lower()
    return b"auth.login" in b or b"auth%2elogin" in b


def is_upload(body):
    b = body.lower()
    return b"facebook.photos.upload" in b or b"facebook%2ephotos%2eupload" in b


def _save_capture(cfg, body):
    if not cfg.capture_dir or not body:
        return None
    os.makedirs(cfg.capture_dir, exist_ok=True)
    try:
        os.chmod(cfg.capture_dir, 0o700)
    except OSError:
        pass
    name = (time.strftime("%Y%m%d-%H%M%S") + "-"
            + hashlib.sha256(body).hexdigest()[:12] + ".bin")
    path = os.path.join(cfg.capture_dir, name)
    with open(path, "wb") as f:
        f.write(body)
    os.chmod(path, 0o600)
    return path


def respond(cfg, head, body):
    """Shared NAS/fb response logic. Returns (path, ctype, payload, label, saved)."""
    txt = head.decode("latin1", "replace")
    path = txt.split(" ")[1] if " " in txt else ""
    saved = _save_capture(cfg, body)
    print(json.dumps({"path": redact(path), "body_len": len(body),
                      "body_preview": redact(body[:4096].decode("utf-8", "replace")),
                      "saved": saved}), flush=True)
    if path.endswith("/key.bin"):
        return path, b"application/octet-stream", open(cfg.key_bin, "rb").read(), "key.bin", saved
    if path.endswith("/cert.bin"):
        return path, b"application/octet-stream", open(cfg.cert_bin, "rb").read(), "cert.bin", saved
    if is_login(body):
        if check_login(body):
            print("LOGIN approved", flush=True)
        else:
            print("LOGIN rejected", flush=True)
            ctype, payload, label = login_error()
            return path, ctype.encode(), payload, label, saved
    if is_upload(body) and not maybe_inbox(body, cfg.inbox_dir):
        print("INBOX-REJECTED no approved login", flush=True)
        ctype, payload, label = login_error()
        return path, ctype.encode(), payload, "upload-rejected", saved
    ctype, payload, label = mock_response(path, body)
    return path, ctype.encode(), payload, label, saved


def make_ctx(cfg):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.SSLv3
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    try:
        ctx.set_ciphers("AES256-SHA:@SECLEVEL=0")
    except Exception as e:
        print("ciphers", e, flush=True)
    ctx.options |= ssl.OP_NO_TICKET
    ctx.load_cert_chain(cfg.cert, cfg.key)
    return ctx


def handle_tls(cfg, ctx, conn):
    w = ctx.wrap_socket(conn, server_side=True)
    print("TLS OK", w.version(), w.cipher(), flush=True)
    data = b""
    while b"\r\n\r\n" not in data and len(data) < 65536:
        chunk = w.recv(8192)
        if not chunk:
            break
        data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    m = re.search(rb"(?i)content-length:\s*(\d+)", head)
    clen = int(m.group(1)) if m else 0
    while len(body) < clen and len(body) < 2000000:
        chunk = w.recv(8192)
        if not chunk:
            break
        body += chunk
    path, ctype, payload, label, _saved = respond(cfg, head, body)
    print("MOCK", label, "RESP", path, len(payload), flush=True)
    w.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: "
              + str(len(payload)).encode()
              + b"\r\nContent-Type: " + ctype
              + b"\r\nConnection: close\r\n\r\n" + payload)
    w.close()


def handle_conn(cfg, ctx, conn, addr):
    conn.settimeout(30)
    try:
        peek = conn.recv(11, socket.MSG_PEEK)
        if len(peek) >= 11 and peek[0] == 22 and peek[9:11] == b"\x03\x00":
            # SSL3 ClientHello: Nintendo NAS-auth.
            handle_ssl3(conn, addr,
                        lambda head, body: respond(cfg, head, body),
                        cert_path=cfg.cert, key_path=cfg.key)
        else:
            handle_tls(cfg, ctx, conn)
    except Exception as e:
        print("TLS FAIL", repr(e), flush=True)
        try:
            conn.close()
        except OSError:
            pass


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bind", default=os.environ.get("DSI_TLS_BIND", "0.0.0.0"))
    ap.add_argument("--port", type=int,
                    default=int(os.environ.get("DSI_TLS_PORT", "443")),
                    help="DSi dials 443; use a high port only with a 443 redirect")
    ap.add_argument("--cert", default=os.environ.get("DSI_TLS_CERT", "certs/server.chain.crt"))
    ap.add_argument("--key", default=os.environ.get("DSI_TLS_KEY", "certs/server.key"))
    ap.add_argument("--key-bin", default=os.environ.get("DSI_KEY_BIN", "certs/key.bin"))
    ap.add_argument("--cert-bin", default=os.environ.get("DSI_CERT_BIN", "certs/cert.bin"))
    ap.add_argument("--inbox-dir", default=os.environ.get("DSI_INBOX_DIR", "inbox"))
    ap.add_argument("--capture-dir", default=os.environ.get("DSI_CAPTURE_DIR") or None,
                    help="off by default; captures can contain photos/credentials")
    args = ap.parse_args(argv)
    cfg = Config(args)
    for label, path in (("cert", cfg.cert), ("key", cfg.key),
                        ("key.bin", cfg.key_bin), ("cert.bin", cfg.cert_bin)):
        if not os.path.exists(path):
            raise SystemExit(f"missing {label}: {path} "
                             "(see make-cert.py + scripts/make_containers.py)")
    ctx = make_ctx(cfg)
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((cfg.bind, cfg.port))
    srv.listen(5)
    print(f"NAS/fb TLS on {cfg.bind}:{cfg.port}", flush=True)
    while True:
        conn, addr = srv.accept()
        threading.Thread(target=handle_conn, args=(cfg, ctx, conn, addr),
                         daemon=True).start()


if __name__ == "__main__":
    main()
