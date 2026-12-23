## auth/service.py
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from utils.config import settings
from auth.models import User
from security_audit.models import SecurityEvent
from database.session import get_db

# Use argon2 for better security
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
security = HTTPBearer()

# Standalone functions for use outside the service class
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=24)
    to_encode = data.copy()
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
    return encoded_jwt

class AuthService:
    def __init__(self, db: Session):
        self.db = db

    def get_user(self, email: str) -> Optional[User]:
        # [cite_start]Changed from username to email [cite: 4, 17]
        return self.db.query(User).filter(User.email == email).first()

    def authenticate_user(self, email: str, password: str) -> Optional[User]:
        # [cite_start]Changed from username to email [cite: 17, 22]
        user = self.get_user(email)
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    def create_access_token(self, data: dict, expires_delta: Optional[timedelta] = None):
        """Service method that uses the standalone function"""
        return create_access_token(data, expires_delta)

    def log_data_access(self, user_id: int, resource_type: str, resource_id: str, 
                    action: str, ip_address: str = None, user_agent: str = None):
        """Log data access for compliance auditing"""
        # Indentation fixed to be part of AuthService class
        # Note: Mapping resource fields to event_data since SecurityEvent doesn't have these columns directly
        event_data = {
            "resource_type": resource_type,
            "resource_id": resource_id,
            "action": action
        }
        
        event = SecurityEvent(
            event_type="data_access",
            severity="low",
            user_id=user_id,
            description=f"User accessed {resource_type} {resource_id} with action {action}",
            ip_address=ip_address,
            user_agent=user_agent,
            event_data=event_data,
            created_by="system"
        )
        self.db.add(event)
        self.db.commit()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            credentials.credentials, 
            settings.secret_key, 
            algorithms=[settings.algorithm]
        )
        # [cite_start]Changed from username to email [cite: 19, 23, 251]
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    # [cite_start]Query by email [cite: 252]
    user = db.query(User).filter(User.email == email).first()
    if user is None or not user.is_active:
        raise credentials_exception
    return user

def get_current_active_user(current_user: User = Depends(get_current_user)):
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user