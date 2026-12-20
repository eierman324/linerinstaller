# Liner Installer

On-device installation of the Liner IPA: web app + a-Shell + WireGuard loopback.

## Status: mini test

- `index.html`: start page (GitHub Pages). Offers the profile, starts `ping.py` in a-Shell via URL scheme, then jumps to `http://127.0.0.1:8920/`. An HTTPS page may not fetch `127.0.0.1` (mixed content), so the installer UI is served by a-Shell itself.
- `ping.py`: small HTTP server in a-Shell: the page at `/`, `/ping`, and `/vpn` (is lockdownd reachable at `10.7.0.1:62078`). Keeps a-Shell awake with silent audio (from `liner_ipa/installer/siboot/awake.py`).
- `linerinstaller.mobileconfig`: one profile with the web clip and the WireGuard loopback tunnel ("Liner Loopback").

## IPA

No IPA is linked here on purpose. Until one is published, you upload your own IPA in the installer.
