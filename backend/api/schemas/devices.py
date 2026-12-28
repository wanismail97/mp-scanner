import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from core.enums import DevicePlatform


class DeviceRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: DevicePlatform = DevicePlatform.ANDROID
    push_token: str = Field(min_length=10, max_length=4096)
    name: str | None = Field(default=None, max_length=200)


class DeviceOut(BaseModel):
    """The push token is not echoed back."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    platform: str
    name: str | None
    last_seen_at: datetime | None
    created_at: datetime
