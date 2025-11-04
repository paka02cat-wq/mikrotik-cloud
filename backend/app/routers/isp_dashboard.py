from typing import Annotated
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel

from ..db import (
    get_tenant_analytics,
    list_tenant_transactions,
    list_customers,
    get_tenant_by_id,
)
from .auth import require_role, get_current_user

router = APIRouter()


def get_tenant_id_from_user(user: dict) -> int:
    """Extract and validate tenant_id from ISP admin user."""
    tenant_id = user.get("tenant_id")
    if not tenant_id:
        raise HTTPException(403, "ISP admin must be associated with a tenant")
    return tenant_id


@router.get("/analytics")
def get_isp_analytics(current_user: Annotated[dict, Depends(require_role(["isp_admin"]))]):
    """
    ISP-specific analytics dashboard.
    Returns:
      - monthly_revenue: Last 30 days successful payments
      - active_customers: Customers with unexpired service
      - total_customers: All registered customers
      - payment_success_rate: Success percentage for last 30 days
    """
    tenant_id = get_tenant_id_from_user(current_user)
    return get_tenant_analytics(tenant_id)


@router.get("/customers")
def get_customers(
    current_user: Annotated[dict, Depends(require_role(["isp_admin"]))],
    search: str = Query(None, description="Search by name, phone, or username")
):
    """
    List all customers for this ISP.
    Optionally filter by search term (name, phone, or username).
    """
    tenant_id = get_tenant_id_from_user(current_user)
    customers = list_customers(tenant_id)
    
    # Apply search filter if provided
    if search:
        search_lower = search.lower()
        customers = [
            c for c in customers
            if search_lower in c.get("name", "").lower()
            or search_lower in c.get("phone", "").lower()
            or search_lower in c.get("username", "").lower()
        ]
    
    return customers


@router.get("/transactions")
def get_transactions(
    current_user: Annotated[dict, Depends(require_role(["isp_admin"]))],
    limit: int = Query(100, le=1000),
    offset: int = Query(0, ge=0)
):
    """
    List M-Pesa transactions for this ISP.
    Paginated with limit and offset.
    """
    tenant_id = get_tenant_id_from_user(current_user)
    return list_tenant_transactions(tenant_id, limit=limit, offset=offset)


@router.get("/info")
def get_tenant_info(current_user: Annotated[dict, Depends(require_role(["isp_admin"]))]):
    """Get ISP tenant information."""
    tenant_id = get_tenant_id_from_user(current_user)
    tenant = get_tenant_by_id(tenant_id)
    
    if not tenant:
        raise HTTPException(404, "Tenant not found")
    
    # Return safe fields (exclude sensitive credentials)
    return {
        "id": tenant["id"],
        "name": tenant["name"],
        "mpesa_shortcode": tenant["mpesa_shortcode"],
        "contact_email": tenant.get("contact_email"),
        "contact_phone": tenant.get("contact_phone"),
        "access_model": tenant.get("access_model"),
        "status": tenant.get("status"),
        "created_at": tenant.get("created_at"),
    }
