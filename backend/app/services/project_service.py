"""Servicio de aplicación para el CRUD de CloudProject (Entidad 1)."""

from app.domain.models import (
    CloudEvent,
    CloudProject,
    CloudProjectCreate,
    CloudProjectUpdate,
    utc_now_iso,
)
from app.domain.ports import EventQueuePort, ProjectRepositoryPort


class ProjectService:
    """Orquesta reglas de negocio y publicación de eventos para CloudProject."""

    def __init__(self, repo: ProjectRepositoryPort, queue: EventQueuePort) -> None:
        self._repo = repo
        self._queue = queue

    def create_project(self, payload: CloudProjectCreate) -> CloudProject:
        project = CloudProject(**payload.model_dump())
        created = self._repo.create(project)
        self._queue.publish(
            CloudEvent(
                event_type="PROJECT_CREATED",
                entity_id=created.id,
                project_id=created.id,
                payload={
                    "name": created.name,
                    "service_model": created.service_model,
                    "cloud_provider": created.cloud_provider,
                    "multi_cloud_strategy": created.multi_cloud_strategy,
                },
            )
        )
        return created

    def list_projects(self) -> list[CloudProject]:
        return self._repo.list_all()

    def get_project(self, project_id: str) -> CloudProject | None:
        return self._repo.get_by_id(project_id)

    def update_project(
        self, project_id: str, payload: CloudProjectUpdate
    ) -> CloudProject | None:
        existing = self._repo.get_by_id(project_id)
        if not existing:
            return None
        updates = payload.model_dump(exclude_none=True)
        updated = existing.model_copy(update={**updates, "updated_at": utc_now_iso()})
        saved = self._repo.update(updated)
        self._queue.publish(
            CloudEvent(
                event_type="PROJECT_UPDATED",
                entity_id=saved.id,
                project_id=saved.id,
                payload={"updated_fields": list(updates.keys())},
            )
        )
        return saved

    def delete_project(self, project_id: str) -> bool:
        deleted = self._repo.delete(project_id)
        if deleted:
            self._queue.publish(
                CloudEvent(
                    event_type="PROJECT_DELETED",
                    entity_id=project_id,
                    project_id=project_id,
                    payload={},
                )
            )
        return deleted
