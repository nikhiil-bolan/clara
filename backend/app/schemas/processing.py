from datetime import datetime
from uuid import UUID
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings


ProcessingFeature = Literal["ai_detector", "ai_remover", "human_language_rewrite"]


class ProcessingJobCreate(BaseModel):
    feature: ProcessingFeature
    document_id: UUID
    input_text: str = Field(min_length=1, max_length=settings.max_processing_input_characters)


class ProcessingJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    document_id: UUID
    feature: str
    status: str
    input_text: str
    output_text: str | None
    result_metadata: dict | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
