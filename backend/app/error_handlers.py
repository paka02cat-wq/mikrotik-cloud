"""
Comprehensive error handling for the application.
"""
import logging
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import traceback
from typing import Union

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base application error with user-friendly messages."""
    
    def __init__(self, message: str, status_code: int = 500, details: dict = None):
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class TenantNotFoundError(AppError):
    def __init__(self, tenant_id: Union[int, str]):
        super().__init__(
            message=f"Tenant not found: {tenant_id}",
            status_code=404,
            details={"tenant_id": tenant_id}
        )


class CustomerNotFoundError(AppError):
    def __init__(self, username: str = None, customer_id: int = None):
        identifier = username or customer_id
        super().__init__(
            message=f"Customer not found: {identifier}",
            status_code=404,
            details={"username": username, "customer_id": customer_id}
        )


class PackageNotFoundError(AppError):
    def __init__(self, package_id: int = None, price: float = None):
        identifier = package_id if package_id else f"price={price}"
        super().__init__(
            message=f"Package not found: {identifier}",
            status_code=404,
            details={"package_id": package_id, "price": price}
        )


class MikroTikConnectionError(AppError):
    def __init__(self, host: str, error: str):
        super().__init__(
            message=f"Failed to connect to MikroTik at {host}: {error}",
            status_code=503,
            details={"host": host, "error": str(error)}
        )


class DarajaAPIError(AppError):
    def __init__(self, operation: str, error: str):
        super().__init__(
            message=f"Daraja API error during {operation}: {error}",
            status_code=502,
            details={"operation": operation, "error": str(error)}
        )


class DuplicateUsernameError(AppError):
    def __init__(self, username: str):
        super().__init__(
            message=f"Username already exists: {username}",
            status_code=409,
            details={"username": username}
        )


class RateLimitExceededError(AppError):
    def __init__(self, resource: str, limit: int, window_seconds: int):
        super().__init__(
            message=f"Rate limit exceeded for {resource}: {limit} requests per {window_seconds} seconds",
            status_code=429,
            details={"resource": resource, "limit": limit, "window_seconds": window_seconds}
        )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Handle custom application errors."""
    logger.error(
        f"AppError: {exc.message}",
        extra={
            "status_code": exc.status_code,
            "details": exc.details,
            "path": request.url.path,
            "method": request.method
        }
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.message,
            "details": exc.details,
            "type": exc.__class__.__name__
        }
    )


async def http_exception_handler(request: Request, exc: Union[HTTPException, StarletteHTTPException]) -> JSONResponse:
    """Handle HTTP exceptions with better formatting."""
    logger.warning(
        f"HTTP Exception: {exc.status_code} - {exc.detail}",
        extra={
            "path": request.url.path,
            "method": request.method,
            "status_code": exc.status_code
        }
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "type": "HTTPException"
        }
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Handle request validation errors with detailed info."""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(x) for x in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })
    
    logger.warning(
        "Validation error",
        extra={
            "path": request.url.path,
            "method": request.method,
            "errors": errors
        }
    )
    
    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation failed",
            "details": errors,
            "type": "ValidationError"
        }
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler for unexpected errors."""
    logger.error(
        f"Unhandled exception: {str(exc)}",
        extra={
            "path": request.url.path,
            "method": request.method,
            "traceback": traceback.format_exc()
        }
    )
    
    # In production, don't expose internal error details
    return JSONResponse(
        status_code=500,
        content={
            "error": "An internal error occurred. Please try again later.",
            "type": "InternalServerError"
        }
    )


def register_error_handlers(app):
    """Register all error handlers with the FastAPI app."""
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)
