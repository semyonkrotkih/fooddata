# =============================================================================
# Change the values of these variables as needed.
# =============================================================================

rg = "Food_data_resource_group"  # Resource Group name
location = "northeurope"   # Azure region for the resources
identity_name = "id-fooddata-api"  # User-assigned managed identity the API container runs as

# =============================================================================
# DON'T CHANGE ANYTHING BELOW THIS LINE.
# =============================================================================

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Suppress Azure CLI preview / deprecation WARNINGs from every subprocess call.
os.environ.setdefault("AZURE_CORE_ONLY_SHOW_ERRORS", "true")

_EXE_CACHE: dict[str, str] = {}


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


def write_env_files(env_vars: dict[str, str], directory: str = ".") -> None:
    """Write .env (bash) and .env.ps1 (PowerShell) side by side.

    Writes UTF-8 without BOM and LF line endings so both bash `source` and
    PowerShell dot-source read them correctly on every supported shell.
    """
    target_dir = Path(directory)
    target_dir.mkdir(parents=True, exist_ok=True)

    def bash_escape(value: str) -> str:
        return (
            value.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("$", "\\$")
            .replace("`", "\\`")
        )

    def ps_escape(value: str) -> str:
        return (
            value.replace("`", "``")
            .replace('"', '`"')
            .replace("$", "`$")
        )

    bash_lines = {k: f'export {k}="{bash_escape(v)}"\n' for k, v in env_vars.items()}
    ps_lines = {k: f'$env:{k} = "{ps_escape(v)}"\n' for k, v in env_vars.items()}

    _merge_env_file(target_dir / ".env", bash_lines, _bash_key)
    _merge_env_file(target_dir / ".env.ps1", ps_lines, _ps_key)


def _bash_key(line: str) -> str | None:
    """Key of a `KEY=value` or `export KEY=value` line, else None."""
    stripped = line.strip()
    if stripped.startswith("export "):
        stripped = stripped[len("export "):].lstrip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        return None
    return stripped.split("=", 1)[0].strip()


def _ps_key(line: str) -> str | None:
    """Key of a `$env:KEY = value` line, else None."""
    stripped = line.strip()
    if not stripped.startswith("$env:") or "=" not in stripped:
        return None
    return stripped[len("$env:"):].split("=", 1)[0].strip()


def _merge_env_file(path: Path, new_lines: dict[str, str], key_of) -> None:
    """Set only the given keys in an env file, keeping every other line as it is.

    A line for a key that is already there is replaced in place; keys not yet in the
    file are appended. Comments, blank lines and other variables are left alone.
    """
    existing: list[str] = []
    if path.is_file():
        with open(path, "r", encoding="utf-8-sig") as f:
            existing = f.read().splitlines(keepends=True)

    pending = dict(new_lines)
    merged: list[str] = []
    for line in existing:
        key = key_of(line)
        if key in new_lines:
            if key in pending:
                merged.append(pending.pop(key))
            # else: a duplicate of a key already written; drop it
        else:
            merged.append(line if line.endswith("\n") else line + "\n")
    merged.extend(pending.values())

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(merged)


def _derived_names(user_object_id: str) -> str:
    user_hash = hashlib.sha1(user_object_id.encode("utf-8")).hexdigest()[:8]
    return f"acr{user_hash}"


def print_banner(acr_name: str) -> None:
    print("=====================================================================")
    print("    Azure Container Registry Exercise - Deployment Script")
    print("=====================================================================")
    print(f"Resource Group: {rg}")
    print(f"Location: {location}")
    print(f"ACR Name: {acr_name}")
    print("=====================================================================")
    print()


def create_resource_group() -> bool:
    print(f"Creating resource group '{rg}'...")
    exists = az_query(["az", "group", "exists", "--name", rg])
    if exists == "true":
        print(f"Resource group already exists: {rg}")
    else:
        if not run_quiet(
            "Create resource group",
            [
                "az", "group", "create",
                "--name", rg,
                "--location", location,
            ],
        ):
            return False
        print(f"Resource group created: {rg}")
    return True


def create_acr(acr_name: str) -> bool:
    print(f"Creating Azure Container Registry '{acr_name}'...")
    if not run_quiet(
        "Create Azure Container Registry",
        [
            "az", "acr", "create",
            "--resource-group", rg,
            "--name", acr_name,
            "--location", location,
            "--sku", "Basic",
        ],
    ):
        return False
    print(f"ACR created: {acr_name}")
    print(f"  Login server: {acr_name}.azurecr.io")
    return True


def _preflight() -> None:
    """Anchor cwd to the script folder so env files land next to the script."""
    script_dir = Path(__file__).resolve().parent
    dockerfile = script_dir / "fooddata_api" / "Dockerfile"
    if not dockerfile.is_file():
        print("Error: 'fooddata_api/Dockerfile' is missing next to azdeploy.py. "
              "Make sure you kept the exercise folder intact.")
        sys.exit(1)
    if not (script_dir / "prod.env").is_file():
        print("Error: 'prod.env' is missing next to azuredeploy.py. "
              "It must define APP_ENVIRONMENT=production and KEY_VAULT_URL.")
        sys.exit(1)
    os.chdir(script_dir)


def read_key_vault_url() -> str:
    """KEY_VAULT_URL from prod.env, e.g. https://myvault.vault.azure.net/."""
    for line in Path("prod.env").read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip().removeprefix("export ").strip() == "KEY_VAULT_URL":
            return value.strip().strip('"').strip("'")
    print("Error: prod.env does not define KEY_VAULT_URL.")
    sys.exit(1)


def create_managed_identity() -> dict[str, str] | None:
    """Create (or reuse) the user-assigned identity the API container runs as."""
    print(f"Creating managed identity '{identity_name}'...")
    if not run_quiet(
        "Create managed identity",
        [
            "az", "identity", "create",
            "--resource-group", rg,
            "--name", identity_name,
            "--location", location,
        ],
    ):
        return None
    fields = az_query([
        "az", "identity", "show",
        "--resource-group", rg,
        "--name", identity_name,
        "--query", "[id, clientId, principalId]",
        "-o", "tsv",
    ]).split()
    if len(fields) != 3:
        print("Error: could not read the managed identity's ids.")
        return None
    identity = dict(zip(("id", "clientId", "principalId"), fields))
    print(f"Managed identity ready: {identity_name} (client id {identity['clientId']})")
    return identity


def assign_role(principal_id: str, role: str, scope: str, description: str) -> bool:
    """Grant a role to the identity; succeeds if the assignment already exists."""
    existing = az_query([
        "az", "role", "assignment", "list",
        "--assignee", principal_id,
        "--role", role,
        "--scope", scope,
        "--query", "[0].id",
        "-o", "tsv",
    ])
    if existing:
        print(f"{description}: already assigned")
        return True
    # --assignee-object-id + principal type avoids lookups in Microsoft Entra ID, which
    # can fail for a few minutes after the identity is created.
    if not run_quiet(
        description,
        [
            "az", "role", "assignment", "create",
            "--assignee-object-id", principal_id,
            "--assignee-principal-type", "ServicePrincipal",
            "--role", role,
            "--scope", scope,
        ],
    ):
        print("  Assigning roles needs Owner or User Access Administrator on that scope.")
        return False
    print(f"{description}: assigned")
    return True


def grant_key_vault_access(principal_id: str, key_vault_url: str) -> bool:
    """Let the identity read secrets, via an Azure role or an access policy,
    whichever permission model the vault uses."""
    vault_name = key_vault_url.split("//", 1)[-1].split(".", 1)[0]
    print(f"Granting the identity read access to secrets in Key Vault '{vault_name}'...")
    vault = az_query([
        "az", "keyvault", "show",
        "--name", vault_name,
        "--query", "[id, properties.enableRbacAuthorization]",
        "-o", "tsv",
    ]).split()
    if not vault:
        print(f"Error: Key Vault '{vault_name}' not found, or you cannot read it.")
        return False
    vault_id = vault[0]
    uses_rbac = len(vault) > 1 and vault[1].lower() == "true"

    if uses_rbac:
        return assign_role(principal_id, "Key Vault Secrets User", vault_id,
                           "Key Vault Secrets User role")
    if not run_quiet(
        "Set Key Vault access policy",
        [
            "az", "keyvault", "set-policy",
            "--name", vault_name,
            "--object-id", principal_id,
            "--secret-permissions", "get", "list",
        ],
    ):
        return False
    print("Key Vault access policy (secrets: get, list): set")
    return True


def grant_acr_pull(principal_id: str, acr_name: str) -> bool:
    """Let the identity pull the API image from the registry."""
    acr_id = az_query([
        "az", "acr", "show", "--name", acr_name, "--query", "id", "-o", "tsv",
    ])
    if not acr_id:
        print(f"Error: could not read the id of registry '{acr_name}'.")
        return False
    return assign_role(principal_id, "AcrPull", acr_id, "AcrPull role on the registry")


def copy_prod_env(identity_client_id: str) -> None:
    """Copy prod.env into the Docker build context, where the Dockerfile picks it up.

    The build context is fooddata_api/, so the repo-root prod.env is not visible to
    COPY. Inside the image it becomes /app/.env, which config.py loads at startup.
    AZURE_CLIENT_ID is added so DefaultAzureCredential signs in as the user-assigned
    managed identity (it cannot pick one by itself when a host has several).
    """
    source = Path("prod.env")
    target = Path("fooddata_api") / "prod.env"
    shutil.copyfile(source, target)
    write_env_values(target, {"AZURE_CLIENT_ID": identity_client_id})
    print(f"Copied {source} -> {target} (baked into the image as /app/.env), "
          f"with AZURE_CLIENT_ID={identity_client_id}")


def write_env_values(path: Path, env_vars: dict[str, str]) -> None:
    """Set plain KEY=value lines in a dotenv file, keeping its other lines."""
    _merge_env_file(path, {k: f"{k}={v}\n" for k, v in env_vars.items()}, _bash_key)


def main() -> None:
    _preflight()
    key_vault_url = read_key_vault_url()
    user_object_id = require_az_login() + '_container'
    acr_name = _derived_names(user_object_id)

    print_banner(acr_name)

    if not create_resource_group():
        sys.exit(1)
    print()

    if not create_acr(acr_name):
        sys.exit(1)
    print()

    identity = create_managed_identity()
    if identity is None:
        sys.exit(1)
    if not grant_key_vault_access(identity["principalId"], key_vault_url):
        sys.exit(1)
    if not grant_acr_pull(identity["principalId"], acr_name):
        sys.exit(1)
    print()

    copy_prod_env(identity["clientId"])
    print()

    write_env_files({
        "RESOURCE_GROUP": rg,
        "ACR_NAME": acr_name,
        "LOCATION": location,
        "IDENTITY_ID": identity["id"],
        "IDENTITY_CLIENT_ID": identity["clientId"],
    })

    print("=====================================================================")
    print("  Deployment Complete!")
    print("=====================================================================")
    print()
    print("Environment variables have been saved to: .env and .env.ps1")
    print()
    print(f"  RESOURCE_GROUP={rg}")
    print(f"  ACR_NAME={acr_name}")
    print(f"  LOCATION={location}")
    print(f"  IDENTITY_ID={identity['id']}")
    print(f"  IDENTITY_CLIENT_ID={identity['clientId']}")
    print()
    print("Attach the identity to the host that runs the container, e.g.:")
    print("  az containerapp create ... --user-assigned $IDENTITY_ID "
          "--registry-identity $IDENTITY_ID")
    print()
    print("=====================================================================")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        sys.exit(130)
