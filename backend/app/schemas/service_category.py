"""Pydantic v2 request and response schemas for ``service_categories``.

Implements Section 3.4 of ``docs/BACKEND_STEP_3_MONGODB_SCHEMA_DESIGN.md`` and
enforces canonical taxonomy and Model 1 / Model 3 / Model 4 alignment rules
defined in ``docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .service_request import (
    CUSTOMER_TO_HELPER_KEY_TO_LABEL,
    PROVIDER_TO_HELPER_KEY_TO_LABEL,
    WorkflowType,
)
from .user import PyObjectIdStr
from .worker_common import (
    HELPER_SKILL_KEY_TO_LABEL,
    SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL,
    deduplicate_preserving_order,
    normalize_required_text,
)

ServiceCategoryWorkerType = Literal["service_provider", "helper"]

CanonicalServiceCategoryKey = Literal[
    "electrician",
    "plumber",
    "carpenter",
    "painter",
    "ac_technician",
    "cleaning_service",
    "cleaning_assistance",
    "loading_and_unloading",
    "general_labour",
    "furniture_moving",
    "gardening",
    "construction_assistance",
    "painting_assistance",
    "electrical_assistance",
    "plumbing_assistance",
    "event_setup",
    "packing_assistance",
]

ServiceCategoryDisplayName = Literal[
    "Electrician",
    "Plumber",
    "Carpenter",
    "Painter",
    "AC Technician",
    "Cleaning Service",
    "Cleaning Assistance",
    "Loading and Unloading",
    "General Labour",
    "Furniture Moving",
    "Gardening",
    "Construction Assistance",
    "Painting Assistance",
    "Electrical Assistance",
    "Plumbing Assistance",
    "Event Setup",
    "Packing Assistance",
]

# Excludes "Out-of-Scope" (non-catalog rule gate) and keeps "Cleaning" (never "Cleaning Service")
Model1ServiceCategoryLabel = Literal[
    "Electrician",
    "Plumber",
    "Carpenter",
    "Painter",
    "AC Technician",
    "Cleaning",
    "Helper",
]

# Exact 9 helper skills present in Model 3 TASK_SKILLS (excludes Event Setup, Packing Assistance, and trades)
Model3TaskSkill = Literal[
    "Cleaning Assistance",
    "Loading and Unloading",
    "General Labour",
    "Furniture Moving",
    "Gardening",
    "Construction Assistance",
    "Painting Assistance",
    "Electrical Assistance",
    "Plumbing Assistance",
]

# Exact 15 categories accepted by Model 4 (excludes Electrical Assistance, Plumbing Assistance, Cleaning, Helper)
Model4CategoryLabel = Literal[
    "Electrician",
    "Plumber",
    "Carpenter",
    "Painter",
    "AC Technician",
    "Cleaning Service",
    "Cleaning Assistance",
    "Loading and Unloading",
    "General Labour",
    "Furniture Moving",
    "Gardening",
    "Construction Assistance",
    "Painting Assistance",
    "Event Setup",
    "Packing Assistance",
]

_CANONICAL_KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,99}$")
_MODEL3_UNSUPPORTED_HELPER_KEYS: frozenset[str] = frozenset(
    {"event_setup", "packing_assistance"}
)
_MODEL4_UNSUPPORTED_HELPER_KEYS: frozenset[str] = frozenset(
    {"electrical_assistance", "plumbing_assistance"}
)
_HELPER_WORKFLOWS: frozenset[str] = frozenset({"customer_to_helper", "provider_to_helper"})

# Exact Model 4 WORKFLOW_CATEGORIES compatibility (label -> valid Model 4 workflows)
MODEL4_CATEGORY_WORKFLOWS: dict[str, tuple[WorkflowType, ...]] = {
    **{label: ("customer_to_provider",) for label in SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL.values()},
    **{
        label: tuple(
            wf
            for wf, key_map in (
                ("customer_to_helper", CUSTOMER_TO_HELPER_KEY_TO_LABEL),
                ("provider_to_helper", PROVIDER_TO_HELPER_KEY_TO_LABEL),
            )
            if key in key_map
        )
        for key, label in HELPER_SKILL_KEY_TO_LABEL.items()
        if key not in _MODEL4_UNSUPPORTED_HELPER_KEYS
    },
}


@dataclass(frozen=True)
class CanonicalCategorySpec:
    """Authoritative per-category rules derived from Phase B Step 2 & Step 3 design."""

    canonical_key: str
    display_name: str
    worker_type: ServiceCategoryWorkerType
    supported_workflows: tuple[WorkflowType, ...]
    allowed_model1_labels: frozenset[str | None]
    model3_task_skill: str | None
    model4_category: str | None
    model4_supported_workflows: tuple[WorkflowType, ...]


def _build_canonical_category_specs() -> dict[str, CanonicalCategorySpec]:
    specs: dict[str, CanonicalCategorySpec] = {}
    for key, label in SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL.items():
        m1_label = "Cleaning" if key == "cleaning_service" else label
        specs[key] = CanonicalCategorySpec(
            canonical_key=key,
            display_name=label,
            worker_type="service_provider",
            supported_workflows=("customer_to_provider",),
            allowed_model1_labels=frozenset({None, m1_label}),
            model3_task_skill=None,
            model4_category=label,
            model4_supported_workflows=("customer_to_provider",),
        )

    for key, label in HELPER_SKILL_KEY_TO_LABEL.items():
        workflows = tuple(
            wf
            for wf, key_map in (
                ("customer_to_helper", CUSTOMER_TO_HELPER_KEY_TO_LABEL),
                ("provider_to_helper", PROVIDER_TO_HELPER_KEY_TO_LABEL),
            )
            if key in key_map
        )
        m1_allowed: frozenset[str | None] = (
            frozenset({None, "Helper"})
            if "customer_to_helper" in workflows
            else frozenset({None})
        )
        m3_skill = None if key in _MODEL3_UNSUPPORTED_HELPER_KEYS else label
        m4_workflows = MODEL4_CATEGORY_WORKFLOWS.get(label, ())
        m4_cat = label if m4_workflows else None
        specs[key] = CanonicalCategorySpec(
            canonical_key=key,
            display_name=label,
            worker_type="helper",
            supported_workflows=workflows,
            allowed_model1_labels=m1_allowed,
            model3_task_skill=m3_skill,
            model4_category=m4_cat,
            model4_supported_workflows=m4_workflows,
        )
    return specs


CANONICAL_CATEGORY_SPECS: dict[str, CanonicalCategorySpec] = _build_canonical_category_specs()
CANONICAL_LABEL_TO_SPEC: dict[str, CanonicalCategorySpec] = {
    spec.display_name: spec for spec in CANONICAL_CATEGORY_SPECS.values()
}


def _normalize_canonical_key(value: object) -> str:
    """Validate lowercase snake_case slug against approved canonical keys."""
    if not isinstance(value, str):
        raise ValueError("canonical_key must be a string.")
    cleaned = value.strip()
    if not _CANONICAL_KEY_PATTERN.fullmatch(cleaned):
        raise ValueError(
            "canonical_key must be a lowercase snake_case slug matching ^[a-z][a-z0-9_]{1,99}$."
        )
    if cleaned not in CANONICAL_CATEGORY_SPECS:
        raise ValueError(f"Unsupported canonical_key '{cleaned}'.")
    return cleaned


def _dedupe_workflows_preserving_order(
    workflows: list[WorkflowType],
    *,
    require_non_empty: bool,
    field_name: str,
) -> list[WorkflowType]:
    """Deduplicate workflows and block mixing skilled-provider and helper workflow types."""
    deduped: list[WorkflowType] = deduplicate_preserving_order(list(workflows))  # type: ignore[assignment]
    if require_non_empty and not deduped:
        raise ValueError(f"{field_name} must contain at least one workflow.")
    has_provider_wf = "customer_to_provider" in deduped
    has_helper_wf = any(wf in _HELPER_WORKFLOWS for wf in deduped)
    if has_provider_wf and has_helper_wf:
        raise ValueError(
            f"{field_name} cannot mix 'customer_to_provider' with helper workflows."
        )
    return deduped


def _validate_against_spec(
    spec: CanonicalCategorySpec,
    *,
    display_name: str | None = None,
    worker_type: ServiceCategoryWorkerType | None = None,
    supported_workflows: list[WorkflowType] | None = None,
    model1_label: str | None = None,
    model3_task_skill: str | None = None,
    model4_category: str | None = None,
    model4_supported_workflows: list[WorkflowType] | None = None,
    require_m4_pairing: bool,
) -> None:
    """Enforce Phase B Step 2 taxonomy and Step 3 Section 3.4 invariants for one category."""
    if display_name is not None and display_name != spec.display_name:
        raise ValueError(
            f"display_name '{display_name}' does not match canonical label '{spec.display_name}' for '{spec.canonical_key}'."
        )
    if worker_type is not None and worker_type != spec.worker_type:
        raise ValueError(
            f"canonical_key '{spec.canonical_key}' requires worker_type '{spec.worker_type}', got '{worker_type}'."
        )
    if supported_workflows is not None:
        for wf in supported_workflows:
            if wf not in spec.supported_workflows:
                raise ValueError(
                    f"Workflow '{wf}' is not valid for canonical category '{spec.canonical_key}'."
                )

    if model1_label is not None and model1_label not in spec.allowed_model1_labels:
        raise ValueError(
            f"model1_label '{model1_label}' is not valid for canonical category '{spec.canonical_key}'."
        )
    if (
        spec.worker_type == "helper"
        and supported_workflows is not None
        and "customer_to_helper" not in supported_workflows
        and model1_label is not None
    ):
        raise ValueError(
            "model1_label must be null for helper categories limited to provider_to_helper."
        )

    if model3_task_skill is not None:
        if spec.model3_task_skill is None or model3_task_skill != spec.model3_task_skill:
            raise ValueError(
                f"model3_task_skill '{model3_task_skill}' is not supported for canonical category '{spec.canonical_key}'."
            )

    if model4_category is not None:
        if spec.model4_category is None or model4_category != spec.model4_category:
            raise ValueError(
                f"model4_category '{model4_category}' is not supported for canonical category '{spec.canonical_key}'."
            )

    if model4_supported_workflows is not None:
        for wf in model4_supported_workflows:
            if wf not in spec.model4_supported_workflows:
                raise ValueError(
                    f"Model 4 does not support workflow '{wf}' for canonical category '{spec.canonical_key}'."
                )
            if supported_workflows is not None and wf not in supported_workflows:
                raise ValueError(
                    f"model4_supported_workflows entry '{wf}' must also be included in supported_workflows."
                )

    if require_m4_pairing:
        has_m4_cat = model4_category is not None
        has_m4_wfs = bool(model4_supported_workflows)
        if has_m4_cat != has_m4_wfs:
            raise ValueError(
                "model4_category must be paired with non-empty model4_supported_workflows (or null with [] when unsupported)."
            )


class ServiceCategoryEscoReference(BaseModel):
    """Embedded ESCO v1.2.1 occupation and skill group metadata on ``service_categories``."""

    model_config = ConfigDict(extra="forbid")

    occupations: list[str] = Field(default_factory=list)
    skill_groups: list[str] = Field(default_factory=list)

    @field_validator("occupations")
    @classmethod
    def validate_occupations(cls, items: list[str]) -> list[str]:
        cleaned = [
            normalize_required_text(item, field_name="occupation", min_length=2, max_length=150)
            for item in items
        ]
        return deduplicate_preserving_order(cleaned)

    @field_validator("skill_groups")
    @classmethod
    def validate_skill_groups(cls, items: list[str]) -> list[str]:
        cleaned = [
            normalize_required_text(item, field_name="skill_group", min_length=1, max_length=50)
            for item in items
        ]
        return deduplicate_preserving_order(cleaned)

    @model_validator(mode="after")
    def require_non_empty_reference(self) -> "ServiceCategoryEscoReference":
        if not self.occupations and not self.skill_groups:
            raise ValueError(
                "esco_reference must include at least one occupation or skill_group when provided."
            )
        return self


class ServiceCategoryCreateRequest(BaseModel):
    """Client/admin creation payload for ``service_categories``.

    System-managed ``_id``, ``created_at``, and ``updated_at`` fields are excluded.
    """

    model_config = ConfigDict(extra="forbid")

    canonical_key: str
    display_name: ServiceCategoryDisplayName
    worker_type: ServiceCategoryWorkerType
    description: str
    supported_workflows: list[WorkflowType] = Field(..., min_length=1)
    model1_label: Model1ServiceCategoryLabel | None = None
    model3_task_skill: Model3TaskSkill | None = None
    model4_category: Model4CategoryLabel | None = None
    model4_supported_workflows: list[WorkflowType]
    esco_reference: ServiceCategoryEscoReference | None = None
    is_active: bool = True

    @field_validator("canonical_key", mode="before")
    @classmethod
    def validate_canonical_key(cls, value: object) -> str:
        return _normalize_canonical_key(value)

    @field_validator("display_name", mode="before")
    @classmethod
    def validate_display_name(cls, value: object) -> str:
        return normalize_required_text(value, field_name="display_name", min_length=2, max_length=100)

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return normalize_required_text(value, field_name="description", min_length=5, max_length=1500)

    @field_validator("supported_workflows")
    @classmethod
    def validate_supported_workflows(cls, workflows: list[WorkflowType]) -> list[WorkflowType]:
        return _dedupe_workflows_preserving_order(
            workflows, require_non_empty=True, field_name="supported_workflows"
        )

    @field_validator("model4_supported_workflows")
    @classmethod
    def validate_model4_workflows(cls, workflows: list[WorkflowType]) -> list[WorkflowType]:
        return _dedupe_workflows_preserving_order(
            workflows, require_non_empty=False, field_name="model4_supported_workflows"
        )

    @model_validator(mode="after")
    def validate_category_create(self) -> "ServiceCategoryCreateRequest":
        spec = CANONICAL_CATEGORY_SPECS[self.canonical_key]
        _validate_against_spec(
            spec,
            display_name=self.display_name,
            worker_type=self.worker_type,
            supported_workflows=self.supported_workflows,
            model1_label=self.model1_label,
            model3_task_skill=self.model3_task_skill,
            model4_category=self.model4_category,
            model4_supported_workflows=self.model4_supported_workflows,
            require_m4_pairing=True,
        )
        return self


class ServiceCategoryUpdateRequest(BaseModel):
    """Client/admin partial update payload for ``service_categories``.

    Immutable identity/partition fields (``canonical_key``, ``worker_type``) and
    system-managed audit fields (``_id``, ``created_at``, ``updated_at``) are excluded.
    """

    model_config = ConfigDict(extra="forbid")

    display_name: ServiceCategoryDisplayName | None = None
    description: str | None = None
    supported_workflows: list[WorkflowType] | None = None
    model1_label: Model1ServiceCategoryLabel | None = None
    model3_task_skill: Model3TaskSkill | None = None
    model4_category: Model4CategoryLabel | None = None
    model4_supported_workflows: list[WorkflowType] | None = None
    esco_reference: ServiceCategoryEscoReference | None = None
    is_active: bool | None = None

    @field_validator("display_name", mode="before")
    @classmethod
    def validate_display_name(cls, value: object) -> str | None:
        if value is None:
            return None
        return normalize_required_text(value, field_name="display_name", min_length=2, max_length=100)

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str | None:
        if value is None:
            return None
        return normalize_required_text(value, field_name="description", min_length=5, max_length=1500)

    @field_validator("supported_workflows")
    @classmethod
    def validate_supported_workflows(
        cls, workflows: list[WorkflowType] | None
    ) -> list[WorkflowType] | None:
        if workflows is None:
            return None
        return _dedupe_workflows_preserving_order(
            workflows, require_non_empty=True, field_name="supported_workflows"
        )

    @field_validator("model4_supported_workflows")
    @classmethod
    def validate_model4_workflows(
        cls, workflows: list[WorkflowType] | None
    ) -> list[WorkflowType] | None:
        if workflows is None:
            return None
        return _dedupe_workflows_preserving_order(
            workflows, require_non_empty=False, field_name="model4_supported_workflows"
        )

    @model_validator(mode="after")
    def validate_update_payload(self) -> "ServiceCategoryUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one updatable field must be provided.")

        non_nullable = {
            "display_name",
            "description",
            "supported_workflows",
            "model4_supported_workflows",
            "is_active",
        }
        for field_name in self.model_fields_set & non_nullable:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be set to null.")

        if (
            self.supported_workflows is not None
            and self.model4_supported_workflows is not None
            and any(wf not in self.supported_workflows for wf in self.model4_supported_workflows)
        ):
            raise ValueError(
                "All model4_supported_workflows entries must be present in supported_workflows."
            )

        if (
            "model4_category" in self.model_fields_set
            and "model4_supported_workflows" in self.model_fields_set
            and (self.model4_category is None) != (not self.model4_supported_workflows)
        ):
            raise ValueError(
                "model4_category must be paired with non-empty model4_supported_workflows (or null with [])."
            )

        if self.model4_category is not None and self.model4_supported_workflows is not None:
            allowed_m4_wfs = MODEL4_CATEGORY_WORKFLOWS.get(self.model4_category, ())
            for wf in self.model4_supported_workflows:
                if wf not in allowed_m4_wfs:
                    raise ValueError(
                        f"Model 4 does not support workflow '{wf}' for '{self.model4_category}'."
                    )

        if self.display_name is not None:
            spec = CANONICAL_LABEL_TO_SPEC[self.display_name]
            _validate_against_spec(
                spec,
                display_name=self.display_name,
                supported_workflows=self.supported_workflows,
                model1_label=self.model1_label,
                model3_task_skill=self.model3_task_skill,
                model4_category=self.model4_category,
                model4_supported_workflows=self.model4_supported_workflows,
                require_m4_pairing=(
                    "model4_category" in self.model_fields_set
                    and "model4_supported_workflows" in self.model_fields_set
                ),
            )
        return self


class ServiceCategoryResponse(BaseModel):
    """Full API/DB response schema for ``service_categories``."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    canonical_key: str
    display_name: ServiceCategoryDisplayName
    worker_type: ServiceCategoryWorkerType
    description: str
    supported_workflows: list[WorkflowType] = Field(..., min_length=1)
    model1_label: Model1ServiceCategoryLabel | None = None
    model3_task_skill: Model3TaskSkill | None = None
    model4_category: Model4CategoryLabel | None = None
    model4_supported_workflows: list[WorkflowType]
    esco_reference: ServiceCategoryEscoReference | None = None
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

    @field_validator("canonical_key", mode="before")
    @classmethod
    def validate_canonical_key(cls, value: object) -> str:
        return _normalize_canonical_key(value)

    @field_validator("display_name", mode="before")
    @classmethod
    def validate_display_name(cls, value: object) -> str:
        return normalize_required_text(value, field_name="display_name", min_length=2, max_length=100)

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return normalize_required_text(value, field_name="description", min_length=5, max_length=1500)

    @field_validator("supported_workflows")
    @classmethod
    def validate_supported_workflows(cls, workflows: list[WorkflowType]) -> list[WorkflowType]:
        return _dedupe_workflows_preserving_order(
            workflows, require_non_empty=True, field_name="supported_workflows"
        )

    @field_validator("model4_supported_workflows")
    @classmethod
    def validate_model4_workflows(cls, workflows: list[WorkflowType]) -> list[WorkflowType]:
        return _dedupe_workflows_preserving_order(
            workflows, require_non_empty=False, field_name="model4_supported_workflows"
        )

    @model_validator(mode="after")
    def validate_category_document(self) -> "ServiceCategoryResponse":
        spec = CANONICAL_CATEGORY_SPECS[self.canonical_key]
        _validate_against_spec(
            spec,
            display_name=self.display_name,
            worker_type=self.worker_type,
            supported_workflows=self.supported_workflows,
            model1_label=self.model1_label,
            model3_task_skill=self.model3_task_skill,
            model4_category=self.model4_category,
            model4_supported_workflows=self.model4_supported_workflows,
            require_m4_pairing=True,
        )
        return self


ServiceCategory = ServiceCategoryResponse
