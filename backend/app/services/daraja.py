import base64
import httpx
from datetime import datetime
from ..config import settings
from ..utils.retry_async import retry_async
import logging

logger = logging.getLogger(__name__)

# Use sandbox for testing, production for live
DARAJA_BASE_URL = "https://sandbox.safaricom.co.ke"  # Change to https://api.safaricom.co.ke for production

async def _get_token() -> str:
    if not settings.daraja_consumer_key or not settings.daraja_consumer_secret:
        raise RuntimeError("Daraja credentials not configured")
    creds = f"{settings.daraja_consumer_key}:{settings.daraja_consumer_secret}".encode()
    b64 = base64.b64encode(creds).decode()
    async def _call():
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{DARAJA_BASE_URL}/oauth/v1/generate?grant_type=client_credentials",
                headers={"Authorization": f"Basic {b64}"},
                timeout=20,
            )
            r.raise_for_status()
            return r.json()["access_token"]
    return await retry_async(_call, retries=3, backoff_base=0.5)

async def register_c2b(shortcode: str, validation_url: str, confirmation_url: str, response_type: str = "Completed"):
    """Register C2B validation and confirmation URLs."""
    token = await _get_token()
    payload = {
        "ShortCode": shortcode,
        "ResponseType": response_type,
        "ConfirmationURL": confirmation_url,
        "ValidationURL": validation_url,
    }
    async def _call():
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{DARAJA_BASE_URL}/mpesa/c2b/v1/registerurl",
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
                timeout=30,
            )
            r.raise_for_status()
            return r.json()
    return await retry_async(_call, retries=3, backoff_base=0.5)


async def stk_push(
    business_short_code: str,
    phone_number: str,
    amount: int,
    account_reference: str,
    transaction_desc: str = "Payment",
    callback_url: str = None
) -> dict:
    """
    Initiate STK Push (Lipa Na M-Pesa Online) request.
    
    Args:
        business_short_code: The paybill or till number
        phone_number: Customer's phone number (format: 254XXXXXXXXX)
        amount: Amount to charge
        account_reference: Reference for the transaction (usually username)
        transaction_desc: Description of the transaction
        callback_url: URL to receive payment status callback
        
    Returns:
        dict: Response from Daraja API containing CheckoutRequestID
    """
    if not settings.daraja_passkey:
        raise RuntimeError("Daraja passkey not configured")
    
    # Generate timestamp (YYYYMMDDHHmmss)
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    
    # Generate password: base64(BusinessShortCode + Passkey + Timestamp)
    password_str = f"{business_short_code}{settings.daraja_passkey}{timestamp}"
    password = base64.b64encode(password_str.encode()).decode()
    
    # Use provided callback or construct from settings
    if not callback_url:
        if settings.public_base_url:
            callback_url = f"{settings.public_base_url}/api/mpesa/stk-callback"
        elif settings.mpesa_callback_url:
            callback_url = settings.mpesa_callback_url
        else:
            raise RuntimeError("No callback URL configured. Set PUBLIC_BASE_URL or MPESA_CALLBACK_URL")
    
    token = await _get_token()
    
    payload = {
        "BusinessShortCode": business_short_code,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",  # or CustomerBuyGoodsOnline for till
        "Amount": amount,
        "PartyA": phone_number,  # Customer phone number
        "PartyB": business_short_code,  # Paybill/Till number
        "PhoneNumber": phone_number,
        "CallBackURL": callback_url,
        "AccountReference": account_reference,
        "TransactionDesc": transaction_desc
    }
    
    logger.info(
        f"Initiating STK Push: phone={phone_number}, amount={amount}, ref={account_reference}"
    )
    
    async def _call():
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{DARAJA_BASE_URL}/mpesa/stkpush/v1/processrequest",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json"
                },
                json=payload,
                timeout=30,
            )
            r.raise_for_status()
            result = r.json()
            logger.info(f"STK Push response: {result}")
            return result
    
    return await retry_async(_call, retries=2, backoff_base=0.5)


async def query_stk_status(business_short_code: str, checkout_request_id: str) -> dict:
    """
    Query the status of an STK Push transaction.
    
    Args:
        business_short_code: The paybill or till number
        checkout_request_id: The CheckoutRequestID from STK Push response
        
    Returns:
        dict: Transaction status
    """
    if not settings.daraja_passkey:
        raise RuntimeError("Daraja passkey not configured")
    
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    password_str = f"{business_short_code}{settings.daraja_passkey}{timestamp}"
    password = base64.b64encode(password_str.encode()).decode()
    
    token = await _get_token()
    
    payload = {
        "BusinessShortCode": business_short_code,
        "Password": password,
        "Timestamp": timestamp,
        "CheckoutRequestID": checkout_request_id
    }
    
    async def _call():
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{DARAJA_BASE_URL}/mpesa/stkpushquery/v1/query",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json"
                },
                json=payload,
                timeout=30,
            )
            r.raise_for_status()
            return r.json()
    
    return await retry_async(_call, retries=2, backoff_base=0.5)
