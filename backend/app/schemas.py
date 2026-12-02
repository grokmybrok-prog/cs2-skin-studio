"""Pydantic request and response models. Extra fields are rejected."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")

PriorityName = Literal["low", "normal", "high", "urgent"]
AssetKind = Literal[
    "reference",
    "albedo",
    "normal",
    "roughness",
    "metalness",
    "orm",
    "mask",
    "preview",
    "workshop_source",
    "other",
]
EditorKind = Literal["3d", "texture", "material"]
DiagnosticsMode = Literal["sample", "fail_once", "sleep"]
TextureSlot = Literal["albedo", "normal", "roughness", "metalness", "orm", "mask"]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResourceRequest(APIModel):
    ram_mb: int = Field(128, ge=0, le=1_048_576)
    vram_mb: int = Field(0, ge=0, le=1_048_576)
    api_spend_usd: float = Field(0, ge=0, le=100_000)
    uses_gpu: bool = False


class ProjectCreate(APIModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=8000)
    weapon_label: str | None = Field(default=None, max_length=80)
    tags: list[str] = Field(default_factory=list, max_length=32)
    collection_id: str | None = None
    favorite: bool = False


class ProjectUpdate(APIModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=8000)
    weapon_label: str | None = Field(default=None, max_length=80)
    tags: list[str] | None = Field(default=None, max_length=32)
    collection_id: str | None = None
    clear_collection: bool = False
    favorite: bool | None = None
    status: str | None = None
    autosave: bool = True


class ActorNote(APIModel):
    actor: str = Field(min_length=1, max_length=120)
    note: str = Field(default="", max_length=4000)


class VerifyRequest(APIModel):
    actor: str = Field(min_length=1, max_length=120)
    note: str = Field(min_length=1, max_length=4000)
    evidence: str = Field(min_length=1, max_length=4000)


class PublishRequest(APIModel):
    actor: str = Field(min_length=1, max_length=120)
    note: str = Field(min_length=1, max_length=4000)
    destination: str = Field(min_length=1, max_length=200)


class ManualVersionRequest(APIModel):
    message: str = Field(min_length=1, max_length=400)


class ProjectRead(APIModel):
    id: str
    name: str
    description: str
    status: str
    status_label_ru: str
    previous_status: str | None
    archived: bool
    favorite: bool
    collection_id: str | None
    weapon_label: str | None
    tags: list[str]
    content_hash: str
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class ProjectGroup(APIModel):
    collection_id: str | None
    collection_name: str | None
    projects: list[ProjectRead]


class ProjectListResponse(APIModel):
    items: list[ProjectRead]
    total: int
    groups: list[ProjectGroup] | None = None


class ActionRead(APIModel):
    id: str
    project_id: str
    action: str
    actor: str
    note: str
    evidence: str
    created_at: datetime


class VersionRead(APIModel):
    id: str
    project_id: str
    number: int
    kind: str
    message: str
    created_at: datetime


class VersionDetail(VersionRead):
    snapshot: dict[str, Any]


class CollectionCreate(APIModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=4000)


class CollectionUpdate(APIModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)


class CollectionRead(APIModel):
    id: str
    name: str
    description: str
    project_count: int
    created_at: datetime
    updated_at: datetime


class ConceptCreate(APIModel):
    title: str = Field(min_length=1, max_length=200)
    prompt: str = Field(min_length=1, max_length=8000)
    style: str | None = Field(default=None, max_length=200)
    palette: list[str] = Field(default_factory=list, max_length=16)
    notes: str = Field(default="", max_length=8000)
    weapon_label: str | None = Field(default=None, max_length=80)
    title_en: str | None = Field(default=None, max_length=200)
    title_ru: str | None = Field(default=None, max_length=200)
    idea: str | None = Field(default=None, max_length=4000)
    negative_prompt: str | None = Field(default=None, max_length=4000)
    workshop_description_en: str | None = Field(default=None, max_length=4000)
    workshop_description_ru: str | None = Field(default=None, max_length=4000)
    recommendations: str | None = Field(default=None, max_length=4000)
    wear: str | None = Field(default=None, max_length=1000)
    reflection: str | None = Field(default=None, max_length=1000)
    placement: dict[str, str] = Field(default_factory=dict)
    element_prompts: list[str] = Field(default_factory=list, max_length=16)
    test_resource: bool = True
    attributes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("palette")
    @classmethod
    def _palette(cls, value: list[str]) -> list[str]:
        for color in value:
            if not _HEX.match(color):
                raise ValueError("palette colors must be #RRGGBB")
        return value


class ConceptUpdate(APIModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    prompt: str | None = Field(default=None, min_length=1, max_length=8000)
    style: str | None = Field(default=None, max_length=80)
    palette: list[str] | None = Field(default=None, max_length=16)
    notes: str | None = Field(default=None, max_length=8000)
    weapon_label: str | None = Field(default=None, max_length=80)
    test_resource: bool | None = None
    attributes: dict[str, str | int | float | bool] | None = None

    @field_validator("palette")
    @classmethod
    def _palette(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return value
        for color in value:
            if not _HEX.match(color):
                raise ValueError("palette colors must be #RRGGBB")
        return value


class ConceptRead(APIModel):
    id: str
    project_id: str
    title: str
    prompt: str
    style: str | None
    palette: list[str]
    notes: str
    weapon_label: str | None
    test_resource: bool
    attributes: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class AssetRead(APIModel):
    id: str
    project_id: str
    kind: str
    filename: str
    media_type: str
    size_bytes: int
    sha256: str
    label: str
    test_resource: bool
    meta: dict[str, Any]
    created_at: datetime


class AssetUpdate(APIModel):
    kind: AssetKind | None = None
    label: str | None = Field(default=None, max_length=500)
    test_resource: bool | None = None


class MaterialBody(APIModel):
    name: str = Field(min_length=1, max_length=200)
    shader: Literal["studio_pbr_stub"] = "studio_pbr_stub"
    parameters: dict[str, float | int | str] = Field(default_factory=dict)
    texture_slots: dict[TextureSlot, str] = Field(default_factory=dict)
    test_resource: bool = True


class MaterialUpdate(APIModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    parameters: dict[str, float | int | str] | None = None
    texture_slots: dict[TextureSlot, str] | None = None
    test_resource: bool | None = None


class MaterialRead(APIModel):
    id: str
    project_id: str
    name: str
    shader: str
    parameters: dict[str, Any]
    texture_slots: dict[str, str]
    test_resource: bool
    created_at: datetime
    updated_at: datetime


class CharmDocument(APIModel):
    name: str = Field(min_length=1, max_length=200)
    tint: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    geometry: Literal["test_token"] = "test_token"
    offset: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0], min_length=3, max_length=3)
    notes: str = Field(default="", max_length=4000)
    test_resource: bool = True


class CharmRead(APIModel):
    id: str
    project_id: str
    name: str
    document: dict[str, Any]
    test_resource: bool
    created_at: datetime
    updated_at: datetime


class StickerDocument(APIModel):
    name: str = Field(min_length=1, max_length=200)
    image_asset_id: str | None = None
    slot: int = Field(0, ge=0, le=4)
    wear: float = Field(0, ge=0, le=1)
    rotation: float = Field(0, ge=-180, le=180)
    notes: str = Field(default="", max_length=4000)
    test_resource: bool = True


class StickerRead(APIModel):
    id: str
    project_id: str
    name: str
    document: dict[str, Any]
    test_resource: bool
    created_at: datetime
    updated_at: datetime


class EditorDocumentBody(APIModel):
    document: dict[str, Any]


class EditorDocumentRead(APIModel):
    id: str
    project_id: str
    kind: str
    document: dict[str, Any]
    updated_at: datetime
    implementation: Literal["platform"] = "platform"


class JobRead(APIModel):
    id: str
    job_type: str
    priority: int
    priority_name: str
    status: str
    project_id: str | None
    pipeline_id: str | None
    step_index: int | None
    progress: float
    message: str
    error: str | None
    attempt: int
    max_attempts: int
    timeout_seconds: int
    ram_mb: int
    vram_mb: int
    api_spend_usd: float
    uses_gpu: bool
    payload: dict[str, Any]
    result: dict[str, Any] | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    updated_at: datetime


class JobListResponse(APIModel):
    items: list[JobRead]
    total: int


class JobControl(APIModel):
    project_id: str | None = None
    priority: PriorityName = "normal"
    timeout_seconds: int | None = Field(default=None, ge=1, le=86_400)
    resources: ResourceRequest = Field(default_factory=ResourceRequest)


class ConceptJobRequest(JobControl):
    project_id: str
    prompt: str = Field(min_length=1, max_length=8000)
    style: str | None = Field(default=None, max_length=80)
    palette: list[str] = Field(default_factory=list, max_length=16)
    weapon_label: str | None = Field(default=None, max_length=80)

    @field_validator("palette")
    @classmethod
    def _palette(cls, value: list[str]) -> list[str]:
        for color in value:
            if not _HEX.match(color):
                raise ValueError("palette colors must be #RRGGBB")
        return value


class ImageJobRequest(JobControl):
    project_id: str
    prompt: str = Field(min_length=1, max_length=8000)
    model: Literal["test-swatch"] = "test-swatch"


class TextureJobRequest(JobControl):
    project_id: str
    prompt: str = Field(default="test texture", min_length=1, max_length=8000)
    kind: Literal["albedo", "normal", "roughness", "orm"] = "albedo"


class MaterialJobRequest(JobControl):
    project_id: str
    name: str = Field(default="Test material", min_length=1, max_length=200)


class EditorJobRequest(JobControl):
    project_id: str
    document: dict[str, Any]


class CharmJobRequest(JobControl):
    project_id: str
    charm_id: str | None = None
    document: CharmDocument


class StickerJobRequest(JobControl):
    project_id: str
    sticker_id: str | None = None
    document: StickerDocument


class CollectionJobRequest(JobControl):
    collection_id: str


class RenderJobRequest(JobControl):
    project_id: str
    prompt: str = Field(default="test preview", min_length=1, max_length=8000)


class WorkshopJobRequest(JobControl):
    project_id: str


class SimilarityJobRequest(JobControl):
    project_id: str


class BlenderJobRequest(JobControl):
    project_id: str
    note: str = Field(default="", max_length=2000)


class DiagnosticsJobRequest(JobControl):
    mode: DiagnosticsMode = "sample"
    sleep_seconds: float = Field(0, ge=0, le=5)


class AutoStudioRequest(APIModel):
    project_id: str
    prompt: str = Field(min_length=1, max_length=8000)
    style: str | None = Field(default=None, max_length=80)
    palette: list[str] = Field(default_factory=list, max_length=16)
    weapon_label: str | None = Field(default=None, max_length=80)
    priority: PriorityName = "normal"
    use_test_resources: Literal[True]
    concept_count: int = Field(default=1, ge=1, le=32)
    categories: list[str] = Field(default_factory=list, max_length=40)
    budget_usd: float | None = Field(default=None, ge=0, le=100_000)

    @field_validator("palette")
    @classmethod
    def _palette(cls, value: list[str]) -> list[str]:
        for color in value:
            if not _HEX.match(color):
                raise ValueError("palette colors must be #RRGGBB")
        return value


class PipelineStepRead(APIModel):
    index: int
    job_type: str
    job_id: str | None
    status: str | None


class PipelineRead(APIModel):
    id: str
    project_id: str
    kind: str
    status: str
    current_step: int
    steps: list[PipelineStepRead]
    error: str | None
    created_at: datetime
    updated_at: datetime
    implementation: Literal["platform"] = "platform"
    uses_stub_workers: Literal[True] = True


class ApiKeyCreate(APIModel):
    provider: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")
    label: str = Field(min_length=1, max_length=120)
    secret: str = Field(min_length=8, max_length=4096)


class ApiKeyUpdate(APIModel):
    label: str | None = Field(default=None, min_length=1, max_length=120)
    secret: str | None = Field(default=None, min_length=8, max_length=4096)


class ApiKeyRead(APIModel):
    id: str
    provider: str
    label: str
    hint: str
    created_at: datetime
    updated_at: datetime


class LimitsRead(APIModel):
    max_concurrent_jobs: int
    max_concurrent_gpu_jobs: int
    max_ram_mb: int
    max_vram_mb: int
    max_api_spend_usd: float
    default_timeout_seconds: int
    max_upload_bytes: int
    max_zip_bytes: int


class SettingsRead(APIModel):
    version: str
    host: str
    port: int
    allow_lan: bool
    worker_enabled: bool
    cors_origins: list[str]
    limits: LimitsRead
    master_key_source: str
    vac_interaction: Literal[False] = False
    game_injection: Literal[False] = False


class SettingsUpdate(APIModel):
    limits: LimitsRead


class BackupRead(APIModel):
    id: str
    project_id: str | None
    size_bytes: int
    note: str
    created_at: datetime


class HealthRead(APIModel):
    status: Literal["ok"] = "ok"
    version: str
    bind_host: str
    lan_exposed: bool
    vac_interaction: Literal[False] = False
    game_injection: Literal[False] = False


class ModuleRead(APIModel):
    id: str
    title: str
    implementation: str
    crud: bool
    job_types: list[str]
    notes: str


class DiagnosticsRead(APIModel):
    status: Literal["ok", "degraded"]
    version: str
    database: Literal["ok"]
    storage: Literal["ok"]
    bind_host: str
    lan_exposed: bool
    queue: dict[str, int]
    limits: LimitsRead
    modules: list[ModuleRead]
    vac_interaction: Literal[False] = False
    game_injection: Literal[False] = False
    notes: list[str]
