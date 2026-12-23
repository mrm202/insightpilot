# utils/sqladmin.py
from sqladmin import Admin, ModelView
from typing import Iterable

def init_sqladmin(app, engine, auto_register: bool = False, Base=None) -> Admin:
    """
    Initialize and return a sqladmin Admin instance.

    - app: FastAPI app
    - engine: SQLAlchemy engine (your database.session.engine)
    - auto_register: if True, will auto-register mapped classes found on Base
    - Base: SQLAlchemy declarative Base (required if auto_register=True)
    """
    admin = Admin(
        app=app,
        engine=engine,
        base_url="/admin"
    )

    # Inject custom JS
    admin.app.add_api_route(
        "/admin/logout.js",
        lambda: None,
        include_in_schema=False
    )

    if auto_register:
        if Base is None:
            raise ValueError("Base must be provided if auto_register=True")
        # Use public registry API (SQLAlchemy 1.4+ / 2.0)
        from sqlalchemy import inspect
        for mapper in Base.registry.mappers:
            cls = mapper.class_
            try:
                if inspect(cls, raiseerr=False) is None:
                    continue
                view = type(f"{cls.__name__}Admin", (ModelView,), {"model": cls})
                admin.add_view(view)
            except Exception:
                # ignore classes that can't be registered
                continue

    return admin


def register_views(admin: Admin, views: Iterable[type]) -> None:
    """
    Helper to register explicit ModelView subclasses.
    views: an iterable of ModelView subclasses (classes, not instances).
    """
    for view in views:
        admin.add_view(view)
