"""Pruebas automatizadas de integración para CRUD (2 entidades), S3, SQS y portabilidad Multi-Cloud."""

import os
import time
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.mark.parametrize(
    "provider",
    [
        pytest.param("generic-local", id="multicloud-generic-local"),
        pytest.param(
            "aws-emulator",
            id="official-aws-emulator",
            marks=pytest.mark.skipif(
                os.getenv("RUN_AWS_EMULATOR_TESTS", "true").lower() != "true",
                reason="AWS Emulator integration tests disabled",
            ),
        ),
    ],
)
def test_full_crud_and_cloud_workflow(provider: str):
    app = create_app(provider_override=provider)
    with TestClient(app) as client:
        # 1. Health & Cloud Status
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["active_cloud_adapter"] == provider

        # 2. CREATE CloudProject (Entidad 1)
        proj_resp = client.post(
            "/api/projects",
            json={
                "name": f"Pagos Multi-Cloud ({provider})",
                "description": "Plataforma de pagos contenerizada con estrategia Active-Active",
                "service_model": "PaaS",
                "cloud_provider": "AWS",
                "multi_cloud_strategy": "Active-Active",
                "target_region": "us-east-1",
                "vpc_cidr": "10.0.0.0/16",
                "owner": "Daniel Santiago Avila",
            },
        )
        assert proj_resp.status_code == 201
        project = proj_resp.json()
        project_id = project["id"]

        # 3. READ CloudProject (list + get)
        assert any(p["id"] == project_id for p in client.get("/api/projects").json())
        assert client.get(f"/api/projects/{project_id}").status_code == 200

        # 4. UPDATE CloudProject
        upd_proj = client.put(
            f"/api/projects/{project_id}",
            json={"service_model": "SaaS", "cloud_provider": "GCP"},
        )
        assert upd_proj.status_code == 200
        assert upd_proj.json()["service_model"] == "SaaS"
        assert upd_proj.json()["cloud_provider"] == "GCP"

        # 5. CREATE DeploymentArtifact (Entidad 2 -> DynamoDB + S3 + SQS)
        dep_resp = client.post(
            "/api/deployments",
            json={
                "project_id": project_id,
                "version": "1.2.0",
                "environment": "prod",
                "compute_target": "AWS Fargate",
                "pipeline_engine": "AWS CodePipeline",
                "manifest": {"cpu": "512", "memory": "1024", "replicas": 3},
                "notes": "Release de prueba automatizada",
            },
        )
        assert dep_resp.status_code == 201
        dep = dep_resp.json()
        dep_id = dep["id"]
        assert dep["status"] == "QUEUED"

        # 6. READ manifest directly from S3 / Storage Port
        manifest_resp = client.get(f"/api/deployments/{dep_id}/manifest")
        assert manifest_resp.status_code == 200
        assert manifest_resp.json()["manifest"]["version"] == "1.2.0"

        # 7. Si estamos contra AWS Emulator + Worker corriendo, verificar procesamiento asíncrono
        if provider == "aws-emulator" and os.getenv("EXPECT_WORKER", "false").lower() == "true":
            final_status = "QUEUED"
            for _ in range(12):
                time.sleep(1)
                current = client.get(f"/api/deployments/{dep_id}").json()
                final_status = current["status"]
                if final_status == "DEPLOYED":
                    break
            assert final_status == "DEPLOYED"

        # 8. UPDATE DeploymentArtifact
        upd_dep = client.put(
            f"/api/deployments/{dep_id}",
            json={"status": "ROLLED_BACK", "notes": "Rollback verificado en prueba"},
        )
        assert upd_dep.status_code == 200
        assert upd_dep.json()["status"] == "ROLLED_BACK"

        # 9. Verify Cloud Status & Events
        status_resp = client.get("/api/cloud/status")
        assert status_resp.status_code == 200
        events_resp = client.get("/api/events")
        assert events_resp.status_code == 200
        assert len(events_resp.json()["events"]) >= 2

        # 10. DELETE DeploymentArtifact & CloudProject
        assert client.delete(f"/api/deployments/{dep_id}").status_code == 204
        assert client.get(f"/api/deployments/{dep_id}").status_code == 404
        assert client.delete(f"/api/projects/{project_id}").status_code == 204
        assert client.get(f"/api/projects/{project_id}").status_code == 404
