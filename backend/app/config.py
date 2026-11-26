"""Configuración centralizada de CloudDeploy Hub."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Variables de entorno para el backend y la selección de proveedor Cloud (Multi-Cloud)."""

    app_name: str = "CloudDeploy Hub API"
    app_version: str = "1.0.0"

    # Estrategia Multi-Cloud: "aws-emulator" (por defecto) o "generic-local"
    cloud_provider: str = "aws-emulator"

    # Configuración AWS SDK / AWS Emulator oficial
    aws_region: str = "us-east-1"
    aws_endpoint_url: str = "https://aws-emulator:9297"
    aws_access_key_id: str = "test"
    aws_secret_access_key: str = "test"
    aws_ca_bundle: str = "/certs/9297/ca.pem"
    aws_verify_ssl: bool = False  # En Docker internal private_subnet el cert usa SAN localhost/127.0.0.1

    # Recursos AWS emulados
    dynamodb_projects_table: str = "CloudProjects"
    dynamodb_deployments_table: str = "DeploymentArtifacts"
    s3_artifacts_bucket: str = "clouddeploy-artifacts"
    sqs_events_queue: str = "clouddeploy-events"

    # Datos de red / topología simulada
    vpc_cidr: str = "10.0.0.0/16"
    public_subnet_cidr: str = "10.0.1.0/24"
    private_subnet_cidr: str = "10.0.2.0/24"

    # Ruta para el adaptador agnóstico Multi-Cloud (SQLite/JSON local)
    generic_storage_dir: str = "/tmp/clouddeploy-generic"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
