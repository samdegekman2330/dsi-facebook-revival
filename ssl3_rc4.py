#!/usr/bin/env python3
"""Pure-Python SSL3/RC4 terminator for Nintendo NAS-auth.

The DSi NAS client speaks SSL3 with RC4-SHA (cipher 0x0005) or
RC4-MD5 (0x0004). Modern OpenSSL refuses both, so this implements
just enough SSL3 server side: ClientHello, ServerHello, Certificate,
ServerHelloDone, RSA ClientKeyExchange, ChangeCipherSpec, Finished,
then one HTTP request/response in application data.

Used by server_tls.py; not a general TLS library. Requires the
`cryptography` package for RSA decryption of the premaster secret.
You supply your own certificate/key (see make-cert.py /
scripts/make_containers.py); none are shipped in this repo.
"""
import socket, os, hashlib, struct, re, json, time

def rc4(key):
    S=list(range(256)); j=0
    for i in range(256):
        j=(j+S[i]+key[i%len(key)])&255; S[i],S[j]=S[j],S[i]
    i=j=0
    def crypt(data):
        nonlocal i,j
        out=bytearray()
        for b in data:
            i=(i+1)&255; j=(j+S[i])&255; S[i],S[j]=S[j],S[i]
            out.append(b ^ S[(S[i]+S[j])&255])
        return bytes(out)
    return crypt

def recvn(c,n):
    d=b''
    while len(d)<n:
        x=c.recv(n-len(d))
        if not x: raise EOFError('eof')
        d+=x
    return d

def record(c):
    h=recvn(c,5); typ,ver,ln=struct.unpack('>BHH',h)
    return typ,ver,recvn(c,ln)

def send_record(c,typ,payload):
    c.sendall(struct.pack('>BHH',typ,0x0300,len(payload))+payload)

def hs(typ,body):
    return bytes([typ])+len(body).to_bytes(3,'big')+body

def prf_ssl3(secret,label,seed,n):
    out=b''; i=0
    while len(out)<n:
        lab=bytes([65+i])*(i+1)
        out+=hashlib.md5(secret+hashlib.sha1(lab+secret+seed).digest()).digest(); i+=1
    return out[:n]

def finished_verify(master,msgs,sender):
    pad1=b'\x36'*48; pad2=b'\x5c'*48
    md5=hashlib.md5(master+pad2+hashlib.md5(msgs+sender+master+pad1).digest()).digest()
    pad1=b'\x36'*40; pad2=b'\x5c'*40
    sha=hashlib.sha1(master+pad2+hashlib.sha1(msgs+sender+master+pad1).digest()).digest()
    return md5+sha

class Cipher:
    def __init__(self,mac_secret,key,hashname):
        self.mac=mac_secret; self.crypt=rc4(key); self.h=hashname; self.seq=0
    def mac_calc(self,typ,frag):
        if self.h=='sha1': pad1=b'\x36'*40; pad2=b'\x5c'*40; H=hashlib.sha1
        else: pad1=b'\x36'*48; pad2=b'\x5c'*48; H=hashlib.md5
        inner=H(self.mac+pad1+struct.pack('>Q',self.seq)+bytes([typ])+struct.pack('>H',len(frag))+frag).digest()
        return H(self.mac+pad2+inner).digest()
    def encrypt(self,typ,frag):
        m=self.mac_calc(typ,frag); self.seq+=1
        return self.crypt(frag+m)
    def decrypt(self,typ,data):
        plain=self.crypt(data)
        mlen=20 if self.h=='sha1' else 16
        frag,mac=plain[:-mlen],plain[-mlen:]
        exp=self.mac_calc(typ,frag); self.seq+=1
        if mac!=exp: print('SSL3 MAC mismatch',flush=True)
        return frag

def handle_ssl3(c,addr,respond,cert_path='certs/server.chain.crt',key_path='certs/server.key'):
    typ,ver,payload=record(c)
    if typ!=22 or payload[0]!=1: raise ValueError('not clienthello')
    msgs=payload
    body=payload[4:]
    cver=body[:2]; crandom=body[2:34]; sidlen=body[34]; off=35+sidlen
    clen=struct.unpack('>H',body[off:off+2])[0]; off+=2
    ciphers=[body[i:i+2] for i in range(off,off+clen,2)]
    print('SSL3 ClientHello ciphers',[x.hex() for x in ciphers],flush=True)
    cipher=b'\x00\x05' if b'\x00\x05' in ciphers else b'\x00\x04'
    hashname='sha1' if cipher==b'\x00\x05' else 'md5'
    maclen=20 if hashname=='sha1' else 16
    srandom=os.urandom(32)
    sh=hs(2,b'\x03\x00'+srandom+b'\x00'+cipher+b'\x00')
    pem=open(cert_path,'rb').read()
    ders=[]
    for m in re.finditer(rb'-----BEGIN CERTIFICATE-----([A-Za-z0-9+/=\s]+)-----END CERTIFICATE-----',pem):
        import base64; ders.append(base64.b64decode(m.group(1)))
    certbody=b''.join(len(d).to_bytes(3,'big')+d for d in ders)
    cert=hs(11,len(certbody).to_bytes(3,'big')+certbody)
    done=hs(14,b'')
    for m in (sh,cert,done):
        send_record(c,22,m); msgs+=m
    # ClientKeyExchange, maybe CCS in same flight
    premaster=None; client_cipher=None; server_cipher=None; master=None
    app=b''
    while True:
        typ,ver,payload=record(c)
        if typ==22 and premaster is None:
            # may contain one handshake
            if payload[0]!=16: raise ValueError('expected CKE got %d'%payload[0])
            msgs+=payload
            enc=payload[4:]
            # TLS-style length prefix tolerance
            if len(enc)>2 and struct.unpack('>H',enc[:2])[0]==len(enc)-2: enc=enc[2:]
            from cryptography.hazmat.primitives.asymmetric import padding
            from cryptography.hazmat.primitives.serialization import load_pem_private_key
            key=load_pem_private_key(open(key_path,'rb').read(),None)
            premaster=key.decrypt(enc,padding.PKCS1v15())
            print('SSL3 premaster len',len(premaster),flush=True)
            master=prf_ssl3(premaster,b'',crandom+srandom,48)
            kb=prf_ssl3(master,b'',srandom+crandom,2*maclen+32)
            cmac=kb[:maclen]; smac=kb[maclen:2*maclen]; ckey=kb[2*maclen:2*maclen+16]; skey=kb[2*maclen+16:2*maclen+32]
            client_cipher=Cipher(cmac,ckey,hashname); server_cipher=Cipher(smac,skey,hashname)
        elif typ==20:
            # encrypted Finished next
            typ2,ver2,payload2=record(c)
            if typ2!=22: raise ValueError('expected finished')
            plain=client_cipher.decrypt(22,payload2)
            print('SSL3 client finished len',len(plain),'type',plain[0] if plain else None,flush=True)
            exp=finished_verify(master,msgs,b'CLNT')
            got=plain[4:] if len(plain)>4 else b''
            print('SSL3 finished verify',got==exp,flush=True)
            msgs+=plain
            send_record(c,20,b'\x01')
            sfin=hs(20,finished_verify(master,msgs,b'SRVR'))
            send_record(c,22,server_cipher.encrypt(22,sfin))
            print('SSL3 OK cipher',cipher.hex(),flush=True)
            break
        else:
            raise ValueError('unexpected record %d'%typ)
    # application data
    data=b''
    c.settimeout(30)
    while b'\r\n\r\n' not in data and len(data)<65536:
        typ,ver,payload=record(c)
        if typ==23: data+=client_cipher.decrypt(23,payload)
        elif typ==21: break
    head,_,reqbody=data.partition(b'\r\n\r\n')
    m=re.search(rb'(?i)content-length:\s*(\d+)',head); clen=int(m.group(1)) if m else 0
    while len(reqbody)<clen and len(reqbody)<2000000:
        typ,ver,payload=record(c)
        if typ==23: reqbody+=client_cipher.decrypt(23,payload)
        else: break
    path,ctype,body,label,saved=respond(head,reqbody)
    resp=b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(body)).encode()+b'\r\nContent-Type: '+ctype+b'\r\nConnection: close\r\n\r\n'+body
    # fragment
    for i in range(0,len(resp),4096):
        send_record(c,23,server_cipher.encrypt(23,resp[i:i+4096]))
    print('SSL3 RESP',path,len(body),label,flush=True)
    c.close()
