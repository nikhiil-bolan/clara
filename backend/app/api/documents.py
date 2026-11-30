from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.user import User
from app.schemas.documents import (
    DocumentCreate, DocumentList, DocumentRead, DocumentUpdate, DocumentVersionRead
)

router = APIRouter(prefix="/api/v1/documents", tags=["Documents"])


def _owned_document(db: Session, document_id: UUID, owner_id: UUID, *, lock: bool = False) -> Document:
    statement = select(Document).where(
        Document.id == document_id, Document.owner_id == owner_id
    )
    if lock:
        statement = statement.with_for_update()
    document = db.scalar(statement)
    if document is None:
        # Do not reveal whether another user's document exists.
        raise HTTPException(status_code=404, detail="Document not found")
    return document


def _snapshot(db: Session, document: Document, version_number: int) -> None:
    content = document.current_text or ""
    db.add(DocumentVersion(
        document_id=document.id,
        version_number=version_number,
        title=document.title,
        content=content,
        character_count=len(content),
    ))


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
def create_document(
    payload: DocumentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content = payload.content
    document = Document(
        owner_id=current_user.id,
        title=payload.title,
        original_text=content,
        current_text=content,
        character_count=len(content),
    )
    db.add(document)
    db.flush()
    _snapshot(db, document, 1)
    db.commit()
    db.refresh(document)
    return document


@router.get("", response_model=DocumentList)
def list_documents(
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    base = select(Document).where(Document.owner_id == current_user.id)
    count_query = select(func.count()).select_from(Document).where(Document.owner_id == current_user.id)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        condition = or_(Document.title.ilike(pattern), Document.current_text.ilike(pattern))
        base = base.where(condition)
        count_query = count_query.where(condition)
    total = db.scalar(count_query) or 0
    items = db.scalars(
        base.order_by(Document.updated_at.desc(), Document.id).limit(limit).offset(offset)
    ).all()
    return DocumentList(items=items, total=total, limit=limit, offset=offset)


@router.get("/{document_id}", response_model=DocumentRead)
def get_document(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _owned_document(db, document_id, current_user.id)


@router.patch("/{document_id}", response_model=DocumentRead)
def update_document(
    document_id: UUID,
    payload: DocumentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Provide a title or content to update")
    document = _owned_document(db, document_id, current_user.id, lock=True)
    if "title" in changes:
        document.title = changes["title"]
    if "content" in changes:
        document.current_text = changes["content"]
        document.character_count = len(changes["content"])
    latest_version = db.scalar(
        select(func.max(DocumentVersion.version_number)).where(
            DocumentVersion.document_id == document.id
        )
    ) or 0
    _snapshot(db, document, latest_version + 1)
    db.commit()
    db.refresh(document)
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = _owned_document(db, document_id, current_user.id, lock=True)
    db.delete(document)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{document_id}/versions", response_model=list[DocumentVersionRead])
def list_document_versions(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = _owned_document(db, document_id, current_user.id)
    return db.scalars(
        select(DocumentVersion)
        .where(DocumentVersion.document_id == document.id)
        .order_by(DocumentVersion.version_number.desc())
    ).all()


@router.get("/{document_id}/versions/{version_number}", response_model=DocumentVersionRead)
def get_document_version(
    document_id: UUID,
    version_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = _owned_document(db, document_id, current_user.id)
    version = db.scalar(select(DocumentVersion).where(
        DocumentVersion.document_id == document.id,
        DocumentVersion.version_number == version_number,
    ))
    if version is None:
        raise HTTPException(status_code=404, detail="Document version not found")
    return version
