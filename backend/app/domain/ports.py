"""Puertos (Interfaces) que materializan el Principio DIP (SOLID) y habilitan Multi-Cloud."""

from abc import ABC, abstractmethod
from typing import Any

from app.domain.models import CloudEvent, CloudProject, DeploymentArtifact


class ProjectRepositoryPort(ABC):
    """Contrato de persistencia para la entidad CloudProject."""

    @abstractmethod
    def create(self, project: CloudProject) -> CloudProject:
        ...

    @abstractmethod
    def get_by_id(self, project_id: str) -> CloudProject | None:
        ...

    @abstractmethod
    def list_all(self) -> list[CloudProject]:
        ...

    @abstractmethod
    def update(self, project: CloudProject) -> CloudProject:
        ...

    @abstractmethod
    def delete(self, project_id: str) -> bool:
        ...


class DeploymentRepositoryPort(ABC):
    """Contrato de persistencia para la entidad DeploymentArtifact."""

    @abstractmethod
    def create(self, deployment: DeploymentArtifact) -> DeploymentArtifact:
        ...

    @abstractmethod
    def get_by_id(self, deployment_id: str) -> DeploymentArtifact | None:
        ...

    @abstractmethod
    def list_all(self, project_id: str | None = None) -> list[DeploymentArtifact]:
        ...

    @abstractmethod
    def update(self, deployment: DeploymentArtifact) -> DeploymentArtifact:
        ...

    @abstractmethod
    def delete(self, deployment_id: str) -> bool:
        ...


class ArtifactStoragePort(ABC):
    """Contrato de Object Storage (Amazon S3 / Azure Blob / GCS / Local)."""

    @abstractmethod
    def put_json_artifact(self, key: str, data: dict[str, Any]) -> str:
        ...

    @abstractmethod
    def get_json_artifact(self, key: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    def delete_artifact(self, key: str) -> None:
        ...

    @abstractmethod
    def list_artifact_keys(self) -> list[str]:
        ...


class EventQueuePort(ABC):
    """Contrato de mensajería asíncrona (Amazon SQS / Azure Service Bus / PubSub)."""

    @abstractmethod
    def publish(self, event: CloudEvent) -> str:
        ...

    @abstractmethod
    def peek_recent_events(self) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def get_queue_stats(self) -> dict[str, Any]:
        ...


class CloudBackendBundle(ABC):
    """Agrupa todos los puertos provistos por un adaptador Cloud específico."""

    provider_name: str
    projects: ProjectRepositoryPort
    deployments: DeploymentRepositoryPort
    storage: ArtifactStoragePort
    queue: EventQueuePort

    @abstractmethod
    def initialize(self) -> None:
        ...

    @abstractmethod
    def health_details(self) -> dict[str, Any]:
        ...
