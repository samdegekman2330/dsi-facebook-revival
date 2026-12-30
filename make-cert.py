#!/usr/bin/env python3
"""Sign a DSi-trusted server certificate using YOUR OWN Wii client cert/key.

Extract nwc.crt / nwc.key from your own Wii NAND dump first (e.g. with
WiiCertDump). This project ships no Nintendo keys and downloads none.
Validity starts in 2009: many DSi clocks are set years in the past, and
a certificate that is not yet valid on the console clock is rejected.
"""
import subprocess, sys, os, tempfile
if len(sys.argv) != 3:
    sys.exit("usage: make-cert.py path/to/nwc.crt path/to/nwc.key")
ca, cakey = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.makedirs("certs", exist_ok=True)
def run(*a): subprocess.run(a, check=True)
run("openssl","genrsa","-out","certs/server.key","1024")
run("openssl","req","-new","-key","certs/server.key","-out","certs/server.csr",
    "-subj","/CN=fb.t.app.nintendowifi.net")
with tempfile.TemporaryDirectory() as td:
    open(td+"/db.txt","w").close()
    open(td+"/serial.txt","w").write("1000\n")
    cfg = f"""[ca]
default_ca=CA_default
[CA_default]
database={td}/db.txt
serial={td}/serial.txt
new_certs_dir={td}
private_key={cakey}
certificate={ca}
default_md=sha1
policy=policy_any
copy_extensions=none
[policy_any]
commonName=supplied
[ext]
basicConstraints=CA:FALSE
"""
    open(td+"/ca.cnf","w").write(cfg)
    run("openssl","ca","-batch","-config",td+"/ca.cnf","-in","certs/server.csr",
        "-out","certs/server.crt","-startdate","20090101000000Z",
        "-enddate","20350101000000Z","-extfile",td+"/ca.cnf","-extensions","ext")
with open("certs/server.chain.crt","wb") as out:
    out.write(open("certs/server.crt","rb").read())
    out.write(open(ca,"rb").read())
print("certs/server.chain.crt + certs/server.key ready")
