from typing import Annotated
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel

from ..db import (
    get_global_analytics,
    get_tenants_with_stats,
    list_all_transactions,
    update_tenant_status,
    get_tenant_by_id,
)
from .auth import require_role, get_current_user
from .tenants import TenantCreate, create_tenant
from ..services.daraja import register_c2b
from ..config import settings
from ..ratelimit import allow_key

router = APIRouter()


class TenantStatusUpdate(BaseModel):
    status: str  # "active" | "suspended"


@router.get("/analytics")
def get_global_stats(current_user: Annotated[dict, Depends(require_role(["super_admin"]))]):
    """
    Global analytics dashboard for Super Admin.
    Returns:
      - total_revenue: Sum of all successful M-Pesa transactions
      - active_subscribers: Count of customers with unexpired service
      - active_isps: Count of active tenants
      - failed_txns_24h: Failed transactions in last 24 hours
    """
    return get_global_analytics()


@router.get("/isps")
def list_isps_with_stats(current_user: Annotated[dict, Depends(require_role(["super_admin"]))]):
    """
    List all ISPs/tenants with revenue and customer statistics.
    Each ISP includes:
      - Basic info (id, name, shortcode, status, email)
      - monthly_revenue: Last 30 days successful transaction sum
      - total_customers: All registered customers
      - active_customers: Customers with unexpired service
    """
    return get_tenants_with_stats()


@router.post("/isps/{tenant_id}/status")
def update_isp_status(
    tenant_id: int,
    req: TenantStatusUpdate,
    current_user: Annotated[dict, Depends(require_role(["super_admin"]))]
):
    """Activate or suspend an ISP tenant."""
    if req.status not in ["active", "suspended"]:
        raise HTTPException(400, "Status must be 'active' or 'suspended'")
    
    success = update_tenant_status(tenant_id, req.status)
    if not success:
        raise HTTPException(404, "Tenant not found")
    
    return {"ok": True, "tenant_id": tenant_id, "status": req.status}


@router.post("/isps/{tenant_id}/register-mpesa")
def register_isp_mpesa(
    tenant_id: int,
    current_user: Annotated[dict, Depends(require_role(["super_admin"]))]
):
    """
    Register ISP's M-Pesa ShortCode with Daraja API.
    Uses Super Admin's Daraja credentials to set callback URLs pointing to this platform.
    """
    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(404, "Tenant not found")
    
    if not settings.daraja_consumer_key or not settings.daraja_consumer_secret:
        raise HTTPException(400, "Daraja credentials not configured")
    
    # Build callback URLs
    if settings.public_base_url:
        validation_url = f"{settings.public_base_url}/api/mpesa/c2b/validate"
        confirmation_url = f"{settings.public_base_url}/api/mpesa/c2b/confirm"
    elif settings.mpesa_callback_url:
        validation_url = settings.mpesa_callback_url
        confirmation_url = settings.mpesa_callback_url
    else:
        raise HTTPException(400, "Set PUBLIC_BASE_URL or MPESA_CALLBACK_URL in environment")
    
    # Rate limit Daraja calls
    if not allow_key(
        key="daraja",
        limit=settings.daraja_rate_limit,
        window=settings.daraja_rate_window_sec,
    ):
        raise HTTPException(429, "Daraja registration throttled")
    
    resp = register_c2b(
        shortcode=tenant["mpesa_shortcode"],
        validation_url=validation_url,
        confirmation_url=confirmation_url
    )
    
    return {"ok": True, "tenant_id": tenant_id, "result": resp}


@router.get("/transactions")
def list_all_txns(
    current_user: Annotated[dict, Depends(require_role(["super_admin"]))],
    limit: int = Query(100, le=1000),
    offset: int = Query(0, ge=0)
):
    """
    Audit log: List all M-Pesa transactions across all ISPs.
    Includes tenant name for each transaction.
    """
    return list_all_transactions(limit=limit, offset=offset)


@router.post("/isps")
def onboard_new_isp(
    tenant: TenantCreate,
    current_user: Annotated[dict, Depends(require_role(["super_admin"]))]
):
    """
    Onboard a new ISP.
    Required fields:
      - name: ISP business name
      - mpesa_shortcode: Paybill/Till number (must be unique)
      - mikrotik_ip: Public IP of their MikroTik router
      - mikrotik_api_user: API username
      - mikrotik_api_pass: API password
      - contact_email: Primary contact email
      - contact_phone: Phone number (optional)
      - access_model: "hotspot", "pppoe", or "both"
    """
    tid = create_tenant(
        name=tenant.name,
        mpesa_shortcode=tenant.mpesa_shortcode,
        mikrotik_ip=tenant.mikrotik_ip,
        mikrotik_api_user=tenant.mikrotik_api_user,
        mikrotik_api_pass=tenant.mikrotik_api_pass,
        contact_email=tenant.contact_email if hasattr(tenant, 'contact_email') else None,
        contact_phone=tenant.contact_phone if hasattr(tenant, 'contact_phone') else None,
        access_model=tenant.access_model,
        mikrotik_port=tenant.mikrotik_port,
        mikrotik_use_ssl=tenant.mikrotik_use_ssl,
    )
    return {"id": tid, "message": "ISP onboarded successfully"}
