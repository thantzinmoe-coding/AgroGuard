"""Repository encapsulating ML model weight discovery, caching, and inference."""

from __future__ import annotations

from typing import Any

from app.ml.model import GroupModelManager, ModelUnavailableError, model_manager


class ModelRepository:
    def __init__(self, manager: GroupModelManager | None = None) -> None:
        self._manager = manager or model_manager

    def describe_groups(self) -> list[dict[str, Any]]:
        return self._manager.describe_groups()

    def has_available_models(self) -> bool:
        return any(group["available"] for group in self._manager.describe_groups())

    def predict(
        self,
        *,
        image_bytes: bytes,
        group_id: str,
        crop_name: str = "",
    ) -> dict[str, Any]:
        return self._manager.predict(
            image_bytes=image_bytes,
            group_id=group_id,
            crop_name=crop_name,
        )


model_repository = ModelRepository()

__all__ = ["ModelRepository", "ModelUnavailableError", "model_repository"]
