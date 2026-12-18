"""Cloudflare Quick Tunnel manager for public HTTPS QR sharing (4G/5G compatible)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from app.core.config import get_project_root
from app.core.logger import get_logger

logger = get_logger("sharing.tunnel")

_TRYCLOUDFLARE_RE = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")


class CloudflareTunnelManager:
    """Runs cloudflared in the background to expose the local Waitress server over HTTPS."""

    def __init__(self, cloudflared_path: str = "tools/cloudflared.exe") -> None:
        self.configured_path = cloudflared_path
        self._proc: subprocess.Popen | None = None
        self._reader_thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._url_ready_event = threading.Event()
        self._public_url: str = ""
        self._last_error: str = ""
        self._local_port: int = 8080

    def resolve_binary(self) -> Path | None:
        p = Path(self.configured_path)
        if not p.is_absolute():
            p = get_project_root() / p
        if p.is_file():
            return p
        which = shutil.which("cloudflared")
        return Path(which) if which else None

    @property
    def public_url(self) -> str:
        with self._lock:
            return self._public_url

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def start(self, local_port: int) -> bool:
        """Start cloudflared tunnel asynchronously pointing to 127.0.0.1:<local_port>."""
        self.stop()
        binary = self.resolve_binary()
        if binary is None:
            msg = (
                "Chưa tìm thấy cloudflared.exe (tại tools/cloudflared.exe hoặc PATH). "
                "Không thể tạo link QR Public."
            )
            with self._lock:
                self._last_error = msg
            logger.warning(msg)
            return False

        self._local_port = local_port
        self._url_ready_event.clear()
        with self._lock:
            self._public_url = ""
            self._last_error = ""

        cmd = [
            str(binary),
            "tunnel",
            "--no-autoupdate",
            "--url",
            f"http://127.0.0.1:{local_port}",
        ]
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
        except Exception as exc:
            with self._lock:
                self._last_error = f"Không khởi chạy được cloudflared: {exc}"
            logger.error("Failed to start cloudflared: %s", exc)
            return False

        with self._lock:
            self._proc = proc

        self._reader_thread = threading.Thread(
            target=self._read_output,
            args=(proc,),
            name="CloudflaredLogReader",
            daemon=True,
        )
        self._reader_thread.start()
        logger.info("Started cloudflared tunnel targeting http://127.0.0.1:%d", local_port)
        return True

    def _read_output(self, proc: subprocess.Popen) -> None:
        assert proc.stdout is not None
        try:
            for line in proc.stdout:
                text = line.strip()
                if not text:
                    continue
                match = _TRYCLOUDFLARE_RE.search(text)
                if match:
                    url = match.group(0)
                    with self._lock:
                        self._public_url = url
                        self._last_error = ""
                    self._url_ready_event.set()
                    logger.info("Public Cloudflare Tunnel URL ready: %s", url)
                elif "ERR" in text or "failed" in text.lower():
                    logger.debug("cloudflared: %s", text)
        except Exception as exc:
            logger.debug("cloudflared log reader ended: %s", exc)
        finally:
            if proc.poll() is not None and not self.public_url:
                with self._lock:
                    if not self._last_error:
                        self._last_error = f"cloudflared đã thoát sớm (mã {proc.returncode}). Kiểm tra kết nối Internet."
                self._url_ready_event.set()

    def wait_for_url(self, timeout_sec: float = 12.0) -> str:
        """Wait up to timeout_sec for the public HTTPS URL to be assigned."""
        self._url_ready_event.wait(timeout=timeout_sec)
        return self.public_url

    def stop(self) -> None:
        with self._lock:
            proc = self._proc
            self._proc = None
            self._public_url = ""
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=3.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        self._url_ready_event.clear()
