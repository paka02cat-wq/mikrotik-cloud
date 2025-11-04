from datetime import datetime
from typing import Dict, List
import logging

import psycopg

from ..config import settings

logger = logging.getLogger(__name__)


class RADIUSManager:
    """
    FreeRADIUS integration using PostgreSQL (psycopg)
    Provides user provisioning and accounting helpers.
    """

    def __init__(self):
        self.dsn = settings.database_url

    def _conn(self):
        return psycopg.connect(self.dsn)

    # ---------- Provisioning ----------
    def create_radius_user(
        self,
        *,
        username: str,
        password: str,
        profile_name: str,
        valid_until: datetime,
        tenant_id: int,
        transaction_id: int | None,
    ) -> bool:
        """Create or update a RADIUS user with expiry and attributes."""
        try:
            with self._conn() as conn, conn.cursor() as cur:
                # radcheck: Cleartext-Password
                cur.execute(
                    """
                    INSERT INTO radcheck (username, attribute, op, value)
                    VALUES (%s, 'Cleartext-Password', ':=', %s)
                    ON CONFLICT (username, attribute)
                    DO UPDATE SET value = EXCLUDED.value
                    """,
                    (username, password),
                )

                # radreply attributes
                attrs: list[tuple[str, str, str]] = [
                    (username, 'Mikrotik-Rate-Limit', profile_name),
                    (username, 'Session-Timeout', str(self._calculate_timeout(valid_until))),
                    (username, 'Acct-Interim-Interval', '300'),
                ]
                for u, attr, val in attrs:
                    cur.execute(
                        """
                        INSERT INTO radreply (username, attribute, op, value)
                        VALUES (%s, %s, ':=', %s)
                        """,
                        (u, attr, val),
                    )

                # group membership
                cur.execute(
                    """
                    INSERT INTO radusergroup (username, groupname, priority)
                    VALUES (%s, %s, 1)
                    ON CONFLICT (username, groupname) DO NOTHING
                    """,
                    (username, profile_name),
                )

                # tracking
                cur.execute(
                    """
                    INSERT INTO radius_users_tracking (username, tenant_id, transaction_id, created_at, expires_at, is_active)
                    VALUES (%s, %s, %s, NOW(), %s, TRUE)
                    ON CONFLICT (username)
                    DO UPDATE SET tenant_id = EXCLUDED.tenant_id,
                                  transaction_id = COALESCE(EXCLUDED.transaction_id, radius_users_tracking.transaction_id),
                                  expires_at = EXCLUDED.expires_at,
                                  is_active = TRUE
                    """,
                    (username, tenant_id, transaction_id, valid_until),
                )
            logger.info("RADIUS user created/updated: %s", username)
            return True
        except Exception as e:
            logger.exception("create_radius_user failed: %s", e)
            return False

    def disable_radius_user(self, username: str) -> bool:
        try:
            with self._conn() as conn, conn.cursor() as cur:
                # Deny auth via Auth-Type := Reject (upsert on (username, attribute))
                cur.execute(
                    """
                    INSERT INTO radcheck (username, attribute, op, value)
                    VALUES (%s, 'Auth-Type', ':=', 'Reject')
                    ON CONFLICT (username, attribute)
                    DO UPDATE SET value = 'Reject'
                    """,
                    (username,),
                )
                # Mark inactive
                cur.execute(
                    """
                    UPDATE radius_users_tracking
                       SET is_active = FALSE, disabled_at = NOW()
                     WHERE username = %s
                    """,
                    (username,),
                )
            logger.info("RADIUS user disabled: %s", username)
            return True
        except Exception as e:
            logger.exception("disable_radius_user failed: %s", e)
            return False

    # ---------- Sessions ----------
    def get_active_sessions(self, tenant_id: int) -> List[Dict]:
        try:
            with self._conn() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT ra.username, ra.nasipaddress, ra.framedipaddress, ra.acctstarttime,
                           ra.acctinputoctets, ra.acctoutputoctets, ra.acctsessionid
                      FROM radacct ra
                      JOIN radius_users_tracking rut ON ra.username = rut.username
                     WHERE rut.tenant_id = %s AND ra.acctstoptime IS NULL
                     ORDER BY ra.acctstarttime DESC
                    """,
                    (tenant_id,),
                )
                rows = cur.fetchall()
                out: list[Dict] = []
                now = datetime.now()
                for r in rows:
                    start = r[3]
                    duration = int((now - start).total_seconds()) if start else 0
                    out.append(
                        {
                            "username": r[0],
                            "nas_ip": r[1],
                            "framed_ip": r[2],
                            "start_time": start.isoformat() if start else None,
                            "download_bytes": int(r[4] or 0),
                            "upload_bytes": int(r[5] or 0),
                            "session_id": r[6],
                            "duration": duration,
                        }
                    )
                return out
        except Exception as e:
            logger.exception("get_active_sessions failed: %s", e)
            return []

    def process_accounting_start(self, accounting_data: Dict) -> bool:
        try:
            with self._conn() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO radacct (acctsessionid, username, nasipaddress, framedipaddress, acctstarttime, acctstatustype)
                    VALUES (%s, %s, %s, %s, NOW(), 'Start')
                    ON CONFLICT (acctsessionid) DO NOTHING
                    """,
                    (
                        accounting_data.get("Acct-Session-Id"),
                        accounting_data.get("User-Name"),
                        accounting_data.get("NAS-IP-Address"),
                        accounting_data.get("Framed-IP-Address"),
                    ),
                )
                cur.execute(
                    """
                    UPDATE radius_users_tracking
                       SET last_session_start = NOW()
                     WHERE username = %s
                    """,
                    (accounting_data.get("User-Name"),),
                )
            return True
        except Exception as e:
            logger.exception("process_accounting_start failed: %s", e)
            return False

    def process_accounting_stop(self, accounting_data: Dict) -> bool:
        try:
            with self._conn() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE radacct
                       SET acctstoptime = NOW(),
                           acctstatustype = 'Stop',
                           acctinputoctets = %s,
                           acctoutputoctets = %s,
                           acctsessiontime = %s,
                           acctterminatecause = %s
                     WHERE acctsessionid = %s
                    """,
                    (
                        accounting_data.get("Acct-Input-Octets", 0),
                        accounting_data.get("Acct-Output-Octets", 0),
                        accounting_data.get("Acct-Session-Time", 0),
                        accounting_data.get("Acct-Terminate-Cause", "Unknown"),
                        accounting_data.get("Acct-Session-Id"),
                    ),
                )
            return True
        except Exception as e:
            logger.exception("process_accounting_stop failed: %s", e)
            return False

    def cleanup_expired_users(self) -> int:
        try:
            with self._conn() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT username
                      FROM radius_users_tracking
                     WHERE expires_at < NOW() AND is_active = TRUE
                    """
                )
                users = [r[0] for r in cur.fetchall()]
                for u in users:
                    self.disable_radius_user(u)
                logger.info("Disabled %d expired RADIUS users", len(users))
                return len(users)
        except Exception as e:
            logger.exception("cleanup_expired_users failed: %s", e)
            return 0

    @staticmethod
    def _calculate_timeout(valid_until: datetime) -> int:
        delta = valid_until - datetime.now()
        return max(int(delta.total_seconds()), 0)
