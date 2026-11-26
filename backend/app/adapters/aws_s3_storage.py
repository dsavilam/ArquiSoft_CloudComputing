"""Adaptador de Object Storage sobre Amazon S3 (emulado con AWS Emulator)."""

import json
from typing import Any
from botocore.exceptions import ClientError

from app.domain.ports import ArtifactStoragePort


class S3ArtifactStorage(ArtifactStoragePort):
    """Almacena y recupera manifiestos de despliegue JSON en Amazon S3."""

    def __init__(self, s3_client, bucket_name: str) -> None:
        self._client = s3_client
        self._bucket = bucket_name

    def ensure_bucket(self) -> None:
        existing = [
            b["Name"] for b in self._client.list_buckets().get("Buckets", [])
        ]
        if self._bucket not in existing:
            self._client.create_bucket(Bucket=self._bucket)

    def put_json_artifact(self, key: str, data: dict[str, Any]) -> str:
        body = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
        self._client.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=body,
            ContentType="application/json",
        )
        return f"s3://{self._bucket}/{key}"

    def get_json_artifact(self, key: str) -> dict[str, Any] | None:
        try:
            resp = self._client.get_object(Bucket=self._bucket, Key=key)
            content = resp["Body"].read().decode("utf-8")
            return json.loads(content)
        except ClientError:
            return None

    def delete_artifact(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except ClientError:
            pass

    def list_artifact_keys(self) -> list[str]:
        try:
            resp = self._client.list_objects_v2(Bucket=self._bucket)
            return [obj["Key"] for obj in resp.get("Contents", [])]
        except ClientError:
            return []
