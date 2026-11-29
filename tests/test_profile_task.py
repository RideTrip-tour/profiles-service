from unittest.mock import AsyncMock, patch

import pytest

from app.tasks.profile_tasks import (
    DeleteFavoriteLocationsTask,
    SoftDeleteProfileTask,
)


@pytest.mark.parametrize(
    ("task_class", "crud_function", "kwargs"),
    [
        (
            SoftDeleteProfileTask,
            "delete_profile_by_user_id",
            {"user_id": 10},
        ),
        (
            DeleteFavoriteLocationsTask,
            "delete_favorite_locations",
            {"location_id": 20},
        ),
    ],
)
@pytest.mark.asyncio
async def test_run_async(db, task_class, crud_function, kwargs):
    task = task_class()

    with patch(
        f"app.tasks.profile_tasks.{crud_function}",
        new_callable=AsyncMock,
    ) as delete_mock:
        result = await task.run_async(db=db, **kwargs)

    assert result is None
    delete_mock.assert_awaited_once_with(db=db, **kwargs)


@pytest.mark.parametrize(
    ("task_class", "task_name"),
    [
        (SoftDeleteProfileTask, "profile.soft_delete_profile"),
        (DeleteFavoriteLocationsTask, "profile.delete_favorite_locations"),
    ],
)
def test_task_configuration(task_class, task_name):
    task = task_class()

    assert task.name == task_name
    assert task.max_retries == 5
    assert task.retry_backoff == 5
    assert task.retry_backoff_max == 300
    assert task.retry_jitter is True
