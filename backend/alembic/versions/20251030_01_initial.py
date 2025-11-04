"""initial bootstrap: ensure new columns and unique index exist"""
from alembic import op

revision = "20251030_01"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    # Add columns to tenants if missing
    op.execute("""
    ALTER TABLE IF EXISTS tenants
      ADD COLUMN IF NOT EXISTS access_model TEXT NOT NULL DEFAULT 'hotspot';
    """)
    op.execute("""
    ALTER TABLE IF EXISTS tenants
      ADD COLUMN IF NOT EXISTS mikrotik_port INTEGER NOT NULL DEFAULT 8728;
    """)
    op.execute("""
    ALTER TABLE IF EXISTS tenants
      ADD COLUMN IF NOT EXISTS mikrotik_use_ssl BOOLEAN NOT NULL DEFAULT FALSE;
    """)
    # Unique index for idempotency
    op.execute("""
    CREATE UNIQUE INDEX IF NOT EXISTS idx_mpesa_tenant_trans
      ON mpesa_transactions(tenant_id, trans_id);
    """)


def downgrade() -> None:
    # Safe no-op on downgrade for now
    pass
