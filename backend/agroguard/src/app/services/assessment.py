from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utcnow
from app.models.assessment import Assessment
from app.models.crop_requirement import CropRequirement
from app.models.field import Field
from app.models.field_context_snapshot import FieldContextSnapshot
from app.models.sensor_observation import SensorObservation
from app.repositories.alert_repo import AlertRepository
from app.repositories.assessment_repo import AssessmentRepository
from app.repositories.crop_repo import CropRepository
from app.repositories.device_repo import DeviceRepository
from app.repositories.field_repo import FieldRepository
from app.repositories.observation_repo import ObservationRepository
from app.schemas.assessment import AssessmentResponse, FieldStatusResponse
from app.services.alerting import AlertService
from app.services.sensor_quality import classify_factor_quality_with_repo

MIN_CONDITION_SCORE = 5.0

_CRITICALITY_WEIGHTS = {
    "critical": 100.0,
    "important": 100.0,
    "advisory": 25.0,
}


def _compute_factor_impact(
    value: float | None,
    req_min: float,
    req_max: float,
    criticality: str,
    factor: str | None = None,
) -> dict[str, Any]:
    if value is None:
        return {
            "impact": 0.0,
            "status": "unknown",
            "gap": None,
        }

    if req_min <= value <= req_max:
        return {"impact": 0.0, "status": "within_range", "gap": 0.0}
    if value < req_min:
        gap = (req_min - value) / max(req_max - req_min, 0.001)
        impact = min(gap * _CRITICALITY_WEIGHTS.get(criticality, 50.0), 100.0)
        if factor in {"soil_moisture", "ph"}:
            impact = max(impact, 55.0)
        return {"impact": round(impact, 2), "status": "below_range", "gap": round(gap, 3)}
    gap = (value - req_max) / max(req_max - req_min, 0.001)
    impact = min(gap * _CRITICALITY_WEIGHTS.get(criticality, 50.0), 100.0)
    if factor in {"soil_moisture", "ph"}:
        impact = max(impact, 55.0)
    return {"impact": round(impact, 2), "status": "above_range", "gap": round(gap, 3)}


def _generate_recommendation(
    primary_risk: str | None,
    health_score: float,
    status: str,
) -> str:
    if status == "healthy":
        return "Conditions are within the crop profile. Continue routine monitoring."

    if primary_risk:
        if "temperature" in primary_risk:
            return "Adjust planting schedule or select a heat/cold-tolerant variety."
        if "soil_moisture" in primary_risk:
            return "Irrigate to raise soil moisture to the target range."
        if "ph" in primary_risk:
            return "Apply lime or sulfur to adjust pH to the target range."
        if "light" in primary_risk:
            return "Use shade management or select a variety suited to local light conditions."
        if "rainfall" in primary_risk:
            return "Plan supplemental irrigation or drainage based on expected rainfall."
        if "humidity" in primary_risk:
            return "Monitor for disease; consider ventilation or spacing adjustments."
        return "Address the most critical out-of-range factor first."

    return "Review field conditions and crop requirements for optimal management."


def run_assessment(
    observation: SensorObservation | None,
    context: FieldContextSnapshot | None,
    requirements: list[CropRequirement],
) -> dict[str, Any]:
    field_values: dict[str, float | None] = {}

    for key in ("temperature", "humidity", "soil_moisture", "ph", "light"):
        obs_val = getattr(observation, key, None)
        ctx_val = getattr(context, key, None) if context else None
        field_values[key] = obs_val if obs_val is not None else ctx_val

    field_values["rainfall"] = context.rainfall if context else None

    evidence_list = []
    total_impact = 0.0

    for req in requirements:
        value = field_values.get(req.factor)
        result = _compute_factor_impact(
            value,
            req.min_value,
            req.max_value,
            req.criticality,
            req.factor,
        )
        factor_entry = {
            "factor": req.factor,
            "value": value,
            "range_min": req.min_value,
            "range_max": req.max_value,
            "unit": req.unit,
            "criticality": req.criticality,
            "impact": result["impact"],
            "status": result["status"],
        }
        evidence_list.append(factor_entry)
        total_impact += result["impact"]

    health_score = max(MIN_CONDITION_SCORE, 100.0 - total_impact)

    if health_score >= 70:
        status = "healthy"
    elif health_score >= 50:
        status = "warning"
    else:
        status = "critical"

    risk_entries = [
        e
        for e in evidence_list
        if e["status"] in ("below_range", "above_range") and e["criticality"] != "advisory"
    ]
    worst_risk = max(risk_entries, key=lambda entry: entry["impact"]) if risk_entries else None
    primary_risk = f"{worst_risk['factor']}_{worst_risk['status']}" if worst_risk else None

    recommendation = _generate_recommendation(primary_risk, health_score, status)
    confidence = (
        "medium" if any(e.get("status") == "unknown" for e in evidence_list) else "high"
    )

    return {
        "status": status,
        "health_score": round(health_score, 1),
        "primary_risk": primary_risk,
        "recommendation": recommendation,
        "evidence": {"factors": evidence_list, "total_impact": round(total_impact, 1)},
        "confidence": confidence,
        "decision_mode": "rules",
    }


def _to_assessment_response(assessment: Assessment) -> AssessmentResponse:
    return AssessmentResponse(
        id=assessment.id,
        field_id=assessment.field_id,
        observation_id=assessment.observation_id,
        crop_profile_id=assessment.crop_profile_id,
        status=assessment.status,
        health_score=assessment.health_score,
        primary_risk=assessment.primary_risk,
        recommendation=assessment.recommendation,
        evidence=assessment.evidence,
        decision_mode=assessment.decision_mode,
        created_at=assessment.created_at,
    )


class AssessmentService:
    def __init__(
        self,
        assessment_repo: AssessmentRepository,
        device_repo: DeviceRepository,
        crop_repo: CropRepository,
        observation_repo: ObservationRepository,
        field_repo: FieldRepository,
        alert_service: AlertService,
    ) -> None:
        self.assessment_repo = assessment_repo
        self.device_repo = device_repo
        self.crop_repo = crop_repo
        self.observation_repo = observation_repo
        self.field_repo = field_repo
        self.alert_service = alert_service

    async def get_field_current_status(self, field_id: int) -> FieldStatusResponse:
        latest = await self.assessment_repo.get_latest_for_field(field_id)
        total, active, stale = await self.device_repo.count_status_by_field(field_id)
        return FieldStatusResponse(
            field_id=field_id,
            latest_assessment=_to_assessment_response(latest) if latest else None,
            device_count=total,
            active_devices=active,
            stale_devices=stale,
        )

    async def get_field_assessment_history(self, field_id: int) -> list[AssessmentResponse]:
        assessments = await self.assessment_repo.list_for_field(field_id)
        return [_to_assessment_response(a) for a in assessments]

    async def recompute_assessment(self, field: Field) -> tuple[Assessment, Any, Any]:
        crop_profile = await self.crop_repo.get_first_with_requirements()
        if not crop_profile:
            raise ValueError("No crop profile found")

        observation = await self.observation_repo.get_latest_for_field(field.id)
        context = await self.field_repo.get_latest_context_snapshot(field.id)

        result = run_assessment(observation, context, crop_profile.requirements)

        if observation is not None:
            for factor_entry in result["evidence"]["factors"]:
                if factor_entry["status"] not in ("below_range", "above_range"):
                    continue
                obs_value = getattr(observation, factor_entry["factor"], None)
                if obs_value is None:
                    continue
                factor_entry["quality"] = await classify_factor_quality_with_repo(
                    self.observation_repo,
                    field_id=field.id,
                    factor=factor_entry["factor"],
                    direction=factor_entry["status"],
                    range_min=factor_entry["range_min"],
                    range_max=factor_entry["range_max"],
                    recorded_at=observation.recorded_at,
                    exclude_observation_id=observation.id,
                )

        confidence = (
            "medium"
            if any(
                e.get("status") == "unknown"
                for e in result.get("evidence", {}).get("factors", [])
            )
            else "high"
        )

        assessment = Assessment(
            field_id=field.id,
            observation_id=observation.id if observation else None,
            crop_profile_id=crop_profile.id,
            status=result["status"],
            health_score=result["health_score"],
            primary_risk=result["primary_risk"],
            recommendation=result["recommendation"],
            evidence=result["evidence"],
            confidence=confidence,
            decision_mode=result["decision_mode"],
            updated_at=utcnow(),
        )
        self.assessment_repo.add(assessment)
        await self.assessment_repo.flush()

        alert, delivery = await self.alert_service.create_alert_for_assessment(
            field=field,
            assessment=assessment,
        )
        await self.assessment_repo.commit()
        await self.assessment_repo.refresh(assessment)
        return assessment, alert, delivery


async def recompute_assessment(
    session: AsyncSession,
    field: Field,
) -> tuple[Assessment, Any, Any]:
    service = AssessmentService(
        assessment_repo=AssessmentRepository(session),
        device_repo=DeviceRepository(session),
        crop_repo=CropRepository(session),
        observation_repo=ObservationRepository(session),
        field_repo=FieldRepository(session),
        alert_service=AlertService(AlertRepository(session)),
    )
    return await service.recompute_assessment(field)
