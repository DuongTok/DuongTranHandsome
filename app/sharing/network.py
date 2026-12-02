"""LAN IPv4 detection and Windows Firewall diagnostic utilities."""

from __future__ import annotations

import ipaddress
import socket
import subprocess
import sys
from typing import Any


def _is_usable_lan_ip(ip_str: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if ip_obj.version != 4 or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_unspecified:
        return False
    return True


def detect_lan_ip(preferred_ip: str = "") -> tuple[str, bool]:
    """Return (best_ipv4, is_valid_lan). Never returns localhost as valid LAN."""
    if preferred_ip.strip():
        candidate = preferred_ip.strip()
        if _is_usable_lan_ip(candidate):
            return candidate, True

    # Primary check: route lookup via UDP socket (no traffic sent)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.5)
            s.connect(("8.8.8.8", 80))
            primary_ip = s.getsockname()[0]
            if _is_usable_lan_ip(primary_ip):
                return primary_ip, True
    except OSError:
        pass

    # Fallback: enumerate host interface addresses, preferring private Wi-Fi/LAN subnets
    candidates: list[str] = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, family=socket.AF_INET):
            ip_str = info[4][0]
            if _is_usable_lan_ip(ip_str) and ip_str not in candidates:
                candidates.append(ip_str)
    except OSError:
        pass

    for ip_str in candidates:
        if ipaddress.ip_address(ip_str).is_private:
            return ip_str, True
    if candidates:
        return candidates[0], True

    return "", False


def check_windows_firewall_status(port: int) -> dict[str, Any]:
    """Inspect Windows Firewall profile/rule hints without mutating system state."""
    if not sys.platform.startswith("win"):
        return {"supported": False, "status": "Không phải Windows", "hint": ""}

    rule_name = f"DigitalPhotobooth_{port}"
    try:
        proc = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", f"name={rule_name}"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        has_rule = proc.returncode == 0 and rule_name in (proc.stdout or "")
        hint = (
            f"Đã phát hiện rule Firewall '{rule_name}'."
            if has_rule
            else (
                f"Chưa thấy rule riêng cho cổng {port}. Nếu điện thoại không truy cập được, "
                f"hãy mở cổng TCP {port} trong Windows Defender Firewall (hoặc chạy PowerShell Admin: "
                f'netsh advfirewall firewall add rule name="{rule_name}" dir=in action=allow protocol=TCP localport={port}).'
            )
        )
        return {"supported": True, "has_custom_rule": has_rule, "hint": hint}
    except Exception as exc:
        return {"supported": True, "has_custom_rule": False, "hint": f"Không kiểm tra được Firewall: {exc}"}
