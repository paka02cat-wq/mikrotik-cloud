from fastapi import APIRouter, HTTPException, Body, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, timedelta

from ..db import (
    get_tenant_by_shortcode,
    get_tenant_by_id,
    get_customer_by_username_and_tenant,
    get_package_by_price_and_tenant,
    insert_mpesa_txn,
    set_customer_package_and_extend,
    get_txn_by_tenant_and_transid,
)
from ..services.mikrotik import MikroTikService
from ..services.radius import RADIUSManager
from ..services.daraja import stk_push, query_stk_status
from ..security import is_ip_allowed, get_client_ip
from ..ratelimit import allow_c2b
import logging
import psycopg
from ..config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


def _extract(payload: dict, *keys: str) -> dict:
    return {k: payload.get(k) for k in keys}


@router.post("/c2b/validate")
async def c2b_validate(
    request: Request,
    payload: dict = Body(..., examples={
        "sandbox": {
            "summary": "Validation sample",
            "value": {
                "ShortCode": "600123",
                "BillRefNumber": "alice",
                "Amount": 500
            }
        }
    })
):
    client_ip = get_client_ip(request)
    if not is_ip_allowed(client_ip):
        return JSONResponse({"ResultCode": 1, "ResultDesc": "Rejected"}, status_code=403)
    if not allow_c2b(client_ip):
        return JSONResponse({"ResultCode": 1, "ResultDesc": "Throttled"}, status_code=429)

    shortcode = payload.get("ShortCode") or payload.get("BusinessShortCode")
    bill_ref = payload.get("BillRefNumber") or payload.get("AccountReference")
    amount = payload.get("Amount") or payload.get("TransAmount")
    if not all([shortcode, bill_ref, amount]):
        return JSONResponse({"ResultCode": 1, "ResultDesc": "Rejected"}, status_code=200)

    tenant = get_tenant_by_shortcode(str(shortcode))
    if not tenant:
        return JSONResponse({"ResultCode": 1, "ResultDesc": "Rejected"}, status_code=200)

    customer = get_customer_by_username_and_tenant(str(bill_ref), tenant["id"])  # username must match BillRefNumber
    package = get_package_by_price_and_tenant(float(amount), tenant["id"])  # price maps to package
    if not customer or not package:
        return JSONResponse({"ResultCode": 1, "ResultDesc": "Rejected"}, status_code=200)

    return JSONResponse({"ResultCode": 0, "ResultDesc": "Accepted"}, status_code=200)


@router.post("/c2b/confirm")
async def c2b_confirm(
    request: Request,
    payload: dict = Body(
        ...,
        examples={
            "sandbox": {
                "summary": "Typical C2B payload",
                "value": {
                    "ShortCode": "600123",
                    "BillRefNumber": "alice",
                    "TransID": "RKTQDM7W12",
                    "TransTime": "20250101120100",
                    "MSISDN": "254700000001",
                    "Amount": 500
                }
            },
            "alt_keys": {
                "summary": "Alternative keys",
                "value": {
                    "BusinessShortCode": "600123",
                    "AccountReference": "alice",
                    "TransactionID": "RKTQDM7W12",
                    "TransactionDate": "20250101120100",
                    "SenderMSISDN": "254700000001",
                    "Amount": 500
                }
            }
        },
    )
):
    # IP allowlist
    client_ip = get_client_ip(request)
    if not is_ip_allowed(client_ip):
        return JSONResponse({"ResultCode": 1, "ResultDesc": "Rejected"}, status_code=403)
    if not allow_c2b(client_ip):
        return JSONResponse({"ResultCode": 1, "ResultDesc": "Throttled"}, status_code=429)

    # Accept variations for shortcode key
    shortcode = payload.get("ShortCode") or payload.get("BusinessShortCode")
    bill_ref = payload.get("BillRefNumber") or payload.get("AccountReference")
    trans_id = payload.get("TransID") or payload.get("TransactionID")
    trans_time = payload.get("TransTime") or payload.get("TransactionDate")
    msisdn = payload.get("MSISDN") or payload.get("SenderMSISDN")
    amount = payload.get("Amount") or payload.get("TransAmount")

    if not all([shortcode, bill_ref, trans_id, trans_time, msisdn, amount]):
        raise HTTPException(status_code=400, detail="Missing required C2B fields")

    # Resolve tenant
    tenant = get_tenant_by_shortcode(str(shortcode))
    if not tenant:
        # Unknown shortcode; log and return 200 so Daraja doesn't keep retrying
        insert_mpesa_txn(
            tenant_id=0,
            customer_id=None,
            trans_id=str(trans_id),
            trans_time=str(trans_time),
            amount=float(amount),
            msisdn=str(msisdn),
            status="tenant_not_found",
            raw_payload=payload,
        )
        return JSONResponse({"ResultCode": 0, "ResultDesc": "Received"})

    # Idempotency: if we've already processed this TransID for this tenant, acknowledge and exit
    existing_txn = get_txn_by_tenant_and_transid(tenant["id"], str(trans_id))
    if existing_txn:
        return JSONResponse({"ResultCode": 0, "ResultDesc": "Duplicate Ignored"})

    # Resolve customer & package
    customer = get_customer_by_username_and_tenant(str(bill_ref), tenant["id"])  # username must match BillRefNumber
    package = get_package_by_price_and_tenant(float(amount), tenant["id"])  # price maps to package

    if not customer or not package:
        status = "customer_not_found" if not customer else "package_not_found"
        insert_mpesa_txn(
            tenant_id=tenant["id"],
            customer_id=customer["id"] if customer else None,
            trans_id=str(trans_id),
            trans_time=str(trans_time),
            amount=float(amount),
            msisdn=str(msisdn),
            status=status,
            raw_payload=payload,
        )
        return JSONResponse({"ResultCode": 0, "ResultDesc": "Received"})

    # Apply package on MikroTik
    mikrotik_status = "ok"
    try:
        # Per-tenant MikroTik rate cap
        from ..ratelimit import allow_key as _allow_key
        if not _allow_key(f"mt:{tenant['id']}", settings.mikrotik_rate_limit, settings.mikrotik_rate_window_sec):
            mikrotik_status = "throttled"
        else:
            with MikroTikService(
                host=tenant["mikrotik_ip"],
                username=tenant["mikrotik_api_user"],
                password=tenant["mikrotik_api_pass"],
                port=int(tenant.get("mikrotik_port", 8728)),
            ) as mt:
                model = (tenant.get("access_model") or "hotspot").lower()
                if model in ("hotspot", "both"):
                    mt.set_hotspot_user_profile(customer["username"], package["mikrotik_profile_name"])
                    mt.set_hotspot_user_limit_uptime(customer["username"], int(package["duration_days"]))
                if model in ("pppoe", "both"):
                    mt.set_pppoe_secret_profile(customer["username"], package["mikrotik_profile_name"])
                    mt.set_pppoe_secret_limit_uptime(customer["username"], int(package["duration_days"]))
                # Extend service expiry and set current package only if router update performed
                set_customer_package_and_extend(customer["id"], package["id"], package["duration_days"])
    except Exception as e:
        mikrotik_status = f"error: {e}"

    # Also provision via FreeRADIUS (for scalable auth/accounting)
    radius_status = "ok"
    try:
        valid_until = datetime.now() + timedelta(days=int(package["duration_days"]))
        # Use username as password by default (or could use phone)
        radius_ok = RADIUSManager().create_radius_user(
            username=customer["username"],
            password=customer["username"],
            profile_name=package["mikrotik_profile_name"],
            valid_until=valid_until,
            tenant_id=tenant["id"],
            transaction_id=None,
        )
        if not radius_ok:
            radius_status = "error"
    except Exception as e:
        radius_status = f"error: {e}"

    # Log transaction
    combined_status = f"mt:{mikrotik_status};radius:{radius_status}"
    insert_mpesa_txn(
        tenant_id=tenant["id"],
        customer_id=customer["id"],
        trans_id=str(trans_id),
        trans_time=str(trans_time),
        amount=float(amount),
        msisdn=str(msisdn),
        status="processed",
        mikrotik_update_status=combined_status,
        raw_payload=payload,
    )

    # Structured log
    logging.getLogger("mpesa").info(
        "c2b_processed",
        extra={
            "tenant_id": tenant["id"],
            "username": customer["username"],
            "trans_id": trans_id,
            "amount": amount,
            "msisdn": msisdn,
            "mikrotik_status": mikrotik_status,
        },
    )

    # Respond success to Daraja
    return {"ResultCode": 0, "ResultDesc": "Accepted"}


# ========== STK Push Endpoints ==========

class STKPushRequest(BaseModel):
    tenant_id: int
    phone_number: str = Field(pattern=r"^254[0-9]{9}$")
    amount: int = Field(gt=0)
    account_reference: str  # Usually username
    transaction_desc: Optional[str] = "WiFi Package Payment"

    class Config:
        json_schema_extra = {
            "example": {
                "tenant_id": 1,
                "phone_number": "254712345678",
                "amount": 100,
                "account_reference": "testuser",
                "transaction_desc": "Daily Package"
            }
        }


@router.post("/stk-push")
async def initiate_stk_push(request: STKPushRequest):
    """
    Initiate STK Push (Lipa Na M-Pesa Online) payment request.
    
    This sends a payment prompt to the customer's phone.
    The result will be sent to the STK callback endpoint.
    """
    # Get tenant
    tenant = get_tenant_by_id(request.tenant_id)
    if not tenant:
        raise HTTPException(404, "Tenant not found")
    
    # Verify customer exists
    customer = get_customer_by_username_and_tenant(request.account_reference, request.tenant_id)
    if not customer:
        raise HTTPException(404, f"Customer not found: {request.account_reference}")
    
    # Verify package exists for this amount
    package = get_package_by_price_and_tenant(float(request.amount), request.tenant_id)
    if not package:
        raise HTTPException(404, f"No package found for amount: KES {request.amount}")
    
    try:
        # Initiate STK Push
        result = await stk_push(
            business_short_code=tenant["mpesa_shortcode"],
            phone_number=request.phone_number,
            amount=request.amount,
            account_reference=request.account_reference,
            transaction_desc=request.transaction_desc
        )
        
        logger.info(
            f"STK Push initiated: CheckoutRequestID={result.get('CheckoutRequestID')}, "
            f"phone={request.phone_number}, amount={request.amount}"
        )
        
        # Store pending transaction
        with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO mpesa_transactions 
                (tenant_id, customer_id, trans_id, trans_time, amount, msisdn, status, raw_payload)
                VALUES (%s, %s, %s, NOW()::text, %s, %s, %s, %s)
                """,
                (
                    request.tenant_id,
                    customer["id"],
                    result.get("CheckoutRequestID", "PENDING"),
                    request.amount,
                    request.phone_number,
                    "pending",
                    psycopg.types.json.Json(result)
                )
            )
            conn.commit()
        
        return {
            "success": True,
            "message": "STK Push sent. Please check your phone to complete payment.",
            "checkout_request_id": result.get("CheckoutRequestID"),
            "merchant_request_id": result.get("MerchantRequestID"),
            "response_code": result.get("ResponseCode"),
            "response_description": result.get("ResponseDescription"),
            "customer_message": result.get("CustomerMessage")
        }
        
    except Exception as e:
        logger.error(f"STK Push failed: {str(e)}")
        raise HTTPException(500, f"Failed to initiate payment: {str(e)}")


@router.post("/stk-callback")
async def stk_callback(request: Request, payload: dict = Body(...)):
    """
    Callback endpoint for STK Push results from Daraja.
    
    This is called by Safaricom when the customer completes/cancels the payment.
    """
    logger.info(f"STK Callback received: {payload}")
    
    try:
        # Extract callback data
        body = payload.get("Body", {})
        stk_callback_data = body.get("stkCallback", {})
        
        merchant_request_id = stk_callback_data.get("MerchantRequestID")
        checkout_request_id = stk_callback_data.get("CheckoutRequestID")
        result_code = stk_callback_data.get("ResultCode")
        result_desc = stk_callback_data.get("ResultDesc")
        
        # Extract callback metadata (contains phone, amount, transaction ID)
        callback_metadata = stk_callback_data.get("CallbackMetadata", {})
        items = callback_metadata.get("Item", [])
        
        # Parse metadata items
        metadata = {}
        for item in items:
            name = item.get("Name")
            value = item.get("Value")
            if name:
                metadata[name] = value
        
        amount = metadata.get("Amount")
        mpesa_receipt = metadata.get("MpesaReceiptNumber")
        phone_number = metadata.get("PhoneNumber")
        transaction_date = metadata.get("TransactionDate")
        
        # Determine status
        if result_code == 0:
            status = "completed"
            logger.info(f"Payment successful: {mpesa_receipt}, Amount: {amount}")
        else:
            status = "failed"
            logger.warning(f"Payment failed: {result_desc}")
        
        # Update transaction in database
        with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
            # Find the pending transaction
            cur.execute(
                "SELECT * FROM mpesa_transactions WHERE trans_id = %s AND status = 'pending' LIMIT 1",
                (checkout_request_id,)
            )
            row = cur.fetchone()
            
            if row:
                cols = [desc[0] for desc in cur.description]
                txn = dict(zip(cols, row))
                
                if status == "completed" and mpesa_receipt:
                    # Payment successful - provision service
                    tenant = get_tenant_by_id(txn["tenant_id"])
                    customer_id = txn["customer_id"]
                    
                    # Get customer
                    cur.execute("SELECT * FROM customers WHERE id = %s", (customer_id,))
                    customer_row = cur.fetchone()
                    if customer_row:
                        customer_cols = [desc[0] for desc in cur.description]
                        customer = dict(zip(customer_cols, customer_row))
                        
                        # Get package
                        package = get_package_by_price_and_tenant(float(amount), tenant["id"])
                        
                        if tenant and customer and package:
                            # Provision MikroTik access
                            mikrotik_status = "ok"
                            try:
                                with MikroTikService(
                                    host=tenant["mikrotik_ip"],
                                    username=tenant["mikrotik_api_user"],
                                    password=tenant["mikrotik_api_pass"],
                                    port=int(tenant.get("mikrotik_port", 8728)),
                                ) as mt:
                                    model = (tenant.get("access_model") or "hotspot").lower()
                                    if model in ("hotspot", "both"):
                                        mt.set_hotspot_user_profile(customer["username"], package["mikrotik_profile_name"])
                                        mt.set_hotspot_user_limit_uptime(customer["username"], int(package["duration_days"]))
                                    if model in ("pppoe", "both"):
                                        mt.set_pppoe_secret_profile(customer["username"], package["mikrotik_profile_name"])
                                        mt.set_pppoe_secret_limit_uptime(customer["username"], int(package["duration_days"]))
                                    
                                    # Update customer package and expiry
                                    set_customer_package_and_extend(customer["id"], package["id"], package["duration_days"])
                            except Exception as e:
                                mikrotik_status = f"error: {str(e)}"
                                logger.error(f"MikroTik provisioning failed: {e}")

                            # Also provision via FreeRADIUS
                            radius_status = "ok"
                            try:
                                valid_until = datetime.now() + timedelta(days=int(package["duration_days"]))
                                ok = RADIUSManager().create_radius_user(
                                    username=customer["username"],
                                    password=customer["username"],
                                    profile_name=package["mikrotik_profile_name"],
                                    valid_until=valid_until,
                                    tenant_id=tenant["id"],
                                    transaction_id=None,
                                )
                                if not ok:
                                    radius_status = "error"
                            except Exception as e:
                                radius_status = f"error: {str(e)}"
                                logger.error(f"RADIUS provisioning failed: {e}")

                            # Update transaction status fields
                            cur.execute(
                                """
                                UPDATE mpesa_transactions
                                   SET status = %s,
                                       trans_id = %s,
                                       msisdn = %s,
                                       raw_payload = %s,
                                       mikrotik_update_status = %s
                                 WHERE id = %s
                                """,
                                (
                                    "processed",
                                    mpesa_receipt or checkout_request_id,
                                    phone_number,
                                    psycopg.types.json.Json(payload),
                                    f"mt:{mikrotik_status};radius:{radius_status}",
                                    txn["id"],
                                ),
                            )
                            conn.commit()
                            
                            logger.info(f"Transaction processed: {mpesa_receipt}, status: mt={mikrotik_status}")
                else:
                    # Payment failed or cancelled
                    cur.execute(
                        "UPDATE mpesa_transactions SET status = %s, raw_payload = %s WHERE id = %s",
                        (status, psycopg.types.json.Json(payload), txn["id"])
                    )
                    conn.commit()
        
        return JSONResponse({"ResultCode": 0, "ResultDesc": "Success"}, status_code=200)
        
    except Exception as e:
        logger.error(f"STK Callback error: {str(e)}")
        return JSONResponse({"ResultCode": 1, "ResultDesc": str(e)}, status_code=200)


@router.get("/stk-status/{checkout_request_id}")
async def query_stk_push_status(checkout_request_id: str, tenant_id: int):
    """
    Query the status of an STK Push transaction.
    
    Use this to check payment status if callback wasn't received.
    """
    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(404, "Tenant not found")
    
    try:
        result = await query_stk_status(
            business_short_code=tenant["mpesa_shortcode"],
            checkout_request_id=checkout_request_id
        )
        return result
    except Exception as e:
        logger.error(f"STK status query failed: {str(e)}")
        raise HTTPException(500, f"Failed to query status: {str(e)}")
