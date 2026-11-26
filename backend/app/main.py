"""Punto de entrada principal de CloudDeploy Hub API (FastAPI)."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.provider_factory import build_cloud_bundle
from app.api.routes_cloud_info import router as cloud_info_router
from app.api.routes_deployments import router as deployments_router
from app.api.routes_projects import router as projects_router
from app.config import settings
from app.services.deployment_service import DeploymentService
from app.services.project_service import ProjectService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)


def create_app(provider_override: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        bundle = build_cloud_bundle(provider_override)
        bundle.initialize()
        app.state.bundle = bundle
        app.state.project_service = ProjectService(bundle.projects, bundle.queue)
        app.state.deployment_service = DeploymentService(
            deployments_repo=bundle.deployments,
            projects_repo=bundle.projects,
            storage=bundle.storage,
            queue=bundle.queue,
        )
        yield

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "API REST de gestión de proyectos Cloud y despliegues Multi-Cloud "
            "sobre AWS Emulator oficial (DynamoDB, S3 y SQS)."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(cloud_info_router)
    app.include_router(projects_router)
    app.include_router(deployments_router)
    return app


app = create_app()
