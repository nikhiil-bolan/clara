import pytest
from pydantic import ValidationError

from app.schemas.documents import DocumentCreate, DocumentUpdate


def test_document_title_is_trimmed():
    payload = DocumentCreate(title="  Research notes  ", content="hello")
    assert payload.title == "Research notes"


def test_blank_title_is_rejected():
    with pytest.raises(ValidationError):
        DocumentCreate(title="   ", content="")


def test_document_content_limit_is_enforced():
    with pytest.raises(ValidationError):
        DocumentCreate(title="Large", content="x" * 200_001)


def test_empty_update_is_valid_schema_but_route_rejects_it():
    payload = DocumentUpdate()
    assert payload.model_dump(exclude_unset=True) == {}
