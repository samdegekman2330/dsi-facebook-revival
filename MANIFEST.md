# MANIFEST — verificatie

Gebouwd en getest lokaal, niet gepusht. Builders reproduceren exact:

- usrcheat abc-url: 744 B, sha256 77abca0e6d5831940ca41836c0edc8d1fdf6e779c954ac1bd7d171959319b435
- usrcheat abc: 520 B, sha256 38b990d0265f364091a2c23e5628d1222c2fecfabacc3de4922c0af1cbf64049
- patched ROM v2: 4471808 B, sha256 a139fdd4e7acc6610dea56e3d4bb32751b9eb62cc0e8f6e0dd11619434e76c18
- baseline allowlist: d8e35d027ad0493c2c3fc9a9b5ca254240e14bbb3f8de4ffc690d35dc001257b

Tests: py_compile alle scripts OK; setup.py --help/--dry-run OK;
sh -n wrappers OK; blz_opt.c compile OK; secret-scan geen hits
(alleen generieke getpass-regels in backend); geen .nds/.bin/.app/.dat/.jpg in pakket.

## Bestanden (sha256, MANIFEST.md zelf uitgesloten)

```
ef25d3bef694f71cf311791618005376c65b04442ec440e32fe61ba77cfe722f  ./.gitignore
105ae60d4219e555489873e2f55aefaf7a6d02481cf389f34078156780f4c290  ./ANDROID-HOSTING.md
6eece249c2e810362d5b371c284b092e7b7c62247895c01309cb0f16687b9e72  ./BUILD.md
4ecc3b48662a08413d211e77d390db8470ab9c4b057e56d1cd8c8bf6a16efcc2  ./PATCHES.md
a04203b9ee4f393a5a43b974278028b14826ff97e68414c609885fd5fbc8b1f6  ./README-client.md
dadf30c1e19bff70487a9300167490223dad798b928a58f8f49c360f72206a19  ./README.md
705d789f4fb2304f8ea2ab9df424b851eae8073647101ae9e7dcd0d621714183  ./SELF-HOSTING.md
e30fcbb8e5acb8ba943bba9da22f91cb2f6a46c5d820a2cc04e0ec3615986b4f  ./scripts/.env.example
76b0511cbdf589313ad0070c7161db2b26fbe4627347f90e55e2f614623fa934  ./scripts/blz_opt.c
b9383dc74900a72091043a744a1cf489ee29032a273f0b4419d51004116b2abb  ./scripts/home-proxy-tunnel.sh
0cb83e2b5c7d90c55bc724057c6b29df31f10979f76486021efe223430a52e31  ./scripts/instagram_backend.py
7fe9e785be93ceed91421ee409864032710c530864c240c052fd809609fa8b2f  ./scripts/make_patched_rom.py
4b8ca9f1df39211efe939b7284b1f008ec3ed21c568cce27085f4a5a47282dad  ./scripts/make_usrcheat.py
d24bce578d9d41248dc73a5696833f45024e2468be820ce32ff94e46cf01b646  ./scripts/requirements.txt
0d9db53b8f2bb34a580e1b390aaf479d2f0444b87356ac7e4615eaef2835a2f3  ./scripts/setup.py
f8e1a25ef00b4253e06f136231ff7fd8991739ea78525457905e555d2ce18d8b  ./scripts/setup.sh
47fe15f6e244c60203a8e3299618ff6f39e591dd4ca9c737b4e4fe3ec3edb6cb  ./systemd/dsi-instagram-backend.service
4116d38ffc4f619ed8a8805de4f6576938a2e26fcc887ea6aa2cd0e4be099667  ./systemd/home-proxy-tunnel.service
```
