"""Flask + Waitress LAN sharing server with strict per-session token isolation."""

from __future__ import annotations

import html
import threading
from pathlib import Path
from typing import Any

from flask import Flask, abort, render_template_string, request, send_file
from waitress import create_server

from app.core.config import SharingConfig
from app.core.logger import get_logger
from app.core.models import SessionMetadata
from app.core.session_manager import SessionManager
from app.sharing.base import ShareProvider
from app.sharing.network import check_windows_firewall_status, detect_lan_ip

logger = get_logger("sharing.lan")

_DOWNLOAD_PAGE_HTML = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{{ event_name }} - Nhận ảnh Photobooth</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: linear-gradient(160deg, #0B192C 0%, #1E3A5F 100%);
      color: #F8FAFC;
      min-height: 100vh;
      padding: 20px 14px 40px;
    }
    .container {
      max-width: 560px;
      margin: 0 auto;
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(125, 211, 252, 0.25);
      border-radius: 20px;
      padding: 20px;
      backdrop-filter: blur(8px);
    }
    h1 { margin: 0 0 6px; font-size: 1.35rem; text-align: center; color: #FFFFFF; }
    .meta { text-align: center; color: #BAE6FD; font-size: 0.9rem; margin-bottom: 16px; }
    .preview-wrap {
      background: #091322;
      border-radius: 14px;
      padding: 10px;
      text-align: center;
      margin-bottom: 18px;
    }
    .preview-wrap img {
      max-width: 100%;
      max-height: 68vh;
      border-radius: 10px;
      display: inline-block;
    }
    .btn-primary {
      display: block;
      width: 100%;
      padding: 16px;
      border-radius: 14px;
      background: #0EA5E9;
      color: #FFFFFF;
      font-weight: 700;
      font-size: 1.05rem;
      text-align: center;
      text-decoration: none;
      margin-bottom: 16px;
      box-shadow: 0 8px 20px rgba(14, 165, 233, 0.35);
    }
    .btn-primary:active { transform: scale(0.98); }
    .originals-title {
      font-size: 0.95rem;
      font-weight: 600;
      color: #E0F2FE;
      margin: 10px 0 10px;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 10px;
    }
    .card {
      background: rgba(15, 23, 42, 0.7);
      border-radius: 12px;
      padding: 8px;
      text-align: center;
      border: 1px solid rgba(255, 255, 255, 0.1);
    }
    .card img {
      width: 100%;
      height: 120px;
      object-fit: cover;
      border-radius: 8px;
      margin-bottom: 6px;
    }
    .btn-small {
      display: inline-block;
      width: 100%;
      padding: 8px 6px;
      border-radius: 8px;
      background: rgba(56, 189, 248, 0.22);
      color: #E0F2FE;
      font-size: 0.85rem;
      font-weight: 600;
      text-decoration: none;
    }
    .note {
      margin-top: 16px;
      font-size: 0.8rem;
      color: #94A3B8;
      text-align: center;
    }
  </style>
</head>
<body>
  <div class="container">
    <h1>{{ event_name }}</h1>
    <div class="meta">Phiên chụp: {{ session_id }} &bull; {{ created_at }}</div>

    {% if has_final %}
    <div class="preview-wrap">
      <img src="/s/{{ token }}/final" alt="Ảnh Photobooth đã ghép" />
    </div>
    <a class="btn-primary" href="/s/{{ token }}/final?download=1" download="photobooth_{{ session_id }}.jpg">
      DOWNLOAD PHOTO (Tải ảnh ghép)
    </a>
    {% endif %}

    {% if originals %}
    <div class="originals-title">Ảnh gốc trong lượt chụp ({{ originals|length }} ảnh):</div>
    <div class="grid">
      {% for name in originals %}
      <div class="card">
        <img src="/s/{{ token }}/original/{{ name }}" alt="{{ name }}" />
        <a class="btn-small" href="/s/{{ token }}/original/{{ name }}?download=1" download="{{ session_id }}_{{ name }}">
          Tải {{ name }}
        </a>
      </div>
      {% endfor %}
    </div>
    {% endif %}

    <div class="note">
      Kết nối qua mạng Wi-Fi nội bộ (LAN). Nếu không tải được trên iPhone/Android, hãy nhấn giữ vào ảnh và chọn Lưu ảnh.
    </div>
  </div>
</body>
</html>
"""


class LanShareProvider(ShareProvider):
    """Serves isolated per-session photos on the local Wi-Fi LAN using Flask + Waitress."""

    def __init__(self, session_manager: SessionManager, sharing_cfg: SharingConfig) -> None:
        self.session_manager = session_manager
        self.sharing_cfg = sharing_cfg
        self._app = self._build_flask_app()
        self._server = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._lock = threading.Lock()
        self._bound_port: int = sharing_cfg.port

    def _build_flask_app(self) -> Flask:
        app = Flask("photobooth_lan_share")

        @app.route("/")
        def index():
            # Never expose directory listings or list other guests' sessions
            return (
                "<h3>Digital Photobooth LAN Sharing</h3>"
                "<p>Vui lòng quét mã QR riêng của lượt chụp để xem và tải ảnh.</p>",
                403,
            )

        @app.route("/health")
        def health():
            return {"status": "ok", "mode": "lan"}

        @app.route("/s/<token>")
        def session_page(token: str):
            found = self.session_manager.find_by_token(token)
            if found is None:
                abort(404)
            meta, session_dir = found
            has_final = bool(meta.final_photo and (session_dir / meta.final_photo).is_file())
            originals = [
                name for name in meta.original_photos if (session_dir / name).is_file()
            ]
            return render_template_string(
                _DOWNLOAD_PAGE_HTML,
                event_name=html.escape(meta.event_name or "Digital Photobooth"),
                session_id=meta.session_id,
                created_at=meta.created_at,
                token=meta.token,
                has_final=has_final,
                originals=originals,
            )

        @app.route("/s/<token>/final")
        def serve_final(token: str):
            found = self.session_manager.find_by_token(token)
            if found is None:
                abort(404)
            meta, session_dir = found
            if not meta.final_photo:
                abort(404)
            file_path = (session_dir / meta.final_photo).resolve()
            if not file_path.is_file() or file_path.parent != session_dir.resolve():
                abort(404)
            as_attach = request.args.get("download") == "1"
            return send_file(
                file_path,
                mimetype="image/jpeg",
                as_attachment=as_attach,
                download_name=f"{meta.session_id}_final.jpg",
            )

        @app.route("/s/<token>/original/<filename>")
        def serve_original(token: str, filename: str):
            found = self.session_manager.find_by_token(token)
            if found is None:
                abort(404)
            meta, session_dir = found
            if filename not in meta.original_photos:
                abort(404)
            file_path = (session_dir / filename).resolve()
            if not file_path.is_file() or file_path.parent != session_dir.resolve():
                abort(404)
            as_attach = request.args.get("download") == "1"
            return send_file(
                file_path,
                mimetype="image/jpeg",
                as_attachment=as_attach,
                download_name=f"{meta.session_id}_{filename}",
            )

        return app

    @property
    def test_client(self):
        """Expose Flask test client for unit tests."""
        return self._app.test_client()

    @property
    def port(self) -> int:
        return self._bound_port

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            server = create_server(
                self._app,
                host="0.0.0.0",
                port=self.sharing_cfg.port,
                threads=6,
            )
            self._bound_port = int(server.effective_port)
            self._server = server
            self._running = True
            self._thread = threading.Thread(
                target=self._run_server_loop,
                name="PhotoboothLanServer",
                daemon=True,
            )
            self._thread.start()
            lan_ip, ok = detect_lan_ip(self.sharing_cfg.manual_ip)
            logger.info(
                "LAN Share Server started on 0.0.0.0:%d (LAN IP: %s, valid=%s)",
                self._bound_port,
                lan_ip or "none",
                ok,
            )

    def _run_server_loop(self) -> None:
        try:
            if self._server is not None:
                self._server.run()
        except Exception as exc:
            logger.error("LAN server stopped with error: %s", exc)
        finally:
            self._running = False

    def stop(self) -> None:
        with self._lock:
            if self._server is not None:
                try:
                    self._server.close()
                except Exception as exc:
                    logger.debug("Error closing Waitress server: %s", exc)
                self._server = None
            self._running = False
            if self._thread is not None and self._thread.is_alive():
                self._thread.join(timeout=2.0)
            self._thread = None

    def is_running(self) -> bool:
        return self._running

    def get_current_base_url(self) -> tuple[str, bool]:
        """Dynamically resolve the current LAN base URL (never uses localhost)."""
        lan_ip, is_valid = detect_lan_ip(self.sharing_cfg.manual_ip)
        if not is_valid or not lan_ip:
            return "", False
        return f"http://{lan_ip}:{self._bound_port}", True

    def build_session_url(self, metadata: SessionMetadata, session_dir: Path) -> str:
        base_url, is_valid = self.get_current_base_url()
        if not is_valid:
            raise RuntimeError(
                "Không tìm thấy địa chỉ IP LAN hợp lệ (không dùng localhost). "
                "Vui lòng kết nối laptop vào Wi-Fi hoặc nhập IP thủ công trong Admin."
            )
        return f"{base_url}/s/{metadata.token}"

    def get_status(self) -> dict[str, Any]:
        lan_ip, is_valid = detect_lan_ip(self.sharing_cfg.manual_ip)
        fw = check_windows_firewall_status(self._bound_port)
        return {
            "mode": "lan",
            "running": self._running,
            "port": self._bound_port,
            "lan_ip": lan_ip,
            "lan_ip_valid": is_valid,
            "base_url": f"http://{lan_ip}:{self._bound_port}" if is_valid else "",
            "firewall": fw,
        }
