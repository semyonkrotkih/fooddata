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

else:
    EXPO_PUBLIC_API_URL = os.environ["EXPO_PUBLIC_API_URL"]
    SQL_CONNECTION_STRING = os.environ["SQL_CONNECTION_STRING"]
    ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]