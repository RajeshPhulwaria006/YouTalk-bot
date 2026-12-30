from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status

from ...auth import UserRecord
from ...services import (
    ConversationNotFoundError,
    ConversationRecord,
    ConversationService,
)
from ..dependencies import get_conversation_service, get_current_user
from ..schemas import (
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
    ConversationUpdateRequest,
    MessageResponse,
)

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


def _to_response(record: ConversationRecord) -> ConversationResponse:
    return ConversationResponse(
        id=record.id,
        title=record.title,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: ConversationCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationResponse:
    record = service.create_conversation(title=payload.title, owner_id=current_user.id)
    return _to_response(record)


@router.get("", response_model=ConversationListResponse)
def list_conversations(
    current_user: UserRecord = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationListResponse:
    items = [
        _to_response(r) for r in service.list_conversations(owner_id=current_user.id)
    ]
    return ConversationListResponse(items=items)


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: UUID,
    current_user: UserRecord = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationDetailResponse:
    try:
        record, messages = service.get_conversation_with_messages(
            conversation_id, owner_id=current_user.id
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from exc

    return ConversationDetailResponse(
        id=record.id,
        title=record.title,
        created_at=record.created_at,
        updated_at=record.updated_at,
        messages=[MessageResponse(role=m.role, content=m.content) for m in messages],
    )


@router.patch("/{conversation_id}", response_model=ConversationResponse)
def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdateRequest,
    current_user: UserRecord = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationResponse:
    try:
        record = service.rename_conversation(
            conversation_id, payload.title, owner_id=current_user.id
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from exc
    return _to_response(record)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: UUID,
    current_user: UserRecord = Depends(get_current_user),
    service: ConversationService = Depends(get_conversation_service),
) -> Response:
    try:
        service.delete_conversation(conversation_id, owner_id=current_user.id)
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
