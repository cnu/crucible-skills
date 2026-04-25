"""Database routing module with primary-replica support."""

from .router import (
    DatabaseRouter,
    DBNode,
    DBRole,
    get_router,
    init_router,
    close_router,
)

__all__ = [
    "DatabaseRouter",
    "DBNode",
    "DBRole",
    "get_router",
    "init_router",
    "close_router",
]
