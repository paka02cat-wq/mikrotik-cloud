from datetime import datetime, timezone
from typing import List

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings

http_bearer = HTTPBearer(auto_error=False)


def require_scope(required: List[str]):
    def _dep(creds: HTTPAuthorizationCredentials = Depends(http_bearer)):
        # If auth disabled or no secret, allow
        if not settings.auth_enabled or not settings.secret_key:
            return None
        if creds is None or not creds.scheme.lower() == "bearer":
            raise HTTPException(status_code=401, detail="Missing token")
        try:
            payload = jwt.decode(creds.credentials, settings.secret_key, algorithms=["HS256"])
        except Exception:
            raise HTTPException(status_code=401, detail="Invalid token")
        # exp check (jwt.decode already validates exp if present, but ensure)
        if "exp" in payload and datetime.fromtimestamp(payload["exp"], tz=timezone.utc) < datetime.now(timezone.utc):
            raise HTTPException(status_code=401, detail="Token expired")
        scopes = payload.get("scopes", [])
        if not isinstance(scopes, list):
            scopes = []
        if not set(required).issubset(set(scopes)):
            raise HTTPException(status_code=403, detail="Insufficient scope")
        return payload

    return _dep
