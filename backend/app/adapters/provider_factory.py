"""Selector Strategy / Factory que instancia los adaptadores según CLOUD_PROVIDER."""

import time
import logging
from typing import Any

from app.config import settings
from app.domain.ports import CloudBackendBundle
from app.adapters.aws_client import create_aws_client
from app.adapters.aws_dynamodb_repo import (
    DynamoDBDeploymentRepository,
    DynamoDBProjectRepository,
)
from app.adapters.aws_s3_storage import S3ArtifactStorage
from app.adapters.aws_sqs_queue import SQSEventQueue
from app.adapters.generic_local_adapter import GenericLocalCloudBundle

logger = logging.getLogger("clouddeploy.factory")


class AWSEmulatorBundle(CloudBackendBundle):
    """Bundle oficial conectado al AWS Emulator (DynamoDB + S3 + SQS)."""

    provider_name = "aws-emulator"

    def __init__(self) -> None:
        self._ddb_client = create_aws_client("dynamodb")
        self._s3_client = create_aws_client("s3")
        self._sqs_client = create_aws_client("sqs")

        self.projects = DynamoDBProjectRepository(
            self._ddb_client, settings.dynamodb_projects_table
        )
        self.deployments = DynamoDBDeploymentRepository(
            self._ddb_client, settings.dynamodb_deployments_table
        )
        self.storage = S3ArtifactStorage(self._s3_client, settings.s3_artifacts_bucket)
        self.queue = SQSEventQueue(self._sqs_client, settings.sqs_events_queue)

    def initialize(self) -> None:
        """Reintenta la inicialización hasta que aws-emulator esté listo en el puerto 9297."""
        last_err: Exception | None = None
        for attempt in range(1, 21):
            try:
                self.projects.ensure_table()
                self.deployments.ensure_table()
                self.storage.ensure_bucket()
                self.queue.ensure_queue()
                logger.info("Recursos AWS Emulator inicializados correctamente (intento %s).", attempt)
                return
            except Exception as exc:
                last_err = exc
                logger.warning(
                    "Esperando a AWS Emulator (%s) intento %s/20: %s",
                    settings.aws_endpoint_url,
                    attempt,
                    exc,
                )
                time.sleep(1.5)
        raise RuntimeError(f"No se pudo conectar con AWS Emulator: {last_err}")

    def health_details(self) -> dict[str, Any]:
        tables = self._ddb_client.list_tables().get("TableNames", [])
        buckets = [b["Name"] for b in self._s3_client.list_buckets().get("Buckets", [])]
        return {
            "provider": self.provider_name,
            "endpoint_url": settings.aws_endpoint_url,
            "region": settings.aws_region,
            "services": {
                "dynamodb_tables": tables,
                "s3_buckets": buckets,
                "s3_artifacts_count": len(self.storage.list_artifact_keys()),
                "sqs": self.queue.get_queue_stats(),
            },
        }


def build_cloud_bundle(provider: str | None = None) -> CloudBackendBundle:
    selected = (provider or settings.cloud_provider).strip().lower()
    if selected == "generic-local":
        return GenericLocalCloudBundle(settings.generic_storage_dir)
    return AWSEmulatorBundle()
