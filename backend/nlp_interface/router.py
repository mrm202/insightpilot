# nlp_interface/router.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime
import uuid

from tasks.nlp_query_tasks import process_nlp_query_task
from utils.dependencies import get_current_user_id
from utils.logger import logger
from database.session import get_db
from .service import NLPService
from .schemas import *
from .models import ConversationSession, ChatMessage, NLPQueryLog, NLPQueryTask, NLPQueryTaskStatus

router = APIRouter(prefix="/nlp", tags=["NLP Interface"])

@router.post("/query", response_model=NLPQueryTaskResponse)
def process_nlp_query(
    query: NLPQuery,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    """
    Enqueue a natural language query as a background Celery task.
    Returns a task_id that the client can poll via GET /nlp/query-status/{task_id}.
    """

    service = NLPService(db)

    # Ensure the conversation session exists (use existing or create new one).
    session_id = query.conversation_id or str(uuid.uuid4())
    session = service.ensure_chat_session(session_id, user_id)

    # Save the user message immediately so chat history stays consistent
    turn_count = session.turn_count
    service.save_chat_message(
        session_id,
        "user",
        query.query,
        metadata={},
        message_order=turn_count * 2,
    )

    # Enqueue the background Celery task
    celery_task = process_nlp_query_task.apply_async(
        kwargs={
            "user_id": user_id,
            "session_id": session_id,
            "query_text": query.query,
            "turn_count": turn_count,
        }
    )

    # Persist the task record so status can be polled
    nlp_task = NLPQueryTask(
        id=celery_task.id,
        user_id=user_id,
        session_id=session_id,
        query_text=query.query,
        status=NLPQueryTaskStatus.PENDING,
    )
    db.add(nlp_task)
    db.commit()

    return NLPQueryTaskResponse(
        task_id=celery_task.id,
        session_id=session_id,
        status=NLPQueryTaskStatus.PENDING,
        message="Query enqueued. Poll /nlp/query-status/{task_id} for results.",
    )


@router.get("/query-status/{task_id}", response_model=NLPQueryStatusResponse)
def get_query_status(
    task_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    """
    Poll the status and result of a background NLP query task.
    """
    task = db.query(NLPQueryTask).filter(
        NLPQueryTask.id == task_id,
        NLPQueryTask.user_id == user_id,
    ).first()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found or access denied")

    return NLPQueryStatusResponse(
        task_id=task.id,
        session_id=task.session_id,
        status=task.status,
        progress=task.progress or 0,
        current_step=task.current_step,
        result=task.result,
        error_message=task.error_message,
        created_at=task.created_at.isoformat() if task.created_at else None,
        completed_at=task.completed_at.isoformat() if task.completed_at else None,
    )

def _serialize_message_metadata(msg: ChatMessage) -> dict:
    """Build a clean metadata dict for the frontend from a ChatMessage."""
    meta = msg.chat_metadata or {}
    result = {}
    if msg.routed_to:
        result["routed_to"] = msg.routed_to
    if msg.message_uuid:
        result["message_id"] = msg.message_uuid
    chart_config = meta.get("chart_config")
    if chart_config:
        result["chart_config"] = chart_config
        result["has_chart"] = True
    table_data = meta.get("table_data")
    if table_data:
        result["table_data"] = table_data
    return result


@router.get("/chat-history/{session_id}")
def get_chat_history(
    session_id: str,
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
) -> Dict[str, Any]:
    """
    Get paginated chat history for a session.
    """

    logger.info(f"Getting chat history for session {session_id}, user {user_id}")

    # 1️⃣ Verify session belongs to user
    session = db.query(ConversationSession).filter(
        ConversationSession.id == session_id,
        ConversationSession.user_id == user_id
    ).first()

    if not session:
        logger.warning(
            f"Session {session_id} not found or access denied for user {user_id}"
        )
        return {
            "error": "Session not found or access denied",
            "session_id": session_id,
            "messages": [],
            "total": 0
        }

    # 2️⃣ Get total message count
    total_messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == session_id
    ).count()

    # 3️⃣ Fetch paginated messages (latest first)
    messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == session_id
    ).order_by(
        desc(ChatMessage.created_at)
    ).offset(skip).limit(limit).all()

    # 4️⃣ Convert to chronological order
    messages_list = list(reversed(messages))

    logger.info(
        f"Retrieved {len(messages_list)} messages (total: {total_messages}) "
        f"for session {session_id}"
    )

    return {
        "session_id": session_id,
        "user_id": user_id,
        "messages": [
            {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.created_at.isoformat() if msg.created_at else None,
                "metadata": _serialize_message_metadata(msg)
            }
            for msg in messages_list
        ],
        "pagination": {
            "skip": skip,
            "limit": limit,
            "total": total_messages,
            "has_more": skip + limit < total_messages
        },
        "session_info": {
            "turn_count": session.turn_count,
            "created_at": session.created_at.isoformat() if session.created_at else None,
            "is_active": session.is_active,
            "session_title": session.session_title
        }
    }

@router.get("/chat-sessions")
def get_user_chat_sessions(
    skip: int = 0,
    limit: int = 10,
    active_only: bool = True,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """Get all chat sessions for the current user"""
    from sqlalchemy import desc
    
    try:
        # Build query
        query = db.query(ConversationSession).filter(
            ConversationSession.user_id == user_id
        )
        
        if active_only:
            query = query.filter(ConversationSession.is_active == True)
        
        # Get total count
        total_sessions = query.count()
        
        # Get paginated sessions
        sessions = query.order_by(
            desc(ConversationSession.updated_at)
        ).offset(skip).limit(limit).all()
        
        # Get message counts for each session
        session_data = []
        for session in sessions:
            message_count = db.query(ChatMessage).filter(
                ChatMessage.session_id == session.id
            ).count()
            
            # Get last message timestamp
            last_message = db.query(ChatMessage).filter(
                ChatMessage.session_id == session.id
            ).order_by(desc(ChatMessage.created_at)).first()
            
            session_data.append({
                "session_id": session.id,
                "created_at": session.created_at.isoformat() if session.created_at else None,
                "updated_at": session.updated_at.isoformat() if session.updated_at else None,
                "turn_count": session.turn_count,
                "is_active": session.is_active,
                "session_title": session.session_title,
                "message_count": message_count,
                "last_message_at": last_message.created_at.isoformat() if last_message and last_message.created_at else None
            })
            
        return {
            "user_id": user_id,
            "sessions": session_data,
            "pagination": {
                "skip": skip,
                "limit": limit,
                "total": total_sessions,
                "has_more": skip + limit < total_sessions
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve chat sessions: {str(e)}")

@router.delete("/chat-history/{session_id}")
def archive_chat(
    session_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """Archive a chat session (soft delete by marking as inactive)"""
    try:
        session = db.query(ConversationSession).filter(
            ConversationSession.id == session_id,
            ConversationSession.user_id == user_id
        ).first()
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found or access denied")
        
        session.is_active = False
        session.updated_at = datetime.utcnow()
        db.commit()
        
        return {
            "message": "Chat session marked as inactive",
            "session_id": session_id,
            "is_active": False
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to clear chat history: {str(e)}")


@router.patch("/chat-history/{session_id}/title")
def update_session_title(
    session_id: str,
    payload: SessionTitleUpdate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """Update the title of a chat session."""
    try:
        session = db.query(ConversationSession).filter(
            ConversationSession.id == session_id,
            ConversationSession.user_id == user_id
        ).first()

        if not session:
            raise HTTPException(status_code=404, detail="Session not found or access denied")

        session.session_title = payload.session_title
        session.updated_at = datetime.utcnow()
        db.commit()

        return {
            "message": "Session title updated successfully",
            "session_id": session_id,
            "session_title": session.session_title
        }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update session title: {str(e)}")


@router.patch("/chat-history/{session_id}")
def update_chat_session_status(
    session_id: str,
    payload: ChatSessionStatusUpdate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """
    Archive or restore a chat session.
    is_active = False → archive
    is_active = True  → restore
    """
    try:
        session = db.query(ConversationSession).filter(
            ConversationSession.id == session_id,
            ConversationSession.user_id == user_id
        ).first()

        if not session:
            raise HTTPException(
                status_code=404,
                detail="Session not found or access denied"
            )

        if session.is_active == payload.is_active:
            return {
                "message": "No state change required",
                "session_id": session_id,
                "is_active": session.is_active
            }

        session.is_active = payload.is_active
        session.updated_at = datetime.utcnow()
        db.commit()

        return {
            "message": "Session status updated successfully",
            "session_id": session_id,
            "is_active": session.is_active
        }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update session status: {str(e)}"
        )


@router.patch("/chat-history")
def bulk_update_chat_sessions(
    payload: BulkChatSessionStatusUpdate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """
    Bulk archive or restore sessions.
    """
    try:
        sessions = db.query(ConversationSession).filter(
            ConversationSession.id.in_(payload.session_ids),
            ConversationSession.user_id == user_id
        ).all()

        if not sessions:
            raise HTTPException(
                status_code=404,
                detail="No valid sessions found"
            )

        updated_count = 0

        for session in sessions:
            if session.is_active != payload.is_active:
                session.is_active = payload.is_active
                session.updated_at = datetime.utcnow()
                updated_count += 1

        db.commit()

        return {
            "message": "Bulk session update completed",
            "requested": len(payload.session_ids),
            "updated": updated_count,
            "final_state": payload.is_active
        }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Bulk update failed: {str(e)}"
        )


@router.delete("/chat-history/{session_id}/permanent")
def permanently_delete_chat_session(
    session_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """
    Permanently delete a chat session.
    """
    try:
        session = db.query(ConversationSession).filter(
            ConversationSession.id == session_id,
            ConversationSession.user_id == user_id
        ).first()

        if not session:
            raise HTTPException(
                status_code=404,
                detail="Session not found or access denied"
            )

        # 🚨 Prevent deletion if any task is RUNNING
        running_task_exists = db.query(NLPQueryTask).filter(
            NLPQueryTask.session_id == session_id,
            NLPQueryTask.status == NLPQueryTaskStatus.PROCESSING
        ).first() is not None

        if running_task_exists:
            raise HTTPException(
                status_code=400,
                detail="Cannot delete session with active running tasks"
            )

        db.delete(session)
        db.commit()

        return {
            "message": "Chat session permanently deleted",
            "session_id": session_id
        }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Permanent deletion failed: {str(e)}"
        )


@router.delete("/chat-history")
def bulk_permanent_delete_chat_sessions(
    payload: BulkDeleteRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id)
):
    """
    Bulk permanently delete sessions.
    """
    try:
        sessions = db.query(ConversationSession).filter(
            ConversationSession.id.in_(payload.session_ids),
            ConversationSession.user_id == user_id
        ).all()

        if not sessions:
            raise HTTPException(
                status_code=404,
                detail="No valid sessions found"
            )

        # 🚨 Check for running tasks across all sessions
        running_task_exists = db.query(NLPQueryTask).filter(
            NLPQueryTask.session_id.in_(payload.session_ids),
            NLPQueryTask.status == NLPQueryTaskStatus.PROCESSING
        ).first() is not None

        if running_task_exists:
            raise HTTPException(
                status_code=400,
                detail="One or more sessions have active running tasks"
            )

        deleted_count = len(sessions)

        for session in sessions:
            db.delete(session)

        db.commit()

        return {
            "message": "Bulk permanent deletion completed",
            "requested": len(payload.session_ids),
            "deleted": deleted_count
        }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Bulk permanent deletion failed: {str(e)}"
        )
        

@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    """Get statistics about active sessions"""
    service = NLPService(db)
    return service.get_session_stats()

@router.get("/query-logs")
def get_query_logs(
    skip: int = 0,
    limit: int = 20,
    intent: str = None,
    db: Session = Depends(get_db)
):
    """Get NLP query logs"""
    
    query = db.query(NLPQueryLog)
    
    if intent:
        query = query.filter(NLPQueryLog.intent == intent)
    
    logs = query.order_by(NLPQueryLog.created_at.desc()).offset(skip).limit(limit).all()
    
    return {
        "logs": [
            {
                "id": log.id,
                "query": log.query_text,
                "intent": log.intent,
                "confidence": log.confidence_score,
                "timestamp": log.created_at.isoformat(),
                "processing_time_ms": log.processing_time_ms
            }
            for log in logs
        ],
        "total": query.count(),
        "skip": skip,
        "limit": limit
    }