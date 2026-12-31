import struct, sys
sys.path.insert(0, ".")
import hashlib, os, tempfile
from server import check_login, dns_response, maybe_inbox, mock_response, redact

def query(name):
    q = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"
    return struct.pack(">HHHHHH", 0x1234, 0x0100, 1, 0, 0, 0) + q + struct.pack(">HH", 1, 1)

def test_dns():
    resp, qname, qtype = dns_response(query("api.facebook.com"), "192.0.2.1")
    assert qname == "api.facebook.com" and qtype == 1
    assert resp[-4:] == bytes([192, 0, 2, 1])

def test_redact():
    assert "hunter2" not in redact("email=a@b.c&password=hunter2&x=1")

def test_mock_create_token():
    ctype, payload, label = mock_response(
        "/restserver.php", b"method=facebook.auth.createToken&api_key=x")
    assert label == "auth.createToken" and b"<token>dummy-" in payload

def test_mock_login():
    ctype, payload, label = mock_response(
        "/restserver.php",
        b"method=facebook.auth.Login&email=dummy@example.invalid&password=dummy")
    assert label == "auth.Login" and b"<session_key>dummy-" in payload
    assert b"password" not in payload

def test_mock_photos_upload():
    ctype, payload, label = mock_response(
        "/restserver.php", b"method=facebook.photos.upload&caption=test")
    assert label == "photos.upload" and b"<pid>" in payload

def test_mock_nas_auth():
    # DWC form: base64 values with '*' padding, NUL-terminated.
    import base64
    dwc = lambda v: base64.b64encode(v.encode()).decode().replace("=", "*")
    body = f"action={dwc('login')}&userid={dwc('12345')}".encode()
    ctype, payload, label = mock_response("/ac", body)
    assert label == "nas-login" and payload.endswith(b"\x00")
    fields = dict(x.split("=", 1) for x in payload[:-1].decode().split("&"))
    assert base64.b64decode(fields["returncd"].replace("*", "=")) == b"001"

def test_mock_unknown_is_generic_ok():
    ctype, payload, label = mock_response("/whatever", b"method=facebook.users.getInfo")
    assert b"<ok>1</ok>" in payload

def test_login_filter_and_inbox():
    digest = hashlib.sha256(b"dummy-pass").hexdigest()
    body = b"method=facebook%2Eauth%2ELogin&email=Dummy@Example.invalid&password=dummy-pass"
    assert check_login(body, "dummy@example.invalid", digest)
    assert not check_login(body.replace(b"dummy-pass", b"wrong"),
                           "dummy@example.invalid", digest)
    # approved window from the good login above is still open
    assert check_login(body, "dummy@example.invalid", digest)
    jpeg = b"\xff\xd8\xff\xe0" + b"x" * 32 + b"\xff\xd9"
    with tempfile.TemporaryDirectory() as td:
        path = maybe_inbox(b"multipart " + jpeg + b" end", td)
        assert path and open(path, "rb").read() == jpeg
        assert os.path.exists(path[:-4] + ".approved.json")
