from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from datetime import datetime

from ..db import (
    get_tenant_by_id,
)
from ..auth import require_scope
import psycopg
from ..config import settings

router = APIRouter()

class TxnOut(BaseModel):
    id: int
    tenant_id: int
    customer_id: Optional[int]
    trans_id: str
    trans_time: str
    amount: float
    msisdn: str
    status: str
    mikrotik_update_status: Optional[str]
    created_at: datetime

@router.get("/tenants/{tenant_id}/transactions", response_model=list[TxnOut])
def list_transactions(
    tenant_id: int,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    username: Optional[str] = None,
    status: Optional[str] = None
):
    """List M-Pesa transactions for a tenant with optional filtering."""
    if not get_tenant_by_id(tenant_id):
        raise HTTPException(404, "Tenant not found")
    
    query = (
        "SELECT id, tenant_id, customer_id, trans_id, trans_time, amount, msisdn, "
        "status, mikrotik_update_status, created_at "
        "FROM mpesa_transactions WHERE tenant_id = %s"
    )
    params = [tenant_id]
    
    if username:
        query += " AND customer_id IN (SELECT id FROM customers WHERE tenant_id=%s AND username=%s)"
        params.extend([tenant_id, username])
    
    if status:
        query += " AND status = %s"
        params.append(status)
    
    query += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])

    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(query, params)
        rows = cur.fetchall()
    
    cols = ["id", "tenant_id", "customer_id", "trans_id", "trans_time", "amount", 
            "msisdn", "status", "mikrotik_update_status", "created_at"]
    return [dict(zip(cols, r)) for r in rows]
