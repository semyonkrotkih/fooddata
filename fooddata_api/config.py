import os
from pathlib import Path

from dotenv import dotenv_values

# Env files are looked up next to this file (/home/site/wwwroot on Azure) and in its parent
# folder (the repo root when running locally). .env.local (git-ignored, never deployed)
# overrides .env, so local runs use development settings while Azure uses production.
# Variables already set in the environment (e.g. App Service app settings) take precedence.
_HERE = Path(__file__).resolve().parent
_file_values: dict[str, str] = {}
for _folder in (_HERE.parent, _HERE):
    for _name in (".env", ".env.local"):
        _path = _folder / _name
        if _path.is_file():
            _file_values.update({k: v for k, v in dotenv_values(_path).items() if v is not None})
for _key, _value in _file_values.items():
    os.environ.setdefault(_key, _value)

APP_ENV = os.getenv("APP_ENVIRONMENT") if os.getenv("APP_ENVIRONMENT") is not None else "development" 
IS_PRODUCTION = APP_ENV.lower() == "production"

if IS_PRODUCTION:
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient

    vault_url = os.environ["KEY_VAULT_URL"]
    credential = DefaultAzureCredential()
    client = SecretClient(
        vault_url=vault_url,
        credential=credential
    )
    EXPO_PUBLIC_API_URL = client.get_secret("expo-public-api-url").value
    SQL_CONNECTION_STRING = client.get_secret("sql-connection-string").value
    ANTHROPIC_API_KEY = client.get_secret("anthropic-api-key").value
    # Signs the API's own session tokens; any long random string, e.g. `openssl rand -hex 32`
    JWT_SECRET = client.get_secret("jwt-secret").value

else:
    EXPO_PUBLIC_API_URL = os.environ["EXPO_PUBLIC_API_URL"]
    SQL_CONNECTION_STRING = os.environ["SQL_CONNECTION_STRING"]
    ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
    JWT_SECRET = os.environ["JWT_SECRET"]

# Sign-in providers. These IDs are public (they ship inside the app), so they are plain
# settings rather than Key Vault secrets. Each is a comma-separated list.
# GOOGLE_CLIENT_IDS: the OAuth client ID of type "Web application" that the app passes to
# GoogleSignin.configure({ webClientId }); Google issues the app's ID tokens for that audience.
GOOGLE_CLIENT_IDS = [c.strip() for c in os.getenv("GOOGLE_CLIENT_IDS", "").split(",") if c.strip()]
# APPLE_AUDIENCES: the iOS bundle identifier. Add host.exp.Exponent to accept tokens from Expo Go.
APPLE_AUDIENCES = [a.strip() for a in os.getenv("APPLE_AUDIENCES", "com.skrotkih.helloworld").split(",") if a.strip()]
# How long a session token issued by /auth/* stays valid
SESSION_TTL_DAYS = int(os.getenv("SESSION_TTL_DAYS", "30"))