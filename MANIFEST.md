# MANIFEST — verificatie

Builders reproduceren exact (eigen dump vereist, geen Nintendo-bestanden
in deze repo):

- usrcheat abc-url: 744 B, sha256 77abca0e6d5831940ca41836c0edc8d1fdf6e779c954ac1bd7d171959319b435
- usrcheat abc: 520 B, sha256 38b990d0265f364091a2c23e5628d1222c2fecfabacc3de4922c0af1cbf64049
- patched ROM v2: 4471808 B, sha256 a139fdd4e7acc6610dea56e3d4bb32751b9eb62cc0e8f6e0dd11619434e76c18
- baseline allowlist HNIP: d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b

Tests: py_compile alle scripts OK; tests/test_server.py + tests/test_tls.py
OK (14 tests: DNS, redact, mocks, NAS DWC, container-formaat 519/565,
login-filter %2E + 401 + approved inbox, RC4 vector); setup.py --dry-run OK;
sh -n wrappers OK; blz_opt.c compile OK; secret-scan schoon (geen
private IP, dummy-login, session, token of persoonlijk adres);
geen .nds/.bin/.app/.dat/.jpg/.key/.pem in repo.

## Bestanden (sha256, MANIFEST.md zelf uitgesloten)

```
fc54ae7441283a1a92bff51c10351ea407131c74859b88f060470be33037d7f6  ./.gitignore
48f2ac119b179e69322be74a11447951fb88c20c517ef9a3f379c29a32f3a9e2  ./ANDROID-HOSTING.md
02ad38c07f7e950fa7ce59b37ad2efdf46277f9fa52b022cad7d8eedae840e08  ./BUILD.md
fb42ceb8d88361ca5507f55ac1bcba6bef7aa4f6d2d0a1b8d9b00ca0b3ab6f42  ./LICENSE
4ecc3b48662a08413d211e77d390db8470ab9c4b057e56d1cd8c8bf6a16efcc2  ./PATCHES.md
a04203b9ee4f393a5a43b974278028b14826ff97e68414c609885fd5fbc8b1f6  ./README-client.md
6065dac085170e585297932a94b1b36848c044e9bcfd66ee4650cbbd77c798d0  ./README.md
e92c79ff027097143939a84376858cd89b2b36acb910ed05adab9340096469c0  ./SELF-HOSTING.md
b338cd80557270d16c97d5bf7f3091997ed600034241f9b50007ed041e4a537e  ./SETUP.md
a1923688c1b7b612b0e344187c58a917069e8ca305e4fc567c6898ab778e5f38  ./make-cert.py
273639d248a63d24af7d2b29b8acc29f28b7c7493e13244cf7105d4662d412cb  ./scripts/.env.example
76b0511cbdf589313ad0070c7161db2b26fbe4627347f90e55e2f614623fa934  ./scripts/blz_opt.c
b9383dc74900a72091043a744a1cf489ee29032a273f0b4419d51004116b2abb  ./scripts/home-proxy-tunnel.sh
0cb83e2b5c7d90c55bc724057c6b29df31f10979f76486021efe223430a52e31  ./scripts/instagram_backend.py
0868850b3d8397404bab5d47c59414685433d5250958f2d3090f9ce7a4efd6f6  ./scripts/make_containers.py
7fe9e785be93ceed91421ee409864032710c530864c240c052fd809609fa8b2f  ./scripts/make_patched_rom.py
4b8ca9f1df39211efe939b7284b1f008ec3ed21c568cce27085f4a5a47282dad  ./scripts/make_usrcheat.py
1bc6481536f75649f9035aa10aabb521bd22749d83eebd14b94872a45d32a9d3  ./scripts/requirements.txt
6b040192cc0ab44cb06a05f298730616af0598adc62dcd65c585b2b50212d3ba  ./scripts/setup.py
f8e1a25ef00b4253e06f136231ff7fd8991739ea78525457905e555d2ce18d8b  ./scripts/setup.sh
9c33ccd25c2d5ea0c76ba609dbbe66fd67d6f51431548dcfd847b3b5e300c726  ./server.py
e511753d34bbe18a6dc9098a57eaab152337d7c9e5fa51038f1515db93a1f55e  ./server_mocks.py
94b1ecca62a04b6d304835b53891e4ce78a3838202acc6db8f51be7a59116215  ./server_tls.py
ba0a0476bb6e0a662f7cf8c7996ba6bdf3396854b52e02b9afa7cd541efaa30f  ./ssl3_rc4.py
47fe15f6e244c60203a8e3299618ff6f39e591dd4ca9c737b4e4fe3ec3edb6cb  ./systemd/dsi-instagram-backend.service
2f1e781d8e2552ea6b01878bf906ae56d16c2efd67d878fa3fd38bf97dad9553  ./systemd/dsi-server-tls.service
40f922c98c1dd5778ac3ac708d7fd0fa050cf262d1c06c1388fb933dff1befc3  ./systemd/dsi-server.service
4116d38ffc4f619ed8a8805de4f6576938a2e26fcc887ea6aa2cd0e4be099667  ./systemd/home-proxy-tunnel.service
9b09048c5274343969844a69f0488c6bc1ad838843078f786ea7becdfda64ab9  ./tests/test_server.py
0ba56b3570be3084289692793d452d5cab2975aceb55c0bbd9703be3ffddbb0c  ./tests/test_tls.py
```
