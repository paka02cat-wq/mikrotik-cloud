import time
from typing import Callable, Type, Iterable


def retry_sync(fn: Callable[[], any], *, retries: int = 3, backoff_base: float = 0.2,
               exceptions: Iterable[Type[BaseException]] = (Exception,)):
    last_exc = None
    for attempt in range(retries):
        try:
            return fn()
        except exceptions as e:
            last_exc = e
            sleep = backoff_base * (2 ** attempt)
            time.sleep(sleep)
    if last_exc:
        raise last_exc
