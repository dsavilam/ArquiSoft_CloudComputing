"""Adaptador Multi-Cloud agnóstico (JSON/Filesystem) que demuestra portabilidad y DIP."""

from collections import deque
import json
from pathlib import Path
from typing import Any

from app.domain.models import CloudEvent, CloudProject, DeploymentArtifact
from app.domain.ports import (
    ArtifactStoragePort,
    CloudBackendBundle,
    DeploymentRepositoryPort,
    EventQueuePort,
    ProjectRepositoryPort,
)


class GenericProjectRepository(ProjectRepositoryPort):
    def __init__(self, store_file: Path) -> None:
        self._file = store_file
        self._data: dict[str, CloudProject] = {}
        self._load()

    def _load(self) -> None:
        if self._file.exists():
            raw = json.loads(self._file.read_text(encoding="utf-8"))
            self._data = {k: CloudProject(**v) for k, v in raw.items()}

    def _save(self) -> None:
        self._file.parent.mkdir(parents=True, exist_ok=True)
        self._file.write_text(
            json.dumps({k: v.model_dump() for k, v in self._data.items()}, indent=2),
            encoding="utf-8",
        )

    def create(self, project: CloudProject) -> CloudProject:
        self._data[project.id] = project
        self._save()
        return project

    def get_by_id(self, project_id: str) -> CloudProject | None:
        return self._data.get(project_id)

    def list_all(self) -> list[CloudProject]:
        return sorted(self._data.values(), key=lambda p: p.created_at, reverse=True)

    def update(self, project: CloudProject) -> CloudProject:
        self._data[project.id] = project
        self._save()
        return project

    def delete(self, project_id: str) -> bool:
        if project_id not in self._data:
            return False
        del self._data[project_id]
        self._save()
        return True


class GenericDeploymentRepository(DeploymentRepositoryPort):
    def __init__(self, store_file: Path) -> None:
        self._file = store_file
        self._data: dict[str, DeploymentArtifact] = {}
        self._load()

    def _load(self) -> None:
        if self._file.exists():
            raw = json.loads(self._file.read_text(encoding="utf-8"))
            self._data = {k: DeploymentArtifact(**v) for k, v in raw.items()}

    def _save(self) -> None:
        self._file.parent.mkdir(parents=True, exist_ok=True)
        self._file.write_text(
            json.dumps({k: v.model_dump() for k, v in self._data.items()}, indent=2),
            encoding="utf-8",
        )

    def create(self, deployment: DeploymentArtifact) -> DeploymentArtifact:
        self._data[deployment.id] = deployment
        self._save()
        return deployment

    def get_by_id(self, deployment_id: str) -> DeploymentArtifact | None:
        return self._data.get(deployment_id)

    def list_all(self, project_id: str | None = None) -> list[DeploymentArtifact]:
        items = list(self._data.values())
        if project_id:
            items = [d for d in items if d.project_id == project_id]
        return sorted(items, key=lambda d: d.created_at, reverse=True)

    def update(self, deployment: DeploymentArtifact) -> DeploymentArtifact:
        self._data[deployment.id] = deployment
        self._save()
        return deployment

    def delete(self, deployment_id: str) -> bool:
        if deployment_id not in self._data:
            return False
        del self._data[deployment_id]
        self._save()
        return True


class GenericArtifactStorage(ArtifactStoragePort):
    def __init__(self, base_dir: Path) -> None:
        self._base = base_dir
        self._base.mkdir(parents=True, exist_ok=True)

    def put_json_artifact(self, key: str, data: dict[str, Any]) -> str:
        target = self._base / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return f"generic-blob://{key}"

    def get_json_artifact(self, key: str) -> dict[str, Any] | None:
        target = self._base / key
        if not target.exists():
            return None
        return json.loads(target.read_text(encoding="utf-8"))

    def delete_artifact(self, key: str) -> None:
        target = self._base / key
        if target.exists():
            target.unlink()

    def list_artifact_keys(self) -> list[str]:
        return [
            str(p.relative_to(self._base)).replace("\\", "/")
            for p in self._base.rglob("*.json")
        ]


class GenericEventQueue(EventQueuePort):
    def __init__(self) -> None:
        self._events: deque[dict[str, Any]] = deque(maxlen=50)

    def publish(self, event: CloudEvent) -> str:
        rec = event.model_dump()
        rec["queue_provider"] = "generic-local"
        self._events.appendleft(rec)
        return event.event_id

    def peek_recent_events(self) -> list[dict[str, Any]]:
        return list(self._events)

    def get_queue_stats(self) -> dict[str, Any]:
        return {
            "queue_name": "generic-in-memory-queue",
            "messages_available": 0,
            "messages_in_flight": 0,
            "recent_published_count": len(self._events),
        }


class GenericLocalCloudBundle(CloudBackendBundle):
    """Bundle alternativo agnóstico para evidenciar portabilidad Multi-Cloud sin vendor lock-in."""

    provider_name = "generic-local"

    def __init__(self, storage_dir: str) -> None:
        base = Path(storage_dir)
        self.projects = GenericProjectRepository(base / "projects.json")
        self.deployments = GenericDeploymentRepository(base / "deployments.json")
        self.storage = GenericArtifactStorage(base / "artifacts")
        self.queue = GenericEventQueue()

    def initialize(self) -> None:
        pass

    def health_details(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "mode": "Cloud-Agnostic Local Adapter (Multi-Cloud Portability Demo)",
            "services": {
                "database": "Local JSON Repository",
                "object_storage": "Local Filesystem Blobs",
                "messaging": "In-Memory Queue",
            },
            "artifacts_count": len(self.storage.list_artifact_keys()),
            "queue": self.queue.get_queue_stats(),
        }
