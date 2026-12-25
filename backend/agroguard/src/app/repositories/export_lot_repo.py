from __future__ import annotations

from typing import TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.export_lot import (
    ExportCertificate,
    ExportLabResult,
    ExportLot,
    ExportQualityCriterion,
)

T = TypeVar("T")


class ExportLotRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, lot_id: int) -> ExportLot | None:
        return await self.session.get(ExportLot, lot_id)

    async def get_with_evidence(self, lot_id: int) -> ExportLot | None:
        result = await self.session.execute(
            select(ExportLot)
            .options(
                selectinload(ExportLot.lab_results),
                selectinload(ExportLot.certificates),
                selectinload(ExportLot.quality_criteria),
            )
            .where(ExportLot.id == lot_id)
        )
        return result.scalar_one_or_none()

    async def list_lots(self, *, field_id: int | None = None) -> list[ExportLot]:
        query = select(ExportLot).order_by(ExportLot.created_at.desc())
        if field_id is not None:
            query = query.where(ExportLot.field_id == field_id)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    def add_lot(self, lot: ExportLot) -> ExportLot:
        self.session.add(lot)
        return lot

    def add_lab_result(self, lab_result: ExportLabResult) -> ExportLabResult:
        self.session.add(lab_result)
        return lab_result

    async def list_lab_results(self, lot_id: int) -> list[ExportLabResult]:
        result = await self.session.execute(
            select(ExportLabResult)
            .where(ExportLabResult.lot_id == lot_id)
            .order_by(ExportLabResult.created_at.desc())
        )
        return list(result.scalars().all())

    def add_certificate(self, certificate: ExportCertificate) -> ExportCertificate:
        self.session.add(certificate)
        return certificate

    async def list_certificates(self, lot_id: int) -> list[ExportCertificate]:
        result = await self.session.execute(
            select(ExportCertificate)
            .where(ExportCertificate.lot_id == lot_id)
            .order_by(ExportCertificate.created_at.desc())
        )
        return list(result.scalars().all())

    def add_criterion(self, criterion: ExportQualityCriterion) -> ExportQualityCriterion:
        self.session.add(criterion)
        return criterion

    async def list_criteria(self, lot_id: int) -> list[ExportQualityCriterion]:
        result = await self.session.execute(
            select(ExportQualityCriterion)
            .where(ExportQualityCriterion.lot_id == lot_id)
            .order_by(ExportQualityCriterion.created_at.desc())
        )
        return list(result.scalars().all())

    async def commit(self) -> None:
        await self.session.commit()

    async def refresh(self, entity: T) -> T:
        await self.session.refresh(entity)
        return entity
