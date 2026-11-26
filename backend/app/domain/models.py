"""Modelos de dominio para las dos entidades CRUD principales."""

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4
from pydantic import BaseModel, Field


ServiceModel = Literal["IaaS", "PaaS", "SaaS"]
CloudProviderName = Literal["AWS", "Azure", "GCP", "OCI"]
MultiCloudStrategy = Literal[
    "Single-Cloud",
    "Active-Active",
    "Active-Passive-DR",
    "Best-of-Breed",
    "Cloud-Bursting",
]
DeploymentEnv = Literal["dev", "qa", "staging", "prod"]
ComputeTarget = Literal[
    "AWS Fargate",
    "Amazon EC2",
    "AWS Lambda",
    "Multi-Cloud Container",
]
PipelineEngine = Literal["AWS CodePipeline", "GitHub Actions", "GitLab CI"]
DeploymentStatus = Literal["QUEUED", "BUILDING", "DEPLOYED", "FAILED", "ROLLED_BACK"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Entidad 1: CloudProject
# ---------------------------------------------------------------------------

class CloudProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, examples=["Ecommerce Core API"])
    description: str = Field(..., min_length=4, max_length=500, examples=["Microservicio desplegado en Fargate con estrategia Active-Active"])
    service_model: ServiceModel = Field(default="PaaS")
    cloud_provider: CloudProviderName = Field(default="AWS")
    multi_cloud_strategy: MultiCloudStrategy = Field(default="Active-Active")
    target_region: str = Field(default="us-east-1", min_length=2, max_length=40)
    vpc_cidr: str = Field(default="10.0.0.0/16", min_length=7, max_length=32)
    owner: str = Field(..., min_length=2, max_length=80, examples=["Daniel Avila"])


class CloudProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, min_length=4, max_length=500)
    service_model: ServiceModel | None = None
    cloud_provider: CloudProviderName | None = None
    multi_cloud_strategy: MultiCloudStrategy | None = None
    target_region: str | None = Field(default=None, min_length=2, max_length=40)
    vpc_cidr: str | None = Field(default=None, min_length=7, max_length=32)
    owner: str | None = Field(default=None, min_length=2, max_length=80)


class CloudProject(CloudProjectCreate):
    id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Entidad 2: DeploymentArtifact
# ---------------------------------------------------------------------------

class DeploymentArtifactCreate(BaseModel):
    project_id: str = Field(..., min_length=4)
    version: str = Field(..., min_length=1, max_length=40, examples=["1.0.0"])
    environment: DeploymentEnv = Field(default="prod")
    compute_target: ComputeTarget = Field(default="AWS Fargate")
    pipeline_engine: PipelineEngine = Field(default="AWS CodePipeline")
    manifest: dict[str, Any] = Field(
        default_factory=lambda: {
            "cpu": "512",
            "memory": "1024",
            "replicas": 2,
            "subnet_tier": "private",
            "healthcheck": "/api/health",
        }
    )
    notes: str = Field(default="Despliegue inicial automatizado", max_length=300)


class DeploymentArtifactUpdate(BaseModel):
    version: str | None = Field(default=None, min_length=1, max_length=40)
    environment: DeploymentEnv | None = None
    compute_target: ComputeTarget | None = None
    pipeline_engine: PipelineEngine | None = None
    status: DeploymentStatus | None = None
    manifest: dict[str, Any] | None = None
    notes: str | None = Field(default=None, max_length=300)


class DeploymentArtifact(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    project_id: str
    version: str
    environment: DeploymentEnv
    compute_target: ComputeTarget
    pipeline_engine: PipelineEngine
    s3_artifact_key: str
    status: DeploymentStatus = "QUEUED"
    notes: str = ""
    manifest: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class CloudEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    entity_id: str
    project_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=utc_now_iso)
