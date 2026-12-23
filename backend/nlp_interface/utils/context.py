"""
Context management utilities
"""
from typing import Dict, Any, Optional
from datetime import datetime

from utils.logger import logger
from ..session_manager import session_manager

class ContextManager:
    """Manages conversation context"""
    
    def __init__(self):
        self.session_manager = session_manager
        logger.info("ContextManager initialized")
    
    def get_context(self, session_id: str, user_id: str) -> Dict[str, Any]:
        """Get context for session"""
        logger.debug(f"Getting context for session {session_id}, user {user_id}")
        
        history = self.session_manager.get_history(session_id)
        
        return {
            "session_id": session_id,
            "user_id": user_id,
            "message_count": len(history),
            "last_activity": self._get_last_activity(session_id),
            "history_summary": self._summarize_history(history),
            "preferences": self._get_user_preferences(user_id)
        }
    
    def _get_last_activity(self, session_id: str) -> Optional[str]:
        """Get last activity timestamp"""
        metadata = self.session_manager.get_session_metadata(session_id)
        if metadata and "last_updated" in metadata:
            last_updated = metadata["last_updated"]
            if isinstance(last_updated, datetime):
                return last_updated.isoformat()
            return last_updated
        return None
    
    def _summarize_history(self, history) -> str:
        """Summarize conversation history"""
        if not history or len(history) < 3:
            return "No significant history"
        
        recent = history[-6:] if len(history) >= 6 else history
        summary = f"Last {len(recent)//2} exchanges:\n"
        
        for i, msg in enumerate(recent):
            if isinstance(msg, dict):
                role = "User" if msg.get('role') == "user" else "Assistant"
                content = msg.get('content', '')
            else:
                role = "User" if msg.role == "user" else "Assistant"
                content = msg.content
                
            summary += f"{role}: {content[:100]}...\n"
        
        return summary
    
    def _get_user_preferences(self, user_id: str) -> Dict[str, Any]:
        """Get user preferences"""
        # In production, this would fetch from database
        return {
            "language": "en",
            "detail_level": "normal",
            "chart_preference": "interactive",
            "timezone": "Asia/Dubai"
        }