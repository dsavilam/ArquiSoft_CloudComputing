"""Rutas REST CRUD para la Entidad 1: CloudProject."""

from fastapi import APIRouter, HTTPException, Request, status

from app.domain.models import CloudProject, CloudProjectCreate, CloudProjectUpdate

router = APIRouter(prefix="/api/projects", tags=["CloudProjects (CRUD)"])


@router.post("", response_model=CloudProject, status_code=status.HTTP_201_CREATED)
def create_project(payload: CloudProjectCreate, request: Request):
    return request.app.state.project_service.create_project(payload)


@router.get("", response_model=list[CloudProject])
def list_projects(request: Request):
    return request.app.state.project_service.list_projects()


@router.get("/{project_id}", response_model=CloudProject)
def get_project(project_id: str, request: Request):
    project = request.app.state.project_service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="CloudProject no encontrado")
    return project


@router.put("/{project_id}", response_model=CloudProject)
def update_project(project_id: str, payload: CloudProjectUpdate, request: Request):
    updated = request.app.state.project_service.update_project(project_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="CloudProject no encontrado")
    return updated


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, request: Request):
    deleted = request.app.state.project_service.delete_project(project_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="CloudProject no encontrado")
    return None
