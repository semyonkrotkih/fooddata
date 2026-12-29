"""Database connections.

The Azure SQL database is serverless and pauses after an hour without use. The first
connection after that wakes it, which can take up to a minute: longer than the driver's
default 15-second login timeout. While it resumes, Azure SQL may also refuse logins
outright (error 40613, "Database ... is not currently available"). connect() waits long
enough for the resume and retries those refusals, so the first request after a pause
succeeds instead of failing with "Login timeout expired".
"""
import time

import pyodbc

from config import SQL_CONNECTION_STRING

# Seconds the driver waits for one login; covers most resumes on its own
LOGIN_TIMEOUT = 60
# Further attempts after a failure that resuming can cause, with the wait before each
RETRY_DELAYS = (5, 15)
# Login timeout (HYT00), cannot connect (08001), and Azure SQL's "not currently available"
_TRANSIENT = ("HYT00", "08001", "40613")


def _is_transient(error: pyodbc.Error) -> bool:
    text = " ".join(str(arg) for arg in error.args)
    return any(code in text for code in _TRANSIENT)


def connect() -> pyodbc.Connection:
    """Opens a connection, waiting for a paused database to resume."""
    for delay in (*RETRY_DELAYS, None):
        try:
            # pyodbc's timeout keyword is the login timeout (SQL_ATTR_LOGIN_TIMEOUT)
            return pyodbc.connect(SQL_CONNECTION_STRING, timeout=LOGIN_TIMEOUT)
        except pyodbc.Error as e:
            if delay is None or not _is_transient(e):
                raise
            time.sleep(delay)
    raise AssertionError("unreachable")
