from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession


class _HasDatabase(Protocol):
    db: AsyncSession


def commit_on_success(
    method: Callable[..., Awaitable[Any]],
) -> Callable[..., Awaitable[Any]]:
    @wraps(method)
    async def wrapper(
        self: _HasDatabase,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        try:
            result = await method(self, *args, **kwargs)
            await self.db.commit()
            return result
        except BaseException:
            await self.db.rollback()
            raise

    return wrapper
