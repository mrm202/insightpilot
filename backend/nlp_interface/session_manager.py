from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
import json
import uuid
import logging
from dataclasses import dataclass
import redis
import threading

from utils.config import get_settings
from utils.logger import logger

@dataclass
class Message:
    role: str
    content: str
    timestamp: datetime
    message_id: str

    def to_dict(self):
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "message_id": self.message_id
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            role=data["role"],
            content=data["content"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            message_id=data["message_id"]
        )

class SessionManager:
    def __init__(self):
        self.settings = get_settings()
        self.use_redis = False
        self.redis_client = None
        self._lock = threading.RLock()

        redis_url = getattr(
            self.settings,
            "session_redis_url",
            "redis://localhost:6379",
        )

        try:
            redis_kwargs = {
                "url": redis_url,
                "decode_responses": True,
                "socket_timeout": 5,
                "socket_connect_timeout": 5,
                "max_connections": 20,
            }

            # Apply SSL only outside development
            if self.settings.environment != "development":
                redis_kwargs["ssl_cert_reqs"] = None

            self.redis_client = redis.from_url(**redis_kwargs)

            # Sanity check
            self.redis_client.ping()

            self.use_redis = True
            logger.info(f"SessionManager initialized with Redis at {redis_url}")

        except Exception as e:
            logger.warning(
                f"Redis unavailable ({e}). "
                "Falling back to in-memory storage. "
                "Session persistence will be lost on restart."
            )
            self._init_memory_storage()

    def _init_memory_storage(self):
        """Fallback in-memory storage initialization"""
        from collections import defaultdict
        self._memory_sessions = defaultdict(list)
        self._memory_metadata = defaultdict(dict)

    def add_message(self, session_id: str, role: str, content: str):
        """Add message to session history"""
        message = Message(
            role=role,
            content=content,
            timestamp=datetime.now(),
            message_id=str(uuid.uuid4())
        )

        if self.use_redis:
            self._add_message_redis(session_id, message)
        else:
            self._add_message_memory(session_id, message)

    def _add_message_redis(self, session_id: str, message: Message):
        try:
            key = f"session:{session_id}:messages"
            # Push JSON string to list
            self.redis_client.rpush(key, json.dumps(message.to_dict()))
            
            # Trim to max history settings
            max_history = self.settings.max_session_history * 2
            self.redis_client.ltrim(key, -max_history, -1)
            
            # Set expiry (e.g., 24 hours)
            timeout = getattr(self.settings, "session_timeout_minutes", 1440) * 60
            self.redis_client.expire(key, timeout)
            
            # Update metadata
            meta_key = f"session:{session_id}:meta"
            self.redis_client.hset(meta_key, mapping={
                "last_updated": datetime.now().isoformat(),
                "message_count": self.redis_client.llen(key)
            })
            self.redis_client.expire(meta_key, timeout)
            
        except Exception as e:
            logger.error(f"Redis add_message error: {e}")

    def _add_message_memory(self, session_id: str, message: Message):
        with self._lock:
            self._memory_sessions[session_id].append(message)
            max_history = self.settings.max_session_history
            if len(self._memory_sessions[session_id]) > max_history * 2:
                self._memory_sessions[session_id] = self._memory_sessions[session_id][-max_history * 2:]
            
            # Update metadata
            self._memory_metadata[session_id] = {
                "last_updated": datetime.now().isoformat(),
                "message_count": len(self._memory_sessions[session_id])
            }

    def get_history(self, session_id: str) -> List[Message]:
        """Get conversation history"""
        if self.use_redis:
            try:
                raw_msgs = self.redis_client.lrange(f"session:{session_id}:messages", 0, -1)
                return [Message.from_dict(json.loads(m)) for m in raw_msgs]
            except Exception as e:
                logger.error(f"Redis get_history error: {e}")
                return []
        else:
            with self._lock:
                return self._memory_sessions.get(session_id, [])

    def get_session_metadata(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session metadata (last_updated, count, etc.)"""
        if self.use_redis:
            try:
                return self.redis_client.hgetall(f"session:{session_id}:meta")
            except Exception as e:
                logger.error(f"Redis get_session_metadata error: {e}")
                return None
        else:
            with self._lock:
                return self._memory_metadata.get(session_id)

    def get_history_as_text(self, session_id: str) -> str:
        """Get history formatted as text for context window"""
        history = self.get_history(session_id)
        if not history:
            return ""
        
        # Get last 3 exchanges (6 messages)
        recent = history[-6:]
        return "Previous conversation:\n" + "\n".join(
            [f"{msg.role.capitalize()}: {msg.content}" for msg in recent]
        )

    def clear_session(self, session_id: str) -> bool:
        """Clear session data"""
        if self.use_redis:
            try:
                self.redis_client.delete(f"session:{session_id}:messages")
                self.redis_client.delete(f"session:{session_id}:meta")
                return True
            except Exception:
                return False
        else:
            with self._lock:
                if session_id in self._memory_sessions:
                    del self._memory_sessions[session_id]
                if session_id in self._memory_metadata:
                    del self._memory_metadata[session_id]
                return True

    def get_active_sessions_count(self) -> int:
        """Approximate active session count"""
        if self.use_redis:
            # Using scan_iter to count keys matching pattern
            return sum(1 for _ in self.redis_client.scan_iter("session:*:meta"))
        else:
            return len(self._memory_sessions)

session_manager = SessionManager()