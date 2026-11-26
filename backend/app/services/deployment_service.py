"""Servicio de aplicación para el CRUD de DeploymentArtifact (Entidad 2) + S3 + SQS."""

from typing import Any
from uuid import uuid4

from app.domain.models import (
    CloudEvent,
    DeploymentArtifact,
    DeploymentArtifactCreate,
    DeploymentArtifactUpdate,
    utc_now_iso,
)
from app.domain.ports import (
    ArtifactStoragePort,
    DeploymentRepositoryPort,
    EventQueuePort,
    ProjectRepositoryPort,
)


class ProjectNotFoundError(ValueError):
    """Se lanza cuando se intenta desplegar un artefacto para un proyecto inexistente."""


class DeploymentService:
    """Orquesta CRUD de despliegues, almacenamiento de manifiestos en S3 y cola SQS."""

    def __init__(
        self,
        deployments_repo: DeploymentRepositoryPort,
        projects_repo: ProjectRepositoryPort,
        storage: ArtifactStoragePort,
        queue: EventQueuePort,
    ) -> None:
        self._repo = deployments_repo
        self._projects = projects_repo
        self._storage = storage
        self._queue = queue

    def create_deployment(
        self, payload: DeploymentArtifactCreate
    ) -> DeploymentArtifact:
        project = self._projects.get_by_id(payload.project_id)
        if not project:
            raise ProjectNotFoundError(f"CloudProject '{payload.project_id}' no existe.")

        deployment_id = str(uuid4())
        s3_key = f"deployments/{payload.project_id}/{deployment_id}/manifest.json"

        enriched_manifest = {
            **payload.manifest,
            "project_name": project.name,
            "service_model": project.service_model,
            "cloud_provider": project.cloud_provider,
            "multi_cloud_strategy": project.multi_cloud_strategy,
            "version": payload.version,
            "environment": payload.environment,
            "compute_target": payload.compute_target,
            "pipeline_engine": payload.pipeline_engine,
        }

        # 1. Almacena manifiesto en Amazon S3 (o adaptador genérico Multi-Cloud)
        self._storage.put_json_artifact(s3_key, enriched_manifest)

        # 2. Persiste entidad en Amazon DynamoDB
        deployment = DeploymentArtifact(
            id=deployment_id,
            project_id=payload.project_id,
            version=payload.version,
            environment=payload.environment,
            compute_target=payload.compute_target,
            pipeline_engine=payload.pipeline_engine,
            s3_artifact_key=s3_key,
            status="QUEUED",
            notes=payload.notes,
            manifest=enriched_manifest,
        )
        created = self._repo.create(deployment)

        # 3. Publica evento en Amazon SQS para que el Worker ejecute el despliegue
        self._queue.publish(
            CloudEvent(
                event_type="DEPLOYMENT_QUEUED",
                entity_id=created.id,
                project_id=created.project_id,
                payload={
                    "deployment_id": created.id,
                    "version": created.version,
                    "environment": created.environment,
                    "compute_target": created.compute_target,
                    "pipeline_engine": created.pipeline_engine,
                    "s3_artifact_key": created.s3_artifact_key,
                },
            )
        )
        return created

    def list_deployments(
        self, project_id: str | None = None
    ) -> list[DeploymentArtifact]:
        return self._repo.list_all(project_id=project_id)

    def get_deployment(self, deployment_id: str) -> DeploymentArtifact | None:
        return self._repo.get_by_id(deployment_id)

    def get_manifest_from_storage(self, deployment_id: str) -> dict[str, Any] | None:
        dep = self._repo.get_by_id(deployment_id)
        if not dep:
            return None
        return self._storage.get_json_artifact(dep.s3_artifact_key)

    def update_deployment(
        self, deployment_id: str, payload: DeploymentArtifactUpdate
    ) -> DeploymentArtifact | None:
        existing = self._repo.get_by_id(deployment_id)
        if not existing:
            return None

        updates = payload.model_dump(exclude_none=True)
        if "manifest" in updates:
            self._storage.put_json_artifact(existing.s3_artifact_key, updates["manifest"])

        updated = existing.model_copy(update={**updates, "updated_at": utc_now_iso()})
        saved = self._repo.update(updated)

        self._queue.publish(
            CloudEvent(
                event_type="DEPLOYMENT_UPDATED",
                entity_id=saved.id,
                project_id=saved.project_id,
                payload={
                    "status": saved.status,
                    "updated_fields": list(updates.keys()),
                },
            )
        )
        return saved

    def delete_deployment(self, deployment_id: str) -> bool:
        existing = self._repo.get_by_id(deployment_id)
        if not existing:
            return False
        self._storage.delete_artifact(existing.s3_artifact_key)
        deleted = self._repo.delete(deployment_id)
        if deleted:
            self._queue.publish(
                CloudEvent(
                    event_type="DEPLOYMENT_DELETED",
                    entity_id=deployment_id,
                    project_id=existing.project_id,
                    payload={"s3_artifact_key": existing.s3_artifact_key},
                )
            )
        return deleted
