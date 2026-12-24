"""Clean dark-mode local Web UI (tickerbar studio) using Python stdlib http.server."""

from __future__ import annotations

import base64
import io
import json
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from tickerbar.export import export_animation
from tickerbar.models import TickerConfig
from tickerbar.renderer import TickerRenderer
from tickerbar.themes import default_chapters_for_theme, default_items_for_theme, list_themes

STUDIO_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>tickerbar studio</title>
  <style>
    :root {
      --bg: #090c12;
      --panel: #111622;
      --panel-2: #171e2e;
      --border: rgba(255,255,255,0.09);
      --text: #eef2f8;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-2: #f59e0b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 16px 28px;
      border-bottom: 1px solid var(--border);
      background: rgba(17,22,34,0.85);
      backdrop-filter: blur(8px);
      position: sticky;
      top: 0;
      z-index: 10;
    }
    .brand { display: flex; align-items: center; gap: 12px; }
    .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 12px var(--accent); }
    h1 { margin: 0; font-size: 18px; letter-spacing: 0.04em; }
    .sub { color: var(--muted); font-size: 13px; }
    .layout {
      display: grid;
      grid-template-columns: 380px 1fr;
      gap: 20px;
      padding: 20px 28px 36px;
      max-width: 1680px;
      margin: 0 auto;
    }
    @media (max-width: 980px) { .layout { grid-template-columns: 1fr; } }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
    }
    .card h2 {
      margin: 0 0 14px;
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--accent);
    }
    .field { margin-bottom: 12px; }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 5px; }
    select, input[type="text"], input[type="number"], textarea {
      width: 100%;
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 8px;
      color: var(--text);
      padding: 8px 10px;
      font-size: 13px;
      font-family: inherit;
    }
    textarea {
      font-family: "JetBrains Mono", ui-monospace, monospace;
      font-size: 12px;
      min-height: 170px;
      resize: vertical;
    }
    input[type="range"] { width: 100%; accent-color: var(--accent); }
    .check { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text); margin: 8px 0; }
    .preview-stage {
      min-height: 220px;
      border-radius: 10px;
      border: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
      overflow: hidden;
      background-image:
        linear-gradient(45deg, #151b28 25%, transparent 25%),
        linear-gradient(-45deg, #151b28 25%, transparent 25%),
        linear-gradient(45deg, transparent 75%, #151b28 75%),
        linear-gradient(-45deg, transparent 75%, #151b28 75%);
      background-size: 20px 20px;
      background-position: 0 0, 0 10px, 10px -10px, -10px 0px;
      background-color: #0d111a;
    }
    .preview-stage img { max-width: 100%; height: auto; border-radius: 4px; box-shadow: 0 14px 36px rgba(0,0,0,0.45); }
    .toolbar { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; align-items: center; }
    button {
      background: var(--panel-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 9px 14px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }
    button.primary { background: var(--accent); color: #06101a; border-color: transparent; }
    button:hover { filter: brightness(1.1); }
    #status { font-size: 12px; color: var(--muted); margin-left: auto; }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <div class="dot"></div>
      <h1>TICKERBAR STUDIO</h1>
      <span class="sub">Broadcast Tickers, Crawlers &amp; Chapter Progress Bars</span>
    </div>
    <span class="sub">v1.0.0 • Local CPU Renderer</span>
  </header>

  <main class="layout">
    <section class="card">
      <h2>Configuration</h2>
      <div class="field">
        <label for="theme">Theme / Mode</label>
        <select id="theme"></select>
      </div>
      <div class="row">
        <div class="field">
          <label for="width">Width (px)</label>
          <input id="width" type="number" value="1920" min="480" max="3840" step="10" />
        </div>
        <div class="field">
          <label for="height">Bar Height (px)</label>
          <input id="height" type="number" value="92" min="48" max="240" step="2" />
        </div>
      </div>
      <div class="row">
        <div class="field">
          <label for="speed">Scroll Speed (px/s)</label>
          <input id="speed" type="number" value="150" min="0" max="600" step="5" />
        </div>
        <div class="field">
          <label for="fps">FPS</label>
          <input id="fps" type="number" value="30" min="10" max="60" />
        </div>
      </div>
      <div class="row">
        <div class="field">
          <label for="duration">Duration (sec)</label>
          <input id="duration" type="number" value="4.0" min="0.5" max="60" step="0.5" />
        </div>
        <div class="field">
          <label for="badge">Badge Text</label>
          <input id="badge" type="text" placeholder="Default theme badge" />
        </div>
      </div>
      <div class="field">
        <label for="clock">Clock / Right Label</label>
        <input id="clock" type="text" placeholder="Default theme clock" />
      </div>
      <label class="check"><input id="transparent" type="checkbox" checked /> Transparent alpha output (PNG / WebM)</label>
      <label class="check"><input id="alert_flash" type="checkbox" checked /> Broadcast alert wipe (broadcast-news)</label>
      <div class="field" style="margin-top:12px;">
        <label for="items_json">Items / Chapters JSON</label>
        <textarea id="items_json"></textarea>
      </div>
    </section>

    <section class="card">
      <h2>Live Preview &amp; Export</h2>
      <div class="preview-stage">
        <img id="preview_img" alt="Ticker preview" />
      </div>
      <div class="field" style="margin-top:14px;">
        <label for="time_slider">Scrub Time: <span id="time_val">0.50</span>s</label>
        <input id="time_slider" type="range" min="0" max="4" step="0.05" value="0.5" />
      </div>
      <div class="toolbar">
        <button class="primary" onclick="refreshPreview()">Render Preview</button>
        <button onclick="exportFile('png')">Export PNG</button>
        <button onclick="exportFile('gif')">Export GIF</button>
        <button onclick="exportFile('webm')">Export WebM (Alpha)</button>
        <button onclick="exportFile('mp4')">Export MP4</button>
        <span id="status">Ready</span>
      </div>
    </section>
  </main>

  <script>
    let themesData = [];
    async function init() {
      const res = await fetch('/api/themes');
      themesData = await res.json();
      const sel = document.getElementById('theme');
      themesData.forEach(t => {
        const opt = document.createElement('option');
        opt.value = t.id;
        opt.textContent = t.name + ' (' + t.id + ')';
        sel.appendChild(opt);
      });
      sel.addEventListener('change', onThemeChange);
      document.getElementById('time_slider').addEventListener('input', e => {
        document.getElementById('time_val').textContent = parseFloat(e.target.value).toFixed(2);
        refreshPreview();
      });
      onThemeChange();
    }

    function onThemeChange() {
      const t = themesData.find(x => x.id === document.getElementById('theme').value);
      if (!t) return;
      document.getElementById('height').value = t.default_height;
      document.getElementById('speed').value = t.default_speed;
      const isTimeline = (t.mode === 'timeline' || t.mode === 'chapters');
      document.getElementById('items_json').value = JSON.stringify(
        isTimeline ? t.default_chapters : t.default_items, null, 2
      );
      refreshPreview();
    }

    function buildPayload() {
      const themeId = document.getElementById('theme').value;
      const t = themesData.find(x => x.id === themeId);
      const isTimeline = t && (t.mode === 'timeline' || t.mode === 'chapters');
      let parsed = [];
      try { parsed = JSON.parse(document.getElementById('items_json').value); } catch (e) {}
      const dur = parseFloat(document.getElementById('duration').value) || 4.0;
      document.getElementById('time_slider').max = dur;
      return {
        theme: themeId,
        width: parseInt(document.getElementById('width').value, 10) || 1920,
        height: parseInt(document.getElementById('height').value, 10) || 92,
        scroll_speed: parseFloat(document.getElementById('speed').value) || 140,
        fps: parseInt(document.getElementById('fps').value, 10) || 30,
        duration: dur,
        badge_text: document.getElementById('badge').value.trim(),
        clock_text: document.getElementById('clock').value.trim(),
        transparent: document.getElementById('transparent').checked,
        alert_flash: document.getElementById('alert_flash').checked,
        items: isTimeline ? [] : parsed,
        chapters: isTimeline ? parsed : [],
        time_sec: parseFloat(document.getElementById('time_slider').value) || 0.0
      };
    }

    async function refreshPreview() {
      const st = document.getElementById('status');
      st.textContent = 'Rendering...';
      const res = await fetch('/api/preview', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(buildPayload())
      });
      const data = await res.json();
      if (data.image_base64) {
        document.getElementById('preview_img').src = 'data:image/png;base64,' + data.image_base64;
        st.textContent = 'Rendered ' + data.width + 'x' + data.height + 'px';
      } else {
        st.textContent = data.error || 'Error';
      }
    }

    async function exportFile(fmt) {
      const st = document.getElementById('status');
      st.textContent = 'Exporting ' + fmt.toUpperCase() + '...';
      const payload = buildPayload();
      payload.format = fmt;
      const res = await fetch('/api/export', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(payload)
      });
      if (!res.ok) {
        st.textContent = 'Export failed';
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'tickerbar-' + payload.theme + '.' + fmt;
      a.click();
      URL.revokeObjectURL(url);
      st.textContent = 'Downloaded ' + fmt.toUpperCase();
    }

    init();
  </script>
</body>
</html>
"""


def _themes_payload() -> list[dict[str, Any]]:
    out = []
    for t in list_themes():
        out.append(
            {
                "id": t.id,
                "name": t.name,
                "tagline": t.tagline,
                "mode": t.mode,
                "default_badge": t.default_badge,
                "default_sub_badge": t.default_sub_badge,
                "default_clock": t.default_clock,
                "default_height": t.default_height,
                "default_speed": t.default_speed,
                "default_items": [i.to_dict() for i in default_items_for_theme(t.id)],
                "default_chapters": [c.to_dict() for c in default_chapters_for_theme(t.id)],
            }
        )
    return out


class StudioHandler(BaseHTTPRequestHandler):
    """HTTP request handler for tickerbar studio."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, obj: Any, status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            body = STUDIO_HTML.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/api/themes":
            self._send_json(_themes_payload())
            return
        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        try:
            payload = self._read_json()
        except Exception as exc:
            self._send_json({"error": f"Invalid JSON: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            return

        if self.path == "/api/preview":
            try:
                t = float(payload.pop("time_sec", 0.0))
                cfg = TickerConfig.from_dict(payload)
                frame = TickerRenderer(cfg).render_frame(t)
                buf = io.BytesIO()
                frame.save(buf, format="PNG")
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                self._send_json({"image_base64": b64, "width": frame.width, "height": frame.height})
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if self.path == "/api/export":
            try:
                fmt = str(payload.pop("format", "png")).lower()
                t = float(payload.pop("time_sec", 0.0))
                cfg = TickerConfig.from_dict(payload)
                with tempfile.TemporaryDirectory() as tmpdir:
                    out_path = Path(tmpdir) / f"ticker.{fmt}"
                    export_animation(cfg, out_path, fmt=fmt, time_sec=t)
                    data = out_path.read_bytes()
                mime = {
                    "png": "image/png",
                    "gif": "image/gif",
                    "webm": "video/webm",
                    "mp4": "video/mp4",
                }.get(fmt, "application/octet-stream")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)


def create_studio_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer serving the tickerbar studio UI."""
    return ThreadingHTTPServer((host, port), StudioHandler)


def run_studio(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Start the local tickerbar studio server and block until interrupted."""
    server = create_studio_server(host, port)
    print(f"tickerbar studio running at http://{host}:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
