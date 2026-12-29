# Pinned to Debian 12 (bookworm): the Microsoft package source below is the bookworm one.
# The plain 3.11-slim tag now follows a newer Debian, which the driver package is not built for.
FROM python:3.11-slim-bookworm

WORKDIR /app

# System deps: unixODBC + Microsoft ODBC Driver 18 for SQL Server (needed by pyodbc)
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl gnupg ca-certificates unixodbc \
 && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
 && echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
 && rm -rf /var/lib/apt/lists/*
# curl and gnupg are not purged (with autoremove) after the install: autoremove can take
# shared libraries the driver loads, and unixODBC then reports "Can't open lib ...: file not found".
# Fail the build here if any library the driver needs is missing, instead of at the first query.
RUN set -e; lib=$(ls /opt/microsoft/msodbcsql18/lib64/libmsodbcsql-18.*.so.*); ldd "$lib"; \
    if ldd "$lib" | grep -q "not found"; then echo "msodbcsql18 is missing shared libraries (see above)"; exit 1; fi

# Python deps (copied first so this layer is cached when only code changes)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code - keep package folder structure
COPY api.py config.py ./
COPY contracts/ ./contracts/
COPY modules/ ./modules/

# Production settings (APP_ENVIRONMENT=production, KEY_VAULT_URL), copied here from the
# repo root by azuredeploy.py. config.py loads /app/.env; variables set on the container
# (e.g. App Service app settings) still take precedence. Secrets come from Key Vault.
COPY prod.env ./.env

ENV APP_VERSION=1.0.0 \
    MODEL_VERSION=v1 \
    PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["gunicorn", "--workers", "1", "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--timeout", "600", "--bind", "0.0.0.0:8000", "api:app"]
