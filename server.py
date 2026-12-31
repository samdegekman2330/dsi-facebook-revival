#!/usr/bin/env python3
"""Capture/revival server for the discontinued Nintendo DSi Facebook upload.

DNS + HTTP capture/mock server with a generic dummy-login filter.

Point a patched DSi at this host as its DNS server. Approved uploads
(only within a short window after the configured dummy login) are
extracted to inbox/*.jpg with a *.approved.json sidecar for
scripts/instagram_backend.py. Credentials are redacted in logs and
never stored; configure only an email plus a SHA-256 password hash
via DSI_ALLOWED_EMAIL / DSI_ALLOWED_PASSWORD_SHA256 (see
scripts/.env.example). Without that config every login is rejected
and nothing reaches the inbox.

NOTE: the TLS terminator for NAS (SSL3/RC4) and fb key.bin/cert.bin
used in the proven deployment is not in this repo yet; server.py
covers DNS, HTTP capture, API mocks, login filter and inbox.
"""
import argparse, hashlib, json, os, socket, struct, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl

SENSITIVE = ("pass", "password", "token", "secret", "session", "auth", "email")

def redact(text):
    if "=" not in text:
        return text
    out = []
    for key, value in parse_qsl(text, keep_blank_values=True):
        if any(s in key.lower() for s in SENSITIVE):
            value = "[redacted]"
        out.append(f"{key}={value}")
    return "&".join(out) if out else text

DUMMY_TOKEN = "dummy-token-not-a-real-credential"
DUMMY_SESSION = "dummy-session-not-a-real-credential"

def _xml(tag, inner):
    return (f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<{tag} xmlns="http://api.facebook.com/1.0/">{inner}</{tag}>').encode()


_approved_until = 0.0

def _method(body):
    params = dict(parse_qsl(body.decode("utf-8", "replace"), keep_blank_values=True))
    # The DSi sends method=facebook%2Eauth%2ELogin; parse_qsl already
    # decodes %2E, but normalise anyway for raw/partial bodies.
    return (params.get("method") or "").lower().replace("%2e", "."), params

def check_login(body, allowed_email=None, allowed_sha256=None):
    """True only for the configured dummy login. Never logs credentials."""
    global _approved_until
    _, params = _method(body)
    email = (params.get("email") or "").strip().lower()
    password = params.get("password") or ""
    allowed_email = (allowed_email if allowed_email is not None
                     else os.environ.get("DSI_ALLOWED_EMAIL", "")).strip().lower()
    allowed_sha256 = (allowed_sha256 if allowed_sha256 is not None
                      else os.environ.get("DSI_ALLOWED_PASSWORD_SHA256", "")).strip().lower()
    ok = bool(allowed_email and allowed_sha256 and email == allowed_email
              and hashlib.sha256(password.encode()).hexdigest() == allowed_sha256)
    if ok:
        _approved_until = time.time() + 600
    return ok

def login_error():
    return "text/xml", _xml(
        "error_response",
        "<error_code>401</error_code>"
        "<error_msg>Incorrect email or password</error_msg>"), "auth.Login-rejected"

def extract_jpeg(body):
    start = body.find(b"\xff\xd8\xff")
    end = body.rfind(b"\xff\xd9")
    if start < 0 or end <= start:
        return None
    return body[start:end + 2]

def maybe_inbox(body, inbox_dir):
    """Write approved upload JPEG + sidecar. Returns path or None."""
    if time.time() > _approved_until:
        return None
    jpeg = extract_jpeg(body)
    if not jpeg:
        return None
    os.makedirs(inbox_dir, exist_ok=True)
    try: os.chmod(inbox_dir, 0o700)
    except OSError: pass
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = os.path.join(inbox_dir, f"{stamp}.jpg")
    n = 1
    while os.path.exists(path):
        path = os.path.join(inbox_dir, f"{stamp}-{n}.jpg"); n += 1
    with open(path, "wb") as f: f.write(jpeg)
    os.chmod(path, 0o600)
    sidecar = path[:-4] + ".approved.json"
    with open(sidecar, "w") as f:
        json.dump({"approved": True, "ts": int(time.time())}, f)
    os.chmod(sidecar, 0o600)
    return path

def mock_response(path, body):
    """Dummy-safe mock for the step after key.bin/cert.bin.

    Returns (content_type, payload, label). These responses exist so a
    client breakthrough is captured in one test: every request is logged
    (credentials redacted) and answered with a plausible old-Facebook-REST
    or Nintendo NAS shape. Nothing here talks to Facebook or Nintendo,
    and the tokens are obviously fake. Exact shapes the DSi parser wants
    are unproven until a real (dummy-login) request is seen.
    """
    method, params = _method(body)
    low_path = path.lower()
    if "createtoken" in method:
        return "text/xml", _xml(
            "auth_createToken_response",
            f"<token>{DUMMY_TOKEN}</token>"), "auth.createToken"
    if "auth.login" in method or method.endswith(".login"):
        return "text/xml", _xml(
            "auth_login_response",
            f"<session_key>{DUMMY_SESSION}</session_key>"
            f"<uid>100000000000001</uid><expires>0</expires>"
            f"<secret>dummy-secret</secret>"), "auth.Login"
    if "grantextendedpermission" in method:
        return "text/xml", _xml("auth_grantExtendedPermission_response",
                                "<ok>1</ok>"), "auth.grantExtendedPermission"
    if "fql.query" in method:
        return "text/xml", _xml("fql_query_response", ""), "fql.query"
    if "photos.createalbum" in method:
        return "text/xml", _xml("photos_createAlbum_response",
                                "<aid>100000000000003</aid>"), "photos.createAlbum"
    if "photos.upload" in method or "photos_upload" in low_path:
        return "text/xml", _xml(
            "photos_upload_response",
            "<pid>100000000000002</pid><aid>100000000000003</aid>"
            "<owner>100000000000001</owner>"
            "<src>https://example.invalid/dummy-photo.jpg</src>"
            "<caption>dummy</caption>"), "photos.upload"
    if "nas" in low_path or low_path.rstrip("/").endswith("/ac"):
        # Nintendo NAS-style key=value answer, success code, dummy token.
        payload = (f"returncd=001&token={DUMMY_TOKEN}"
                   f"&servicetoken={DUMMY_SESSION}").encode()
        return "text/plain", payload, "nas-auth"
    return "text/xml", _xml("response", "<ok>1</ok>"), method or "generic"

def parse_qname(data, offset=12):
    labels = []
    while offset < len(data):
        n = data[offset]; offset += 1
        if n == 0:
            break
        labels.append(data[offset:offset+n].decode("ascii", "replace"))
        offset += n
    return ".".join(labels), offset

def dns_response(data, answer_ip):
    tid, flags, qd = struct.unpack(">HHH", data[:6])
    qname, end = parse_qname(data)
    qtype, qclass = struct.unpack(">HH", data[end:end+4])
    question = data[12:end+4]
    header = struct.pack(">HHHHHH", tid, 0x8180, 1, 1 if qtype == 1 else 0, 0, 0)
    if qtype != 1:
        return header + question, qname, qtype
    ip = answer_ip
    if qname in ("conntest.nintendowifi.net",):
        try: ip = socket.gethostbyname(qname)  # let the connection test pass
        except Exception: pass
    answer = struct.pack(">HHHIH", 0xC00C, 1, 1, 60, 4) + socket.inet_aton(ip)
    return header + question + answer, qname, qtype

def run_dns(bind, port, answer_ip, log):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((bind, port))
    print(f"DNS logger on {bind}:{port}, A -> {answer_ip}", flush=True)
    while True:
        data, addr = sock.recvfrom(2048)
        try:
            resp, qname, qtype = dns_response(data, answer_ip)
        except Exception as e:
            print("bad DNS packet", e, flush=True); continue
        line = {"time": time.time(), "from": addr[0], "qname": qname, "qtype": qtype}
        print(json.dumps(line), flush=True)
        with open(log, "a") as f: f.write(json.dumps(line) + "\n")
        sock.sendto(resp, addr)

def make_handler(capture_dir, on_photo=None, inbox_dir="inbox"):
    class Handler(BaseHTTPRequestHandler):
        def _handle(self):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            os.makedirs(capture_dir, exist_ok=True)
            try: os.chmod(capture_dir, 0o700)
            except OSError: pass
            stamp = time.strftime("%Y%m%d-%H%M%S")
            digest = hashlib.sha256(body).hexdigest()[:12]
            method, _ = _method(body)
            if "auth.login" in method:
                if check_login(body):
                    content_type, payload, mock_label = mock_response(self.path, body)
                    mock_label = "auth.Login-approved"
                else:
                    content_type, payload, mock_label = login_error()
            elif "photos.upload" in method:
                inbox_path = maybe_inbox(body, inbox_dir)
                if inbox_path:
                    content_type, payload, mock_label = mock_response(self.path, body)
                    if on_photo:
                        subprocess.Popen([on_photo, inbox_path])
                else:
                    content_type, payload, mock_label = login_error()
                    mock_label = "upload-rejected"
            else:
                content_type, payload, mock_label = mock_response(self.path, body)
            saved = None
            if body:
                saved = os.path.join(capture_dir, f"{stamp}-{digest}.bin")
                with open(saved, "wb") as f:
                    f.write(body)
                os.chmod(saved, 0o600)
                pass  # on-photo runs only for approved inbox photos
            meta = {"time": time.time(), "from": self.client_address[0],
                    "method": self.command, "path": redact(self.path),
                    "mock": mock_label,
                    "headers": {k: ("[redacted]" if any(s in k.lower() for s in SENSITIVE) else v)
                                for k, v in self.headers.items()},
                    "body_len": len(body), "body_sha256": hashlib.sha256(body).hexdigest(),
                    "body_preview": redact(body[:4096].decode("utf-8", "replace"))}
            print(json.dumps(meta), flush=True)
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers(); self.wfile.write(payload)
        do_GET = do_POST = do_PUT = _handle
        def log_message(self, *args): pass
    return Handler

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--dns-port", type=int, default=53)
    ap.add_argument("--http-port", type=int, default=80)
    ap.add_argument("--answer-ip", default="127.0.0.1")
    ap.add_argument("--log", default="dns.log")
    ap.add_argument("--capture-dir", default="captures")
    ap.add_argument("--inbox-dir", default="inbox")
    ap.add_argument("--dns-only", action="store_true")
    ap.add_argument("--on-photo", help="command run with captured photo path as argument")
    a = ap.parse_args()
    threading.Thread(target=run_dns, args=(a.bind, a.dns_port, a.answer_ip, a.log), daemon=True).start()
    if a.dns_only:
        threading.Event().wait()
    else:
        print(f"HTTP capture on {a.bind}:{a.http_port}", flush=True)
        ThreadingHTTPServer((a.bind, a.http_port), make_handler(a.capture_dir, a.on_photo, a.inbox_dir)).serve_forever()
