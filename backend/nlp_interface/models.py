## nlp_interface\models.py
import enum as python_enum
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey, Boolean, JSON, Enum
from sqlalchemy.orm import relationship
from database.base import Base
from datetime import datetime

class NLPQueryTaskStatus(str, python_enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class ConversationSession(Base):
    __tablename__ = "conversation_sessions"
    
    id = Column(String(36), primary_key=True, index=True)
    user_id = Column(String(255), nullable=False, index=True)
    session_title = Column(String(255), nullable=True)
    turn_count = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    chat_messages = relationship(
        "ChatMessage",
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    nlp_query_tasks = relationship(
        "NLPQueryTask",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(
        String(36),
        ForeignKey("conversation_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    role = Column(String(20), nullable=False)  # 'user', 'assistant', or 'system'
    content = Column(Text, nullable=False)
    message_order = Column(Integer, nullable=False, default=0)
    message_uuid = Column(String(36), nullable=True, index=True)
    routed_to = Column(String(30), nullable=True)
    chat_metadata = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship
    session = relationship("ConversationSession", back_populates="chat_messages")

class NLPQueryLog(Base):
    __tablename__ = "nlp_query_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(255), nullable=False, index=True)
    query_text = Column(Text, nullable=False)
    intent = Column(String(100))
    confidence_score = Column(Float)
    response_text = Column(Text)
    entities_detected = Column(JSON)
    sql_generated = Column(Text)
    processing_time_ms = Column(Integer)
    conversation_id = Column(
        String(36),
        ForeignKey("conversation_sessions.id", ondelete="CASCADE"),
        index=True
    )
    created_by = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

# Financial database schema tables for reference
class FinancialTableMetadata(Base):
    __tablename__ = "financial_table_metadata"
    
    id = Column(Integer, primary_key=True, index=True)
    table_name = Column(String(100), nullable=False, index=True)
    column_name = Column(String(100), nullable=False)
    data_type = Column(String(50))
    is_nullable = Column(Boolean, default=True)
    is_primary_key = Column(Boolean, default=False)
    description = Column(Text)
    sample_data = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class NLPQueryTask(Base):
    """Tracks background Celery NLP query tasks."""
    __tablename__ = "nlp_query_tasks"

    id = Column(String(36), primary_key=True)  # Celery task ID
    user_id = Column(String(255), nullable=False, index=True)
    session_id = Column(
        String(36),
        ForeignKey("conversation_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    query_text = Column(Text, nullable=False)
    status = Column(
        Enum(NLPQueryTaskStatus, name="nlp_query_task_status", create_type=False),
        default=NLPQueryTaskStatus.PENDING,
        nullable=False,
        index=True,
    )
    progress = Column(Integer, default=0)
    current_step = Column(String(255), nullable=True)
    result = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)