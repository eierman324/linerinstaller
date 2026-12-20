# Liner Installer

On-device installation of the Liner IPA: web app + a-Shell + WireGuard loopback.

## Status: mini test

- `index.html`: start page (GitHub Pages): install the profile, start `ping.py` in a-Shell via URL scheme, then open the Home Screen app.
- `linerinstaller.mobileconfig`: one profile with the web clip (`http://127.0.0.1:8920/`, full screen) and the WireGuard loopback tunnel ("Liner Loopback").
- `ping.py`: runs in a-Shell and serves the web app itself at `http://127.0.0.1:8920/` (an HTTPS page may not fetch `127.0.0.1`, and a web app opens other origins in an overlay with a top bar). A service worker keeps the page, so the app still opens while a-Shell is not running and offers to start it. Also `/ping` and `/vpn` (is lockdownd reachable at `10.7.0.1:62078`). Keeps a-Shell awake with silent audio (from `liner_ipa/installer/siboot/awake.py`).

## IPA

No IPA is linked here on purpose. Until one is published, you upload your own IPA in the installer.
