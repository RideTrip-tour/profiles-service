from unittest.mock import AsyncMock, MagicMock

import pytest

from app.db.models import ProfileDevice


@pytest.mark.asyncio
async def test_register_device_returns_without_database_call_when_cached(
    device_manager,
    redis_client,
    monkeypatch,
):
    redis_client.data["profile_service:device:7:device-7"] = "7-device-7"
    create_device = AsyncMock()
    monkeypatch.setattr(
        "app.services.devices_manager.crud_create_or_update_device",
        create_device,
    )
    await device_manager.register_device(
        profile_id=7,
        device_id="device-7",
    )

    create_device.assert_not_awaited()


@pytest.mark.asyncio
async def test_register_device_creates_or_updates_device_when_not_cached(
    device_manager,
    redis_client,
    monkeypatch,
):
    create_device = AsyncMock()
    monkeypatch.setattr(
        "app.services.devices_manager.crud_create_or_update_device",
        create_device,
    )
    await device_manager.register_device(
        profile_id=7,
        device_id="device-7",
        device_name="Chrome",
        platform='"Windows"',
        user_agent="Mozilla/5.0",
    )

    create_device.assert_awaited_once_with(
        device_manager.db,
        7,
        "device-7",
        "Chrome",
        '"Windows"',
        "Mozilla/5.0",
    )
    device_manager.db.commit.assert_awaited_once()
    assert redis_client.data["profile_service:device:7:device-7"] == "7-device-7"


@pytest.mark.asyncio
async def test_register_device_uses_correct_cache_key(
    device_manager,
    redis_client,
    monkeypatch,
):
    create_device = AsyncMock()
    monkeypatch.setattr(
        "app.services.devices_manager.crud_create_or_update_device",
        create_device,
    )
    await device_manager.register_device(
        profile_id=10,
        device_id="device-10",
    )

    create_device.assert_awaited_once_with(
        device_manager.db,
        10,
        "device-10",
        None,
        None,
        None,
    )
    assert "profile_service:device:10:device-10" in redis_client.data


@pytest.mark.asyncio
async def test_get_device(device_manager, monkeypatch, device):

    async def mock_get_device(db, profile_id, device_id):
        assert db is device_manager.db
        assert profile_id == 7
        assert device_id == "device-7"
        return device

    monkeypatch.setattr(
        "app.services.devices_manager.crud_get_device",
        mock_get_device,
    )
    result = await device_manager.get_device(
        profile_id=7,
        device_id="device-7",
    )
    assert result is device


@pytest.mark.asyncio
async def test_get_device_returns_none_when_device_not_found(
    device_manager, monkeypatch
):
    get_device = AsyncMock(return_value=None)
    monkeypatch.setattr(
        "app.services.devices_manager.crud_get_device",
        get_device,
    )
    result = await device_manager.get_device(
        profile_id=7,
        device_id="device-7",
    )

    assert result is None
    get_device.assert_awaited_once_with(device_manager.db, 7, "device-7")


@pytest.mark.asyncio
async def test_get_devices(device_manager, monkeypatch):
    devices = [
        MagicMock(spec=ProfileDevice),
        MagicMock(spec=ProfileDevice),
    ]

    async def mock_get_devices(db, profile_id):
        assert db is device_manager.db
        assert profile_id == 7
        return devices

    monkeypatch.setattr(
        "app.services.devices_manager.crud_get_devices",
        mock_get_devices,
    )
    result = await device_manager.get_devices(profile_id=7)
    assert result == devices


@pytest.mark.asyncio
async def test_get_devices_returns_empty_list(device_manager, monkeypatch):
    get_devices = AsyncMock(return_value=[])
    monkeypatch.setattr(
        "app.services.devices_manager.crud_get_devices",
        get_devices,
    )
    result = await device_manager.get_devices(profile_id=7)

    assert result == []
    get_devices.assert_awaited_once_with(device_manager.db, 7)


@pytest.mark.asyncio
async def test_delete_device(device_manager, redis_client, monkeypatch):
    key = device_manager.cache.device_keys.get_device(7, "device-7")
    redis_client.data[key] = "7-device-7"
    delete_device = AsyncMock(return_value=True)
    monkeypatch.setattr(
        "app.services.devices_manager.crud_delete_device",
        delete_device,
    )

    await device_manager.delete_device(
        profile_id=7,
        device_id="device-7",
    )

    delete_device.assert_awaited_once_with(device_manager.db, 7, "device-7")
    device_manager.db.commit.assert_awaited_once()
    assert key not in redis_client.data


@pytest.mark.asyncio
async def test_delete_device_when_device_not_found(
    device_manager, redis_client, monkeypatch
):
    key = device_manager.cache.device_keys.get_device(7, "device-7")
    redis_client.data[key] = "7-device-7"
    delete_device = AsyncMock(return_value=False)
    monkeypatch.setattr(
        "app.services.devices_manager.crud_delete_device",
        delete_device,
    )

    await device_manager.delete_device(
        profile_id=7,
        device_id="device-7",
    )

    delete_device.assert_awaited_once_with(device_manager.db, 7, "device-7")
    assert redis_client.data[key] == "7-device-7"
