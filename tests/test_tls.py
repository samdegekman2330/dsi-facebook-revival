import base64, hashlib, os, struct, sys, tempfile
sys.path.insert(0, ".")
sys.path.insert(0, "scripts")
import server
from server_mocks import mock_response, nas_response, _dwc, _undwc
from make_containers import container, parse_container


def test_container_roundtrip_proven_sizes():
    key = container([b"k" * 511])
    cert = container([b"c" * 557])
    assert len(key) == 519 and len(cert) == 565
    assert parse_container(key) == [b"k" * 511]
    assert struct.unpack_from("<I", cert, 0)[0] == 1


def test_container_rejects_bad_count():
    for bad in (b"", struct.pack("<I", 0), struct.pack("<I", 9) + b"x" * 16):
        try:
            parse_container(bad)
            raise AssertionError("should have raised")
        except ValueError:
            pass


def test_nas_acctcreate_dwc_shape():
    body = ("action=" + _dwc("acctcreate") + "&userid=" + _dwc("12345")).encode()
    ctype, payload, label = mock_response("/ac", body)
    assert label == "nas-acctcreate" and payload.endswith(b"\x00")
    fields = dict(p.split("=", 1) for p in payload[:-1].decode().split("&"))
    assert _undwc(fields["returncd"]) == "002"
    assert _undwc(fields["userid"]) == "12345"


def test_nas_svcloc_and_login():
    for action, code in (("svcloc", "007"), ("login", "001")):
        ctype, payload, label = nas_response({"action": _dwc(action)})
        fields = dict(p.split("=", 1) for p in payload[:-1].decode().split("&"))
        assert _undwc(fields["returncd"]) == code


def test_respond_login_upload_and_containers():
    import server_tls
    digest = hashlib.sha256(b"dummy-pass").hexdigest()
    os.environ["DSI_ALLOWED_EMAIL"] = "dummy@example.invalid"
    os.environ["DSI_ALLOWED_PASSWORD_SHA256"] = digest
    with tempfile.TemporaryDirectory() as td:
        kb = os.path.join(td, "key.bin"); open(kb, "wb").write(container([b"k" * 511]))
        cb = os.path.join(td, "cert.bin"); open(cb, "wb").write(container([b"c" * 557]))

        class Args: pass
        a = Args(); a.bind = "127.0.0.1"; a.port = 443
        a.cert = a.key = "unused"; a.key_bin = kb; a.cert_bin = cb
        a.inbox_dir = os.path.join(td, "inbox"); a.capture_dir = None
        cfg = server_tls.Config(a)
        head = b"GET /fb_files/key.bin HTTP/1.1\r\nHost: x\r\n"
        _p, _ct, payload, label, _s = server_tls.respond(cfg, head, b"")
        assert label == "key.bin" and len(payload) == 519
        # wrong login (%2E form, as the DSi sends) -> 401 XML
        bad = b"method=facebook%2Eauth%2ELogin&email=dummy@example.invalid&password=wrong"
        _p, _ct, payload, label, _s = server_tls.respond(cfg, b"POST /restserver.php HTTP/1.1", bad)
        assert label == "auth.Login-rejected" and b"<error_code>401</error_code>" in payload
        # upload without approved login -> rejected, nothing in inbox
        server._approved_until = 0
        up = b"method=facebook%2Ephotos%2Eupload&x=" + b"\xff\xd8\xff" + b"y" * 8 + b"\xff\xd9"
        _p, _ct, payload, label, _s = server_tls.respond(cfg, b"POST /restserver.php HTTP/1.1", up)
        assert label == "upload-rejected"
        # good login, then upload -> approved inbox jpg + sidecar
        good = b"method=facebook%2Eauth%2ELogin&email=dummy@example.invalid&password=dummy-pass"
        _p, _ct, _payload, label, _s = server_tls.respond(cfg, b"POST /restserver.php HTTP/1.1", good)
        assert label == "auth.Login"
        _p, _ct, _payload, label, _s = server_tls.respond(cfg, b"POST /restserver.php HTTP/1.1", up)
        assert label == "photos.upload"
        files = os.listdir(a.inbox_dir)
        assert any(f.endswith(".jpg") for f in files)
        assert any(f.endswith(".approved.json") for f in files)
    del os.environ["DSI_ALLOWED_EMAIL"], os.environ["DSI_ALLOWED_PASSWORD_SHA256"]


def test_rc4_known_vector():
    from ssl3_rc4 import rc4
    # RFC 6229: key 0102030405, first keystream bytes b2 39 63 05 f0
    assert rc4(bytes([1, 2, 3, 4, 5]))(b"\x00" * 5) == bytes.fromhex("b2396305f0")
