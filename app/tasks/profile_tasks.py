from sqlalchemy.ext.asyncio import AsyncSession
from task_publisher import AsyncDatabaseTask

from app.celery.app import app as celery_app
from app.crud.favorite_locations_crud import delete_favorite_locations
from app.crud.profiles_crud import delete_profile_by_user_id
from app.db.database import AsyncSessionLocalCelery


class AsyncProfileTask(AsyncDatabaseTask):
    session_factory = AsyncSessionLocalCelery


class SoftDeleteProfileTask(AsyncProfileTask):
    name = "profile.soft_delete_profile"

    async def run_async(self, db: AsyncSession, user_id: int) -> None:
        await delete_profile_by_user_id(
            db=db,
            user_id=user_id,
        )


class DeleteFavoriteLocationsTask(AsyncProfileTask):
    name = "profile.delete_favorite_locations"

    async def run_async(self, db: AsyncSession, location_id: int) -> None:
        await delete_favorite_locations(
            db=db,
            location_id=location_id,
        )


celery_app.register_task(SoftDeleteProfileTask())
celery_app.register_task(DeleteFavoriteLocationsTask())
