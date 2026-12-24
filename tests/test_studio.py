"""Tests for the local tickerbar studio HTTP server."""

from __future__ import annotations

import base64
import json
import threading
import urllib.request

from tickerbar.studio import create_studio_server


def test_studio_endpoints() -> None:
    server = create_studio_server("127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"

    try:
        # GET /
        with urllib.request.urlopen(f"{base}/") as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert "TICKERBAR STUDIO" in html

        # GET /api/themes
        with urllib.request.urlopen(f"{base}/api/themes") as resp:
            assert resp.status == 200
            themes = json.loads(resp.read().decode("utf-8"))
            assert len(themes) == 6
            assert any(t["id"] == "bloomberg-tape" for t in themes)

        # POST /api/preview
        req = urllib.request.Request(
            f"{base}/api/preview",
            data=json.dumps({"theme": "chapter-progress", "width": 800, "height": 96, "time_sec": 0.5}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            payload = json.loads(resp.read().decode("utf-8"))
            assert payload["width"] == 800
            assert payload["height"] == 96
            raw_png = base64.b64decode(payload["image_base64"])
            assert raw_png[:8] == b"\x89PNG\r\n\x1a\n"

        # POST /api/export (PNG)
        req_exp = urllib.request.Request(
            f"{base}/api/export",
            data=json.dumps({"theme": "minimal-dark", "width": 640, "height": 76, "format": "png"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_exp) as resp:
            assert resp.status == 200
            assert resp.headers.get("Content-Type") == "image/png"
            data = resp.read()
            assert data[:8] == b"\x89PNG\r\n\x1a\n"
    finally:
        server.shutdown()
        server.server_close()
