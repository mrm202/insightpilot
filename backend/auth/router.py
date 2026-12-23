# auth/router.py
from fastapi import APIRouter, Depends, HTTPException, status, Form
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta

from database.session import get_db
from auth.service import AuthService, get_password_hash, get_current_user
from security_audit.schemas import SecurityEventCreate
from auth.models import User
from utils.config import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/login")
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """
    User login endpoint using OAuth2 form.
    Note: 'username' field in form_data should contain the user's EMAIL.
    """
    service = AuthService(db)
    # Authenticate using email (passed in form_data.username)
    user = service.authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(hours=24)
    # Use email as the 'sub' (subject) in the token
    access_token = service.create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    
    # Log the login event
    from security_audit.service import SecurityAuditService
    security_service = SecurityAuditService(db)
    security_service.log_security_event(
        SecurityEventCreate(
            event_type="user_login",
            severity="low",
            description=f"User {user.email} logged in successfully"
        ),
        user.id
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 24 * 60 * 60,  # Return expiration in seconds
        "user": {
            "email": user.email,
            "role": user.role,
            "full_name": user.full_name
        }
    }

@router.post("/token")
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """
    Note: 'username' field in form_data should contain the user's EMAIL.
    """
    service = AuthService(db)
    user = service.authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(hours=24)
    access_token = service.create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    
    # Log the login event
    from security_audit.service import SecurityAuditService
    security_service = SecurityAuditService(db)
    security_service.log_security_event(
        SecurityEventCreate(
            event_type="user_login",
            severity="low",
            description=f"User {user.email} logged in successfully"
        ),
        user.id
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 24 * 60 * 60,  # Return expiration in seconds
        "user": {
            "email": user.email,
            "role": user.role
        }
    }

@router.post("/register")
async def register_user(
    email: str,
    password: str,
    full_name: str = None,
    db: Session = Depends(get_db)
):
    # Validate password length
    if len(password) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 3 characters long"
        )
    
    # Check if user exists (by email only)
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user - using the standalone get_password_hash function
    hashed_password = get_password_hash(password)
    user = User(
        email=email,
        hashed_password=hashed_password,
        full_name=full_name,
        is_active=True,
        role="user",
        created_by="system"
    )
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Log user registration
    from security_audit.service import SecurityAuditService
    security_service = SecurityAuditService(db)
    security_service.log_security_event(
        SecurityEventCreate(
            event_type="user_registration",
            severity="low",
            description=f"New user {email} registered"
        ),
        user.id
    )
    
    return {
        "message": "User created successfully",
        "email": user.email
    }

@router.get("/me")
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    return {
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
        "is_active": current_user.is_active
    }

@router.post("/change-password")
async def change_password(
    current_password: str,
    new_password: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify current password using email
    service = AuthService(db)
    user = service.authenticate_user(current_user.email, current_password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )
    
    # Validate new password
    if len(new_password) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be at least 3 characters long"
        )
    
    # Update password
    user.hashed_password = get_password_hash(new_password)
    db.commit()
    
    # Log password change
    from security_audit.service import SecurityAuditService
    security_service = SecurityAuditService(db)
    security_service.log_security_event(
        SecurityEventCreate(
            event_type="password_change",
            severity="medium",
            description=f"User {user.email} changed their password"
        ),
        user.id
    )
    
    return {"message": "Password changed successfully"}

@router.post("/refresh-token")
async def refresh_token(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Refresh the access token without requiring re-login"""
    service = AuthService(db)
    
    access_token_expires = timedelta(hours=24)
    access_token = service.create_access_token(
        data={"sub": current_user.email}, expires_delta=access_token_expires
    )
    
    # Log the token refresh event
    from security_audit.service import SecurityAuditService
    security_service = SecurityAuditService(db)
    security_service.log_security_event(
        SecurityEventCreate(
            event_type="token_refresh",
            severity="low",
            description=f"User {current_user.email} refreshed their access token"
        ),
        current_user.id
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 24 * 60 * 60
    }