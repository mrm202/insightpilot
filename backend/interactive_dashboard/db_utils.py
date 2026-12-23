from sqlalchemy import text


def set_statement_timeout(conn, timeout: str = "10s") -> None:
    """Apply a statement timeout on PostgreSQL connections only.

    SQLite does not support SET statement_timeout, so skip it there.
    """
    try:
        if conn.dialect.name == "postgresql":
            conn.execute(text(f"SET statement_timeout = '{timeout}'"))
    except Exception:
        pass
