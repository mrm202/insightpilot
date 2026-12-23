from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum

# --- Chart Schemas ---
class ChartConfig(BaseModel):
    x_label: Optional[str] = None
    y_label: Optional[str] = None
    title: Optional[str] = None

class ChartData(BaseModel):
    chart_type: str
    data: List[Dict[str, Any]]
    config: Optional[ChartConfig] = None
    summary: Optional[str] = None

class NLPQuery(BaseModel):
    query: str = Field(..., description="User's natural language query")
    conversation_id: Optional[str] = Field(None, description="ID for continuing conversation")

class NLPQueryTaskResponse(BaseModel):
    """Returned immediately after POST /nlp/query enqueues the background task."""
    task_id: str
    session_id: str
    status: str
    message: str

class NLPQueryStatusResponse(BaseModel):
    """Returned by GET /nlp/query-status/{task_id}."""
    task_id: str
    session_id: str
    status: str
    progress: int = 0
    current_step: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None

class ChatSessionStatusUpdate(BaseModel):
    is_active: bool

class BulkChatSessionStatusUpdate(BaseModel):
    session_ids: list[str]
    is_active: bool

class BulkDeleteRequest(BaseModel):
    session_ids: list[str]

class SessionTitleUpdate(BaseModel):
    session_title: str = Field(..., min_length=1, max_length=255, description="New title for the session")