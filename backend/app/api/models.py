from fastapi import APIRouter

from app.services.model_gateway import (
    detector_health,
    generation_health,
    model_configuration,
)

router = APIRouter(prefix="/api/v1/models", tags=["Model Gateway"])


@router.get("/status", summary="Model gateway configuration and reachability")
async def model_status():
    generation, detector = await generation_health(), await detector_health()
    return {
        "configuration": model_configuration(),
        "services": {"generation": generation, "detector": detector},
        "note": "Reachability does not prove model quality or production readiness.",
    }
