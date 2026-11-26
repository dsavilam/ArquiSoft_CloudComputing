"""Rutas REST CRUD para la Entidad 2: DeploymentArtifact + lectura de manifiesto S3."""

from fastapi import APIRouter, HTTPException, Query, Request, status

from app.domain.models import (
    DeploymentArtifact,
    DeploymentArtifactCreate,
    DeploymentArtifactUpdate,
)
from app.services.deployment_service import ProjectNotFoundError

router = APIRouter(prefix="/api/deployments", tags=["DeploymentArtifacts (CRUD + S3/SQS)"])


@router.post("", response_model=DeploymentArtifact, status_code=status.HTTP_201_CREATED)
def create_deployment(payload: DeploymentArtifactCreate, request: Request):
    try:
        return request.app.state.deployment_service.create_deployment(payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("", response_model=list[DeploymentArtifact])
def list_deployments(
    request: Request,
    project_id: str | None = Query(default=None, description="Filtrar por ID de CloudProject"),
):
    return request.app.state.deployment_service.list_deployments(project_id=project_id)


@router.get("/{deployment_id}", response_model=DeploymentArtifact)
def get_deployment(deployment_id: str, request: Request):
    dep = request.app.state.deployment_service.get_deployment(deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="DeploymentArtifact no encontrado")
    return dep


@router.get("/{deployment_id}/manifest")
def get_deployment_manifest_from_s3(deployment_id: str, request: Request):
    """Lee el manifiesto JSON directamente desde Amazon S3 (AWS Emulator) o Storage Port."""
    manifest = request.app.state.deployment_service.get_manifest_from_storage(deployment_id)
    if manifest is None:
        raise HTTPException(
            status_code=404,
            detail="Manifiesto no encontrado en Object Storage (S3)",
        )
    return {"deployment_id": deployment_id, "storage_source": request.app.state.bundle.provider_name, "manifest": manifest}


@router.put("/{deployment_id}", response_model=DeploymentArtifact)
def update_deployment(
    deployment_id: str, payload: DeploymentArtifactUpdate, request: Request
):
    updated = request.app.state.deployment_service.update_deployment(
        deployment_id, payload
    )
    if not updated:
        raise HTTPException(status_code=404, detail="DeploymentArtifact no encontrado")
    return updated


@router.delete("/{deployment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_deployment(deployment_id: str, request: Request):
    deleted = request.app.state.deployment_service.delete_deployment(deployment_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="DeploymentArtifact no encontrado")
    return None
