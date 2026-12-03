from datetime import UTC, date, datetime
from typing import Annotated

from dateutil.relativedelta import relativedelta
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from app.schemas.constants import (
    MAX_AGE,
    MAX_LEN_ABOUT_ME,
    MAX_LEN_ACTIVITIES,
    MAX_LEN_CITIZENSHIP,
    MAX_LEN_NAME,
    MAX_VALUE_INTEGER,
    MIN_AGE,
    MIN_LEN_ABOUT_ME,
    MIN_LEN_CITIZENSHIP,
    MIN_LEN_NAME,
    MIN_VALUE_INTEGER,
    PATTERN_CITIZENSHIP,
    PATTERN_NAME,
)
from app.schemas.validators.activeties import Activity, validate_activities
from app.schemas.validators.phone_number import normalize_phone_number
from app.utils.enums import Gender

PositiveInt32 = Annotated[StrictInt, Field(ge=MIN_VALUE_INTEGER, le=MAX_VALUE_INTEGER)]


class ProfileBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_name: str | None = None
    last_name: str | None = None
    phone_number: str | None = None
    birth_date: date | None = None
    about_me: str | None = None
    activities: list[str] = Field(default_factory=list)
    country_id: int | None = None
    city_id: int | None = None
    citizenship: str | None = None
    gender: Gender = Gender.PREFER_NOT_TO_SAY
    skill: int | None = None

    # Времено отключено по просьбе тестеров. До подключения бакета
    # avatar_url: Optional[str] = None


class ProfileValidated(ProfileBase):
    first_name: str | None = Field(
        default=None,
        min_length=MIN_LEN_NAME,
        max_length=MAX_LEN_NAME,
        pattern=PATTERN_NAME,
    )
    last_name: str | None = Field(
        default=None,
        min_length=MIN_LEN_NAME,
        max_length=MAX_LEN_NAME,
        pattern=PATTERN_NAME,
    )
    about_me: str | None = Field(
        default=None,
        min_length=MIN_LEN_ABOUT_ME,
        max_length=MAX_LEN_ABOUT_ME,
        description="Произвольная информация о себе.",
    )
    activities: list[Activity] = Field(
        default_factory=list,
        max_length=MAX_LEN_ACTIVITIES,
        description="External activity identifiers from activities service",
    )
    country_id: PositiveInt32 | None = None
    city_id: PositiveInt32 | None = None
    citizenship: str | None = Field(
        default=None,
        min_length=MIN_LEN_CITIZENSHIP,
        max_length=MAX_LEN_CITIZENSHIP,
        pattern=PATTERN_CITIZENSHIP,
    )
    gender: Gender = Field(default=Gender.PREFER_NOT_TO_SAY)
    skill: PositiveInt32 | None = None

    # Времено отключено по просьбе тестеров. До подключения бакета
    # avatar_url: Optional[str] = None

    @field_validator("activities")
    @classmethod
    def validate_activities(cls, activities: list[Activity]) -> list[Activity]:
        return validate_activities(activities)

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, phone_number: str | None) -> str | None:
        if phone_number is not None:
            return normalize_phone_number(phone_number)
        return None

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, value: date | None) -> date | None:
        if value is not None:
            age = relativedelta(datetime.now(UTC).date(), value).years
            if age < MIN_AGE:
                raise ValueError("User must be at least 18 years old")
            elif age > MAX_AGE:
                raise ValueError("The user cannot be older than 120 years")
        return value


class ProfileCreate(ProfileValidated):
    pass


class ProfileUpdate(ProfileValidated):
    pass


class ProfileResponse(ProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    role: str
    created_at: datetime
    updated_at: datetime


class ProfileHiddenResponse(BaseModel):
    detail: str


class FavoriteLocationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location_id: int = Field(gt=0)


class FavoriteLocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    location_id: int
    created_at: datetime


class FavoriteLocationsResponse(BaseModel):
    location_ids: list[FavoriteLocationResponse]


class ProfileSettings(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    show_profile: bool
    show_name_in_reviews: bool
    use_activity_for_recommendations: bool
    use_profile_for_recommendations: bool
    use_city_for_tour_matching: bool


class ProfileSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    show_profile: bool | None = None
    show_name_in_reviews: bool | None = None
    use_activity_for_recommendations: bool | None = None
    use_profile_for_recommendations: bool | None = None
    use_city_for_tour_matching: bool | None = None
