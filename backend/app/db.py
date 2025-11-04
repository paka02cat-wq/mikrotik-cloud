import psycopg
from .config import settings

DDL = [
    """
CREATE TABLE IF NOT EXISTS tenants (
        id SERIAL PRIMARY KEY,
        name TEXT NOT NULL,
        mpesa_shortcode TEXT UNIQUE NOT NULL,
        mikrotik_ip TEXT NOT NULL,
        mikrotik_api_user TEXT NOT NULL,
        mikrotik_api_pass TEXT NOT NULL,
        contact_email TEXT,
        contact_phone TEXT,
        access_model TEXT NOT NULL DEFAULT 'hotspot', -- hotspot | pppoe | both
        mikrotik_port INTEGER NOT NULL DEFAULT 8728,
        mikrotik_use_ssl BOOLEAN NOT NULL DEFAULT FALSE,
        status TEXT NOT NULL DEFAULT 'active', -- active | suspended
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS tenant_packages (
        id SERIAL PRIMARY KEY,
        tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        price NUMERIC(12,2) NOT NULL,
        duration_days INTEGER NOT NULL,
        mikrotik_profile_name TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS customers (
        id SERIAL PRIMARY KEY,
        tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        phone TEXT NOT NULL,
        username TEXT NOT NULL,
        current_package_id INTEGER REFERENCES tenant_packages(id),
        service_expiry_date TIMESTAMP WITH TIME ZONE
    );
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS idx_customers_tenant_username
      ON customers(tenant_id, username);
    """,
    """
    CREATE TABLE IF NOT EXISTS mpesa_transactions (
        id SERIAL PRIMARY KEY,
        tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        customer_id INTEGER REFERENCES customers(id),
        trans_id TEXT NOT NULL,
        trans_time TEXT NOT NULL,
        amount NUMERIC(12,2) NOT NULL,
        msisdn TEXT NOT NULL,
        status TEXT NOT NULL,
        mikrotik_update_status TEXT,
        raw_payload JSONB NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS idx_mpesa_tenant_trans
      ON mpesa_transactions(tenant_id, trans_id);
    """,
    """
    CREATE TABLE IF NOT EXISTS admin_users (
        id SERIAL PRIMARY KEY,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL, -- super_admin | isp_admin
        tenant_id INTEGER REFERENCES tenants(id) ON DELETE CASCADE,
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        last_login TIMESTAMPTZ
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_admin_users_tenant
      ON admin_users(tenant_id) WHERE tenant_id IS NOT NULL;
    """,
    """
    CREATE TABLE IF NOT EXISTS radcheck (
        id SERIAL PRIMARY KEY,
        username VARCHAR(64) NOT NULL,
        attribute VARCHAR(64) NOT NULL,
        op CHAR(2) NOT NULL DEFAULT '==',
        value VARCHAR(253) NOT NULL,
        CONSTRAINT uq_radcheck_username_attr UNIQUE (username, attribute)
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_radcheck_username ON radcheck(username);
    """,
    """
    CREATE TABLE IF NOT EXISTS radreply (
        id SERIAL PRIMARY KEY,
        username VARCHAR(64) NOT NULL,
        attribute VARCHAR(64) NOT NULL,
        op CHAR(2) NOT NULL DEFAULT '=',
        value VARCHAR(253) NOT NULL
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_radreply_username ON radreply(username);
    """,
    """
    CREATE TABLE IF NOT EXISTS radusergroup (
        username VARCHAR(64) NOT NULL,
        groupname VARCHAR(64) NOT NULL,
        priority INT NOT NULL DEFAULT 1,
        PRIMARY KEY (username, groupname)
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_radusergroup_username ON radusergroup(username);
    """,
    """
    CREATE TABLE IF NOT EXISTS radacct (
        radacctid BIGSERIAL PRIMARY KEY,
        acctsessionid VARCHAR(64) NOT NULL UNIQUE,
        acctuniqueid VARCHAR(32),
        username VARCHAR(64) NOT NULL,
        groupname VARCHAR(64),
        nasipaddress INET NOT NULL,
        nasportid VARCHAR(15),
        acctstarttime TIMESTAMP,
        acctstoptime TIMESTAMP,
        acctsessiontime BIGINT,
        acctinputoctets BIGINT DEFAULT 0,
        acctoutputoctets BIGINT DEFAULT 0,
        framedipaddress INET,
        acctterminatecause VARCHAR(32),
        acctstatustype VARCHAR(25) NOT NULL
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_radacct_username ON radacct(username);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_radacct_session ON radacct(acctsessionid);
    """
    CREATE TABLE IF NOT EXISTS radius_users_tracking (
        id SERIAL PRIMARY KEY,
        username VARCHAR(64) NOT NULL UNIQUE,
        tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
        transaction_id INTEGER REFERENCES mpesa_transactions(id) ON DELETE SET NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        expires_at TIMESTAMPTZ NOT NULL,
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        disabled_at TIMESTAMPTZ,
        last_session_start TIMESTAMPTZ
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_radius_tracking_tenant ON radius_users_tracking(tenant_id);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_radius_tracking_expires ON radius_users_tracking(expires_at);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_radius_tracking_active ON radius_users_tracking(is_active);
    """,
]


def init_db() -> None:
    with psycopg.connect(settings.database_url) as conn:
        with conn.cursor() as cur:
            for stmt in DDL:
                cur.execute(stmt)
        conn.commit()


def fetchone_dict(cur) -> dict | None:
    row = cur.fetchone()
    if not row:
        return None
    cols = [desc[0] for desc in cur.description]
    return dict(zip(cols, row))


def get_tenant_by_shortcode(shortcode: str) -> dict | None:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM tenants WHERE mpesa_shortcode = %s",
            (shortcode,),
        )
        return fetchone_dict(cur)

def get_tenant_by_id(tenant_id: int) -> dict | None:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM tenants WHERE id = %s",
            (tenant_id,),
        )
        return fetchone_dict(cur)

def list_tenants() -> list[dict]:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT id, name, mpesa_shortcode FROM tenants ORDER BY id DESC")
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def create_tenant(name: str, mpesa_shortcode: str, mikrotik_ip: str, mikrotik_api_user: str,
                  mikrotik_api_pass: str, contact_email: str = None, contact_phone: str = None,
                  access_model: str = 'hotspot', mikrotik_port: int = 8728,
                  mikrotik_use_ssl: bool = False) -> int:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO tenants (name, mpesa_shortcode, mikrotik_ip, mikrotik_api_user, mikrotik_api_pass, contact_email, contact_phone, access_model, mikrotik_port, mikrotik_use_ssl)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            RETURNING id
            """,
            (name, mpesa_shortcode, mikrotik_ip, mikrotik_api_user, mikrotik_api_pass, contact_email, contact_phone, access_model, mikrotik_port, mikrotik_use_ssl),
        )
        tid = cur.fetchone()[0]
        conn.commit()
        return tid


def get_customer_by_username_and_tenant(username: str, tenant_id: int) -> dict | None:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM customers WHERE tenant_id = %s AND username = %s",
            (tenant_id, username),
        )
        return fetchone_dict(cur)

def customer_username_exists(tenant_id: int, username: str) -> bool:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM customers WHERE tenant_id = %s AND username = %s",
            (tenant_id, username),
        )
        return cur.fetchone() is not None

def customer_username_exists_excluding(tenant_id: int, username: str, exclude_customer_id: int) -> bool:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT 1 FROM customers
             WHERE tenant_id = %s AND username = %s AND id <> %s
            """,
            (tenant_id, username, exclude_customer_id),
        )
        return cur.fetchone() is not None


def get_package_by_price_and_tenant(amount: float, tenant_id: int) -> dict | None:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM tenant_packages WHERE tenant_id = %s AND price = %s",
            (tenant_id, amount),
        )
        return fetchone_dict(cur)


def set_customer_package_and_extend(customer_id: int, package_id: int, duration_days: int) -> None:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE customers
               SET current_package_id = %s,
                   service_expiry_date = COALESCE(service_expiry_date, NOW()) + (%s || ' days')::interval
             WHERE id = %s
            """,
            (package_id, duration_days, customer_id),
        )
        conn.commit()


def insert_mpesa_txn(tenant_id: int, customer_id: int | None, trans_id: str, trans_time: str,
                     amount: float, msisdn: str, status: str, raw_payload: dict,
                     mikrotik_update_status: str | None = None) -> int:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO mpesa_transactions
            (tenant_id, customer_id, trans_id, trans_time, amount, msisdn, status, mikrotik_update_status, raw_payload)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            RETURNING id
            """,
            (tenant_id, customer_id, trans_id, trans_time, amount, msisdn, status, mikrotik_update_status, psycopg.types.json.Json(raw_payload)),
        )
        txn_id = cur.fetchone()[0]
        conn.commit()
        return txn_id


def get_txn_by_tenant_and_transid(tenant_id: int, trans_id: str) -> dict | None:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM mpesa_transactions WHERE tenant_id = %s AND trans_id = %s",
            (tenant_id, trans_id),
        )
        return fetchone_dict(cur)

# -----------------
# Packages CRUD
# -----------------

def create_package(tenant_id: int, name: str, price: float, duration_days: int, mikrotik_profile_name: str) -> int:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO tenant_packages (tenant_id, name, price, duration_days, mikrotik_profile_name)
            VALUES (%s,%s,%s,%s,%s)
            RETURNING id
            """,
            (tenant_id, name, price, duration_days, mikrotik_profile_name),
        )
        pid = cur.fetchone()[0]
        conn.commit()
        return pid

def list_packages(tenant_id: int) -> list[dict]:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM tenant_packages WHERE tenant_id = %s ORDER BY id DESC", (tenant_id,))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

def update_package(package_id: int, tenant_id: int, name: str, price: float, duration_days: int, mikrotik_profile_name: str) -> bool:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE tenant_packages
               SET name=%s, price=%s, duration_days=%s, mikrotik_profile_name=%s
             WHERE id=%s AND tenant_id=%s
            """,
            (name, price, duration_days, mikrotik_profile_name, package_id, tenant_id),
        )
        conn.commit()
        return cur.rowcount > 0

def delete_package(package_id: int, tenant_id: int) -> bool:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM tenant_packages WHERE id=%s AND tenant_id=%s", (package_id, tenant_id))
        conn.commit()
        return cur.rowcount > 0

# -----------------
# Customers CRUD
# -----------------

def create_customer(tenant_id: int, name: str, phone: str, username: str, current_package_id: int | None = None) -> int:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO customers (tenant_id, name, phone, username, current_package_id)
            VALUES (%s,%s,%s,%s,%s)
            RETURNING id
            """,
            (tenant_id, name, phone, username, current_package_id),
        )
        cid = cur.fetchone()[0]
        conn.commit()
        return cid

def list_customers(tenant_id: int) -> list[dict]:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM customers WHERE tenant_id = %s ORDER BY id DESC", (tenant_id,))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

def update_customer(customer_id: int, tenant_id: int, name: str, phone: str, username: str, current_package_id: int | None) -> bool:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE customers
               SET name=%s, phone=%s, username=%s, current_package_id=%s
             WHERE id=%s AND tenant_id=%s
            """,
            (name, phone, username, current_package_id, customer_id, tenant_id),
        )
        conn.commit()
        return cur.rowcount > 0

def delete_customer(customer_id: int, tenant_id: int) -> bool:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM customers WHERE id=%s AND tenant_id=%s", (customer_id, tenant_id))
        conn.commit()
        return cur.rowcount > 0

# -----------------
# Admin Users
# -----------------

def create_admin_user(username: str, email: str, password_hash: str, role: str, tenant_id: int | None = None) -> int:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO admin_users (username, email, password_hash, role, tenant_id)
            VALUES (%s,%s,%s,%s,%s)
            RETURNING id
            """,
            (username, email, password_hash, role, tenant_id),
        )
        uid = cur.fetchone()[0]
        conn.commit()
        return uid

def get_admin_user_by_username(username: str) -> dict | None:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM admin_users WHERE username = %s", (username,))
        return fetchone_dict(cur)

def update_admin_last_login(user_id: int) -> None:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("UPDATE admin_users SET last_login = NOW() WHERE id = %s", (user_id,))
        conn.commit()

def update_tenant_status(tenant_id: int, status: str) -> bool:
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute("UPDATE tenants SET status = %s WHERE id = %s", (status, tenant_id))
        conn.commit()
        return cur.rowcount > 0

# -----------------
# Analytics
# -----------------

def get_global_analytics() -> dict:
    """Super Admin global analytics across all ISPs."""
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        # Total revenue
        cur.execute("SELECT COALESCE(SUM(amount), 0) as total_revenue FROM mpesa_transactions WHERE status = 'success'")
        total_revenue = cur.fetchone()[0]
        
        # Active subscribers (customers with unexpired service)
        cur.execute("SELECT COUNT(*) FROM customers WHERE service_expiry_date > NOW()")
        active_subscribers = cur.fetchone()[0]
        
        # Active ISPs
        cur.execute("SELECT COUNT(*) FROM tenants WHERE status = 'active'")
        active_isps = cur.fetchone()[0]
        
        # Failed transactions (last 24h)
        cur.execute(
            "SELECT COUNT(*) FROM mpesa_transactions WHERE status = 'failed' AND created_at > NOW() - INTERVAL '24 hours'"
        )
        failed_txns_24h = cur.fetchone()[0]
        
        return {
            "total_revenue": float(total_revenue),
            "active_subscribers": active_subscribers,
            "active_isps": active_isps,
            "failed_txns_24h": failed_txns_24h,
        }

def get_tenant_analytics(tenant_id: int) -> dict:
    """ISP-specific analytics for their dashboard."""
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        # Monthly revenue
        cur.execute(
            """
            SELECT COALESCE(SUM(amount), 0) 
            FROM mpesa_transactions 
            WHERE tenant_id = %s AND status = 'success' 
              AND created_at > NOW() - INTERVAL '30 days'
            """,
            (tenant_id,)
        )
        monthly_revenue = cur.fetchone()[0]
        
        # Active customers
        cur.execute(
            "SELECT COUNT(*) FROM customers WHERE tenant_id = %s AND service_expiry_date > NOW()",
            (tenant_id,)
        )
        active_customers = cur.fetchone()[0]
        
        # Total customers
        cur.execute("SELECT COUNT(*) FROM customers WHERE tenant_id = %s", (tenant_id,))
        total_customers = cur.fetchone()[0]
        
        # Payment success rate (last 30 days)
        cur.execute(
            """
            SELECT 
                COUNT(*) FILTER (WHERE status = 'success') as success_count,
                COUNT(*) as total_count
            FROM mpesa_transactions 
            WHERE tenant_id = %s AND created_at > NOW() - INTERVAL '30 days'
            """,
            (tenant_id,)
        )
        row = cur.fetchone()
        success_count, total_count = row if row else (0, 0)
        success_rate = (success_count / total_count * 100) if total_count > 0 else 0
        
        return {
            "monthly_revenue": float(monthly_revenue),
            "active_customers": active_customers,
            "total_customers": total_customers,
            "payment_success_rate": round(success_rate, 1),
        }

def list_all_transactions(limit: int = 100, offset: int = 0) -> list[dict]:
    """Super Admin: All transactions across all ISPs."""
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT mt.*, t.name as tenant_name 
            FROM mpesa_transactions mt
            JOIN tenants t ON mt.tenant_id = t.id
            ORDER BY mt.created_at DESC
            LIMIT %s OFFSET %s
            """,
            (limit, offset)
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

def list_tenant_transactions(tenant_id: int, limit: int = 100, offset: int = 0) -> list[dict]:
    """ISP: Transactions for specific tenant."""
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT * FROM mpesa_transactions 
            WHERE tenant_id = %s
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
            """,
            (tenant_id, limit, offset)
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

def get_tenants_with_stats() -> list[dict]:
    """Super Admin: List all tenants with revenue and customer counts."""
    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT 
                t.id,
                t.name,
                t.mpesa_shortcode,
                t.status,
                t.contact_email,
                t.created_at,
                COALESCE(SUM(mt.amount) FILTER (WHERE mt.status = 'success' AND mt.created_at > NOW() - INTERVAL '30 days'), 0) as monthly_revenue,
                COUNT(DISTINCT c.id) as total_customers,
                COUNT(DISTINCT c.id) FILTER (WHERE c.service_expiry_date > NOW()) as active_customers
            FROM tenants t
            LEFT JOIN mpesa_transactions mt ON t.id = mt.tenant_id
            LEFT JOIN customers c ON t.id = c.tenant_id
            GROUP BY t.id, t.name, t.mpesa_shortcode, t.status, t.contact_email, t.created_at
            ORDER BY t.created_at DESC
            """
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
