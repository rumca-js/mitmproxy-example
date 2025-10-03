# save_urls.py
"""
mitmproxy addon that stores only visited URLs (timestamp + url).
Exposes a tiny HTTP endpoint:
  GET /list -> {"count": N, "urls": [{"time": <unix>, "timestamp": "<iso>", "url": "<...>"}, ...]}
"""

from mitmproxy import ctx
import mitmproxy.http as mhttp
import threading
import http.server
import socketserver
import json
import time
import pathlib
from typing import Dict, List

# --- Configuration ---
HTTP_SERVER_PORT = 9000
JSONL_FILE = "mitm_urls.jsonl"
SAVE_DIR = pathlib.Path(".")  # not used here but kept for parity
MAX_IN_MEMORY = 5000
DEDUPE_CONSECUTIVE = True   # if True, skip adding the same URL twice in a row
# ----------------------

class URLCollector:
    def __init__(self):
        self.lock = threading.Lock()
        self.urls: List[Dict] = []
        ctx.log.info("URLCollector initialized")
        self._start_http_server()

    # ---------- persistence ----------
    def _persist(self, entry: Dict):
        try:
            with open(JSONL_FILE, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:
            ctx.log.warn(f"URLCollector persist error: {e}")

    def _append_in_memory(self, entry: Dict):
        with self.lock:
            if DEDUPE_CONSECUTIVE and self.urls:
                if self.urls[-1].get("url") == entry.get("url"):
                    # skip consecutive duplicate
                    return
            self.urls.append(entry)
            if len(self.urls) > MAX_IN_MEMORY:
                # drop oldest
                del self.urls[0 : len(self.urls) - MAX_IN_MEMORY]

    # ---------- mitm hook ----------
    def request(self, flow: mhttp.HTTPFlow):
        """
        Called by mitmproxy when a request is seen.
        We capture only the URL + timestamp.
        """
        try:
            url = flow.request.url
            entry = {
                "time": int(time.time()),
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "url": url,
            }
            self._append_in_memory(entry)
            self._persist(entry)
        except Exception as e:
            ctx.log.warn(f"URLCollector request handler error: {e}")

    # ---------- tiny HTTP server to expose /list ----------
    def _start_http_server(self):
        collector = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def _send_json(self, data, code=200):
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))

            def do_GET(self):
                if self.path == "/list":
                    with collector.lock:
                        payload = list(collector.urls)
                    self._send_json({"count": len(payload), "urls": payload})
                else:
                    self._send_json({"info": "URLCollector. GET /list to fetch URLs."})

            def log_message(self, format, *args):
                # silence default logs
                return

        def server_thread():
            try:
                with socketserver.TCPServer(("0.0.0.0", HTTP_SERVER_PORT), Handler) as httpd:
                    httpd.allow_reuse_address = True
                    ctx.log.info(f"URLCollector HTTP endpoint running on 0.0.0.0:{HTTP_SERVER_PORT} (GET /list)")
                    httpd.serve_forever()
            except Exception as e:
                ctx.log.error(f"URLCollector HTTP server error: {e}")

        t = threading.Thread(target=server_thread, daemon=True)
        t.start()

addons = [URLCollector()]

