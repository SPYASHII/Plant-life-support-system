
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from device_manager import manager
from models import Device, DeviceGroup
from schemas import DeviceGroupTreeNode, DeviceOut

def device_to_out(device: Device) -> DeviceOut:
    return DeviceOut(
        id=device.id,
        name=device.name,
        ip_address=device.ip_address,
        status=manager.effective_status(device.id, device.status),
        last_seen=device.last_seen,
        assigned_profile_id=device.assigned_profile_id,
        group_id=device.group_id,
    )

async def apply_group_profile(session: AsyncSession, group_id: int, profile_id: int | None) -> None:
    group = await session.get(DeviceGroup, group_id)
    if group is None:
        return
    group.assigned_profile_id = profile_id
    devices = await session.scalars(select(Device).where(Device.group_id == group_id))
    device_ids: list[int] = []
    for device in devices:
        device.assigned_profile_id = profile_id
        device_ids.append(device.id)
    await session.flush()
    for device_id in device_ids:
        await manager.refresh_profile(device_id)

async def build_group_tree(session: AsyncSession) -> list[DeviceGroupTreeNode]:
    groups = list(
        await session.scalars(
            select(DeviceGroup)
            .options(selectinload(DeviceGroup.devices))
            .order_by(DeviceGroup.name)
        )
    )
    devices = list(await session.scalars(select(Device).order_by(Device.name)))
    by_parent: dict[int | None, list[DeviceGroup]] = {}
    for group in groups:
        by_parent.setdefault(group.parent_id, []).append(group)

    def node_for(group: DeviceGroup) -> DeviceGroupTreeNode:
        direct_devices = [device_to_out(d) for d in devices if d.group_id == group.id]
        return DeviceGroupTreeNode(
            id=group.id,
            name=group.name,
            parent_id=group.parent_id,
            assigned_profile_id=group.assigned_profile_id,
            children=[node_for(child) for child in by_parent.get(group.id, [])],
            devices=direct_devices,
        )

    return [node_for(g) for g in by_parent.get(None, [])]
