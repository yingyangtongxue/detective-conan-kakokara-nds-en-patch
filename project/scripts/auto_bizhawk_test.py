"""
Automated BizHawk test runner for Meitantei Conan NDS.
Drives EmuHawk via conan_bridge.lua over HTTP :7778, analyzes screenshots
locally with PIL (brightness, freeze/black-screen detection), and prints a
compact text report.

Usage:
  python auto_bizhawk_test.py --rom project/conan_en.nds --slot 1 --steps 20
  python auto_bizhawk_test.py --rom project/conan_en.nds --boot --steps 15 --save-shot test_boot.png
"""
import argparse, hashlib, json, pathlib, subprocess, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
from PIL import Image

BRIDGE_PORT = 7778
EMUHAWK     = r"E:\BizHawk\EmuHawk.exe"
LUA_SCRIPT  = r"E:\BizHawk\Lua\conan_bridge.lua"
SHOT_FILE   = pathlib.Path(r"E:\BizHawk\Lua\_shot.png")


class BridgeServer:
    def __init__(self, port=BRIDGE_PORT):
        self._lock = threading.Lock()
        self._cmd = None
        self._results = {}
        self._events = {}
        self._connected = threading.Event()
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def _send(self, code, body):
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/cmd":
                    parent._connected.set()
                    with parent._lock:
                        cmd = parent._cmd
                    self._send(200, json.dumps(cmd or {"cmd": "noop"}).encode())
                else:
                    self._send(404, b'{"error":"not found"}')

            def do_POST(self):
                if self.path == "/result":
                    n = int(self.headers.get("Content-Length", 0))
                    raw = self.rfile.read(n).decode("utf-8", errors="replace")
                    parsed = parse_qs(raw)
                    json_str = parsed.get("payload", [raw])[0]
                    body = json.loads(json_str)
                    cid = body.get("id", "")
                    res = body.get("result", {})
                    with parent._lock:
                        parent._results[cid] = res
                        if cid in parent._events:
                            parent._events[cid].set()
                    self._send(200, b'{"ok":true}')
                else:
                    self._send(404, b'{"error":"not found"}')

        self.httpd = HTTPServer(("127.0.0.1", port), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def wait_connected(self, timeout=25):
        return self._connected.wait(timeout=timeout)

    def send(self, cmd, timeout=15, **params):
        cid = uuid.uuid4().hex[:8]
        evt = threading.Event()
        with self._lock:
            self._events[cid] = evt
            self._cmd = {"id": cid, "cmd": cmd, **{k: str(v) for k, v in params.items()}}
        ok = evt.wait(timeout=timeout)
        with self._lock:
            res = self._results.pop(cid, None)
            self._events.pop(cid, None)
            if self._cmd and self._cmd.get("id") == cid:
                self._cmd = None
        if not ok or res is None:
            raise TimeoutError(f"BizHawk timeout on cmd={cmd}")
        return res

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def analyze_shot(path: pathlib.Path):
    img = Image.open(path).convert("RGB")
    w, h = img.size
    top = img.crop((0, 0, w, h // 2))
    bot = img.crop((0, h // 2, w, h))

    def stats(im):
        px = list(im.getdata())
        non_black = sum(1 for r, g, b in px if (r + g + b) > 15) / len(px)
        non_white = sum(1 for r, g, b in px if (r + g + b) < 740) / len(px)
        hsh = hashlib.md5(im.tobytes()).hexdigest()[:8]
        return round(non_black, 3), round(non_white, 3), hsh

    t_nb, t_nw, t_h = stats(top)
    b_nb, b_nw, b_h = stats(bot)
    return dict(top_nb=t_nb, top_nw=t_nw, top_h=t_h, bot_nb=b_nb, bot_nw=b_nw, bot_h=b_h)


def run_test(rom_path: pathlib.Path, slot: int | None, steps: int, advance_per_step: int, save_shot: str | None):
    srv = BridgeServer()
    proc = subprocess.Popen(
        [
            EMUHAWK,
            f"--url_get=http://127.0.0.1:{BRIDGE_PORT}/cmd",
            f"--url_post=http://127.0.0.1:{BRIDGE_PORT}/result",
            f"--lua={LUA_SCRIPT}",
            str(rom_path),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        if not srv.wait_connected(timeout=30):
            print(f"[ERROR] {rom_path.name}: BizHawk did not connect within 30s")
            return 2

        st = srv.send("status")
        print(f"CONNECTED: rom={rom_path.name} frame={st.get('frame')} paused={st.get('paused')}")

        if slot is not None:
            ls = srv.send("loadstate", slot=slot)
            print(f"LOADED slot{slot}: frame={ls.get('frame')}")
            srv.send("advance", frames=10)
        else:
            srv.send("advance", frames=180)

        prev_hash = None
        same_count = 0
        black_count = 0
        crashed = False

        for i in range(steps):
            srv.send("screenshot")
            info = analyze_shot(SHOT_FILE)
            st = srv.send("status")
            cur_hash = (info["top_h"], info["bot_h"])
            is_black = info["top_nb"] < 0.02 and info["bot_nb"] < 0.02

            if is_black:
                black_count += 1
            else:
                black_count = 0

            if cur_hash == prev_hash:
                same_count += 1
            else:
                same_count = 0
            prev_hash = cur_hash

            print(
                f"  step {i:02d} f={st.get('frame'):6d} "
                f"top(nb={info['top_nb']:.2f},h={info['top_h']}) "
                f"bot(nb={info['bot_nb']:.2f},h={info['bot_h']})"
            )

            if save_shot and i == 0:
                Image.open(SHOT_FILE).save(save_shot)

            if black_count >= 4:
                print(f"  [CRASH/BLACK] Both screens black for {black_count} consecutive steps!")
                crashed = True
                break

            srv.send("press", buttons="A", frames=4)
            srv.send("advance", frames=advance_per_step)

        if save_shot and steps > 0:
            srv.send("screenshot")
            p = pathlib.Path(save_shot)
            final_p = p.with_name(p.stem + "_end" + p.suffix)
            Image.open(SHOT_FILE).save(final_p)

        verdict = "CRASH" if crashed else ("FROZEN" if same_count >= 6 else "ALIVE")
        print(f"RESULT {rom_path.name}: {verdict} (black_streak={black_count}, same_streak={same_count})")
        return 1 if crashed else 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        srv.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rom", required=True)
    ap.add_argument("--slot", type=int, default=None)
    ap.add_argument("--steps", type=int, default=12)
    ap.add_argument("--advance", type=int, default=45)
    ap.add_argument("--save-shot", default=None)
    args = ap.parse_args()
    raise SystemExit(run_test(pathlib.Path(args.rom), args.slot, args.steps, args.advance, args.save_shot))
