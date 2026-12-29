import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
_EXE_CACHE: dict[str, str] = {}
IMAGE_REPOSITORY: str = "fooddata"  # Tags are v1, v2, ...: each run adds the next one
RESOURCE_GROUP: str = "Food_data_resource_group"
ACR_NAME: str = "acr970f767e"
CONTAINER_APP_NAME: str = "fooddata-api"
REVISION_TIMEOUT_SECONDS: int = 300

def _preflight() -> None:
    """Anchor cwd to the repository root so the API build paths always resolve."""
    script_dir = Path(__file__).resolve().parent.parent.parent
    dockerfile = script_dir / "api" / "Dockerfile"
    if not dockerfile.is_file():
        print("Error: 'api/Dockerfile' is missing from the repository root. "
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

def require_az_login() -> None:
    """Exit if not logged in. Works for users and for service principals (CI)."""
    if not az_query(["az", "account", "show", "--query", "id", "-o", "tsv"]):
        print("Error: Not authenticated with Azure. Please run: az login")
        sys.exit(1)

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
    """Copy the deployment prod.env into the API build context before building.

    The build context is api/, so the Dockerfile's COPY sees only
    api/prod.env, which becomes /app/.env in the image. Copying it on every
    build keeps the image in step with prod.env. Lines for _KEEP_KEYS that prod.env
    lacks are carried over from the old copy.
    """
    source = Path(__file__).resolve().with_name("prod.env")
    target = Path("api") / "prod.env"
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


def next_image_tag() -> str | None:
    """Return the tag after the highest vN in the registry (v1, v2 -> v3).

    Returns None if the tags can't be read: guessing could overwrite an existing image.
    """
    tags = az_query([
        "az", "acr", "repository", "show-tags",
        "--name", ACR_NAME,
        "--repository", IMAGE_REPOSITORY,
        "-o", "tsv",
    ]).split()
    if not tags:
        print(f"Error: could not read the tags of '{IMAGE_REPOSITORY}' in registry '{ACR_NAME}'.")
        return None
    versions = [int(tag[1:]) for tag in tags if re.fullmatch(r"v[0-9]+", tag)]
    return f"v{max(versions, default=0) + 1}"


def build_image(image: str) -> bool:
    """Build the API image in ACR and push it as repository:tag."""
    print(f"Building and pushing container image {image} to ACR...")
    print("This may take a few minutes...")

    if not run_quiet(
        "Build and push container image",
        [
            "az", "acr", "build",
            "--resource-group", RESOURCE_GROUP,
            "--registry", ACR_NAME,
            "--image", image,
            "--file", "api/Dockerfile",
            "--no-logs",
            "api/",
        ],
    ):
        return False
    print(f"Image built and pushed: {ACR_NAME}.azurecr.io/{image}")
    return True


def deploy_image(image: str, tag: str) -> bool:
    """Create a new container app revision, named after the tag, that runs the image."""
    full_image = f"{ACR_NAME}.azurecr.io/{image}"
    revision = f"{CONTAINER_APP_NAME}--{tag}"
    print(f"Creating revision {revision}...")

    # Image and variables go in one update, so that each deployment is one revision.
    if not run_quiet(
        "Deploy the image to Fooddata container App",
        [
            "az", "containerapp", "update",
            "--name", CONTAINER_APP_NAME,
            "--resource-group", RESOURCE_GROUP,
            "--image", full_image,
            "--revision-suffix", tag,
            "--set-env-vars", "SQL_CONNECTION_STRING=secretref:sql-connection-string",
                "ANTHROPIC_API_KEY=secretref:anthropic-api-key",
                "JWT_SECRET=secretref:jwt-secret",
                "GOOGLE_CLIENT_IDS=534497458061-4f9m05fbbfap7ja28hiufj6k5g5h7o3a.apps.googleusercontent.com",
        ],
    ):
        return False
    return wait_for_revision(revision, full_image)


def wait_for_revision(revision: str, full_image: str) -> bool:
    """Wait until the revision runs the expected image and is healthy."""
    print(f"Waiting for revision {revision} to become healthy...")
    image = health = running = ""
    deadline = time.monotonic() + REVISION_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        output = az_query([
            "az", "containerapp", "revision", "show",
            "--name", CONTAINER_APP_NAME,
            "--resource-group", RESOURCE_GROUP,
            "--revision", revision,
            "--query", "{image:properties.template.containers[0].image,"
                       "health:properties.healthState,running:properties.runningState}",
            "-o", "json",
        ])
        if output:
            state = json.loads(output)
            image = state.get("image") or ""
            health = state.get("health") or ""
            running = state.get("running") or ""
            if image != full_image:
                print(f"Error: revision {revision} runs {image}, expected {full_image}.")
                return False
            if health == "Healthy" and running in ("Running", "RunningAtMaxScale", "ScaledToZero"):
                print(f"Revision {revision} is healthy and runs {full_image}")
                return True
        time.sleep(10)
    print(f"Error: revision {revision} is not healthy after {REVISION_TIMEOUT_SECONDS} seconds "
          f"(health: {health or 'unknown'}, state: {running or 'unknown'}).")
    return False


def main() -> None:
    _preflight()
    require_az_login()
    if not copy_prod_env():
        sys.exit(1)
    tag = next_image_tag()
    if tag is None:
        sys.exit(1)
    image = f"{IMAGE_REPOSITORY}:{tag}"
    if not build_image(image) or not deploy_image(image, tag):
        sys.exit(1)
    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        sys.exit(130)