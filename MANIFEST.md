# MANIFEST — verificatie

Builders reproduceren exact (eigen dump vereist, geen Nintendo-bestanden
in deze repo):

- usrcheat abc-url: 744 B, sha256 77abca0e6d5831940ca41836c0edc8d1fdf6e779c954ac1bd7d171959319b435
- usrcheat abc: 520 B, sha256 38b990d0265f364091a2c23e5628d1222c2fecfabacc3de4922c0af1cbf64049
- patched ROM v2: 4471808 B, sha256 a139fdd4e7acc6610dea56e3d4bb32751b9eb62cc0e8f6e0dd11619434e76c18
- baseline allowlist HNIP: d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b

Tests: py_compile alle scripts OK; tests/test_server.py OK (DNS,
redact, mocks, login-filter + approved inbox); setup.py --dry-run OK;
sh -n wrappers OK; blz_opt.c compile OK; secret-scan schoon (geen
private IP, dummy-login, session, token of persoonlijk adres);
geen .nds/.bin/.app/.dat/.jpg/.key/.pem in repo.

## Bestanden (sha256, MANIFEST.md zelf uitgesloten)

```
fc54ae7441283a1a92bff51c10351ea407131c74859b88f060470be33037d7f6  ./.gitignore
b7519d1eb5b933d58e84d76f97ee3b2963eeae0c6dbc5282c27ab0d6940a2eaf  ./ANDROID-HOSTING.md
02ad38c07f7e950fa7ce59b37ad2efdf46277f9fa52b022cad7d8eedae840e08  ./BUILD.md
fb42ceb8d88361ca5507f55ac1bcba6bef7aa4f6d2d0a1b8d9b00ca0b3ab6f42  ./LICENSE
4ecc3b48662a08413d211e77d390db8470ab9c4b057e56d1cd8c8bf6a16efcc2  ./PATCHES.md
a04203b9ee4f393a5a43b974278028b14826ff97e68414c609885fd5fbc8b1f6  ./README-client.md
72fd7e5cfd41c1808f9b7ee0d75e96bc14ac5c8f2c5e699173c0d5854708618d  ./README.md
92b8e276eebf938bcb01bb6b76f04864a7576b1e6fcc8ec5d7467c1ff7f6b795  ./SELF-HOSTING.md
a414dc70abccff45c27871b8d699d9c0ba295afa02304b9028916d0d642379c4  ./SETUP.md
a1923688c1b7b612b0e344187c58a917069e8ca305e4fc567c6898ab778e5f38  ./make-cert.py
00e4ed429a183ec4e2efcdd007fcd2c168600edbf317b1eef95093fb4cf33504  ./scripts/.env.example
76b0511cbdf589313ad0070c7161db2b26fbe4627347f90e55e2f614623fa934  ./scripts/blz_opt.c
b9383dc74900a72091043a744a1cf489ee29032a273f0b4419d51004116b2abb  ./scripts/home-proxy-tunnel.sh
0cb83e2b5c7d90c55bc724057c6b29df31f10979f76486021efe223430a52e31  ./scripts/instagram_backend.py
7fe9e785be93ceed91421ee409864032710c530864c240c052fd809609fa8b2f  ./scripts/make_patched_rom.py
4b8ca9f1df39211efe939b7284b1f008ec3ed21c568cce27085f4a5a47282dad  ./scripts/make_usrcheat.py
d24bce578d9d41248dc73a5696833f45024e2468be820ce32ff94e46cf01b646  ./scripts/requirements.txt
0d9db53b8f2bb34a580e1b390aaf479d2f0444b87356ac7e4615eaef2835a2f3  ./scripts/setup.py
f8e1a25ef00b4253e06f136231ff7fd8991739ea78525457905e555d2ce18d8b  ./scripts/setup.sh
df07e335aca8da5a5d2e43f6a01c65ec9b1bec02feb11b2d203fc0c5b25ce3fb  ./server.py
47fe15f6e244c60203a8e3299618ff6f39e591dd4ca9c737b4e4fe3ec3edb6cb  ./systemd/dsi-instagram-backend.service
4116d38ffc4f619ed8a8805de4f6576938a2e26fcc887ea6aa2cd0e4be099667  ./systemd/home-proxy-tunnel.service
1ef8fa93c132f1537803ea94e05ae1e9175ea3af45669b515fbde1b5d7c2956c  ./tests/test_server.py
```
