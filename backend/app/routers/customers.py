from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field

from ..db import (
    get_tenant_by_id,
    create_customer,
    list_customers,
    update_customer,
    delete_customer,
    customer_username_exists,
    customer_username_exists_excluding,
)

from ..auth import require_scope

router = APIRouter()

class CustomerIn(BaseModel):
    name: str
    phone: str
    username: str  # must match MikroTik username / BillRefNumber
    current_package_id: Optional[int] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Alice Doe",
                "phone": "254700000001",
                "username": "alice",
                "current_package_id": None
            }
        }

class CustomerOut(CustomerIn):
    id: int

@router.get("/tenants/{tenant_id}/customers", response_model=list[CustomerOut])
def customers_list(tenant_id: int):
    if not get_tenant_by_id(tenant_id):
        raise HTTPException(404, "Tenant not found")
    return list_customers(tenant_id)

@router.post("/tenants/{tenant_id}/customers", dependencies=[Depends(require_scope(["admin"]))])
def customers_create(tenant_id: int, payload: CustomerIn):
    if not get_tenant_by_id(tenant_id):
        raise HTTPException(404, "Tenant not found")
    if customer_username_exists(tenant_id, payload.username):
        raise HTTPException(409, "Username already exists for this tenant")
    cid = create_customer(tenant_id, payload.name, payload.phone, payload.username, payload.current_package_id)
    return {"id": cid}

@router.put("/tenants/{tenant_id}/customers/{customer_id}", dependencies=[Depends(require_scope(["admin"]))])
def customers_update(tenant_id: int, customer_id: int, payload: CustomerIn):
    if not get_tenant_by_id(tenant_id):
        raise HTTPException(404, "Tenant not found")
    if customer_username_exists_excluding(tenant_id, payload.username, customer_id):
        raise HTTPException(409, "Username already exists for this tenant")
    ok = update_customer(customer_id, tenant_id, payload.name, payload.phone, payload.username, payload.current_package_id)
    if not ok:
        raise HTTPException(404, "Customer not found")
    return {"ok": True}

@router.delete("/tenants/{tenant_id}/customers/{customer_id}", dependencies=[Depends(require_scope(["admin"]))])
def customers_delete(tenant_id: int, customer_id: int):
    if not get_tenant_by_id(tenant_id):
        raise HTTPException(404, "Tenant not found")
    ok = delete_customer(customer_id, tenant_id)
    if not ok:
        raise HTTPException(404, "Customer not found")
    return {"ok": True}
