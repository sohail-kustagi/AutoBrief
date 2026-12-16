"""Pydantic v2 domain models for AutoBrief playbooks, extractions, and baseline diffs."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class TargetSite(BaseModel):
    """A target web portal and filter configuration for BAT navigation."""

    name: str
    url: str
    filters: dict[str, Any] = Field(default_factory=dict)
    secret_ref: str | None = None


class ExtractionSchema(BaseModel):
    """Expected structured fields to extract from the target site."""

    fields: list[str] = Field(default_factory=list)


class DeliveryConfig(BaseModel):
    """Downstream formatting and delivery options for a playbook run."""

    channel: str = "acs-email"
    include_visual_proof: bool = True
    diff_against_baseline: bool = True


class Playbook(BaseModel):
    """User-defined daily research or portal automation playbook."""

    id: str
    name: str
    description: str = ""
    schedule_cron: str
    approval_required: bool = False
    targets: list[TargetSite] = Field(min_length=1)
    extraction_schema: ExtractionSchema = Field(default_factory=ExtractionSchema)
    delivery: DeliveryConfig = Field(default_factory=DeliveryConfig)


class ExtractedItem(BaseModel):
    """A single source-backed item extracted by the Hosted Agent."""

    source_name: str
    source_url: str
    data: dict[str, Any] = Field(default_factory=dict)
    screenshot_blob_url: str | None = None


class ExtractionPayload(BaseModel):
    """Structured output produced by the Hosted Agent for validation and diffing."""

    playbook_id: str
    run_id: str
    executed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    items: list[ExtractedItem] = Field(default_factory=list)
    trace_id: str | None = None


class RunDiffSummary(BaseModel):
    """Deterministic diff comparing today's run against yesterday's Cosmos DB baseline."""

    playbook_id: str
    current_run_id: str
    baseline_run_id: str | None = None
    added_items: list[ExtractedItem] = Field(default_factory=list)
    changed_items: list[dict[str, Any]] = Field(default_factory=list)
    unchanged_count: int = 0


def load_playbook(path: Path) -> Playbook:
    """Load and validate a JSON playbook file from disk."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Playbook.model_validate(raw)
