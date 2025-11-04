from typing import Literal
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from ..db import create_tenant, get_tenant_by_id, list_tenants
from ..services.mikrotik import MikroTikService
from ..services.daraja import register_c2b
from ..config import settings
from ..ratelimit import allow_key

from ..auth import require_scope

router = APIRouter()

AccessModel = Literal["hotspot", "pppoe", "both"]

class TenantCreate(BaseModel):
    name: str
    mpesa_shortcode: str = Field(min_length=4)
    mikrotik_ip: str
    mikrotik_api_user: str
    mikrotik_api_pass: str
    contact_email: str | None = None
    contact_phone: str | None = None
    access_model: AccessModel = "hotspot"
    mikrotik_port: int = 8728
    mikrotik_use_ssl: bool = False

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Demo ISP",
                "mpesa_shortcode": "600123",
                "mikrotik_ip": "203.0.113.10",
                "mikrotik_api_user": "apiuser",
                "mikrotik_api_pass": "apipass",
                "contact_email": "admin@demoisp.com",
                "contact_phone": "+254700000000",
                "access_model": "both",
                "mikrotik_port": 8728,
                "mikrotik_use_ssl": False
            }
        }

class TenantId(BaseModel):
    id: int

class TenantListItem(BaseModel):
    id: int
    name: str
    mpesa_shortcode: str

@router.get("/", response_model=list[TenantListItem])
def get_all_tenants():
    """List all tenants (public for analytics dashboard)."""
    return list_tenants()

@router.post("/", response_model=TenantId, dependencies=[Depends(require_scope(["admin"]))])
def create(tenant: TenantCreate):
    tid = create_tenant(
        name=tenant.name,
        mpesa_shortcode=tenant.mpesa_shortcode,
        mikrotik_ip=tenant.mikrotik_ip,
        mikrotik_api_user=tenant.mikrotik_api_user,
        mikrotik_api_pass=tenant.mikrotik_api_pass,
        contact_email=tenant.contact_email,
        contact_phone=tenant.contact_phone,
        access_model=tenant.access_model,
        mikrotik_port=tenant.mikrotik_port,
        mikrotik_use_ssl=tenant.mikrotik_use_ssl,
    )
    return {"id": tid}

@router.post("/{tenant_id}/test-connection", dependencies=[Depends(require_scope(["admin"]))])
def test_connection(tenant_id: int):
    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(404, "Tenant not found")
    try:
        with MikroTikService(
            host=tenant["mikrotik_ip"],
            username=tenant["mikrotik_api_user"],
            password=tenant["mikrotik_api_pass"],
            port=int(tenant.get("mikrotik_port", 8728)),
        ) as mt:
            # Try fetching identity as a connectivity check
            ident = mt.api.get_resource('/system/identity').get()
            return {"ok": True, "identity": ident[0].get('name') if ident else None}
    except Exception as e:
        raise HTTPException(400, f"Connection failed: {e}")

@router.post("/{tenant_id}/register-mpesa", dependencies=[Depends(require_scope(["admin"]))])
def register_mpesa(tenant_id: int):
    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(404, "Tenant not found")
    if not settings.daraja_consumer_key or not settings.daraja_consumer_secret:
        raise HTTPException(400, "Daraja credentials not configured in environment")

    # Prefer base URL; if not provided, allow explicit callback URL
    if settings.public_base_url:
        validation_url = f"{settings.public_base_url}/api/mpesa/c2b/validate"
        confirmation_url = f"{settings.public_base_url}/api/mpesa/c2b/confirm"
    elif settings.mpesa_callback_url:
        # If single explicit URL provided, use same for both
        validation_url = settings.mpesa_callback_url
        confirmation_url = settings.mpesa_callback_url
    else:
        raise HTTPException(400, "Set PUBLIC_BASE_URL or MPESA_CALLBACK_URL in environment")

    # Rate limit Daraja registration calls
    if not allow_key(
        key="daraja",
        limit=settings.daraja_rate_limit,
        window=settings.daraja_rate_window_sec,
    ):
        raise HTTPException(429, "Daraja registration throttled")

    resp = register_c2b(shortcode=tenant["mpesa_shortcode"], validation_url=validation_url, confirmation_url=confirmation_url)
    return {"ok": True, "result": resp}
