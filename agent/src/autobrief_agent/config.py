"""Runtime configuration loaded strictly from process environment variables."""

import os

from pydantic import BaseModel, Field


class AgentSettings(BaseModel):
    """Configuration for the AutoBrief Hosted Agent (no .env file loading)."""

    deepinfra_api_key: str | None = Field(default=None)
    deepinfra_base_url: str = Field(default="https://api.deepinfra.com/v1/openai")
    deepinfra_model: str = Field(default="meta-llama/Meta-Llama-3.1-70B-Instruct")
    foundry_toolbox_mcp_url: str | None = Field(default=None)
    cosmos_endpoint: str | None = Field(default=None)
    blob_account_url: str | None = Field(default=None)

    @classmethod
    def from_env(cls) -> "AgentSettings":
        """Build settings exclusively from current OS environment variables."""
        return cls(
            deepinfra_api_key=os.environ.get("DEEPINFRA_API_KEY") or None,
            deepinfra_base_url=os.environ.get(
                "DEEPINFRA_BASE_URL", "https://api.deepinfra.com/v1/openai"
            ),
            deepinfra_model=os.environ.get(
                "DEEPINFRA_MODEL", "meta-llama/Meta-Llama-3.1-70B-Instruct"
            ),
            foundry_toolbox_mcp_url=os.environ.get("FOUNDRY_TOOLBOX_MCP_URL") or None,
            cosmos_endpoint=os.environ.get("COSMOS_ENDPOINT") or None,
            blob_account_url=os.environ.get("BLOB_ACCOUNT_URL") or None,
        )
