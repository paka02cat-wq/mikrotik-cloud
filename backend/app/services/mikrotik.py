from routeros_api import RouterOsApiPool

class MikroTikService:
    def __init__(self, host: str, username: str, password: str, port: int = 8728, use_ssl: bool = False):
        self.host = host
        self.username = username
        self.password = password
        self.port = port
        self.use_ssl = use_ssl

    def __enter__(self):
        self.pool = RouterOsApiPool(
            host=self.host,
            username=self.username,
            password=self.password,
            port=self.port,
            use_ssl=self.use_ssl,
            plaintext_login=True,
        )
        self.api = self.pool.get_api()
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            self.pool.disconnect()
        except Exception:
            pass

    def _retry(self, fn):
        from ..utils.retry import retry_sync
        return retry_sync(fn, retries=3, backoff_base=0.3)

    def set_hotspot_user_profile(self, username: str, profile: str):
        def _op():
            users = self.api.get_resource('/ip/hotspot/user')
            existing = users.get(name=username)
            if not existing:
                users.add(name=username, profile=profile)
            else:
                users.set(id=existing[0]['.id'], profile=profile)
        return self._retry(_op)

    def set_hotspot_user_limit_uptime(self, username: str, duration_days: int):
        def _op():
            users = self.api.get_resource('/ip/hotspot/user')
            existing = users.get(name=username)
            if existing:
                users.set(id=existing[0]['.id'], **{"limit-uptime": f"{duration_days}d"})
        return self._retry(_op)

    def set_pppoe_secret_profile(self, username: str, profile: str):
        def _op():
            secrets = self.api.get_resource('/ppp/secret')
            existing = secrets.get(name=username)
            if not existing:
                secrets.add(name=username, profile=profile, service='pppoe')
            else:
                secrets.set(id=existing[0]['.id'], profile=profile)
        return self._retry(_op)

    def set_pppoe_secret_limit_uptime(self, username: str, duration_days: int):
        def _op():
            secrets = self.api.get_resource('/ppp/secret')
            existing = secrets.get(name=username)
            if existing:
                try:
                    secrets.set(id=existing[0]['.id'], **{"limit-uptime": f"{duration_days}d"})
                except Exception:
                    # Some RouterOS versions may not support limit-uptime on PPP secret; ignore
                    pass
        return self._retry(_op)
