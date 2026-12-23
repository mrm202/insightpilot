# utils/admin_auth.py
from fastapi import Request
from fastapi.responses import RedirectResponse
from jose import JWTError, jwt
from database.session import SessionLocal
from auth.models import User
from utils.config import settings

_SKIP_PREFIXES = (
    "/admin/static",
    "/admin/assets",
    "/admin/images",
    "/admin/fonts",
    "/favicon.ico",
)

_SKIP_EXT = (
    ".js", ".css", ".png", ".jpg", ".jpeg",
    ".svg", ".woff", ".woff2", ".ttf", ".map"
)

async def admin_auth_middleware(request: Request, call_next):
    path = request.url.path or ""

    # Allow static assets & login/logout routes
    if (
        any(path.startswith(p) for p in _SKIP_PREFIXES)
        or path.lower().endswith(_SKIP_EXT)
        or path in ("/admin-login", "/admin-logout", "/admin/logout.js")
    ):
        return await call_next(request)


    # Only protect /admin
    if not path.startswith("/admin"):
        return await call_next(request)

    # Read token from cookie or Authorization header
    token = request.cookies.get("admin_access_token")

    if not token:
        auth_header = request.headers.get("authorization")
        if auth_header:
            try:
                scheme, token = auth_header.split(" ", 1)
                if scheme.lower() != "bearer":
                    token = None
            except Exception:
                token = None

    if not token:
        return RedirectResponse("/admin-login")

    # Decode JWT
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm]
        )
        email = payload.get("sub")
        if not email:
            return RedirectResponse("/admin-login")
    except JWTError:
        return RedirectResponse("/admin-login")

    # Verify admin user
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user or not user.is_active or not user.is_superuser:
            return RedirectResponse("/admin-login")

        request.state.current_admin_user = user
    finally:
        db.close()

    return await call_next(request)
