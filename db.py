"""
db.py
-----
Single Responsibility : manage the MSSQL database connection and execute
                        read-only queries. No business logic, no agent logic.

Handles two connection modes automatically:
  - LocalDB  → Windows Authentication (Trusted_Connection=yes)
  - SQL Server → Username + Password from .env
"""

import pyodbc

from config import DB_NAME, DB_PASSWORD, DB_SERVER, DB_USER, logger


# ── Connection factory ────────────────────────────────────────────────────────

def get_connection() -> pyodbc.Connection:
    """
    Build and return a pyodbc connection.
    LocalDB instances use Windows Auth; all others use credentials from .env.
    """
    if "localdb" in DB_SERVER.lower():
        conn_str = (
            "DRIVER={ODBC Driver 17 for SQL Server};"
            f"SERVER={DB_SERVER};"
            f"DATABASE={DB_NAME};"
            "Trusted_Connection=yes;"
            "Encrypt=no;"
        )
    else:
        conn_str = (
            "DRIVER={ODBC Driver 17 for SQL Server};"
            f"SERVER={DB_SERVER};"
            f"DATABASE={DB_NAME};"
            f"UID={DB_USER};"
            f"PWD={DB_PASSWORD};"
            "TrustServerCertificate=yes;"
        )

    logger.debug("Connecting to %s / %s", DB_SERVER, DB_NAME)
    return pyodbc.connect(conn_str)


# ── Query runner ──────────────────────────────────────────────────────────────

def run_query(sql: str, params: tuple = ()) -> list[dict]:
    """
    Execute a parameterised read-only SQL query.
    Returns results as a list of plain dicts (column → value).
    Always closes the connection, even on error.
    """
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(sql, params)
        cols = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
        return [dict(zip(cols, row)) for row in rows]
    finally:
        cursor.close()
        conn.close()
