import pyodbc

from config import SQL_CONNECTION_STRING


def create_unknown(name: str, language: str = 'da', cursor: pyodbc.Cursor | None = None) -> int:
    """Inserts an unknown food and returns its Id.

    Pass an existing cursor to run the insert inside the caller's transaction.
    """
    sql = """
            INSERT INTO [dbo].[UnknownFoods] ([Name], [NameDanish])
            OUTPUT INSERTED.Id
            VALUES (?, ?)
        """
    params = (None, name) if language == 'da' else (name, None)

    if cursor is not None:
        return cursor.execute(sql, *params).fetchval()

    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        return conn.cursor().execute(sql, *params).fetchval()



def get_or_create_unknown(name: str, cursor: pyodbc.Cursor) -> int:
    """Returns the Id of the unknown food with this Danish name, creating it if none exists.

    Runs on the caller's cursor, so it takes part in the caller's transaction.
    """
    sql = """
            SELECT TOP 1 Id
            FROM [dbo].[UnknownFoods]
            WHERE NameDanish = ?
            ORDER BY Id
        """
    existing_id = cursor.execute(sql, name).fetchval()
    if existing_id is not None:
        return existing_id

    return create_unknown(name, cursor=cursor)
