from fastapi import APIRouter, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from .db import list_tenants, create_tenant, get_tenant_by_id
from .routers.tenants import test_connection as api_test_connection, register_mpesa as api_register_mpesa
from .routers.packages import packages_list, packages_create
from .routers.customers import customers_list, customers_create

router = APIRouter()
templates = Jinja2Templates(directory="backend/app/templates")

@router.get("/admin", response_class=HTMLResponse)
async def admin_index(request: Request):
    tenants = list_tenants()
    return templates.TemplateResponse("index.html", {"request": request, "tenants": tenants})

@router.get("/admin/tenants/new", response_class=HTMLResponse)
async def tenant_new_form(request: Request):
    return templates.TemplateResponse("tenant_new.html", {"request": request})

@router.post("/admin/tenants/new")
async def tenant_new(
    request: Request,
    name: str = Form(...),
    mpesa_shortcode: str = Form(...),
    mikrotik_ip: str = Form(...),
    mikrotik_api_user: str = Form(...),
    mikrotik_api_pass: str = Form(...),
    access_model: str = Form("hotspot"),
    mikrotik_port: int = Form(8728),
    mikrotik_use_ssl: bool = Form(False),
):
    create_tenant(
        name=name,
        mpesa_shortcode=mpesa_shortcode,
        mikrotik_ip=mikrotik_ip,
        mikrotik_api_user=mikrotik_api_user,
        mikrotik_api_pass=mikrotik_api_pass,
        access_model=access_model,
        mikrotik_port=mikrotik_port,
        mikrotik_use_ssl=mikrotik_use_ssl,
    )
    return RedirectResponse(url="/admin", status_code=303)

@router.post("/admin/tenants/{tenant_id}/test-connection")
async def tenant_test_connection(tenant_id: int):
    # Proxy to API
    return await api_test_connection(tenant_id)

@router.post("/admin/tenants/{tenant_id}/register-mpesa")
async def tenant_register_mpesa(tenant_id: int):
    return await api_register_mpesa(tenant_id)

@router.get("/admin/tenants/{tenant_id}/packages", response_class=HTMLResponse)
async def admin_packages(request: Request, tenant_id: int):
    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(404)
    items = packages_list(tenant_id)
    return templates.TemplateResponse("packages.html", {"request": request, "tenant": tenant, "packages": items})

@router.post("/admin/tenants/{tenant_id}/packages")
async def admin_packages_create(
    tenant_id: int,
    name: str = Form(...),
    price: float = Form(...),
    duration_days: int = Form(...),
    mikrotik_profile_name: str = Form(...),
):
    packages_create(tenant_id, type("Obj", (), {
        "name": name,
        "price": price,
        "duration_days": duration_days,
        "mikrotik_profile_name": mikrotik_profile_name
    }))
    return RedirectResponse(url=f"/admin/tenants/{tenant_id}/packages", status_code=303)

@router.get("/admin/tenants/{tenant_id}/customers", response_class=HTMLResponse)
async def admin_customers(request: Request, tenant_id: int):
    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(404)
    items = customers_list(tenant_id)
    return templates.TemplateResponse("customers.html", {"request": request, "tenant": tenant, "customers": items})

@router.post("/admin/tenants/{tenant_id}/customers")
async def admin_customers_create(
    tenant_id: int,
    name: str = Form(...),
    phone: str = Form(...),
    username: str = Form(...),
):
    customers_create(tenant_id, type("Obj", (), {
        "name": name,
        "phone": phone,
        "username": username,
        "current_package_id": None
    }))
    return RedirectResponse(url=f"/admin/tenants/{tenant_id}/customers", status_code=303)
