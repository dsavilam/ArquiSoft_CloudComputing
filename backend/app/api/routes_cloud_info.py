"""Endpoints de observabilidad Cloud, topología VPC simulada, eventos SQS y artefactos S3."""

import os
from fastapi import APIRouter, Request

from app.config import settings

router = APIRouter(prefix="/api", tags=["Cloud Telemetry & VPC Info"])


@router.get("/health")
def health(request: Request):
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "active_cloud_adapter": request.app.state.bundle.provider_name,
    }


@router.get("/cloud/status")
def cloud_status(request: Request):
    """Retorna el estado en tiempo real de AWS Emulator, S3, DynamoDB, SQS y la VPC simulada."""
    bundle = request.app.state.bundle
    return {
        "active_provider": bundle.provider_name,
        "multicloud_supported_adapters": ["aws-emulator", "generic-local"],
        "tls_ca_bundle_present": os.path.exists(settings.aws_ca_bundle),
        "vpc_topology": {
            "vpc_cidr": settings.vpc_cidr,
            "public_subnet": {
                "cidr": settings.public_subnet_cidr,
                "components": ["nginx-gateway (ALB + Dashboard SaaS :8080)"],
                "internet_access": "Internet Gateway (host port mapping)",
            },
            "private_subnet": {
                "cidr": settings.private_subnet_cidr,
                "internal_only": True,
                "components": [
                    "clouddeploy-api (FastAPI :8000)",
                    "pipeline-worker (Fargate/CodePipeline Simulator)",
                    "aws-emulator (Official AWS API Emulator :9297 HTTPS)",
                ],
                "internet_access": "Aislada (sin exposición directa al host)",
            },
        },
        "cloud_resources": bundle.health_details(),
        "s3_artifacts": bundle.storage.list_artifact_keys(),
    }


@router.get("/events")
def recent_events(request: Request):
    """Lista los eventos recientes publicados en la cola SQS / EventQueuePort."""
    return {
        "provider": request.app.state.bundle.provider_name,
        "stats": request.app.state.bundle.queue.get_queue_stats(),
        "events": request.app.state.bundle.queue.peek_recent_events(),
    }
