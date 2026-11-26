"""Fábrica de clientes boto3 apuntando al AWS Emulator oficial con credenciales SigV4 efímeras."""

import configparser
import os
import time
import urllib3
import boto3
from botocore.config import Config

from app.config import settings

if not settings.aws_verify_ssl:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

EMULATOR_CREDS_FILE = os.getenv("AWS_EMULATOR_CREDENTIALS_FILE", "/certs/9297/emulator_credentials")


def load_emulator_credentials() -> tuple[str, str]:
    """Lee las credenciales SigV4 efímeras exportadas por aws-emulator en /certs/9297/."""
    for _ in range(25):
        if os.path.exists(EMULATOR_CREDS_FILE):
            parser = configparser.ConfigParser()
            parser.read(EMULATOR_CREDS_FILE, encoding="utf-8")
            if parser.has_section("default"):
                key_id = parser.get("default", "aws_access_key_id", fallback="").strip()
                secret = parser.get("default", "aws_secret_access_key", fallback="").strip()
                if key_id and secret:
                    return key_id, secret
        time.sleep(0.4)
    return settings.aws_access_key_id, settings.aws_secret_access_key


def resolve_verify_param() -> str | bool:
    """Devuelve la ruta de ca.pem si AWS_VERIFY_SSL está activo y el archivo existe."""
    if settings.aws_verify_ssl and os.path.exists(settings.aws_ca_bundle):
        return settings.aws_ca_bundle
    return False


def create_aws_client(service_name: str):
    """Construye un cliente oficial de boto3 redirigido al endpoint del AWS Emulator."""
    access_key, secret_key = load_emulator_credentials()
    if service_name == "s3":
        cfg = Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            retries={"max_attempts": 3, "mode": "standard"},
        )
    else:
        cfg = Config(
            retries={"max_attempts": 3, "mode": "standard"},
        )

    return boto3.client(
        service_name,
        region_name=settings.aws_region,
        endpoint_url=settings.aws_endpoint_url,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        verify=resolve_verify_param(),
        config=cfg,
    )
