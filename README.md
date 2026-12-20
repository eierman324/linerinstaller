# Liner Installer

On-Device-Installation der Liner-IPA: Web-App + a-Shell + WireGuard-Loopback.

## Stand: Mini-Test

Prüft, ob eine HTTPS-Seite einen Server in a-Shell unter `http://127.0.0.1:8920` erreicht.

- `index.html`: Testseite, startet `ping.py` in a-Shell per URL-Scheme und fragt `/ping` ab.
- `ping.py`: kleiner HTTP-Server, hält a-Shell mit stummem Audio wach (aus `liner_ipa/installer/siboot/awake.py`).

## IPA

Hier ist bewusst keine IPA verlinkt. Solange keine veröffentlicht ist, lädt man im Installer seine eigene IPA hoch.
