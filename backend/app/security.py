import ipaddress
from typing import List
from fastapi import Request
from .config import settings


def parse_allowlist() -> List[ipaddress._BaseNetwork]:
    nets: List[ipaddress._BaseNetwork] = []
    raw = settings.callback_allowlist or ""
    for token in [t.strip() for t in raw.split(",") if t.strip()]:
        try:
            # If single IP, treat as /32 or /128
            if "/" not in token:
                net = ipaddress.ip_network(token + ("/32" if ":" not in token else "/128"), strict=False)
            else:
                net = ipaddress.ip_network(token, strict=False)
            nets.append(net)
        except Exception:
            # ignore invalid entries
            pass
    return nets


def get_client_ip(request: Request) -> str:
    # Prefer X-Forwarded-For (first IP)
    xff = request.headers.get("x-forwarded-for")
    if xff:
        first = xff.split(",")[0].strip()
        return first
    return request.client.host if request.client else ""


def is_ip_allowed(ip: str) -> bool:
    nets = parse_allowlist()
    if not nets:
        return True
    try:
        addr = ipaddress.ip_address(ip)
    except Exception:
        return False
    return any(addr in net for net in nets)
