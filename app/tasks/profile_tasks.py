from sqlalchemy.exc import OperationalError, TimeoutError
from sqlalchemy.ext.asyncio import AsyncSession

from app.celery.app import app as celery_app
from app.celery.base_task import AsyncDatabaseTask
from app.crud.favorite_locations_crud import delete_favorite_locations
from app.crud.profiles_crud import delete_profile_by_user_id


class ProfileTask(AsyncDatabaseTask):
    autoretry_for = (
        OperationalError,
        TimeoutError,
    )

    max_retries = 5
    retry_backoff = 5
    retry_backoff_max = 300
    retry_jitter = True


class SoftDeleteProfileTask(ProfileTask):
    name = "profile.soft_delete_profile"

    async def run_async(self, db: AsyncSession, user_id: int) -> None:
        await delete_profile_by_user_id(
            db=db,
            user_id=user_id,
        )


class DeleteFavoriteLocationsTask(ProfileTask):
    name = "profile.delete_favorite_locations"

    async def run_async(self, db: AsyncSession, location_id: int) -> None:
        await delete_favorite_locations(
            db=db,
            location_id=location_id,
        )


celery_app.register_task(SoftDeleteProfileTask())
celery_app.register_task(DeleteFavoriteLocationsTask())
