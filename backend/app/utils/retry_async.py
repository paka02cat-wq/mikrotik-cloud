import asyncio
from typing import Awaitable, Callable, Type, Iterable


async def retry_async(fn: Callable[[], Awaitable], *, retries: int = 3, backoff_base: float = 0.2,
                      exceptions: Iterable[Type[BaseException]] = (Exception,)):
    last_exc = None
    for attempt in range(retries):
        try:
            return await fn()
        except exceptions as e:
            last_exc = e
            sleep = backoff_base * (2 ** attempt)
            await asyncio.sleep(sleep)
    if last_exc:
        raise last_exc
