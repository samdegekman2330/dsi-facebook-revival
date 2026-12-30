#!/usr/bin/env python3
"""Capture/revival server for the discontinued Nintendo DSi Facebook upload.

Phase 1: DNS logger. Point a DSi at this host as its DNS server, press the
Facebook button in DSi Camera, and see which hostnames it asks for.
Credentials in HTTP bodies are redacted before logging/saving metadata.
"""
import argparse, hashlib, json, os, socket, struct, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl

SENSITIVE = ("pass", "password", "token", "secret", "session", "auth", "email")

def redact(text):
    out = []
    for key, value in parse_qsl(text, keep_blank_values=True):
        if any(s in key.lower() for s in SENSITIVE):
            value = "[redacted]"
        out.append(f"{key}={value}")
    return "&".join(out) if out else text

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

def make_handler(capture_dir, on_photo=None):
    class Handler(BaseHTTPRequestHandler):
        def _handle(self):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            os.makedirs(capture_dir, exist_ok=True)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            digest = hashlib.sha256(body).hexdigest()[:12]
            saved = None
            if body:
                saved = os.path.join(capture_dir, f"{stamp}-{digest}.bin")
                with open(saved, "wb") as f:
                    f.write(body)
                if on_photo:
                    # User-supplied backend command; photo path is argv[1].
                    subprocess.Popen([on_photo, saved])
            meta = {"time": time.time(), "from": self.client_address[0],
                    "method": self.command, "path": redact(self.path),
                    "headers": {k: ("[redacted]" if any(s in k.lower() for s in SENSITIVE) else v)
                                for k, v in self.headers.items()},
                    "body_len": len(body), "body_sha256": hashlib.sha256(body).hexdigest(),
                    "body_preview": redact(body[:512].decode("utf-8", "replace"))}
            print(json.dumps(meta), flush=True)
            payload = b'<?xml version="1.0"?><response>ok</response>'
            self.send_response(200)
            self.send_header("Content-Type", "text/xml")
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
    ap.add_argument("--dns-only", action="store_true")
    ap.add_argument("--on-photo", help="command run with captured photo path as argument")
    a = ap.parse_args()
    threading.Thread(target=run_dns, args=(a.bind, a.dns_port, a.answer_ip, a.log), daemon=True).start()
    if a.dns_only:
        threading.Event().wait()
    else:
        print(f"HTTP capture on {a.bind}:{a.http_port}", flush=True)
        ThreadingHTTPServer((a.bind, a.http_port), make_handler(a.capture_dir, a.on_photo)).serve_forever()
