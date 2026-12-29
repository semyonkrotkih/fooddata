-- Users who have signed in with Google or Apple. Run once against the database.
-- Users.Id is the user ID the API exposes to endpoints (CurrentUser.Id); store it
-- alongside posted data, e.g. in a UserId column referencing this table.

IF OBJECT_ID(N'[dbo].[Users]', N'U') IS NULL
BEGIN
    CREATE TABLE [dbo].[Users] (
        [Id]             INT IDENTITY(1, 1) NOT NULL CONSTRAINT [PK_Users] PRIMARY KEY,
        -- 'google' or 'apple'
        [Provider]       NVARCHAR(20)  NOT NULL,
        -- The provider's stable user identifier (the ID token's "sub" claim)
        [ProviderUserId] NVARCHAR(255) NOT NULL,
        [Email]          NVARCHAR(320) NULL,
        [Name]           NVARCHAR(200) NULL,
        [CreatedAt]      DATETIME2     NOT NULL CONSTRAINT [DF_Users_CreatedAt] DEFAULT SYSUTCDATETIME(),
        [LastLoginAt]    DATETIME2     NOT NULL CONSTRAINT [DF_Users_LastLoginAt] DEFAULT SYSUTCDATETIME(),
        CONSTRAINT [UQ_Users_Provider] UNIQUE ([Provider], [ProviderUserId])
    );
END;

-- Example: record who created each recipe. Uncomment to add it.
ALTER TABLE [dbo].[Recipes] ADD [UserId] INT NULL
CONSTRAINT [FK_Recipes_Users] FOREIGN KEY REFERENCES [dbo].[Users] ([Id]);
