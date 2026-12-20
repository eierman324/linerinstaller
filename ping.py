"""Mini test: serves the installer page itself at http://127.0.0.1:8920/
(an HTTPS page may not fetch 127.0.0.1: mixed content), with /ping and /vpn
(loopback to lockdownd at 10.7.0.1:62078). Keeps a-Shell awake with silent
audio (copied from liner_ipa/installer/siboot/awake.py).
Run in a-Shell: python ping.py"""


import ctypes
import threading

log = print


MIX_WITH_OTHERS = 1             # AVAudioSessionCategoryOptionMixWithOthers
NOTIFY_OTHERS = 1               # AVAudioSessionSetActiveOptionNotifyOthersOnDeactivation
LOOPS = 1                       # AVAudioPlayerNodeBufferLoops
ID = ctypes.c_void_p

_lock = threading.Lock()
_holders = 0
_done = None


class ObjC:
    """objc_msgSend with the types of each call, in an autorelease pool."""

    def __init__(self):
        self.lib = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
        ctypes.CDLL("/System/Library/Frameworks/AVFoundation.framework/AVFoundation")
        self.lib.objc_getClass.restype = ID
        self.lib.objc_getClass.argtypes = [ctypes.c_char_p]
        self.lib.sel_registerName.restype = ID
        self.lib.sel_registerName.argtypes = [ctypes.c_char_p]
        self.lib.objc_autoreleasePoolPush.restype = ID
        self.lib.objc_autoreleasePoolPop.argtypes = [ID]
        self.send = ctypes.cast(self.lib.objc_msgSend, ID).value

    def cls(self, name):
        c = self.lib.objc_getClass(name.encode())
        if not c:
            raise OSError("no class %s" % name)
        return c

    def call(self, restype, obj, selector, *args):
        """[obj selector…] with `args` as (ctype, value) pairs."""
        f = ctypes.CFUNCTYPE(restype, ID, ID, *(t for t, _ in args))(self.send)
        return f(obj, self.lib.sel_registerName(selector.encode()), *(v for _, v in args))

    def new(self, name):
        return self.call(ID, self.call(ID, self.cls(name), "alloc"), "init")

    def string(self, text):
        return self.call(ID, self.cls("NSString"), "stringWithUTF8String:", (ctypes.c_char_p, text.encode()))

    def pool(self):
        return self.lib.objc_autoreleasePoolPush()

    def drain(self, pool):
        self.lib.objc_autoreleasePoolPop(pool)


class Silence:
    """One AVAudioEngine playing silence; the session's category as it was
    before is set again at the end."""

    def __init__(self):
        o = self.o = ObjC()
        self.category = self.engine = self.player = None
        pool = o.pool()
        try:
            self.session = o.call(ID, o.cls("AVAudioSession"), "sharedInstance")
            self.category = o.call(ID, o.call(ID, self.session, "category"), "retain")
            self.options = o.call(ctypes.c_ulong, self.session, "categoryOptions")
            if not o.call(ctypes.c_bool, self.session, "setCategory:withOptions:error:",
                          (ID, o.string("AVAudioSessionCategoryPlayback")), (ctypes.c_ulong, MIX_WITH_OTHERS),
                          (ID, None)):
                raise OSError("the audio session refused its category")
            o.call(ctypes.c_bool, self.session, "setActive:error:", (ctypes.c_bool, True), (ID, None))
            self.engine, self.player = o.new("AVAudioEngine"), o.new("AVAudioPlayerNode")
            o.call(None, self.engine, "attachNode:", (ID, self.player))
            mixer = o.call(ID, self.engine, "mainMixerNode")
            form = o.call(ID, mixer, "outputFormatForBus:", (ctypes.c_ulong, 0))
            frames = int(o.call(ctypes.c_double, form, "sampleRate")) if form else 0
            if not (self.engine and self.player and frames and o.call(ctypes.c_uint32, form, "channelCount")):
                # AVAudioEngine raises an Objective-C exception on what follows without them: a-Shell would end.
                raise OSError("no audio output")
            o.call(None, self.engine, "connect:to:format:", (ID, self.player), (ID, mixer), (ID, form))
            # A new buffer is zeros: silence.
            buffer = o.call(ID, o.call(ID, o.cls("AVAudioPCMBuffer"), "alloc"), "initWithPCMFormat:frameCapacity:",
                            (ID, form), (ctypes.c_uint32, frames))
            if not buffer:
                raise OSError("no audio buffer")
            o.call(None, buffer, "setFrameLength:", (ctypes.c_uint32, frames))
            o.call(None, self.player, "scheduleBuffer:atTime:options:completionHandler:", (ID, buffer), (ID, None),
                   (ctypes.c_ulong, LOOPS), (ID, None))
            o.call(None, buffer, "release")
            self.check()
        except Exception:
            self.close()
            raise
        finally:
            o.drain(pool)

    def check(self):
        """Plays again if it stopped (another app's sound took the session)."""
        o = self.o
        pool = o.pool()
        try:
            if o.call(ctypes.c_bool, self.engine, "isRunning") and o.call(ctypes.c_bool, self.player, "isPlaying"):
                return
            o.call(ctypes.c_bool, self.session, "setActive:error:", (ctypes.c_bool, True), (ID, None))
            if not o.call(ctypes.c_bool, self.engine, "isRunning") and \
                    not o.call(ctypes.c_bool, self.engine, "startAndReturnError:", (ID, None)):
                # A player node told to play while its engine stops raises an exception: not asked.
                raise OSError("the audio engine did not start")
            o.call(None, self.player, "play")
        finally:
            o.drain(pool)

    def close(self):
        """Stops, and sets the session as it was (a message to nil does
        nothing: this also undoes an engine made halfway)."""
        o = self.o
        pool = o.pool()
        try:
            o.call(None, self.player, "stop")
            o.call(None, self.engine, "stop")
            if self.category:
                o.call(ctypes.c_bool, self.session, "setActive:withOptions:error:", (ctypes.c_bool, False),
                       (ctypes.c_ulong, NOTIFY_OTHERS), (ID, None))
                o.call(ctypes.c_bool, self.session, "setCategory:withOptions:error:", (ID, self.category),
                       (ctypes.c_ulong, self.options), (ID, None))
            for x in (self.player, self.engine, self.category):
                o.call(None, x, "release")
        finally:
            o.drain(pool)


def _keep(done):
    try:
        silence = Silence()
    except Exception as e:
        log("awake: no silent audio: %s" % e)
        return
    log("awake: silent audio on (the installer JIT)")
    try:
        while not done.wait(2):
            try:
                silence.check()
            except Exception as e:
                log("awake: %s" % e)
    finally:
        silence.close()
        log("awake: silent audio off")


def hold():
    """Keeps a-Shell running until the function returned is called (once);
    holds overlap."""
    global _holders, _done
    with _lock:
        _holders += 1
        if _holders == 1:
            _done = threading.Event()
            threading.Thread(target=_keep, args=(_done,), daemon=True, name="awake").start()
    released = []

    def release():
        global _holders
        with _lock:
            if released:
                return
            released.append(True)
            _holders -= 1
            if _holders == 0:
                _done.set()
    return release


import http.server
import json
import socket

PORT = 8920
# Where a-Shell gets this file when the page starts it again.
SOURCE = "https://eierman324.github.io/linerinstaller/ping.py"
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
  <p>Then tap <b>◀</b> in the top-left corner to come back here.</p>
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
    const on = (await (await fetch('/vpn', {cache: 'no-store'})).json()).on;
    vpn.textContent = on ? 'Loopback VPN on (10.7.0.1:62078 reachable)' : 'Loopback VPN off: turn on “Liner Loopback” in WireGuard';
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
            self._send(200, "application/json", json.dumps({"on": vpn_on()}).encode())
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
        release = hold()
        print("linerinstaller: http://127.0.0.1:%d/ (Ctrl-C to stop)" % PORT)
        print('Now open "Liner Installer" from your Home Screen, or tap the back link in the top-left corner.')
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            release()
