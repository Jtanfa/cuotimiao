from __future__ import annotations

import ipaddress
import logging

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import Settings

logger = logging.getLogger(__name__)


def _normalize_ip(value: str):
    try:
        ip = ipaddress.ip_address(value.strip())
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        return ip.ipv4_mapped
    return ip


def is_ip_allowed(client_ip: str, allowed_specs: list[str]) -> bool:
    ip = _normalize_ip(client_ip)
    if ip is None:
        return False

    for spec in allowed_specs:
        spec = spec.strip()
        if not spec:
            continue
        if spec == "*":
            return True

        if "/" in spec:
            try:
                network = ipaddress.ip_network(spec, strict=False)
            except ValueError:
                continue
            if ip.version == network.version and ip in network:
                return True
            continue

        allowed_ip = _normalize_ip(spec)
        if allowed_ip is not None and allowed_ip == ip:
            return True
    return False


def client_ip_from_request(request: Request, trust_proxy: bool) -> str | None:
    if trust_proxy:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


class IPAllowlistMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self.settings = settings

    async def dispatch(self, request: Request, call_next):
        if not self.settings.ip_allowlist_enabled:
            return await call_next(request)
        if request.url.path == "/health":
            return await call_next(request)

        client_ip = client_ip_from_request(request, self.settings.trust_proxy) or ""
        if is_ip_allowed(client_ip, self.settings.allowed_ips_list):
            return await call_next(request)

        logger.warning("拒绝未授权 IP 访问: %s %s", client_ip, request.url.path)
        return JSONResponse(
            status_code=403,
            content={
                "code": 14001,
                "msg": "IP 未授权",
                "data": {"clientIp": client_ip},
            },
        )
