import struct, sys
sys.path.insert(0, ".")
from server import dns_response, redact

def query(name):
    q = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"
    return struct.pack(">HHHHHH", 0x1234, 0x0100, 1, 0, 0, 0) + q + struct.pack(">HH", 1, 1)

def test_dns():
    resp, qname, qtype = dns_response(query("api.facebook.com"), "192.0.2.1")
    assert qname == "api.facebook.com" and qtype == 1
    assert resp[-4:] == bytes([192, 0, 2, 1])

def test_redact():
    assert "hunter2" not in redact("email=a@b.c&password=hunter2&x=1")
