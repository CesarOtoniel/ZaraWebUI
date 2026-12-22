#!/usr/bin/env python3
"""Browser-controlled ZaraStudio ASDFG virtual input board."""
import argparse
import base64
from collections import deque
import getpass
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import secrets
import threading
import time
from urllib.parse import urlsplit

COMMANDS = b"ASDFG"
LABELS = ["Satellite 1", "Satellite 2", "Input 3", "Input 4", "Reload events"]


class Board:
    def __init__(self, port="COM4", demo=False):
        self.lock = threading.RLock()
        self.port = port
        self.demo = demo
        self.status = "Disconnected"
        self.states = [0] * 5
        self.counts = [0] * 5
        self.timers = [None] * 5
        self.generations = [0] * 5
        self.original = [0] * 5
        self.log = deque(maxlen=100)
        self.worker = None
        self.stop = threading.Event()
        self.error = ""

    def note(self, message):
        with self.lock:
            self.log.append(time.strftime("%H:%M:%S") + "  " + message)

    def snapshot(self):
        with self.lock:
            return dict(port=self.port, status=self.status, demo=self.demo,
                        states=self.states.copy(), counts=self.counts.copy(),
                        pulsing=[t is not None for t in self.timers],
                        labels=LABELS, commands=COMMANDS.decode(),
                        log=list(self.log), error=self.error)

    def cancel(self, i):
        self.generations[i] += 1
        if self.timers[i]:
            self.timers[i].cancel()
            self.timers[i] = None

    def set_state(self, i, value):
        with self.lock:
            self.cancel(i)
            self.states[i] = value
            self.note(f"Pin {i+1}: {'HIGH' if value else 'LOW'}")

    def pulse(self, i, ms):
        with self.lock:
            # A repeated pulse extends the original pulse, rather than
            # flipping the temporary state and restoring the wrong value.
            original = self.original[i] if self.timers[i] else self.states[i]
            self.cancel(i)
            self.original[i] = original
            self.states[i] = 1 - original
            generation = self.generations[i]
            self.note(f"Pin {i+1}: pulse {ms} ms")

            def restore():
                with self.lock:
                    if self.generations[i] != generation:
                        return
                    self.timers[i] = None
                    self.states[i] = original
                    self.note(f"Pin {i+1}: pulse ended")

            timer = threading.Timer(ms / 1000, restore)
            timer.daemon = True
            self.timers[i] = timer
            timer.start()

    def reset(self):
        with self.lock:
            for i in range(5):
                self.cancel(i)
                self.states[i] = 0
            self.note("All inputs LOW")

    def connect(self, port):
        with self.lock:
            if self.worker and self.worker.is_alive():
                raise ValueError("Disconnect the current serial session first.")
            self.port = port
            self.counts = [0] * 5
            self.error = ""
            self.stop = threading.Event()
            self.status = "Connecting"
            self.worker = threading.Thread(target=self.run, daemon=True)
            self.worker.start()

    def disconnect(self):
        with self.lock:
            if self.worker and self.worker.is_alive():
                self.status = "Disconnecting"
                self.stop.set()
            self.reset()

    def respond(self, data):
        """Return ASCII responses in request order, ignoring unknown bytes."""
        with self.lock:
            out = bytearray()
            for byte in data:
                if byte in COMMANDS:
                    i = COMMANDS.index(byte)
                    out.append(48 + self.states[i])
                    self.counts[i] += 1
            return bytes(out)

    def run(self):
        try:
            if self.demo:
                with self.lock:
                    self.status = "Demo"
                while not self.stop.wait(.25):
                    result = self.respond(COMMANDS)
                    self.note(f"SIM RX: ASDFG | TX: {result.decode()}")
                return

            import serial
            with serial.Serial(self.port, baudrate=9600, bytesize=8,
                               parity="N", stopbits=1, timeout=.1,
                               write_timeout=1, xonxoff=False,
                               rtscts=False, dsrdtr=False) as link:
                with self.lock:
                    self.status = "Connected"
                    self.note(f"Opened {self.port} at 9600 8N1")
                rx, tx = bytearray(), bytearray()
                last = time.monotonic()
                while not self.stop.is_set():
                    data = link.read(min(link.in_waiting or 1, 1024))
                    response = self.respond(data)
                    if response:
                        link.write(response)
                    rx.extend(data)
                    tx.extend(response)
                    now = time.monotonic()
                    if now - last >= .25 or len(rx) >= 4096:
                        if rx:
                            self.note(f"RX: {bytes(rx[:256])!r} | TX: {bytes(tx[:256])!r}"
                                      + (" (truncated)" if len(rx) > 256 else ""))
                        rx.clear()
                        tx.clear()
                        last = now
        except Exception as exc:
            with self.lock:
                self.error = str(exc)
                self.note("Serial error: " + self.error)
        finally:
            with self.lock:
                self.reset()
                self.status = "Disconnected"
                self.note("Serial session closed")


HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Zara USB Relay Board</title>
<style>
:root{color-scheme:dark;--bg:#10151c;--panel:#19212c;--line:#2b3746;--text:#e5edf7;--muted:#9aabc0;--blue:#82b7ff;--green:#69db9d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}main{max-width:1000px;margin:auto;padding:34px 20px}
header{display:flex;align-items:center;justify-content:space-between;gap:15px;flex-wrap:wrap;margin-bottom:26px}h1{font-size:26px;margin:0;letter-spacing:-.7px}h2{font-size:17px;margin:0 0 14px}p{margin:4px 0;color:var(--muted)}.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:20px;margin:16px 0}.row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.spread{justify-content:space-between}.badge{background:#293544;padding:6px 12px;border-radius:30px;font-size:13px}.online{color:var(--green)}button,input,select{font:inherit;border:1px solid #42516a;border-radius:7px;padding:9px 12px;color:var(--text);background:#202c3a}button{cursor:pointer;font-weight:600}button:hover{background:#30425a}button:disabled{opacity:.45;cursor:not-allowed}.primary{background:#315d91;border-color:#477fbd}.danger{color:#ffb8b8}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px}.pin{border:1px solid var(--line);border-radius:9px;padding:14px;background:#151c25}.pin strong{font-size:17px}.pin small{color:var(--muted)}.dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:#64748b;margin-right:7px}.high .dot{background:var(--green);box-shadow:0 0 10px #69db9d55}.state{min-width:85px}.high .state{background:#15533b;border-color:#398a64;color:#b8ffdb}.actions{margin-top:15px}.actions button{flex:1}.log{white-space:pre-wrap;overflow-wrap:anywhere;background:#0d1218;border:1px solid var(--line);padding:12px;border-radius:7px;height:205px;overflow:auto;font:12px/1.7 ui-monospace,monospace;color:#b4d8c1}label{color:var(--muted);font-size:13px}#error{color:#ffb8b8;min-height:24px;margin-top:8px}input{max-width:150px}.notice{color:#ffdf91}.footer{font-size:12px;color:var(--muted)}@media(max-width:550px){main{padding:20px 12px}.panel{padding:14px}h1{font-size:22px}}
</style></head><body><main>
<header><div><h1>Zara USB Relay Board</h1><p>Virtual digital inputs · 9600 8N1</p></div><span class="badge" id="status">Loading…</span></header>
<section class="panel"><h2>Serial connection</h2><div class="row">
<label for="port">Emulator port</label><input id="port" list="ports" value="COM4" autocomplete="off"><datalist id="ports"></datalist>
<button id="refresh">Scan ports</button><button id="connect" class="primary">Connect</button><button id="disconnect">Disconnect</button>
</div><div id="error" role="alert"></div><p id="demo" class="notice" hidden>Demo mode: polling is simulated. No serial hardware is connected.</p></section>
<section class="panel"><div class="row spread"><h2>Digital inputs</h2><button class="danger" id="reset">All LOW</button></div>
<div class="row" style="margin-bottom:16px"><label for="duration">Pulse duration (ms)</label><input type="number" id="duration" value="1000" min="50" max="60000" step="50"></div><div class="cards" id="pins"></div></section>
<section class="panel"><div class="row spread"><h2>Serial monitor</h2><button id="clear">Clear log</button></div><pre class="log" id="log"></pre></section>
<div class="footer">Independent emulator · ASDFG ASCII protocol · All inputs initialize LOW</div></main>
<script>
const $=id=>document.getElementById(id), token="__TOKEN__";
let current=null, busy=false, reachable=false, first=true, localError="", editing=false, revision=0;
const pinViews=[];
for(let i=0;i<5;i++){
 const el=document.createElement("article"); el.className="pin";
 el.innerHTML='<div class="row spread"><small>PIN '+(i+1)+' · '+ "ASDFG"[i]+'</small><small class="polls">0 polls</small></div><strong class="name"></strong><div class="row actions"><button class="state"><span class="dot"></span><span class="stateText">LOW</span></button><button class="pulse">Pulse</button></div>';
 el.querySelector(".state").onclick=()=>current&&action("set",{pin:i+1,value:1-current.states[i]});
 el.querySelector(".pulse").onclick=()=>{const ms=Number($("duration").value);if(!Number.isInteger(ms)||ms<50||ms>60000){localError="Pulse duration must be 50–60000 ms.";showError();return}action("pulse",{pin:i+1,ms})};
 $("pins").append(el);pinViews.push(el);
}
function showError(){ $("error").textContent=localError||(current&&current.error)||"" }
function render(s){
 current=s; const online=["Connected","Demo"].includes(s.status);
 $("status").textContent=s.status+(online?" · "+s.port:"");$("status").classList.toggle("online",online);
 $("demo").hidden=!s.demo;
 if(first||(!editing&&online))$("port").value=s.port;first=false;
 for(let i=0;i<5;i++){
  let e=pinViews[i];e.classList.toggle("high",!!s.states[i]);e.querySelector(".name").textContent=s.labels[i];
  e.querySelector(".polls").textContent=s.counts[i].toLocaleString()+" polls";
  e.querySelector(".stateText").textContent=s.states[i]?"HIGH":"LOW";
  e.querySelector(".state").setAttribute("aria-pressed",String(!!s.states[i]));
  e.querySelector(".pulse").textContent=s.pulsing[i]?"Extend pulse":"Pulse";
 }
 const log=$("log"), atEnd=log.scrollHeight-log.scrollTop-log.clientHeight<30;
 log.textContent=s.log.join("\n");if(atEnd)log.scrollTop=log.scrollHeight;
 showError();controls();
}
function controls(){
 const disconnected=current&&current.status==="Disconnected";
 $("connect").disabled=busy||!reachable||!disconnected;
 $("disconnect").disabled=busy||!reachable||!current||disconnected||current.status==="Disconnecting";
 $("port").disabled=busy||!disconnected;
 $("reset").disabled=busy||!reachable;
 $("clear").disabled=busy||!reachable;
 for(const el of pinViews) for(const b of el.querySelectorAll("button"))b.disabled=busy||!reachable||!current;
}
async function request(path,body){
 const opt={cache:"no-store",signal:AbortSignal.timeout(4000)};
 if(body){opt.method="POST";opt.headers={"Content-Type":"application/json","X-Board-Token":token};opt.body=JSON.stringify(body)}
 const r=await fetch(path,opt);const data=await r.json();if(!r.ok)throw Error(data.error||r.statusText);return data;
}
async function action(action,extra={}){
 if(busy)return;busy=true;revision++;localError="";controls();
 try{const s=await request("/api/control",{action,...extra});reachable=true;render(s)}
 catch(e){localError=e.message;showError()}
 finally{busy=false;controls()}
}
async function tick(){
 if(!busy){const version=revision;try{const s=await request("/api/state");if(!busy&&version===revision){if(!reachable)localError="";reachable=true;render(s)}}catch(e){if(version===revision){reachable=false;$("status").textContent="Server unreachable";localError=e.message;showError();controls()}}}
 setTimeout(tick,500);
}
async function scan(){try{const p=await request("/api/ports");$("ports").replaceChildren(...p.ports.map(x=>{const o=document.createElement("option");o.value=x;return o}));localError=p.error||"";showError()}catch(e){localError=e.message;showError()}}
 $("port").addEventListener("input",()=>editing=true);
 $("refresh").onclick=scan;$("connect").onclick=()=>action("connect",{port:$("port").value.trim()});
 $("disconnect").onclick=()=>action("disconnect");$("reset").onclick=()=>action("reset");$("clear").onclick=()=>action("clear");
 controls();tick();scan();
</script></body></html>"""


def make_handler(board, password):
    token = secrets.token_urlsafe(32)
    expected = ("Basic " + base64.b64encode(
        ("admin:" + password).encode()).decode()) if password else None

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            # Avoid printing two status requests per second to the console.
            if not self.path.startswith("/api/state"):
                super().log_message(fmt, *args)

        def reply(self, status, body, content_type="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body)

        def authorized(self):
            # Restrict unauthenticated mode to localhost hostnames as well
            # as loopback binding, to reduce DNS rebinding exposure.
            if not expected:
                host = self.headers.get("Host", "").split(":")[0].lower()
                if host not in ("localhost", "127.0.0.1"):
                    self.reply(403, {"error": "Use localhost or 127.0.0.1."})
                    return False
                return True
            provided = self.headers.get("Authorization", "")
            if hmac.compare_digest(provided.encode(), expected.encode()):
                return True
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="Zara relay board"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return False

        def do_GET(self):
            if not self.authorized():
                return
            path = urlsplit(self.path).path
            if path == "/":
                self.reply(200, HTML.replace("__TOKEN__", token).encode(),
                           "text/html; charset=utf-8")
            elif path == "/api/state":
                self.reply(200, board.snapshot())
            elif path == "/api/ports":
                try:
                    from serial.tools import list_ports
                    ports = [p.device for p in list_ports.comports()]
                    self.reply(200, {"ports": ports})
                except ImportError:
                    self.reply(200, {"ports": [], "error":
                                    "" if board.demo else "Install pyserial first."})
            else:
                self.reply(404, {"error": "Not found"})

        def do_POST(self):
            if not self.authorized():
                return
            if urlsplit(self.path).path != "/api/control":
                self.reply(404, {"error": "Not found"})
                return
            if (self.headers.get("X-Board-Token") != token or
                    self.headers.get_content_type() != "application/json"):
                self.reply(403, {"error": "Invalid request token or content type. Reload the page."})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4096:
                    raise ValueError("Invalid request size")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object")
                action = data.get("action")
                if action in ("set", "pulse"):
                    pin = data.get("pin")
                    if type(pin) is not int or not 1 <= pin <= 5:
                        raise ValueError("Pin must be an integer from 1 to 5")
                    if action == "set":
                        value = data.get("value")
                        if type(value) is not int or value not in (0, 1):
                            raise ValueError("Value must be 0 or 1")
                        board.set_state(pin-1, value)
                    else:
                        ms = data.get("ms")
                        if type(ms) is not int or not 50 <= ms <= 60000:
                            raise ValueError("Pulse must be 50–60000 ms")
                        board.pulse(pin-1, ms)
                elif action == "connect":
                    port = data.get("port")
                    if not isinstance(port, str) or not port.strip() or len(port) > 128:
                        raise ValueError("Enter a valid serial port")
                    board.connect(port.strip())
                elif action == "disconnect":
                    board.disconnect()
                elif action == "reset":
                    board.reset()
                elif action == "clear":
                    with board.lock:
                        board.log.clear()
                else:
                    raise ValueError("Unknown action")
                self.reply(200, board.snapshot())
            except (ValueError, TypeError, UnicodeError) as exc:
                self.reply(400, {"error": str(exc)})

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial-port", default="COM4")
    parser.add_argument("--serial-enable", action="store_true",
                        help="Connect at startup")
    parser.add_argument("--host", default="127.0.0.1",
                        help="HTTP bind address; use 0.0.0.0 for trusted LAN access")
    parser.add_argument("--port", type=int, default=2026, help="HTTP port")
    parser.add_argument("--demo", action="store_true",
                        help="Simulate polling without pyserial or COM ports")
    parser.add_argument("--auth", action="store_true",
                        help="Require admin password even on localhost")
    args = parser.parse_args()
    password = os.environ.get("ZARA_WEB_PASSWORD", "")
    if (args.auth or args.host != "127.0.0.1") and not password:
        password = getpass.getpass("Set web password for admin: ")
        if not password:
            parser.error("A password is required for authenticated/LAN mode.")
    board = Board(args.serial_port, args.demo)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(board, password))
    server.daemon_threads = True
    print(f"Open http://{'127.0.0.1' if args.host == '0.0.0.0' else args.host}:{server.server_port}/")
    if password:
        print("Login username: admin")
    if args.host != "127.0.0.1":
        print("LAN enabled: use a trusted LAN or VPN. HTTP is not encrypted.")
    if args.serial_enable:
        board.connect(args.serial_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        board.disconnect()
        if board.worker:
            board.worker.join(timeout=2)
        server.server_close()


if __name__ == "__main__":
    main()
