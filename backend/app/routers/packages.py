from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field

from ..db import (
    get_tenant_by_id,
    create_package,
    list_packages,
    update_package,
    delete_package,
)

from ..auth import require_scope

router = APIRouter()

class PackageIn(BaseModel):
    name: str
    price: float = Field(gt=0)
    duration_days: int = Field(gt=0)
    mikrotik_profile_name: str

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Home 10Mbps",
                "price": 500.0,
                "duration_days": 30,
                "mikrotik_profile_name": "10M_Profile"
            }
        }

class PackageOut(PackageIn):
    id: int

@router.get("/tenants/{tenant_id}/packages", response_model=list[PackageOut])
def packages_list(tenant_id: int):
    if not get_tenant_by_id(tenant_id):
        raise HTTPException(404, "Tenant not found")
    return list_packages(tenant_id)

@router.post("/tenants/{tenant_id}/packages", dependencies=[Depends(require_scope(["admin"]))])
def packages_create(tenant_id: int, payload: PackageIn):
    if not get_tenant_by_id(tenant_id):
        raise HTTPException(404, "Tenant not found")
    pid = create_package(tenant_id, payload.name, payload.price, payload.duration_days, payload.mikrotik_profile_name)
    return {"id": pid}

@router.put("/tenants/{tenant_id}/packages/{package_id}", dependencies=[Depends(require_scope(["admin"]))])
def packages_update(tenant_id: int, package_id: int, payload: PackageIn):
    if not get_tenant_by_id(tenant_id):
        raise HTTPException(404, "Tenant not found")
    ok = update_package(package_id, tenant_id, payload.name, payload.price, payload.duration_days, payload.mikrotik_profile_name)
    if not ok:
        raise HTTPException(404, "Package not found")
    return {"ok": True}

@router.delete("/tenants/{tenant_id}/packages/{package_id}", dependencies=[Depends(require_scope(["admin"]))])
def packages_delete(tenant_id: int, package_id: int):
    if not get_tenant_by_id(tenant_id):
        raise HTTPException(404, "Tenant not found")
    ok = delete_package(package_id, tenant_id)
    if not ok:
        raise HTTPException(404, "Package not found")
    return {"ok": True}
