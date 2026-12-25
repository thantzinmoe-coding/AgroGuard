from __future__ import annotations

from datetime import timedelta

from app.core.exceptions import BadRequestError, NotFoundError, ValidationError
from app.models.export_lot import (
    ExportCertificate,
    ExportLabResult,
    ExportLot,
    ExportQualityCriterion,
)
from app.repositories.assessment_repo import AssessmentRepository
from app.repositories.export_lot_repo import ExportLotRepository
from app.repositories.field_repo import FieldRepository
from app.repositories.observation_repo import ObservationRepository
from app.schemas.eu_export_quality import (
    EUCriteriaImportValidateRequest,
    EUCriteriaImportValidateResponse,
    EUMemberStateEntry,
    EUReadinessResponse,
    EURequirementsResponse,
    FruitCatalogEntry,
)
from app.schemas.export_quality import (
    ExportCertificateCreateRequest,
    ExportCertificateResponse,
    ExportLabResultCreateRequest,
    ExportLotCreateRequest,
    ExportLotDetailResponse,
    ExportQualityCriterionCreateRequest,
    ExportQualityGapResponse,
    ExportReadinessResponse,
    ExportTraceabilityResponse,
)
from app.services.eu_criteria_importer import validate_rows
from app.services.eu_criteria_reference import get_requirements
from app.services.eu_export_readiness import evaluate_eu_readiness
from app.services.eu_fruit_catalog import get_fruit_by_code, get_fruit_catalog
from app.services.eu_member_states import EU_MEMBER_STATES, is_valid_member_state
from app.services.export_quality import (
    TRACEABILITY_WINDOW_DAYS,
    build_evidence_pack_csv,
    build_traceability_response,
    certificate_responses,
    compute_quality_gaps,
    compute_readiness,
)

QUALITY_GAP_DISCLAIMER = (
    "Buyer-specification comparisons only. Not a regulatory compliance verdict, "
    "certification, or export approval -- a designated human reviewer/certifier "
    "always makes that call."
)

EU_REQUIREMENTS_DISCLAIMER = (
    "Reference knowledge only, not evidence of anything about a specific lot. A row marked "
    "needs_review or unavailable has not been independently confirmed against its source_url "
    "and must never be treated as a legal pass/fail."
)


def _lot_detail_response(lot: ExportLot) -> ExportLotDetailResponse:
    return ExportLotDetailResponse(
        id=lot.id,
        field_id=lot.field_id,
        crop_name=lot.crop_name,
        fruit_code=lot.fruit_code,
        variety=lot.variety,
        harvest_date=lot.harvest_date,
        harvest_moisture_pct=lot.harvest_moisture_pct,
        storage_type=lot.storage_type,
        storage_started_at=lot.storage_started_at,
        milling_broken_pct=lot.milling_broken_pct,
        milling_class=lot.milling_class,
        notes=lot.notes,
        created_at=lot.created_at,
        lab_results=lot.lab_results,
        certificates=certificate_responses(lot.certificates),
    )


class ExportQualityService:
    def __init__(
        self,
        export_lot_repo: ExportLotRepository,
        field_repo: FieldRepository,
        observation_repo: ObservationRepository,
        assessment_repo: AssessmentRepository,
    ) -> None:
        self.export_lot_repo = export_lot_repo
        self.field_repo = field_repo
        self.observation_repo = observation_repo
        self.assessment_repo = assessment_repo

    async def _require_lot(self, lot_id: int) -> ExportLot:
        lot = await self.export_lot_repo.get_by_id(lot_id)
        if not lot:
            raise NotFoundError("Export lot not found")
        return lot

    async def _require_lot_with_evidence(self, lot_id: int) -> ExportLot:
        lot = await self.export_lot_repo.get_with_evidence(lot_id)
        if not lot:
            raise NotFoundError("Export lot not found")
        return lot

    async def create_lot(self, request: ExportLotCreateRequest) -> ExportLot:
        field = await self.field_repo.get_by_id(request.field_id)
        if not field:
            raise NotFoundError("Field not found")

        fruit_code = request.fruit_code
        if fruit_code is not None and get_fruit_by_code(fruit_code) is None:
            raise BadRequestError("Unknown fruit_code")

        lot = ExportLot(
            field_id=request.field_id,
            crop_name=request.crop_name,
            fruit_code=fruit_code,
            variety=request.variety,
            harvest_date=request.harvest_date,
            harvest_moisture_pct=request.harvest_moisture_pct,
            storage_type=request.storage_type,
            storage_started_at=request.storage_started_at,
            milling_broken_pct=request.milling_broken_pct,
            milling_class=request.milling_class,
            notes=request.notes,
        )
        self.export_lot_repo.add_lot(lot)
        await self.export_lot_repo.commit()
        return await self.export_lot_repo.refresh(lot)

    async def list_lots(self, *, field_id: int | None = None) -> list[ExportLot]:
        return await self.export_lot_repo.list_lots(field_id=field_id)

    async def get_lot_detail(self, lot_id: int) -> ExportLotDetailResponse:
        lot = await self._require_lot_with_evidence(lot_id)
        return _lot_detail_response(lot)

    async def create_lab_result(
        self, lot_id: int, request: ExportLabResultCreateRequest
    ) -> ExportLabResult:
        await self._require_lot(lot_id)
        lab_result = ExportLabResult(
            lot_id=lot_id,
            analyte=request.analyte,
            result_value=request.result_value,
            unit=request.unit,
            method=request.method,
            lab_name=request.lab_name,
            lab_accredited=request.lab_accredited,
            sample_date=request.sample_date,
            notes=request.notes,
        )
        self.export_lot_repo.add_lab_result(lab_result)
        await self.export_lot_repo.commit()
        return await self.export_lot_repo.refresh(lab_result)

    async def list_lab_results(self, lot_id: int) -> list[ExportLabResult]:
        await self._require_lot(lot_id)
        return await self.export_lot_repo.list_lab_results(lot_id)

    async def create_certificate(
        self, lot_id: int, request: ExportCertificateCreateRequest
    ) -> ExportCertificateResponse:
        await self._require_lot(lot_id)
        certificate = ExportCertificate(
            lot_id=lot_id,
            issuer=request.issuer,
            certificate_number=request.certificate_number,
            certificate_type=request.certificate_type,
            valid_from=request.valid_from,
            valid_to=request.valid_to,
            notes=request.notes,
        )
        self.export_lot_repo.add_certificate(certificate)
        await self.export_lot_repo.commit()
        await self.export_lot_repo.refresh(certificate)
        return certificate_responses([certificate])[0]

    async def list_certificates(self, lot_id: int) -> list[ExportCertificateResponse]:
        await self._require_lot(lot_id)
        certificates = await self.export_lot_repo.list_certificates(lot_id)
        return certificate_responses(certificates)

    async def get_readiness(self, lot_id: int) -> ExportReadinessResponse:
        lot = await self._require_lot_with_evidence(lot_id)
        return compute_readiness(lot)

    async def get_evidence_pack_csv(self, lot_id: int) -> str:
        lot = await self._require_lot_with_evidence(lot_id)
        return build_evidence_pack_csv(lot)

    async def get_traceability(self, lot_id: int) -> ExportTraceabilityResponse:
        lot = await self._require_lot(lot_id)
        field = await self.field_repo.get_by_id(lot.field_id)
        if not field:
            raise NotFoundError("Field for this lot was not found")

        if lot.harvest_date is not None:
            window_start = lot.harvest_date - timedelta(days=TRACEABILITY_WINDOW_DAYS)
            window_end = lot.harvest_date + timedelta(days=TRACEABILITY_WINDOW_DAYS)
            observations = await self.observation_repo.list_for_field(
                field.id, window_start=window_start, window_end=window_end, limit=200
            )
            assessments = await self.assessment_repo.list_for_field(
                field.id, window_start=window_start, window_end=window_end, limit=200
            )
        else:
            observations = await self.observation_repo.list_for_field(field.id, limit=20)
            assessments = await self.assessment_repo.list_for_field(field.id, limit=20)

        return build_traceability_response(lot, field, observations, assessments)

    async def create_quality_criterion(
        self,
        lot_id: int,
        request: ExportQualityCriterionCreateRequest,
    ) -> ExportQualityCriterion:
        await self._require_lot(lot_id)
        if request.operator == "range" and request.threshold_value_max is None:
            raise ValidationError("operator 'range' requires thresholdValueMax")

        criterion = ExportQualityCriterion(
            lot_id=lot_id,
            analyte=request.analyte,
            unit=request.unit,
            operator=request.operator,
            threshold_value=request.threshold_value,
            threshold_value_max=request.threshold_value_max,
            source_name=request.source_name,
            source_date=request.source_date,
            verified=request.verified,
            verified_note=request.verified_note,
        )
        self.export_lot_repo.add_criterion(criterion)
        await self.export_lot_repo.commit()
        return await self.export_lot_repo.refresh(criterion)

    async def list_quality_criteria(self, lot_id: int) -> list[ExportQualityCriterion]:
        await self._require_lot(lot_id)
        return await self.export_lot_repo.list_criteria(lot_id)

    async def get_quality_gaps(self, lot_id: int) -> ExportQualityGapResponse:
        lot = await self._require_lot_with_evidence(lot_id)
        results = compute_quality_gaps(lot, lot.quality_criteria)
        return ExportQualityGapResponse(
            lot_id=lot_id,
            results=results,
            disclaimer=QUALITY_GAP_DISCLAIMER,
        )

    @staticmethod
    def list_fruits() -> list[FruitCatalogEntry]:
        return get_fruit_catalog()

    @staticmethod
    def list_eu_member_states() -> list[EUMemberStateEntry]:
        return EU_MEMBER_STATES

    @staticmethod
    def _validate_eu_inputs(fruit: str, member_state: str | None) -> None:
        known_codes = {f.fruit_code for f in get_fruit_catalog()}
        if fruit not in known_codes:
            raise NotFoundError("Unknown fruit code")
        if not is_valid_member_state(member_state):
            raise ValidationError(
                f"'{member_state}' is not one of the 27 current EU Member States"
            )

    @classmethod
    def get_eu_requirements(
        cls, *, fruit: str, member_state: str | None = None
    ) -> EURequirementsResponse:
        cls._validate_eu_inputs(fruit, member_state)
        requirements = get_requirements(
            fruit_code=fruit, destination_market="EU", member_state=member_state
        )
        return EURequirementsResponse(
            fruit_code=fruit,
            destination_market="EU",
            member_state=member_state,
            requirements=requirements,
            disclaimer=EU_REQUIREMENTS_DISCLAIMER,
        )

    async def get_eu_readiness(
        self, *, lot_id: int, fruit: str, member_state: str | None = None
    ) -> EUReadinessResponse:
        self._validate_eu_inputs(fruit, member_state)
        lot = await self._require_lot_with_evidence(lot_id)
        requirements = get_requirements(
            fruit_code=fruit, destination_market="EU", member_state=member_state
        )
        return evaluate_eu_readiness(
            lot=lot,
            fruit_code=fruit,
            destination_market="EU",
            member_state=member_state,
            criteria=requirements,
        )

    @staticmethod
    def validate_eu_criteria_import(
        request: EUCriteriaImportValidateRequest,
    ) -> EUCriteriaImportValidateResponse:
        results = validate_rows(request.rows)
        accepted = sum(1 for r in results if r.accepted)
        return EUCriteriaImportValidateResponse(
            total_rows=len(results),
            accepted_count=accepted,
            rejected_count=len(results) - accepted,
            results=results,
            note=(
                "Validation only. No row was written to app/data/export_data/eu_fruit_criteria.csv "
                "or any database table. Accepted rows still require independent legal confirmation "
                "before being added to the shipped reference dataset by a human reviewer."
            ),
        )
