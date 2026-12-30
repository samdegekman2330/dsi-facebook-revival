#!/usr/bin/env python3
"""Sign a DSi-trusted server certificate using YOUR OWN Wii client cert/key.

Extract nwc.crt / nwc.key from your own Wii NAND dump first (e.g. with
WiiCertDump). This project ships no Nintendo keys and downloads none.
"""
import subprocess, sys, os
if len(sys.argv) != 3:
    sys.exit("usage: make-cert.py path/to/nwc.crt path/to/nwc.key")
ca, cakey = sys.argv[1], sys.argv[2]
os.makedirs("certs", exist_ok=True)
def run(*a): subprocess.run(a, check=True)
run("openssl","genrsa","-out","certs/server.key","1024")
run("openssl","req","-new","-key","certs/server.key","-out","certs/server.csr",
    "-subj","/CN=fb.t.app.nintendowifi.net")
run("openssl","x509","-req","-in","certs/server.csr","-CA",ca,"-CAkey",cakey,
    "-CAcreateserial","-out","certs/server.crt","-days","3650","-sha1")
with open("certs/server.chain.crt","wb") as out:
    out.write(open("certs/server.crt","rb").read())
    out.write(open(ca,"rb").read())
print("certs/server.chain.crt + certs/server.key ready")
