#!/usr/bin/env python3
"""Old-Facebook-REST and Nintendo NAS response mocks.

Shared by server.py (DNS/HTTP) and server_tls.py (NAS SSL3/RC4 +
fb TLS). Returns (content_type, payload, label). Nothing here talks
to Facebook or Nintendo; all tokens are obviously fake dummy values.
The NAS shapes (acctcreate/svcloc/login, DWC base64 with '*' padding,
NUL terminator) are the ones a real DSi accepted in the proven
deployment.
"""
import base64, time
from urllib.parse import parse_qsl

SENSITIVE = ("pass", "password", "token", "secret", "session", "auth", "email")
DUMMY_TOKEN = "dummy-token-not-a-real-credential"
DUMMY_SESSION = "dummy-session-not-a-real-credential"

def redact(text):
    if "=" not in text:
        return text
    out = []
    for key, value in parse_qsl(text, keep_blank_values=True):
        if any(s in key.lower() for s in SENSITIVE):
            value = "[redacted]"
        out.append(f"{key}={value}")
    return "&".join(out) if out else text

def _xml(tag, inner):
    return (f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<{tag} xmlns="http://api.facebook.com/1.0/">{inner}</{tag}>').encode()

def _method(body):
    params = dict(parse_qsl(body.decode("utf-8", "replace"), keep_blank_values=True))
    # DSi sends method=facebook%2Eauth%2ELogin; parse_qsl decodes %2E,
    # normalise anyway for raw/partial bodies.
    return (params.get("method") or "").lower().replace("%2e", "."), params

def _dwc(v):
    return base64.b64encode(str(v).encode()).decode().replace("=", "*")

def _undwc(v):
    try:
        return base64.b64decode(v.replace("*", "=")).decode("utf-8", "replace")
    except Exception:
        return ""

def nas_response(params):
    """Nintendo NAS/DWC answer. Returns (content_type, payload, label)."""
    action = _undwc(params.get("action", "")).lower()
    dt = time.strftime("%Y%m%d%H%M%S", time.gmtime())
    if action == "acctcreate":
        reply = {"retry": "0", "datetime": dt, "returncd": "002",
                 "userid": _undwc(params.get("userid", "")) or "6677117321405"}
    elif action == "svcloc":
        reply = {"retry": "0", "datetime": dt, "returncd": "007",
                 "statusdata": "Y", "servicetoken": "NDS/SVCLOC/TOKEN",
                 "svchost": "n/a"}
    else:
        reply = {"retry": "0", "datetime": dt, "returncd": "001",
                 "locator": "gamespy.com", "challenge": "12345678",
                 "token": DUMMY_TOKEN}
    payload = ("&".join(f"{k}={_dwc(v)}" for k, v in reply.items())).encode() + b"\x00"
    return "text/plain", payload, "nas-" + (action or "auth")

def mock_response(path, body):
    method, params = _method(body)
    low_path = path.lower()
    if "createtoken" in method:
        return "text/xml", _xml("auth_createToken_response",
                                f"<token>{DUMMY_TOKEN}</token>"), "auth.createToken"
    if "auth.login" in method or method.endswith(".login"):
        return "text/xml", _xml(
            "auth_login_response",
            f"<session_key>{DUMMY_SESSION}</session_key>"
            "<uid>100000000000001</uid><expires>0</expires>"
            "<secret>dummy-secret</secret>"), "auth.Login"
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
        return nas_response(params)
    return "text/xml", _xml("response", "<ok>1</ok>"), method or "generic"
