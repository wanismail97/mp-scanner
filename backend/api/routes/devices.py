import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import select

from api.dependencies.db import SessionDep
from api.dependencies.user import CurrentUser
from api.schemas.devices import DeviceOut, DeviceRegister
from core.models import Device
from modules import devices

router = APIRouter(prefix="/devices", tags=["devices"])


@router.post("", response_model=DeviceOut)
async def register_device(
    body: DeviceRegister, session: SessionDep, user: CurrentUser, response: Response
) -> DeviceOut:
    """Register (or refresh) this device's push token. 201 when new, 200 when refreshed."""
    device, created = await devices.register(
        session,
        user.id,
        platform=body.platform.value,
        push_token=body.push_token,
        name=body.name,
    )
    await session.commit()
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return DeviceOut.model_validate(device)


@router.get("", response_model=list[DeviceOut])
async def list_devices(session: SessionDep, user: CurrentUser) -> list[DeviceOut]:
    rows = await session.scalars(
        select(Device).where(Device.user_id == user.id).order_by(Device.created_at)
    )
    return [DeviceOut.model_validate(d) for d in rows]


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unregister_device(
    device_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> Response:
    """Stop push to this device (sign out). Idempotent."""
    await devices.unregister(session, user.id, device_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
