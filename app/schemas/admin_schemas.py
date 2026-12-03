from pydantic import Field

from app.schemas.profiles_schemas import (
    ProfileResponse,
    ProfileUpdate,
    ProfileValidated,
)

__all__ = ["ProfileCreate", "ProfileResponse", "ProfileUpdate", "ProfileValidated"]


class ProfileCreate(ProfileValidated):
    user_id: int = Field(gt=0)
