import pyodbc

from config import SQL_CONNECTION_STRING
from contracts.fooddata_contracts import User


def get_or_create(provider: str, provider_user_id: str, email: str | None, name: str | None) -> User:
    """Returns the user signed in with this provider account, creating it on first sign-in.

    Email and name are only updated when given: Apple sends them on the first sign-in only,
    so a later sign-in without them must not erase the stored values.
    """
    sql = """
            MERGE [dbo].[Users] WITH (HOLDLOCK) AS target
            USING (VALUES (?, ?, ?, ?)) AS source ([Provider], [ProviderUserId], [Email], [Name])
            ON target.[Provider] = source.[Provider] AND target.[ProviderUserId] = source.[ProviderUserId]
            WHEN MATCHED THEN
                UPDATE SET target.[Email] = COALESCE(source.[Email], target.[Email]),
                           target.[Name] = COALESCE(source.[Name], target.[Name]),
                           target.[LastLoginAt] = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN
                INSERT ([Provider], [ProviderUserId], [Email], [Name])
                VALUES (source.[Provider], source.[ProviderUserId], source.[Email], source.[Name])
            OUTPUT INSERTED.[Id], INSERTED.[Email], INSERTED.[Name];
        """
    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        row = conn.cursor().execute(sql, provider, provider_user_id, email, name).fetchone()

    return User(Id=row.Id, Email=row.Email, Name=row.Name)
