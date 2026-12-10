from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .agents import GeminiProvider, get_provider
from .auth import get_current_user
from .config import get_settings
from .database import get_db
from .models import Document, Project, User
from .ownership import get_owned_project
from .projects import record_activity
from .schemas import (
    DocumentContentRead,
    DocumentRead,
    KnowledgeAnswer,
    KnowledgeAskRequest,
    KnowledgeSearchResult,
)

router = APIRouter(tags=["knowledge"])
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 100
MAX_DOCUMENT_CHARS = 200_000
MAX_PROJECT_DOCUMENTS = 100
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown"}


def _document_read(document: Document) -> DocumentRead:
    return DocumentRead(
        id=document.id,
        filename=document.filename,
        content_type=document.content_type,
        status=document.status,
        created_at=document.created_at,
        character_count=len(document.content),
    )


def _owned_document(db: Session, project_id: str, document_id: str, user_id: str) -> Document:
    get_owned_project(db, project_id, user_id)
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.project_id == project_id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


def _owned_document_by_id(db: Session, document_id: str, user_id: str) -> Document:
    document = db.scalar(
        select(Document)
        .join(Project, Project.id == Document.project_id)
        .where(Document.id == document_id, Project.owner_id == user_id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


async def _extract_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Upload a PDF, TXT, or Markdown document.")
    if suffix == ".pdf":
        from io import BytesIO

        try:
            reader = PdfReader(BytesIO(content))
            if reader.is_encrypted:
                raise HTTPException(status_code=422, detail="Encrypted PDFs are not supported.")
            if len(reader.pages) > MAX_PDF_PAGES:
                raise HTTPException(
                    status_code=413, detail=f"PDFs must contain {MAX_PDF_PAGES} pages or fewer."
                )
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except (PdfReadError, ValueError) as error:
            raise HTTPException(status_code=422, detail="The uploaded PDF could not be read.") from error
    else:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise HTTPException(status_code=422, detail="Text documents must use UTF-8 encoding.") from error
    text = text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="The document contains no extractable text.")
    if len(text) > MAX_DOCUMENT_CHARS:
        raise HTTPException(
            status_code=413,
            detail=f"Extracted document text must be {MAX_DOCUMENT_CHARS} characters or fewer.",
        )
    return text


@router.get("/projects/{project_id}/documents", response_model=list[DocumentRead])
def list_documents(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DocumentRead]:
    get_owned_project(db, project_id, user.id)
    docs = db.scalars(
        select(Document).where(Document.project_id == project_id).order_by(Document.created_at.desc())
    ).all()
    return [_document_read(document) for document in docs]


@router.post(
    "/projects/{project_id}/documents",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    project_id: str,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentRead:
    project = get_owned_project(db, project_id, user.id)
    document_count = db.scalar(
        select(func.count()).select_from(Document).where(Document.project_id == project.id)
    ) or 0
    if document_count >= MAX_PROJECT_DOCUMENTS:
        raise HTTPException(
            status_code=409,
            detail=f"A project can contain at most {MAX_PROJECT_DOCUMENTS} documents.",
        )
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=422, detail="A filename is required.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Documents must be 5 MB or smaller.")
    text = await _extract_text(filename, content)
    upload_root = Path(get_settings().upload_dir).resolve()
    project_dir = upload_root / project.id
    project_dir.mkdir(parents=True, exist_ok=True)
    file_path = project_dir / f"{uuid4().hex}{Path(filename).suffix.lower()}"
    file_path.write_bytes(content)
    document = Document(
        project_id=project.id,
        filename=filename[:255],
        content_type=file.content_type or "application/octet-stream",
        file_path=str(file_path),
        content=text,
    )
    db.add(document)
    record_activity(db, project.id, user.id, "document.uploaded", f"Uploaded {document.filename}")
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise
    db.refresh(document)
    return _document_read(document)


@router.get(
    "/projects/{project_id}/documents/{document_id}", response_model=DocumentContentRead
)
def read_document(
    project_id: str,
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentContentRead:
    document = _owned_document(db, project_id, document_id, user.id)
    return DocumentContentRead(**_document_read(document).model_dump(), content=document.content)


@router.get("/documents/{document_id}", response_model=DocumentContentRead)
def read_document_by_id(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentContentRead:
    document = _owned_document_by_id(db, document_id, user.id)
    return DocumentContentRead(**_document_read(document).model_dump(), content=document.content)


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    document = _owned_document_by_id(db, document_id, user.id)
    path = Path(document.file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Original document file is no longer available.")
    return FileResponse(path, media_type="application/octet-stream", filename=document.filename)


@router.delete("/projects/{project_id}/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    project_id: str,
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    document = _owned_document(db, project_id, document_id, user.id)
    path = Path(document.file_path)
    db.delete(document)
    record_activity(db, project_id, user.id, "document.deleted", f"Deleted {document.filename}")
    db.commit()
    if path.is_file():
        path.unlink()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _search_documents(documents: list[Document], query: str) -> list[KnowledgeSearchResult]:
    terms = set(re.findall(r"[\w'-]+", query.lower()))
    if not terms:
        return []
    results: list[KnowledgeSearchResult] = []
    for document in documents:
        text = document.content
        lowered = text.lower()
        score = sum(lowered.count(term) for term in terms)
        if score:
            first = min((lowered.find(term) for term in terms if lowered.find(term) >= 0), default=0)
            start = max(0, first - 120)
            excerpt = text[start : start + 320].strip()
            results.append(
                KnowledgeSearchResult(
                    document_id=document.id, filename=document.filename, excerpt=excerpt, score=score
                )
            )
    return sorted(results, key=lambda result: result.score, reverse=True)[:10]


async def _summarize(document: Document, provider: GeminiProvider) -> dict[str, str]:
    summary = await provider.generate(
        "Summarize the supplied project document accurately. Preserve important decisions, "
        "constraints, and action items. Do not invent details.\n\n"
        f"Document: {document.filename}\n\n{document.content[:30000]}"
    )
    return {"summary": summary, "model": provider.model}


@router.post("/documents/{document_id}/summary")
async def summarize_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    provider: GeminiProvider = Depends(get_provider),
) -> dict[str, str]:
    document = _owned_document_by_id(db, document_id, user.id)
    return await _summarize(document, provider)


@router.post(
    "/projects/{project_id}/documents/{document_id}/summary",
    include_in_schema=False,
)
async def summarize_project_document(
    project_id: str,
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    provider: GeminiProvider = Depends(get_provider),
) -> dict[str, str]:
    document = _owned_document(db, project_id, document_id, user.id)
    return await _summarize(document, provider)


@router.get("/projects/{project_id}/knowledge/search", response_model=list[KnowledgeSearchResult])
def search_knowledge(
    project_id: str,
    q: str = Query(min_length=1, max_length=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[KnowledgeSearchResult]:
    get_owned_project(db, project_id, user.id)
    documents = list(
        db.scalars(select(Document).where(Document.project_id == project_id)).all()
    )
    return _search_documents(documents, q)


@router.post("/projects/{project_id}/knowledge/ask", response_model=KnowledgeAnswer)
async def ask_knowledge(
    project_id: str,
    payload: KnowledgeAskRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    provider: GeminiProvider = Depends(get_provider),
) -> KnowledgeAnswer:
    get_owned_project(db, project_id, user.id)
    documents = list(
        db.scalars(select(Document).where(Document.project_id == project_id)).all()
    )
    sources = _search_documents(documents, payload.question)
    context = "\n\n".join(
        f"[{source.filename}]\n{source.excerpt}"
        for source in sources
    ) or "(No matching project documents were found.)"
    answer = await provider.generate(
        "Answer the question using only the supplied project documents. If they do not contain "
        "the answer, say so plainly. Do not invent citations.\n\n"
        f"Question:\n{payload.question}\n\nDocuments:\n{context}"
    )
    return KnowledgeAnswer(answer=answer, sources=sources, model=provider.model)
