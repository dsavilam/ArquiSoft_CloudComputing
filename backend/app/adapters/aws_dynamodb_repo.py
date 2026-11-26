"""Adaptadores de persistencia sobre Amazon DynamoDB (emulado con AWS Emulator)."""

import json
from typing import Any
from botocore.exceptions import ClientError

from app.domain.models import CloudProject, DeploymentArtifact
from app.domain.ports import DeploymentRepositoryPort, ProjectRepositoryPort


def _ensure_table(dynamodb_client, table_name: str) -> None:
    """Crea la tabla en DynamoDB si aún no existe (idempotente)."""
    existing = dynamodb_client.list_tables().get("TableNames", [])
    if table_name in existing:
        return
    dynamodb_client.create_table(
        TableName=table_name,
        KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )


class DynamoDBProjectRepository(ProjectRepositoryPort):
    """CRUD completo de CloudProject sobre Amazon DynamoDB."""

    def __init__(self, dynamodb_client, table_name: str) -> None:
        self._client = dynamodb_client
        self._table = table_name

    def ensure_table(self) -> None:
        _ensure_table(self._client, self._table)

    def _to_item(self, project: CloudProject) -> dict[str, Any]:
        return {
            "id": {"S": project.id},
            "name": {"S": project.name},
            "description": {"S": project.description},
            "service_model": {"S": project.service_model},
            "cloud_provider": {"S": project.cloud_provider},
            "multi_cloud_strategy": {"S": project.multi_cloud_strategy},
            "target_region": {"S": project.target_region},
            "vpc_cidr": {"S": project.vpc_cidr},
            "owner": {"S": project.owner},
            "created_at": {"S": project.created_at},
            "updated_at": {"S": project.updated_at},
        }

    def _from_item(self, item: dict[str, Any]) -> CloudProject:
        return CloudProject(
            id=item["id"]["S"],
            name=item["name"]["S"],
            description=item["description"]["S"],
            service_model=item["service_model"]["S"],
            cloud_provider=item["cloud_provider"]["S"],
            multi_cloud_strategy=item["multi_cloud_strategy"]["S"],
            target_region=item["target_region"]["S"],
            vpc_cidr=item["vpc_cidr"]["S"],
            owner=item["owner"]["S"],
            created_at=item["created_at"]["S"],
            updated_at=item["updated_at"]["S"],
        )

    def create(self, project: CloudProject) -> CloudProject:
        self._client.put_item(TableName=self._table, Item=self._to_item(project))
        return project

    def get_by_id(self, project_id: str) -> CloudProject | None:
        resp = self._client.get_item(
            TableName=self._table,
            Key={"id": {"S": project_id}},
        )
        item = resp.get("Item")
        return self._from_item(item) if item else None

    def list_all(self) -> list[CloudProject]:
        resp = self._client.scan(TableName=self._table)
        projects = [self._from_item(i) for i in resp.get("Items", [])]
        return sorted(projects, key=lambda p: p.created_at, reverse=True)

    def update(self, project: CloudProject) -> CloudProject:
        self._client.put_item(TableName=self._table, Item=self._to_item(project))
        return project

    def delete(self, project_id: str) -> bool:
        existing = self.get_by_id(project_id)
        if not existing:
            return False
        self._client.delete_item(
            TableName=self._table,
            Key={"id": {"S": project_id}},
        )
        return True


class DynamoDBDeploymentRepository(DeploymentRepositoryPort):
    """CRUD completo de DeploymentArtifact sobre Amazon DynamoDB."""

    def __init__(self, dynamodb_client, table_name: str) -> None:
        self._client = dynamodb_client
        self._table = table_name

    def ensure_table(self) -> None:
        _ensure_table(self._client, self._table)

    def _to_item(self, dep: DeploymentArtifact) -> dict[str, Any]:
        return {
            "id": {"S": dep.id},
            "project_id": {"S": dep.project_id},
            "version": {"S": dep.version},
            "environment": {"S": dep.environment},
            "compute_target": {"S": dep.compute_target},
            "pipeline_engine": {"S": dep.pipeline_engine},
            "s3_artifact_key": {"S": dep.s3_artifact_key},
            "status": {"S": dep.status},
            "notes": {"S": dep.notes},
            "manifest_json": {"S": json.dumps(dep.manifest)},
            "created_at": {"S": dep.created_at},
            "updated_at": {"S": dep.updated_at},
        }

    def _from_item(self, item: dict[str, Any]) -> DeploymentArtifact:
        manifest_raw = item.get("manifest_json", {}).get("S", "{}")
        return DeploymentArtifact(
            id=item["id"]["S"],
            project_id=item["project_id"]["S"],
            version=item["version"]["S"],
            environment=item["environment"]["S"],
            compute_target=item["compute_target"]["S"],
            pipeline_engine=item["pipeline_engine"]["S"],
            s3_artifact_key=item["s3_artifact_key"]["S"],
            status=item["status"]["S"],
            notes=item.get("notes", {}).get("S", ""),
            manifest=json.loads(manifest_raw),
            created_at=item["created_at"]["S"],
            updated_at=item["updated_at"]["S"],
        )

    def create(self, deployment: DeploymentArtifact) -> DeploymentArtifact:
        self._client.put_item(TableName=self._table, Item=self._to_item(deployment))
        return deployment

    def get_by_id(self, deployment_id: str) -> DeploymentArtifact | None:
        resp = self._client.get_item(
            TableName=self._table,
            Key={"id": {"S": deployment_id}},
        )
        item = resp.get("Item")
        return self._from_item(item) if item else None

    def list_all(self, project_id: str | None = None) -> list[DeploymentArtifact]:
        resp = self._client.scan(TableName=self._table)
        items = [self._from_item(i) for i in resp.get("Items", [])]
        if project_id:
            items = [d for d in items if d.project_id == project_id]
        return sorted(items, key=lambda d: d.created_at, reverse=True)

    def update(self, deployment: DeploymentArtifact) -> DeploymentArtifact:
        self._client.put_item(TableName=self._table, Item=self._to_item(deployment))
        return deployment

    def delete(self, deployment_id: str) -> bool:
        try:
            existing = self.get_by_id(deployment_id)
            if not existing:
                return False
            self._client.delete_item(
                TableName=self._table,
                Key={"id": {"S": deployment_id}},
            )
            return True
        except ClientError:
            return False
