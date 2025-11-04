import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from .db import init_db
from .routers.mpesa import router as mpesa_router
from .routers.tenants import router as tenants_router
from .routers.packages import router as packages_router
from .routers.customers import router as customers_router
from .routers.transactions import router as transactions_router
from .routers.auth import router as auth_router
from .routers.admin import router as admin_router_new
from .routers.isp_dashboard import router as isp_router
from .logging_config import setup_logging
from .admin import router as legacy_admin_router
from .error_handlers import register_error_handlers

app = FastAPI(
    title="MikroTik + M-Pesa SaaS API",
    version="1.0.0",
    description="Multi-tenant SaaS platform for MikroTik Hotspot + M-Pesa billing with role-based dashboards",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register error handlers
register_error_handlers(app)

@app.on_event("startup")
def on_startup():
    setup_logging()
    init_db()

@app.get("/health")
def health():
    return {"status": "ok"}

# Authentication
app.include_router(auth_router, prefix="/api/auth", tags=["auth"])

# Super Admin Dashboard
app.include_router(admin_router_new, prefix="/api/admin", tags=["super-admin"])

# ISP Dashboard
app.include_router(isp_router, prefix="/api/isp", tags=["isp-dashboard"])

# Original endpoints
app.include_router(mpesa_router, prefix="/api/mpesa", tags=["mpesa"])
app.include_router(tenants_router, prefix="/api/tenants", tags=["tenants"])
app.include_router(packages_router, prefix="/api", tags=["packages"]) 
app.include_router(customers_router, prefix="/api", tags=["customers"])
app.include_router(transactions_router, prefix="/api", tags=["transactions"])
app.include_router(legacy_admin_router, tags=["legacy-admin"]) 

# Serve frontend static files under /ui
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend"))
app.mount("/ui", StaticFiles(directory=FRONTEND_DIR, html=True), name="ui")

# Root redirects to admin login
@app.get("/")
def root():
    return RedirectResponse(url="/ui/admin-login.html", status_code=307)
