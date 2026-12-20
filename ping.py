"""Mini test: serves the installer web app itself at http://127.0.0.1:8920/
(an HTTPS page may not fetch 127.0.0.1: mixed content), with /ping and /vpn,
and answers the WireGuard loopback tunnel (wireguard.py). Keeps a-Shell awake
with silent audio (awake.py). The other files come from the same place as this
one: next to it when run from a file, else from SOURCE.
Run in a-Shell: python ping.py"""

import http.server
import json
import os
import socket
import types
import urllib.parse
import urllib.request

PORT = 8920
# Where a-Shell gets this file when the page starts it again.
SOURCE = "https://eierman324.github.io/linerinstaller/ping.py"
# Opens webapp://127.0.0.1:8920/ (only Shortcuts can open a Home Screen web app).
SHORTCUT = "Open Liner Installer"
BASE = SOURCE.rsplit("/", 1)[0] + "/"


def load(name):
    """A module from a file next to this one, or downloaded from BASE."""
    here = globals().get("__file__")
    path = here and os.path.join(os.path.dirname(os.path.abspath(here)), name)
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            code = f.read()
    else:
        code = urllib.request.urlopen(BASE + name, timeout=30).read().decode("utf-8")
    module = types.ModuleType(name[:-3])
    exec(compile(code, name, "exec"), module.__dict__)
    return module


awake = load("awake.py")
wireguard = load("wireguard.py")

START = "python -c \"import urllib.request as u;exec(u.urlopen('%s').read())\"" % SOURCE

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="apple-mobile-web-app-capable" content="yes">
<title>Liner Installer</title>
<style>
 body { font: 17px -apple-system, system-ui, sans-serif; margin: 24px; max-width: 560px; }
 .box { padding: 14px; border-radius: 10px; background: #eee; margin: 12px 0; }
 .ok { background: #d8f5d8; } .bad { background: #fbe0e0; }
 button { font: inherit; padding: 12px 16px; margin: 6px 0; width: 100%; border-radius: 10px; border: 1px solid #888; background: #f2f2f2; }
 [hidden] { display: none; }
</style></head><body>
<h1>Liner Installer</h1>
<div id="offline" hidden>
  <div class="box bad">a-Shell is not running.</div>
  <button onclick="start('ashellmini://')">Start in a-Shell mini</button>
  <button onclick="start('ashellplus://')">Start in a-Shell</button>
  <p>a-Shell brings you back here through the “Open Liner Installer” shortcut (or tap <b>◀</b> in the top-left corner).</p>
</div>
<div id="online" hidden>
  <div class="box ok">a-Shell is running.</div>
  <div id="vpn" class="box">Loopback VPN …</div>
  <button onclick="check()">Check again</button>
</div>
<div id="sw" class="box">Offline cache …</div>
<script>
const START = __START__;
function start(scheme) { location.href = scheme + encodeURIComponent(START); }

async function check() {
  let up = false;
  try { up = (await (await fetch('/ping', {cache: 'no-store'})).text()) === 'pong'; } catch (e) {}
  document.getElementById('offline').hidden = up;
  document.getElementById('online').hidden = !up;
  if (!up) return;
  const vpn = document.getElementById('vpn');
  try {
    const r = await (await fetch('/vpn', {cache: 'no-store'})).json(), on = r.on, wg = r.wireguard;
    const detail = !wg ? 'reflector not running' : !wg.bound ? 'reflector: ' + (wg.error || 'not bound')
      : wg.seen === null ? 'no packet from WireGuard yet' : 'last WireGuard packet ' + Math.round(wg.seen) + ' s ago';
    vpn.textContent = on ? 'Loopback VPN on (10.7.0.1:62078 reachable)' : 'Loopback VPN off: turn on “Liner Loopback” in WireGuard (' + detail + ')';
    vpn.className = 'box ' + (on ? 'ok' : 'bad');
  } catch (e) { vpn.textContent = 'VPN check: ' + e.message; vpn.className = 'box bad'; }
}

// The service worker keeps this page, so it still opens while a-Shell is not running.
const sw = document.getElementById('sw');
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js')
    .then(() => navigator.serviceWorker.ready)
    .then(() => { sw.textContent = 'Offline cache ready'; sw.className = 'box ok'; })
    .catch(e => { sw.textContent = 'Offline cache failed: ' + e.message; sw.className = 'box bad'; });
} else { sw.textContent = 'Offline cache not supported here'; sw.className = 'box bad'; }

check();
document.addEventListener('visibilitychange', () => { if (!document.hidden) check(); });
</script></body></html>
""".replace("__START__", json.dumps(START))

SW = """const CACHE = 'linerinstaller-1';
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.add('/'))); self.skipWaiting(); });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.mode !== 'navigate') return;
  // Network first (a fresh page while a-Shell runs), the kept page when it does not.
  e.respondWith(fetch(e.request).then(r => {
    if (new URL(e.request.url).pathname === '/' && r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put('/', copy)); }
    return r;
  }).catch(() => caches.match('/')));
});
"""


def vpn_on():
    """lockdownd over the loopback: only works if 10.7.0.1 leads back to this iPhone."""
    try:
        socket.create_connection(("10.7.0.1", 62078), timeout=1).close()
        return True
    except OSError:
        return False


class Ping(http.server.BaseHTTPRequestHandler):
    def _send(self, code, kind, body):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self._send(200, "text/html; charset=utf-8", PAGE.encode())
        elif path == "/sw.js":
            self._send(200, "text/javascript", SW.encode())
        elif path == "/ping":
            self._send(200, "text/plain", b"pong")
        elif path == "/vpn":
            self._send(200, "application/json", json.dumps({"on": vpn_on(), "wireguard": wireguard.status()}).encode())
        else:
            self._send(404, "text/plain", b"not found")


def running():
    try:
        socket.create_connection(("127.0.0.1", PORT), timeout=1).close()
        return True
    except OSError:
        return False


if __name__ == "__main__":
    if running():
        print("linerinstaller: already running on http://127.0.0.1:%d/" % PORT)
    else:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Ping)
        release = awake.hold()
        wireguard.start()
        print("linerinstaller: http://127.0.0.1:%d/ (Ctrl-C to stop)" % PORT)
        print('Opening the web app through the "%s" shortcut ...' % SHORTCUT)
        os.system("openurl 'shortcuts://run-shortcut?name=%s'" % urllib.parse.quote(SHORTCUT))
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            release()
