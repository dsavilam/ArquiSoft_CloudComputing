"""Pipeline Worker: simula la ejecución asíncrona estilo AWS CodePipeline + AWS Fargate.

Consume mensajes de Amazon SQS (AWS Emulator), verifica el manifiesto almacenado
en Amazon S3 y actualiza el estado del despliegue en Amazon DynamoDB a DEPLOYED.
"""

import configparser
from datetime import datetime, timezone
import json
import logging
import os
import time
import urllib3
import boto3
from botocore.config import Config

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] pipeline-worker - %(message)s",
)
logger = logging.getLogger("pipeline-worker")

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
AWS_ENDPOINT_URL = os.getenv("AWS_ENDPOINT_URL", "https://aws-emulator:9297")
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "test")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "test")
EMULATOR_CREDS_FILE = os.getenv("AWS_EMULATOR_CREDENTIALS_FILE", "/certs/9297/emulator_credentials")
DEPLOYMENTS_TABLE = os.getenv("DYNAMODB_DEPLOYMENTS_TABLE", "DeploymentArtifacts")
ARTIFACTS_BUCKET = os.getenv("S3_ARTIFACTS_BUCKET", "clouddeploy-artifacts")
EVENTS_QUEUE = os.getenv("SQS_EVENTS_QUEUE", "clouddeploy-events")


def load_emulator_credentials() -> tuple[str, str]:
    for _ in range(30):
        if os.path.exists(EMULATOR_CREDS_FILE):
            parser = configparser.ConfigParser()
            parser.read(EMULATOR_CREDS_FILE, encoding="utf-8")
            if parser.has_section("default"):
                key_id = parser.get("default", "aws_access_key_id", fallback="").strip()
                secret = parser.get("default", "aws_secret_access_key", fallback="").strip()
                if key_id and secret:
                    return key_id, secret
        time.sleep(0.5)
    return AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY


def make_client(service_name: str, access_key: str, secret_key: str):
    cfg = (
        Config(signature_version="s3v4", s3={"addressing_style": "path"}, retries={"max_attempts": 3})
        if service_name == "s3"
        else Config(retries={"max_attempts": 3})
    )
    return boto3.client(
        service_name,
        region_name=AWS_REGION,
        endpoint_url=AWS_ENDPOINT_URL,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        verify=False,
        config=cfg,
    )


def wait_for_queue(sqs_client) -> str:
    while True:
        try:
            resp = sqs_client.create_queue(QueueName=EVENTS_QUEUE)
            url = resp["QueueUrl"]
            logger.info("Conectado a SQS en AWS Emulator: %s", url)
            return url
        except Exception as exc:
            logger.warning("Esperando cola SQS en %s (%s)...", AWS_ENDPOINT_URL, exc)
            time.sleep(2)


def update_deployment_status(ddb_client, deployment_id: str, new_status: str, note: str) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    resp = ddb_client.get_item(
        TableName=DEPLOYMENTS_TABLE,
        Key={"id": {"S": deployment_id}},
    )
    item = resp.get("Item")
    if not item:
        logger.warning("Deployment %s no encontrado en DynamoDB.", deployment_id)
        return
    item["status"] = {"S": new_status}
    item["notes"] = {"S": note}
    item["updated_at"] = {"S": now_iso}
    ddb_client.put_item(TableName=DEPLOYMENTS_TABLE, Item=item)


def process_message(ddb_client, s3_client, body: dict) -> None:
    if body.get("event_type") != "DEPLOYMENT_QUEUED":
        return

    payload = body.get("payload", {})
    dep_id = payload.get("deployment_id") or body.get("entity_id")
    s3_key = payload.get("s3_artifact_key")
    compute_target = payload.get("compute_target", "AWS Fargate")
    pipeline_engine = payload.get("pipeline_engine", "AWS CodePipeline")

    if not dep_id or not s3_key:
        return

    logger.info("[Stage 1 - Build] Procesando despliegue %s vía %s", dep_id, pipeline_engine)
    update_deployment_status(
        ddb_client,
        dep_id,
        "BUILDING",
        f"Ejecutando etapa Build & Verify en {pipeline_engine}...",
    )
    time.sleep(1.0)

    try:
        obj = s3_client.get_object(Bucket=ARTIFACTS_BUCKET, Key=s3_key)
        manifest = json.loads(obj["Body"].read().decode("utf-8"))
        replicas = manifest.get("replicas", 2)
        logger.info(
            "[Stage 2 - Deploy] Manifiesto verificado en S3 (%s). Desplegando %s réplicas en %s.",
            s3_key,
            replicas,
            compute_target,
        )
        time.sleep(0.8)
        update_deployment_status(
            ddb_client,
            dep_id,
            "DEPLOYED",
            f"Desplegado exitosamente en {compute_target} ({replicas} réplicas) vía {pipeline_engine}.",
        )
        logger.info("[Done] Despliegue %s marcado como DEPLOYED.", dep_id)
    except Exception as exc:
        logger.error("Error procesando despliegue %s: %s", dep_id, exc)
        update_deployment_status(
            ddb_client,
            dep_id,
            "FAILED",
            f"Error al verificar artefacto S3: {exc}",
        )


def main() -> None:
    access_key, secret_key = load_emulator_credentials()
    ddb = make_client("dynamodb", access_key, secret_key)
    s3 = make_client("s3", access_key, secret_key)
    sqs = make_client("sqs", access_key, secret_key)
    queue_url = wait_for_queue(sqs)

    logger.info("Pipeline Worker iniciado. Escuchando eventos SQS...")
    while True:
        try:
            resp = sqs.receive_message(
                QueueUrl=queue_url,
                MaxNumberOfMessages=5,
                WaitTimeSeconds=2,
            )
            messages = resp.get("Messages", [])
            for msg in messages:
                try:
                    body = json.loads(msg["Body"])
                    process_message(ddb, s3, body)
                finally:
                    sqs.delete_message(
                        QueueUrl=queue_url,
                        ReceiptHandle=msg["ReceiptHandle"],
                    )
        except Exception as exc:
            logger.warning("Error consultando SQS: %s", exc)
            time.sleep(2)


if __name__ == "__main__":
    main()
