import os
import sys
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from celery import Celery
from httpx import ASGITransport, AsyncClient
from internal_middleware import user_claims

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["DEBUG"] = "false"

from app.clients.gateway_client import GatewayClient
from app.db.models import ProfileDevice
from app.dependencies.profiles import get_profile_manager
from app.publishers.dependencies import CeleryConnector
from app.publishers.task_publisher import TaskPublisher

# from app.middlerware.context import user_claims
from app.services.cache_manager import CacheManager
from app.services.devices_manager import DeviceManager
from app.services.profiles_manager import ProfileManager
from main import create_app

INVALID_PROFILE_FIELDS = [
    ("about_me", "A" * 201),
    ("about_me", ""),
    ("activities", ["A"] * 26),
    ("country_id", 0),
    ("country_id", 2**31),
    ("city_id", 0),
    ("city_id", 2**31),
    ("citizenship", "A"),
    ("citizenship", "A" * 16),
    ("birth_date", "2002.09.09"),
    ("birth_date", ""),
]


class StubRedis:
    pass


@pytest.fixture
def app():
    app = create_app()
    app.state.redis = StubRedis()
    return app


@pytest.fixture
def device():
    return MagicMock(spec=ProfileDevice)


@pytest.fixture
def db():
    db = MagicMock()
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    db.flush = AsyncMock()
    db.refresh = AsyncMock()
    db.delete = AsyncMock()
    return db


@pytest.fixture
def payload():
    return MagicMock()


@pytest.fixture
def expected():
    return MagicMock()


@pytest.fixture
def result_mock():
    return MagicMock()


@pytest_asyncio.fixture
async def client(app) -> AsyncGenerator[AsyncClient, None, None]:

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as test_client:
        yield test_client


@pytest.fixture
def override_manager(app):
    def _override(manager):
        async def _get_manager():
            return manager

        app.dependency_overrides[get_profile_manager] = _get_manager
        return manager

    yield _override
    app.dependency_overrides.clear()


class MockRedis:
    def __init__(self):
        self.data = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ex=None):
        self.data[key] = value

    async def delete(self, key):
        self.data.pop(key, None)


@pytest.fixture
def redis_client():
    return MockRedis()


@pytest.fixture
def celery_app():
    return MagicMock(spec=Celery)


@pytest.fixture
def celery_connector(celery_app):
    return CeleryConnector(producer=celery_app)


@pytest.fixture
def task_publisher(celery_connector):
    TaskPublisher._instance = None
    publisher = TaskPublisher(connector=celery_connector)
    yield publisher
    TaskPublisher._instance = None


@pytest.fixture
def today():
    return datetime.now(UTC).date()


@pytest.fixture
def cache_manager(redis_client):
    return CacheManager(redis_client)


@pytest.fixture
def gateway_client():
    return GatewayClient()


@pytest.fixture
def device_manager(cache_manager, db):

    return DeviceManager(
        db=db,
        cache=cache_manager,
    )


@pytest.fixture
def profile_manager(cache_manager, gateway_client, db, task_publisher):

    return ProfileManager(
        db=db,
        cache=cache_manager,
        gateway_client=gateway_client,
        task_publisher=task_publisher,
    )


@pytest.fixture
def profile_settings():
    return SimpleNamespace(
        profile_id=1,
        show_profile=True,
        show_name_in_reviews=True,
        use_activity_for_recommendations=False,
        use_profile_for_recommendations=True,
        use_city_for_tour_matching=False,
    )


@pytest.fixture
def user_context():
    token = user_claims.set(
        {
            "id": 7,
            "is_active": True,
            "is_superuser": False,
        }
    )
    yield
    user_claims.reset(token)
