import logging
from typing import TypeVar

import httpx
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.gateway_client import GatewayClient
from app.crud.favorite_locations_crud import (
    delete_favorite_location as crud_delete_favorite_location,
)
from app.crud.favorite_locations_crud import (
    get_favorite_location as crud_get_favorite_location,
)
from app.crud.favorite_locations_crud import (
    get_or_create_favorite_location as crud_get_or_create_favorite_location,
)
from app.crud.profile_settings_crud import (
    get_profile_settings as crud_get_profile_settings,
)
from app.crud.profile_settings_crud import (
    update_profile_settings as crud_update_profile_settings,
)
from app.crud.profiles_crud import (
    admin_create_profile as crud_admin_create_profile,
)
from app.crud.profiles_crud import (
    create_profile as crud_create_profile,
)
from app.crud.profiles_crud import (
    delete_profile_by_id as crud_delete_profile_by_id,
)
from app.crud.profiles_crud import (
    delete_profile_permanently_by_user_id as crud_delete_profile_permanently_by_user_id,
)
from app.crud.profiles_crud import (
    get_profile_by_id as crud_get_profile_by_id,
)
from app.crud.profiles_crud import (
    get_profile_by_user_id as crud_get_profile_by_user_id,
)
from app.crud.profiles_crud import (
    get_profile_id_by_user_id as crud_get_profile_id_by_user_id,
)
from app.crud.profiles_crud import (
    restore_profile_by_user_id as crud_restore_profile_by_user_id,
)
from app.crud.profiles_crud import (
    update_profile_by_id as crud_update_profile_by_id,
)
from app.crud.profiles_crud import (
    update_profile_by_user_id as crud_update_profile_by_user_id,
)
from app.db.models import FavoriteLocation, ProfileSettings
from app.db.transaction import commit_on_success
from app.publishers.task_publisher import TaskPublisher
from app.schemas.admin_schemas import ProfileCreate as AdminProfileCreate
from app.schemas.profiles_schemas import (
    ProfileBase,
    ProfileCreate,
    ProfileSettingsUpdate,
    ProfileUpdate,
)
from app.services.cache_manager import CacheManager
from app.utils.converters import convert_value_to_int

logger = logging.getLogger(__name__)


T = TypeVar("T")


class ProfileManager:
    def __init__(
        self,
        db: AsyncSession,
        cache: CacheManager,
        gateway_client: GatewayClient,
        task_publisher: TaskPublisher,
    ):
        self.db = db
        self.cache = cache
        self.gateway_client = gateway_client
        self.task_publisher = task_publisher

    @commit_on_success
    async def create_profile(self, user_id: int, profile_in: ProfileCreate):
        existing_profile = await crud_get_profile_by_user_id(self.db, user_id)
        self._raise_conflict_if_exists(existing_profile)
        await self._validate_city_country_level(profile_in)
        profile = await crud_create_profile(self.db, user_id, profile_in)
        logger.info(
            "Profile created: user_id=%s profile_id=%s",
            user_id,
            profile.id,
        )
        await self.cache.set(
            key=self.cache.profile_keys.get_show_profile(profile.id),
            value="1" if profile.settings.show_profile else "0",
        )
        return profile

    @commit_on_success
    async def admin_create_profile(self, profile_in: AdminProfileCreate):
        existing_profile = await crud_get_profile_by_user_id(
            self.db, profile_in.user_id
        )
        self._raise_conflict_if_exists(existing_profile)
        await self._validate_city_country_level(profile_in)
        profile = await crud_admin_create_profile(self.db, profile_in)
        logger.info(
            "Profile created by admin: user_id=%s profile_id=%s",
            profile.user_id,
            profile.id,
        )
        return profile

    async def get_profile_by_user_id(self, user_id: int, is_active: bool | None = None):
        return self.get_or_raise_not_found(
            await crud_get_profile_by_user_id(self.db, user_id, is_active=is_active)
        )

    async def get_profile_by_id(self, profile_id: int):
        profile = await crud_get_profile_by_id(self.db, profile_id)
        self._raise_not_found(profile)
        return profile

    async def _validate_city_country_level(self, payload: ProfileBase) -> None:
        try:
            if payload.country_id is not None:
                await self.gateway_client.check_country_exists(payload.country_id)
            if payload.city_id is not None:
                await self.gateway_client.check_city_exists(payload.city_id)
            if payload.skill is not None:
                await self.gateway_client.check_level_exists(payload.skill)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc

    async def get_profile_id(
        self, user_id: int, is_active: bool | None = None
    ) -> int | None:
        key = self.cache.profile_keys.get_profile_id(user_id=user_id)
        cached_profile_id = await self.cache.get(key)
        if cached_profile_id is not None:
            logger.debug(
                "Profile ID cache hit: user_id=%s profile_id=%s",
                user_id,
                cached_profile_id,
            )
            return convert_value_to_int(cached_profile_id)
        logger.debug("Profile ID cache miss: user_id=%s", user_id)
        profile_id = await self._get_profile_id_from_db(
            user_id=user_id, is_active=is_active
        )
        logger.debug(
            "Profile ID loaded from database: user_id=%s profile_id=%s",
            user_id,
            profile_id,
        )
        if profile_id is not None:
            await self.cache.set(value=profile_id, key=key)
            logger.debug("Profile ID cached: profile_id=%s", profile_id)
        return profile_id

    async def get_profile_id_or_raise(
        self, user_id: int, is_active: bool | None = None
    ) -> int:
        return self.get_or_raise_not_found(
            await self.get_profile_id(user_id, is_active=is_active)
        )

    async def _get_profile_id_from_db(
        self, user_id: int, is_active: bool | None = None
    ) -> int | None:
        return await crud_get_profile_id_by_user_id(
            db=self.db, user_id=user_id, is_active=is_active
        )

    @commit_on_success
    async def update_profile_by_user_id(self, user_id: int, payload: ProfileUpdate):
        await self._validate_city_country_level(payload)
        profile = self.get_or_raise_not_found(
            await crud_update_profile_by_user_id(self.db, user_id, payload)
        )
        logger.info(
            "Profile updated: user_id=%s profile_id=%s",
            user_id,
            profile.id,
        )
        return profile

    @commit_on_success
    async def restore_profile_by_user_id(self, user_id: int):
        profile = self.get_or_raise_not_found(
            await crud_restore_profile_by_user_id(self.db, user_id)
        )
        logger.info("Profile updated: profile_id=%s", profile.id)
        return profile

    @commit_on_success
    async def update_profile_by_id(self, profile_id: int, payload: ProfileUpdate):
        await self._validate_city_country_level(payload)
        profile = await crud_update_profile_by_id(self.db, profile_id, payload)
        self._raise_not_found(profile)
        logger.info("Profile updated: profile_id=%s", profile_id)
        return profile

    async def delete_profile_by_user_id(self, user_id: int) -> None:
        await self.task_publisher.delete_profile_and_account(user_id=user_id)
        logger.info(
            "Profile and Account soft-deleted tasks published:: user_id=%s", user_id
        )

    @commit_on_success
    async def delete_profile_permanently_by_user_id(self, user_id: int) -> None:
        deleted = await crud_delete_profile_permanently_by_user_id(self.db, user_id)
        logger.info(
            (
                "Profile permanently deleted: user_id=%s"
                if deleted
                else "Profile already deleted or not found: user_id=%s"
            ),
            user_id,
        )

    @commit_on_success
    async def delete_profile_by_id(self, profile_id: int) -> None:
        deleted = await crud_delete_profile_by_id(self.db, profile_id)
        self._raise_not_found(deleted)
        await self.gateway_client.delete_current_user()
        logger.info("Profile deleted: profile_id=%s", profile_id)

    @commit_on_success
    async def add_favorite_location(self, user_id: int, location_id: int):
        try:
            await self.gateway_client.check_location_exists(location_id)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == status.HTTP_404_NOT_FOUND:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Location not found",
                ) from exc
            raise
        favorite_location = await crud_get_or_create_favorite_location(
            self.db,
            user_id,
            location_id,
        )
        self._raise_not_found(favorite_location, detail="Not found")
        logger.info(
            "Favorite location added: user_id=%s location_id=%s",
            user_id,
            location_id,
        )
        return favorite_location

    async def get_favorite_location(
        self,
        user_id: int,
    ) -> list[FavoriteLocation]:
        return await crud_get_favorite_location(self.db, user_id)

    @commit_on_success
    async def delete_favorite_location(
        self,
        user_id: int,
        location_id: int,
    ) -> None:
        await crud_delete_favorite_location(self.db, user_id, location_id)
        logger.info(
            "Favorite location deleted: user_id=%s location_id=%s",
            user_id,
            location_id,
        )

    def get_or_raise_not_found(
        self, obj: T | None, detail: str = "Profile not found"
    ) -> T:
        if not obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=detail,
            )
        return obj

    async def get_profile_settings(self, profile_id: int) -> ProfileSettings:
        profile_settings = self.get_or_raise_not_found(
            await crud_get_profile_settings(self.db, profile_id),
            detail="Profile settings not found",
        )
        logger.info(
            "Profile settings retrieved: profile_id=%s",
            profile_id,
        )
        return profile_settings

    @commit_on_success
    async def update_profile_settings(
        self,
        profile_id: int,
        payload: ProfileSettingsUpdate,
    ):
        profile_settings = await crud_update_profile_settings(
            self.db,
            await self.get_profile_settings(profile_id),
            payload,
        )
        await self.cache.set(
            key=self.cache.profile_keys.get_show_profile(profile_id),
            value="1" if profile_settings.show_profile else "0",
        )
        logger.info(
            "Profile settings updated: profile_id=%s",
            profile_id,
        )
        return profile_settings

    async def get_show_profile(self, profile_id: int) -> bool:
        key = self.cache.profile_keys.get_show_profile(profile_id)
        cached_value = await self.cache.get(key)

        if cached_value is not None:
            logger.debug(
                "Profile visibility cache hit: profile_id=%s",
                profile_id,
            )
            return cached_value == "1"

        logger.debug(
            "Profile visibility cache miss: profile_id=%s",
            profile_id,
        )
        profile_settings = await self.get_profile_settings(profile_id=profile_id)
        show_profile = profile_settings.show_profile
        await self.cache.set(
            key=key,
            value="1" if show_profile else "0",
        )
        logger.debug(
            "Profile visibility cached: profile_id=%s show_profile=%s",
            profile_id,
            show_profile,
        )
        return show_profile

    @staticmethod
    def _raise_not_found(obj: T | None, detail: str = "Profile not found") -> None:
        if not obj:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)

    @staticmethod
    def _raise_conflict_if_exists(
        existing_obj: T | None, detail: str = "Profile already exists"
    ) -> None:
        if existing_obj:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=detail,
            )
