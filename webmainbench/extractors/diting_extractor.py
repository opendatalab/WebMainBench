"""
Diting browser extractor implementation.

Connects to a local Diting single-binary Rust+V8 browser instance
(https://github.com/yinnho/diting) and extracts clean Markdown from frozen HTML
via a local loopback HTTP server + Diting's `/fetch` endpoint.
"""

from __future__ import annotations

import http.server
import json
import os
import shutil
import socketserver
import subprocess
import tempfile
import threading
import time
import urllib.request
from typing import Any, Dict, Optional

from .base import BaseExtractor, ExtractionResult
from .factory import extractor


class _SinglePageServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


@extractor("diting")
class DitingExtractor(BaseExtractor):
    """Extractor backed by the Diting Rust + V8 headless browser."""

    version = "0.12.1"
    description = "Diting single-binary Rust + V8 browser Markdown extractor"

    def _setup(self) -> None:
        self.endpoint: Optional[str] = self.config.get("endpoint") or os.environ.get(
            "DITING_ENDPOINT"
        )
        self.binary: str = self.config.get("binary") or os.environ.get(
            "DITING_BIN", "diting"
        )
        self.timeout: float = float(self.config.get("timeout", 30))
        self.render_tier: str = self.config.get("render_tier", "auto")
        self.sanitize: bool = bool(self.config.get("sanitize", False))
        self._proc: Optional[subprocess.Popen] = None
        self._cookie_dir: Optional[str] = None
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._lock = threading.Lock()
        self._current_html: bytes = b""
        self._httpd: Optional[_SinglePageServer] = None
        self._html_port: int = 0
        self._start_loopback_server()
        if not self.endpoint:
            self._start_diting_process()

    def _start_loopback_server(self) -> None:
        parent = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                body = parent._current_html
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: Any) -> None:
                pass

        self._httpd = _SinglePageServer(("127.0.0.1", 0), _Handler)
        self._html_port = self._httpd.server_address[1]
        threading.Thread(target=self._httpd.serve_forever, daemon=True).start()

    def _start_diting_process(self) -> None:
        # Pick an ephemeral port by binding briefly, then hand it to DITING_BIND.
        import socket

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        env = os.environ.copy()
        env["DITING_BIND"] = f"127.0.0.1:{port}"
        env["DITING_CACHE_TTL_SECS"] = "0"
        self._cookie_dir = tempfile.mkdtemp(prefix="diting-wmb-")
        env["DITING_COOKIE_STORE_DIR"] = self._cookie_dir
        self._proc = subprocess.Popen(
            [self.binary, "--allow-private-network"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.endpoint = f"http://127.0.0.1:{port}"
        for _ in range(50):
            try:
                self._opener.open(f"{self.endpoint}/health", timeout=1)
                return
            except Exception:
                time.sleep(0.1)
        raise RuntimeError(f"Diting failed to start on {self.endpoint}")

    def _extract_content(self, html: str, url: str = None) -> ExtractionResult:
        try:
            with self._lock:
                self._current_html = (html or "").encode("utf-8", errors="replace")
                target_url = f"http://127.0.0.1:{self._html_port}/page.html"
                req = urllib.request.Request(
                    f"{self.endpoint}/fetch",
                    data=json.dumps(
                        {
                            "url": target_url,
                            "format": "markdown",
                            "max_chars": 0,
                            "sanitize": self.sanitize,
                            "render_tier": self.render_tier,
                            "auto_bypass_challenge": False,
                        }
                    ).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self._opener.open(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))

            return ExtractionResult(
                content=data.get("content", "") or "",
                title=data.get("title") or None,
                success=True,
            )
        except Exception as exc:
            return ExtractionResult.create_error_result(
                f"Diting extraction failed: {exc}"
            )

    def close(self) -> None:
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=5)
            except Exception:
                pass
            self._proc = None
        if self._httpd is not None:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
        if self._cookie_dir is not None:
            shutil.rmtree(self._cookie_dir, ignore_errors=True)
            self._cookie_dir = None

    def __del__(self) -> None:
        self.close()
