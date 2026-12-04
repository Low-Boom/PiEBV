#!/usr/bin/env python3
"""PiEBV web GUI: a local web server that drives the PiEBV over USB serial or the network.

    python tools/piebv_gui/piebv_gui.py                    # then open http://127.0.0.1:8765
    python tools/piebv_gui/piebv_gui.py --connect COM7     # connect at start-up
    python tools/piebv_gui/piebv_gui.py --connect sim      # the simulator (tools/piebv_sim)
    python tools/piebv_gui/piebv_gui.py --connect socket://piebv.local:4242   # network (Wi-Fi) link

The server owns the serial port; any number of browser tabs share it. It binds to
127.0.0.1 only unless --host says otherwise: whoever can reach the page can ARM the
lasers. Serial needs pyserial (python -m pip install pyserial); the simulator does not.
The page and the console speak the firmware's SCPI protocol (src/protocol.h).
Closing the page or stopping the server does NOT disarm -- only DISARM does.
"""
import argparse
import json
import re
import mimetypes
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import piebv_device

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.dev = None
        self.error = None

    def device(self):
        with self.lock:
            if self.dev is None:
                raise piebv_device.LinkError("not connected")
            return self.dev

    def connect(self, target):
        with self.lock:
            if self.dev is not None:
                self.dev.close()
                self.dev = None
            self.error = None
            try:
                self.dev = piebv_device.PiEBV(target)
            except Exception as exc:
                self.error = str(exc)
                raise

    def disconnect(self):
        with self.lock:
            if self.dev is not None:
                self.dev.close()
            self.dev = None


STATE = State()


def snapshot():
    """Everything the page shows, in one JSON object."""
    with STATE.lock:
        dev, err = STATE.dev, STATE.error
    if dev is None:
        return {"connected": False, "error": err}
    try:
        st = dev.status(log=False)  # the poll stays out of the console
    except Exception as exc:
        if dev.link.closed:
            STATE.disconnect()
            return {"connected": False, "error": "link lost: %s" % exc}
        return {"connected": True, "target": dev.target, "identity": dev.identity, "error": str(exc)}
    return {"connected": True, "target": dev.target, "identity": dev.identity, "status": st, "error": None}


class Handler(BaseHTTPRequestHandler):
    server_version = "PiEBV-GUI/1"

    def log_message(self, fmt, *args):  # quiet
        pass

    # ---- helpers
    def _json(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    MAX_BODY = 65536  # bytes; every request of the page is far smaller

    def _body(self):
        """The JSON object of the request, or None if the body is not one (also: too
        long, or not there within 5 s). Never raises. Not called for DISARM."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0:
                return {}
            if n > self.MAX_BODY:
                return None
            self.connection.settimeout(5)
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:  # bad JSON, bad UTF-8, nesting too deep, time-out, ...
            return None
        return body if isinstance(body, dict) else None

    def _same_origin(self):
        """False for a request that a page of another site made in the user's browser:
        such a request carries an Origin header that is not this server."""
        origin = self.headers.get("Origin")
        return not origin or urlparse(origin).netloc == self.headers.get("Host")

    def _static(self, path):
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        full = os.path.normpath(os.path.join(STATIC, rel))
        if not full.startswith(STATIC) or not os.path.isfile(full):
            self.send_error(404)
            return
        data = open(full, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(full)[0] or "application/octet-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---- routes
    def do_GET(self):
        url = urlparse(self.path)
        try:
            if url.path == "/api/state":
                return self._json(snapshot())
            if url.path == "/api/ports":
                return self._json({"ports": piebv_device.list_ports(),
                                   "sim": os.path.exists(os.path.normpath(piebv_device.SIM_EXE))})
            if url.path == "/api/log":
                since = int(parse_qs(url.query).get("since", ["0"])[0])
                with STATE.lock:
                    dev = STATE.dev
                if dev is None:
                    return self._json({"entries": [], "next": since})
                entries, last = dev.log_since(since)
                return self._json({"entries": entries, "next": last})
        except Exception as exc:
            return self._json({"error": str(exc)}, 500)
        return self._static(url.path)

    def do_POST(self):
        url = urlparse(self.path)
        try:
            # DISARM first, before anything is read or checked: it must not depend on
            # the body (which could be malformed, huge or never arrive) or on where the
            # request comes from.
            if url.path == "/api/disarm":
                ok, reply = STATE.device().disarm()
                return self._json({"ok": ok, "reply": reply, "state": snapshot()})
            if not self._same_origin():
                return self._json({"error": "request from another site refused"}, 403)
            body = self._body()
            if body is None:
                return self._json({"error": "the request body must be a JSON object"}, 400)
            if url.path == "/api/disconnect":
                STATE.disconnect()
                return self._json(snapshot())
            if url.path == "/api/arm":
                ok, reply = STATE.device().arm()
                return self._json({"ok": ok, "reply": reply, "state": snapshot()})
            if url.path == "/api/connect":
                target = body.get("target")
                if not isinstance(target, str) or not target.strip():
                    return self._json({"error": "target must be a port name or a URL"}, 400)
                STATE.connect(target.strip())
                return self._json(snapshot())
            dev = STATE.device()
            if url.path == "/api/apply":
                raw = body.get("settings")
                # Whole numbers. EXTSYNCOFFSET (signed ns) can also have decimals: a number,
                # or a decimal text such as "-56.6" (the digits then go to the board as typed).
                def good(k, v):
                    if isinstance(v, bool):
                        return False
                    if str(k).upper() == "EXTSYNCOFFSET":
                        return piebv_device.signed_ns_text(v) is not None
                    return isinstance(v, int)
                if (not isinstance(raw, dict) or not all(re.fullmatch(r"[A-Za-z]+", str(k)) for k in raw)
                        or not all(good(k, v) for k, v in raw.items())):
                    return self._json({"error": "settings must be an object of setting names and whole numbers "
                                                "(EXTSYNCOFFSET: a number in ns, decimals permitted)"}, 400)
                settings = {str(k).upper(): v for k, v in raw.items()}
                results = dev.apply(settings)
                return self._json({"results": [{"name": n, "ok": ok, "reply": r} for n, ok, r in results],
                                   "state": snapshot()})
            if url.path == "/api/calibrate":
                # The J12 self-calibration: the board measures and sets the J12 offset.
                return self._json({"result": dev.calibrate_j12(), "state": snapshot()})
            if url.path == "/api/wifi":
                # ssid / passphrase: a string, or absent/null = leave as the board has it.
                action, ssid, passphrase = body.get("action"), body.get("ssid"), body.get("passphrase")
                if not isinstance(action, str) or not all(v is None or isinstance(v, str) for v in (ssid, passphrase)):
                    return self._json({"error": "action, ssid and passphrase must be text"}, 400)
                try:
                    ok, replies, warning = dev.wifi_setup(action, ssid, passphrase)
                except ValueError as exc:
                    return self._json({"error": str(exc)}, 400)
                return self._json({"ok": ok, "warning": warning, "replies": replies, "state": snapshot()})
            if url.path == "/api/command":
                line = body.get("line")
                line = line.strip() if isinstance(line, str) else ""
                # The error text does not repeat the line: it can hold a passphrase.
                if (not line or len(line.encode("utf-8")) > piebv_device.LINE_MAX
                        or any(piebv_device._is_control(c) for c in line)):
                    return self._json({"error": "one program message without control characters, up to %d bytes"
                                       % piebv_device.LINE_MAX}, 400)
                return self._json({"lines": dev.raw(line), "state": snapshot()})
        except piebv_device.LinkError as exc:
            return self._json({"error": str(exc), "state": snapshot()}, 409)
        except Exception as exc:
            return self._json({"error": "%s: %s" % (type(exc).__name__, exc)}, 500)
        self.send_error(404)


def main():
    ap = argparse.ArgumentParser(description="PiEBV web GUI (local web server for the PiEBV delay generator)")
    ap.add_argument("--connect", metavar="TARGET",
                    help="connect at start-up: a serial port (COM7, /dev/ttyACM0), 'auto', 'sim', or a pyserial URL")
    ap.add_argument("--host", default="127.0.0.1", help="interface to serve on (default 127.0.0.1: this computer only)")
    ap.add_argument("--http-port", type=int, default=8765, help="web server port (default 8765)")
    ap.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    args = ap.parse_args()

    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("WARNING: serving on %s -- anyone who can reach this address can ARM the lasers." % args.host,
              file=sys.stderr)
    if args.connect:
        target = args.connect
        if target == "auto":
            piebvs = [p["device"] for p in piebv_device.list_ports() if p["piebv"]]
            if not piebvs:
                sys.exit("no PiEBV found on USB (VID 0x2E8A); pass --connect PORT")
            target = piebvs[0]
        try:
            STATE.connect(target)
            print("connected to %s: %s" % (target, STATE.dev.identity))
        except Exception as exc:
            print("could not connect to %s: %s" % (target, exc), file=sys.stderr)

    httpd = ThreadingHTTPServer((args.host, args.http_port), Handler)
    url = "http://%s:%d/" % ("127.0.0.1" if args.host in ("0.0.0.0", "::") else args.host, args.http_port)
    print("PiEBV GUI on %s  (Ctrl+C to stop; stopping does not disarm)" % url)
    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        STATE.disconnect()


if __name__ == "__main__":
    main()
