"""Runtime secret loading via Azure Key Vault with process-env fallback (no .env files)."""

import os

from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

DEFAULT_KEY_VAULT_URI = "https://kv-autobrief-sk84.vault.azure.net/"
DEEPINFRA_SECRET_NAME = "deepinfra-api-key"


def get_deepinfra_api_key(
    vault_uri: str | None = None,
    secret_name: str = DEEPINFRA_SECRET_NAME,
) -> str:
    """Resolve DeepInfra API key from process env first, then Azure Key Vault via RBAC."""
    env_key = os.environ.get("DEEPINFRA_API_KEY", "").strip()
    if env_key:
        return env_key

    resolved_vault = (vault_uri or os.environ.get("KEY_VAULT_URI") or DEFAULT_KEY_VAULT_URI).strip()
    credential = DefaultAzureCredential()
    client = SecretClient(vault_url=resolved_vault, credential=credential)
    secret = client.get_secret(secret_name)
    if not secret.value:
        raise ValueError(f"Secret '{secret_name}' in '{resolved_vault}' has an empty value.")
    return secret.value
