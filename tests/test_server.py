import struct, sys
sys.path.insert(0, ".")
from server import dns_response, mock_response, redact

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
    ctype, payload, label = mock_response("/ac", b"action=login&userid=dummy")
    assert label == "nas-auth" and payload.startswith(b"returncd=001")

def test_mock_unknown_is_generic_ok():
    ctype, payload, label = mock_response("/whatever", b"method=facebook.users.getInfo")
    assert b"<ok>1</ok>" in payload
