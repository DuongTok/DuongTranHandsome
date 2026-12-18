"""Flask + Waitress photo sharing server with Public HTTPS Tunnel (4G/5G) & LAN fallback."""

from __future__ import annotations

import html
import threading
from pathlib import Path
from typing import Any

from flask import Flask, abort, render_template_string, request, send_file
from waitress import create_server

from app.core.config import SharingConfig
from app.core.logger import get_logger
from app.core.models import SessionMetadata, SessionStatus
from app.core.session_manager import SessionManager
from app.sharing.base import ShareProvider
from app.sharing.network import check_windows_firewall_status, detect_lan_ip
from app.sharing.tunnel import CloudflareTunnelManager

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
      padding: 18px 14px 44px;
    }
    .container {
      max-width: 560px;
      margin: 0 auto;
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(125, 211, 252, 0.25);
      border-radius: 22px;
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
      margin-bottom: 16px;
    }
    .preview-wrap img {
      max-width: 100%;
      max-height: 70vh;
      border-radius: 10px;
      display: inline-block;
    }
    .btn-primary {
      display: block;
      width: 100%;
      padding: 16px;
      border: none;
      border-radius: 14px;
      background: #0EA5E9;
      color: #FFFFFF;
      font-weight: 800;
      font-size: 1.08rem;
      text-align: center;
      text-decoration: none;
      margin-bottom: 10px;
      cursor: pointer;
      box-shadow: 0 8px 20px rgba(14, 165, 233, 0.35);
    }
    .btn-primary:active { transform: scale(0.98); }
    .btn-share {
      display: none;
      width: 100%;
      padding: 13px;
      border: 1px solid rgba(125, 211, 252, 0.45);
      border-radius: 14px;
      background: rgba(56, 189, 248, 0.18);
      color: #E0F2FE;
      font-weight: 700;
      font-size: 0.98rem;
      text-align: center;
      margin-bottom: 16px;
      cursor: pointer;
    }
    .originals-title {
      font-size: 0.95rem;
      font-weight: 700;
      color: #E0F2FE;
      margin: 14px 0 10px;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 10px;
    }
    .card {
      background: rgba(15, 23, 42, 0.72);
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
      font-size: 0.82rem;
      color: #CBD5E1;
      text-align: center;
      line-height: 1.45;
    }
  </style>
</head>
<body>
  <div class="container">
    <h1>{{ event_name }}</h1>
    <div class="meta">Phiên chụp: {{ session_id }} &bull; {{ created_at }}</div>

    {% if has_final %}
    <div class="preview-wrap">
      <img id="finalImg" src="/s/{{ token }}/final" alt="Ảnh Photobooth đã ghép" />
    </div>
    <a class="btn-primary" href="/s/{{ token }}/final?download=1" download="photobooth_{{ session_id }}.jpg">
      ⬇ LƯU ẢNH VỀ MÁY (DOWNLOAD PHOTO)
    </a>
    <button id="shareBtn" class="btn-share" type="button">
      📤 Lưu thẳng vào Thư viện ảnh / Chia sẻ
    </button>
    {% endif %}

    {% if originals %}
    <div class="originals-title">Ảnh gốc trong lượt chụp ({{ originals|length }} ảnh):</div>
    <div class="grid">
      {% for name in originals %}
      <div class="card">
        <img src="/s/{{ token }}/original/{{ name }}" alt="{{ name }}" />
        <a class="btn-small" href="/s/{{ token }}/original/{{ name }}?download=1" download="{{ session_id }}_{{ name }}">
          ⬇ Lưu {{ name }}
        </a>
      </div>
      {% endfor %}
    </div>
    {% endif %}

    <div class="note">
      Hãy bấm nút <b>LƯU ẢNH VỀ MÁY</b> ngay để lưu ảnh vào điện thoại.<br />
      Trên iPhone (Safari), bạn cũng có thể nhấn giữ vào ảnh rồi chọn <b>Lưu vào Ảnh</b>.
    </div>
  </div>

  <script>
    (function () {
      const shareBtn = document.getElementById("shareBtn");
      if (!shareBtn || !navigator.share || !navigator.canShare) return;
      shareBtn.style.display = "block";
      shareBtn.addEventListener("click", async () => {
        try {
          shareBtn.disabled = true;
          shareBtn.textContent = "Đang chuẩn bị ảnh...";
          const res = await fetch("/s/{{ token }}/final");
          const blob = await res.blob();
          const file = new File([blob], "photobooth_{{ session_id }}.jpg", { type: "image/jpeg" });
          if (navigator.canShare({ files: [file] })) {
            await navigator.share({ files: [file], title: "{{ event_name }}" });
          } else {
            window.location.href = "/s/{{ token }}/final?download=1";
          }
        } catch (err) {
          if (err && err.name !== "AbortError") {
            window.location.href = "/s/{{ token }}/final?download=1";
          }
        } finally {
          shareBtn.disabled = false;
          shareBtn.textContent = "📤 Lưu thẳng vào Thư viện ảnh / Chia sẻ";
        }
      });
    })();
  </script>
</body>
</html>
"""


_RETAKEN_PAGE = (
    '<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8" />'
    '<meta name="viewport" content="width=device-width, initial-scale=1.0" />'
    '<title>Lượt chụp đã được chụp lại</title></head>'
    '<body style="font-family:sans-serif;background:#0B192C;color:#F8FAFC;text-align:center;padding:40px 18px">'
    '<h2>Lượt chụp này đã được chụp lại</h2>'
    '<p>Vui lòng quét <b>mã QR mới</b> trên màn hình Photobooth để nhận ảnh.</p></body></html>'
)


class LanShareProvider(ShareProvider):
    """Serves isolated per-session photos via Waitress + automatic Public Cloudflare Tunnel."""

    def __init__(self, session_manager: SessionManager, sharing_cfg: SharingConfig) -> None:
        self.session_manager = session_manager
        self.sharing_cfg = sharing_cfg
        self._app = self._build_flask_app()
        self._server = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._lock = threading.Lock()
        self._bound_port: int = sharing_cfg.port
        self.tunnel = CloudflareTunnelManager(sharing_cfg.cloudflared_path)

    def _build_flask_app(self) -> Flask:
        app = Flask("photobooth_share")

        @app.route("/")
        def index():
            return (
                "<h3>Digital Photobooth</h3>"
                "<p>Vui lòng quét mã QR riêng của lượt chụp để xem và lưu ảnh.</p>",
                403,
            )

        @app.route("/health")
        def health():
            return {"status": "ok", "mode": self.sharing_cfg.mode}

        @app.route("/s/<token>")
        def session_page(token: str):
            found = self.session_manager.find_by_token(token)
            if found is None:
                abort(404)
            meta, session_dir = found
            if meta.status == SessionStatus.RETAKEN.value:
                return _RETAKEN_PAGE, 410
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
            if meta.status == SessionStatus.RETAKEN.value:
                return _RETAKEN_PAGE, 410
            if not meta.final_photo:
                abort(404)
            file_path = (session_dir / meta.final_photo).resolve()
            if not file_path.is_file() or file_path.parent != session_dir.resolve():
                abort(404)
            as_attach = request.args.get("download") == "1"
            resp = send_file(
                file_path,
                mimetype="image/jpeg",
                as_attachment=as_attach,
                download_name=f"photobooth_{meta.session_id}.jpg",
            )
            resp.headers["Cache-Control"] = "no-store"
            return resp

        @app.route("/s/<token>/original/<filename>")
        def serve_original(token: str, filename: str):
            found = self.session_manager.find_by_token(token)
            if found is None:
                abort(404)
            meta, session_dir = found
            if meta.status == SessionStatus.RETAKEN.value:
                return _RETAKEN_PAGE, 410
            if filename not in meta.original_photos:
                abort(404)
            file_path = (session_dir / filename).resolve()
            if not file_path.is_file() or file_path.parent != session_dir.resolve():
                abort(404)
            as_attach = request.args.get("download") == "1"
            resp = send_file(
                file_path,
                mimetype="image/jpeg",
                as_attachment=as_attach,
                download_name=f"{meta.session_id}_{filename}",
            )
            resp.headers["Cache-Control"] = "no-store"
            return resp

        return app

    @property
    def test_client(self):
        return self._app.test_client()

    @property
    def port(self) -> int:
        return self._bound_port

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            server = None
            wanted = int(self.sharing_cfg.port)
            # Cổng bị app khác chiếm (Zalo, Skype, một bản photobooth cũ đang chạy...)
            # -> thử vài cổng kế tiếp thay vì làm app crash ngay lúc khởi động.
            candidates = [wanted] if wanted == 0 else [wanted + i for i in range(10)]
            last_exc: Exception | None = None
            for port in candidates:
                try:
                    server = create_server(self._app, host="0.0.0.0", port=port, threads=8)
                    break
                except OSError as exc:
                    last_exc = exc
                    logger.warning("Port %d đang bận (%s), thử cổng khác...", port, exc)
            if server is None:
                logger.error("Không mở được máy chủ chia sẻ: %s", last_exc)
                return
            self._bound_port = int(server.effective_port)
            self._server = server
            self._running = True
            self._thread = threading.Thread(
                target=self._run_server_loop,
                name="PhotoboothShareServer",
                daemon=True,
            )
            self._thread.start()
            logger.info("Share server started on 0.0.0.0:%d (mode=%s)", self._bound_port, self.sharing_cfg.mode)

        if self.sharing_cfg.mode == "public":
            self.tunnel.configured_path = self.sharing_cfg.cloudflared_path
            self.tunnel.start(self._bound_port)

    def restart_tunnel(self) -> bool:
        """Manually restart the Cloudflare Public Tunnel."""
        self.tunnel.configured_path = self.sharing_cfg.cloudflared_path
        if self._running and self.sharing_cfg.mode == "public":
            return self.tunnel.start(self._bound_port)
        return False

    def _run_server_loop(self) -> None:
        try:
            if self._server is not None:
                self._server.run()
        except Exception as exc:
            logger.error("Share server stopped with error: %s", exc)
        finally:
            self._running = False

    def stop(self) -> None:
        self.tunnel.stop()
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

    def get_current_base_url(self) -> tuple[str, bool, str]:
        """Return (base_url, is_valid, active_mode: 'public'|'lan'|'none')."""
        if self.sharing_cfg.mode == "public":
            pub = self.tunnel.public_url
            if not pub and self.tunnel.is_running():
                pub = self.tunnel.wait_for_url(timeout_sec=6.0)
            if pub:
                return pub.rstrip("/"), True, "public"
            if not self.sharing_cfg.fallback_to_lan:
                return "", False, "none"

        lan_ip, is_valid = detect_lan_ip(self.sharing_cfg.manual_ip)
        if is_valid and lan_ip:
            return f"http://{lan_ip}:{self._bound_port}", True, "lan"
        return "", False, "none"

    def build_session_url(self, metadata: SessionMetadata, session_dir: Path) -> str:
        base_url, is_valid, _mode = self.get_current_base_url()
        if not is_valid:
            raise RuntimeError(
                "Không thể tạo URL chia sẻ QR (chưa có kết nối Cloudflare Public Tunnel hoặc IP LAN). "
                "Vui lòng kiểm tra kết nối Internet của laptop."
            )
        return f"{base_url}/s/{metadata.token}"

    def get_status(self) -> dict[str, Any]:
        lan_ip, is_valid = detect_lan_ip(self.sharing_cfg.manual_ip)
        pub_url = self.tunnel.public_url
        active_mode = "public" if (self.sharing_cfg.mode == "public" and pub_url) else ("lan" if is_valid else "none")
        base_url = pub_url if active_mode == "public" else (f"http://{lan_ip}:{self._bound_port}" if is_valid else "")
        fw = check_windows_firewall_status(self._bound_port)
        return {
            "mode": self.sharing_cfg.mode,
            "active_mode": active_mode,
            "running": self._running,
            "port": self._bound_port,
            "public_url": pub_url,
            "tunnel_running": self.tunnel.is_running(),
            "tunnel_error": self.tunnel.last_error,
            "lan_ip": lan_ip,
            "lan_ip_valid": is_valid,
            "base_url": base_url,
            "firewall": fw,
        }
