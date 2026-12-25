from typing import Annotated

from fastapi import APIRouter, File, Query, UploadFile

from app.api.dependencies import PhotoServiceDep, ReviewerDep
from app.schemas.photo import (
    LabelledPhoto,
    PhotoQualityResult,
    PhotoReview,
    PhotoReviewRequest,
    ReviewQueueItem,
)

router = APIRouter(tags=["photos"])


@router.post(
    "/photos/quality",
    response_model=PhotoQualityResult,
    summary="Check whether a plant photo is good enough to diagnose from",
)
async def photo_quality(
    service: PhotoServiceDep,
    image: Annotated[UploadFile, File(description="Plant photo (JPG, PNG or WEBP, max 8 MB)")],
) -> PhotoQualityResult:
    data = await image.read()
    return await service.check_quality(content_type=image.content_type, data=data)


@router.get(
    "/photos/review-queue",
    response_model=list[ReviewQueueItem],
    summary="Consented photos awaiting an agronomist, least certain first",
)
async def review_queue(
    _: ReviewerDep,
    service: PhotoServiceDep,
    limit: int = Query(20, ge=1, le=100),
) -> list[ReviewQueueItem]:
    return await service.list_review_queue(limit=limit)


@router.post(
    "/photos/{update_id}/review",
    response_model=PhotoReview,
    summary="Record an agronomist's verdict on one photo",
)
async def review_photo(
    update_id: str,
    body: PhotoReviewRequest,
    _: ReviewerDep,
    service: PhotoServiceDep,
) -> PhotoReview:
    return await service.review_photo(update_id=update_id, body=body)


@router.get(
    "/photos/labelled",
    response_model=list[LabelledPhoto],
    summary="Reviewed photos the farmer agreed to share, as training examples",
)
async def labelled_photos(
    _: ReviewerDep,
    service: PhotoServiceDep,
    limit: int = Query(500, ge=1, le=5000),
) -> list[LabelledPhoto]:
    return await service.list_labelled_photos(limit=limit)
