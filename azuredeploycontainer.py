import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path
_EXE_CACHE: dict[str, str] = {}
CONTAINER_IMAGE: str = "fooddata:v1"
RESOURCE_GROUP: str = "Food_data_resource_group"
ACR_NAME: str = "acr970f767e"
CONTAINER_APP_NAME: str = "fooddata-api"

def _preflight() -> None:
    """Anchor cwd to the script folder so `az acr build ... fooddata_api/` always resolves."""
    script_dir = Path(__file__).resolve().parent
    dockerfile = script_dir / "fooddata_api" / "Dockerfile"
    if not dockerfile.is_file():
        print("Error: 'fooddata_api/Dockerfile' is missing next to azdeploy.py. "
              "Make sure you kept the exercise folder intact.")
        sys.exit(1)
    os.chdir(script_dir)

def _resolve_exe(name: str) -> str:
    """Locate an executable on PATH (handles az.cmd on Windows)."""
    cached = _EXE_CACHE.get(name)
    if cached:
        return cached
    resolved = shutil.which(name)
    if not resolved:
        print(f"Error: '{name}' not found on PATH. Install it and retry.")
        sys.exit(1)
    _EXE_CACHE[name] = resolved
    return resolved

def az_query(argv: list[str]) -> str:
    """Run an `az ... -o tsv` probe and return stripped stdout (or empty)."""
    argv = [_resolve_exe(argv[0]), *argv[1:]]
    result = subprocess.run(argv, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return ""
    return (result.stdout or "").strip()

def require_az_login() -> str:
    """Return the signed-in user's object id, or exit if not logged in."""
    user_object_id = az_query(
        ["az", "ad", "signed-in-user", "show", "--query", "id", "-o", "tsv"]
    )
    if not user_object_id:
        print("Error: Not authenticated with Azure. Please run: az login")
        sys.exit(1)
    return user_object_id

def _derived_names(user_object_id: str) -> tuple[str, str, str]:
    user_hash = hashlib.sha1(user_object_id.encode("utf-8")).hexdigest()[:8]
    return (
        f"acr{user_hash}",
        f"plan-docprocessor-{user_hash}",
        f"app-docprocessor-{user_hash}",
    )

def run_quiet(description: str, argv: list[str]) -> bool:
    """Run a command, print an error on failure, return success as bool."""
    argv = [_resolve_exe(argv[0]), *argv[1:]]
    result = subprocess.run(argv, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        print(f"Error: {description} failed (exit code {result.returncode}).")
        combined = (result.stdout or "") + (result.stderr or "")
        if combined.strip():
            print(combined.rstrip())
        return False
    return True

# Kept from the old copy: azuredeploy.py adds it there (the managed identity's client id)
_KEEP_KEYS = ("AZURE_CLIENT_ID",)


def _env_key(line: str) -> str | None:
    """Key of a `KEY=value` line, else None (comments, blank lines)."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        return None
    return stripped.split("=", 1)[0].strip()


def copy_prod_env() -> bool:
    """Copy the repo-root prod.env into the build context before building.

    The build context is fooddata_api/, so the Dockerfile's COPY sees only
    fooddata_api/prod.env, which becomes /app/.env in the image. Copying it on every
    build keeps the image in step with prod.env. Lines for _KEEP_KEYS that prod.env
    lacks are carried over from the old copy.
    """
    source = Path("prod.env")
    target = Path("fooddata_api") / "prod.env"
    if not source.is_file():
        print("Error: 'prod.env' is missing next to azuredeploycontainer.py.")
        return False

    lines = source.read_text(encoding="utf-8-sig").splitlines()
    present = {_env_key(line) for line in lines}
    if target.is_file():
        kept = [line for line in target.read_text(encoding="utf-8-sig").splitlines()
                if _env_key(line) in _KEEP_KEYS and _env_key(line) not in present]
        lines += kept
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Copied {source} -> {target} (baked into the image as /app/.env)")
    return True


def build_image() -> bool:
    print("Building and pushing container image to ACR...")
    print("This may take a few minutes...")

    if not run_quiet(
        "Build and push container image",
        [
            "az", "acr", "build",
            "--resource-group", RESOURCE_GROUP,
            "--registry", ACR_NAME,
            "--image", CONTAINER_IMAGE,
            "--file", "fooddata_api/Dockerfile",
            "--no-logs",
            "fooddata_api/",
        ],
    ):
        return False
    print(f"Image built and pushed: {ACR_NAME}.azurecr.io/{CONTAINER_IMAGE}")

    if not run_quiet(
        "Deploy the image to Fooddata container App",
        [
            "az", "containerapp", "update",
            "--name", CONTAINER_APP_NAME,
            "--resource-group", RESOURCE_GROUP,
            "--image", f"{ACR_NAME}.azurecr.io/{CONTAINER_IMAGE}",

        ],
    ):
        return False
    print(f"Image is deployed: {ACR_NAME}.azurecr.io/{CONTAINER_IMAGE}")

    if not run_quiet(
            "Deploy the image to Fooddata container App",
            [
                "az", "containerapp", "update",
                "--name", CONTAINER_APP_NAME,
                "--resource-group", RESOURCE_GROUP,
                "--set-env-vars", "SQL_CONNECTION_STRING=secretref:sql-connection-string",
                    "ANTHROPIC_API_KEY=secretref:anthropic-api-key",
                    "JWT_SECRET=secretref:jwt-secret",
                    "GOOGLE_CLIENT_IDS=534497458061-4f9m05fbbfap7ja28hiufj6k5g5h7o3a.apps.googleusercontent.com",
            ],
        ):
            return False
    print(f"Environment variables are set for: {ACR_NAME}.azurecr.io/{CONTAINER_IMAGE}")

    #az containerapp revision copy --name fooddata-api --resource-group $env:RESOURCE_GROUP --image acr970f767e.azurecr.io/foodata:v1 --revision-suffix v1-$(Get-Date -Format 'yyyyMMddHHmmss')

    return True


def main() -> None:
    _preflight()
    user_object_id = require_az_login()
    if not copy_prod_env():
        sys.exit(1)
    build_image()
    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        sys.exit(130)