import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    raw_database_url: str = os.getenv(
        "DATABASE_URL", "postgresql://app:app@localhost:5432/app"
    )
    # Central Daraja credentials (support both DARAJA_* and MPESA_* names)
    daraja_consumer_key: str | None = os.getenv("DARAJA_CONSUMER_KEY") or os.getenv("MPESA_CONSUMER_KEY")
    daraja_consumer_secret: str | None = os.getenv("DARAJA_CONSUMER_SECRET") or os.getenv("MPESA_CONSUMER_SECRET")
    daraja_passkey: str | None = os.getenv("DARAJA_PASSKEY") or os.getenv("MPESA_PASSKEY")
    # Public base URL (used to construct C2B callback URLs) or explicit callback
    public_base_url: str | None = os.getenv("PUBLIC_BASE_URL")
    mpesa_callback_url: str | None = os.getenv("MPESA_CALLBACK_URL")
    # Auth
    secret_key: str | None = os.getenv("SECRET_KEY")
    auth_enabled: bool = os.getenv("ENABLE_AUTH", "false").lower() in ("1", "true", "yes")
    # Callback IP allowlist (comma-separated IPs/CIDRs). Empty = allow all.
    callback_allowlist: str | None = os.getenv("MPESA_CALLBACK_ALLOWLIST") or os.getenv("CALLBACK_ALLOWLIST")
    # Rate limiting (inbound C2B)
    rate_limit_window_sec: int = int(os.getenv("RATE_LIMIT_WINDOW_SEC", "60"))
    rate_limit_c2b: int = int(os.getenv("RATE_LIMIT_C2B", "60"))
    # Rate limiting (outbound integrations)
    daraja_rate_window_sec: int = int(os.getenv("DARAJA_RATE_WINDOW_SEC", "60"))
    daraja_rate_limit: int = int(os.getenv("DARAJA_RATE_LIMIT", "30"))
    mikrotik_rate_window_sec: int = int(os.getenv("MIKROTIK_RATE_WINDOW_SEC", "60"))
    mikrotik_rate_limit: int = int(os.getenv("MIKROTIK_RATE_LIMIT", "60"))
    
    # Admin basic auth
    admin_auth_enabled: bool = os.getenv("ADMIN_AUTH_ENABLED", "true").lower() in ("1","true","yes")
    admin_username: str | None = os.getenv("ADMIN_USERNAME")
    admin_password: str | None = os.getenv("ADMIN_PASSWORD")

    @property
    def database_url(self) -> str:
        # Allow sqlalchemy-style driver prefix but normalize for psycopg
        url = self.raw_database_url
        if "+" in url and url.startswith("postgresql+"):
            url = "postgresql://" + url.split("+", 1)[1].split("://", 1)[1]
        return url

settings = Settings()
