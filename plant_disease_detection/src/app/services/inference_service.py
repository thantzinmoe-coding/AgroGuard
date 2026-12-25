from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    InternalServerError,
    ServiceUnavailableError,
)
from app.ml.disease_data import build_agronomic_details
from app.repositories.model_repo import (
    ModelRepository,
    ModelUnavailableError,
    model_repository,
)
from app.schemas.predict import PredictionResponse
from app.services.translation_service import TranslationService, translation_service

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/jpg"}


class InferenceService:
    def __init__(
        self,
        model_repo: ModelRepository | None = None,
        translator: TranslationService | None = None,
    ) -> None:
        self.model_repo = model_repo or model_repository
        self.translator = translator or translation_service

    def list_groups(self) -> list[dict[str, Any]]:
        return self.model_repo.describe_groups()

    async def analyze_plant_image(
        self,
        *,
        image_bytes: bytes,
        content_type: str | None = "image/jpeg",
        group_id: str,
        crop_name: str = "",
        language: str = "en",
    ) -> PredictionResponse:
        if content_type not in ALLOWED_TYPES:
            raise BadRequestError(
                "Unsupported image format. Please upload a JPG, PNG, or WEBP image."
            )
        if len(image_bytes) > get_settings().max_file_size_bytes:
            raise BadRequestError("Image size exceeds the 8 MB limit.")

        try:
            raw_pred = self.model_repo.predict(
                image_bytes=image_bytes,
                group_id=group_id,
                crop_name=crop_name,
            )
        except ModelUnavailableError as missing:
            raise ServiceUnavailableError(str(missing)) from missing
        except FileNotFoundError as fnf_err:
            raise InternalServerError(str(fnf_err)) from fnf_err
        except ValueError as val_err:
            raise BadRequestError(str(val_err)) from val_err

        details = build_agronomic_details(
            raw_class_name=raw_pred["raw_class_name"],
            confidence=raw_pred["confidence"],
        )
        translated = self.translator.translate_prediction_details(
            details=details,
            raw_language=language,
        )
        return PredictionResponse(
            **translated,
            groupUsed=raw_pred["group_used"],
            rawClassName=raw_pred["raw_class_name"],
        )


inference_service = InferenceService()
