# CloudDeploy Hub — Cloud Computing Services (IaaS, PaaS, SaaS) y Estrategias Multi-Cloud

> **Pontificia Universidad Javeriana** · Facultad de Ingeniería · **Arquitectura de Software**  
> **Integrantes:** Daniel Santiago Ávila · Katherine Sofía Bravo · Juan Sebastián Álvarez  
> **Tema:** *Cloud Computing Services: Modelos de servicio (IaaS, PaaS, SaaS) y estrategias Multi-Cloud*

---

## 1. Entregables del Repositorio

| Entregable | Ubicación | Descripción |
| :--- | :--- | :--- |
| **Informe de Investigación (PDF Final)** | [`docs/Informe_CloudComputing_G3final.pdf`](docs/Informe_CloudComputing_G3final.pdf) | Documento académico final en LaTeX (Grupo 3, 31 págs.): fundamentos Cloud, AWS/Azure/GCP/OCI, OpenStack, IaaS/PaaS/SaaS, Multi-Cloud, evolución AWS, IAM, Organizations, Regiones/AZ, VPC/Subnets, Fargate, CodePipeline, LocalStack vs. AWS Emulator, **5 Matrices de Análisis** y 10 vistas arquitectónicas (Alto Nivel, C4 y UML). |
| **Presentación Final (PDF · 19 diapositivas)** | [`docs/Presentacion_CloudComputing_MultiCloud.pdf`](docs/Presentacion_CloudComputing_MultiCloud.pdf) | 19 diapositivas 16:9 exportadas desde PowerPoint con infografías, diagramas C4/UML y captura real de la Consola AWS CloudDeploy Hub. |
| **Presentación Editable (PPTX · 19 diapositivas)** | [`docs/CloudComputing_MultiCloud_sustentacion.pptx`](docs/CloudComputing_MultiCloud_sustentacion.pptx) | Archivo PowerPoint fuente verificado con el rediseño visual de la demo y tag `v1.1.0`. |
| **Diagramas Editables** | [`docs/diagrams/`](docs/diagrams/) | 10 fuentes Mermaid (`.mmd`) y SVG vectoriales: Alto Nivel, C4 (Contexto, Contenedores, Componentes), C4 Dinámico, C4 Despliegue y Paquetes UML de los 4 componentes. |
| **Caso Práctico Dockerizado** | `docker-compose.yml`, `emulator/`, `backend/`, `worker/`, `frontend/` | Consola SaaS estilo **AWS Management Console** (**CloudDeploy Hub**) con **17 íconos oficiales AWS**, **2 entidades CRUD** corriendo sobre el **AWS Emulator oficial** (`aws/aws-emulator` con TLS `ca.pem` + SigV4) y adaptador Multi-Cloud. |
| **Plantillas AWS Producción (Referencia IaC)** | [`infra/aws-reference/`](infra/aws-reference/) | Ejemplos declarativos de **VPC Multi-AZ (Terraform)**, **AWS Fargate Task Definition** y **AWS CodePipeline**. |

---

## 2. Descripción del Caso Práctico: CloudDeploy Hub

**CloudDeploy Hub** es una aplicación web y API REST dockerizada que integra todos los conceptos del tema asignado:

- **Emulación oficial de AWS en local:** Empaqueta el **AWS Emulator oficial** ([`github.com/aws/aws-emulator`](https://github.com/aws/aws-emulator)) dentro de un contenedor Docker (`amazonlinux:2023-minimal` + paquete oficial LTS `.rpm`) exponiendo **Amazon DynamoDB**, **Amazon S3** y **Amazon SQS** sobre HTTPS (`:9297`).
- **2 Entidades con CRUD completo (requisito mínimo):**
  1. **`CloudProject`** (`/api/projects`): `POST`, `GET`, `GET/{id}`, `PUT/{id}`, `DELETE/{id}` persistido en **DynamoDB** (`CloudProjects`). Modela el modelo de servicio (`IaaS`/`PaaS`/`SaaS`), proveedor (`AWS`/`Azure`/`GCP`/`OCI`), estrategia Multi-Cloud, región y bloque CIDR de VPC.
  2. **`DeploymentArtifact`** (`/api/deployments`): `POST`, `GET`, `GET/{id}`, `GET/{id}/manifest`, `PUT/{id}`, `DELETE/{id}` persistido en **DynamoDB** (`DeploymentArtifacts`), almacenando el manifiesto JSON en **Amazon S3** (`clouddeploy-artifacts`) y publicando eventos en **Amazon SQS** (`clouddeploy-events`).
- **Simulación de Pipeline CI/CD (AWS CodePipeline + AWS Fargate):** Un contenedor independiente (`worker`) consume mensajes de la cola **SQS**, verifica la integridad del manifiesto en **S3** y transiciona automáticamente cada despliegue de `QUEUED → BUILDING → DEPLOYED`.
- **Simulación de VPC con Subnet Pública y Subnet Privada:**
  - `public_subnet` (`10.0.1.0/24`): expone únicamente `frontend` (**Nginx Reverse Proxy + Dashboard SaaS** en el puerto `8080`), emulando un Application Load Balancer (ALB).
  - `private_subnet` (`10.0.2.0/24`, **`internal: true`**): aloja de forma aislada `backend` (FastAPI), `worker` y `aws-emulator` sin exposición directa al host.
- **Portabilidad Multi-Cloud (Principio DIP + Patrón Ports & Adapters / Strategy):** La variable de entorno `CLOUD_PROVIDER` permite alternar entre `aws-emulator` (por defecto, usando `boto3`) y `generic-local` (adaptador agnóstico sin AWS) sin modificar una sola línea de la lógica de negocio.

---

## 3. Requisitos Previos

- **Docker Desktop** (o Docker Engine + Docker Compose v2 / Podman Compose) en ejecución.
- **Git** instalado.
- *(Opcional)* **Python 3.12+** y **Microsoft Edge / Chrome** si deseas recompilar los PDFs desde `docs/sources/build_pdfs.py`.

---

## 4. Pasos para Desplegar y Ejecutar

### Paso 1: Clonar el repositorio

```bash
git clone https://github.com/dsavilam/ArquiSoft_CloudComputing.git
cd ArquiSoft_CloudComputing
```

*(Opcional: para descargar exactamente la versión de entrega)*
```bash
git checkout v1.1.0
```

### Paso 2: Levantar toda la pila con Docker Compose

```bash
docker compose up -d --build
```

> **Nota:** La primera construcción descarga el paquete oficial LTS de `aws-emulator` (~222 MB) e instala las dependencias de Python. Tardará aproximadamente 1–3 minutos según la conexión.

### Paso 3: Verificar que los 4 contenedores estén en ejecución

```bash
docker compose ps
```

Deberías ver activos:
- `clouddeploy-aws-emulator` (en `private_subnet`, puerto interno `9297/HTTPS`)
- `clouddeploy-api` (en `private_subnet`, puerto interno `8000`)
- `clouddeploy-pipeline-worker` (en `private_subnet`, consumiendo SQS)
- `clouddeploy-gateway-ui` (en `public_subnet`, expuesto en **`http://localhost:8080`**)

### Paso 4: Probar la aplicación en el navegador

1. **Dashboard Web SaaS:** Abre [`http://localhost:8080`](http://localhost:8080)
   - En la pestaña **1. CloudProjects (CRUD)**: haz clic en **"Cargar datos demo"** o crea, edita y elimina proyectos manualmente.
   - En la pestaña **2. DeploymentArtifacts (CRUD + S3/SQS)**: lanza un nuevo despliegue y observa cómo pasa automáticamente de `QUEUED` → `BUILDING` → `DEPLOYED` gracias al Worker de SQS; haz clic en **"Ver Manifiesto S3"** para leer el objeto directamente desde el bucket emulado.
   - En la pestaña **3. Topología VPC & AWS Emulator**: inspecciona la separación `public_subnet` vs `private_subnet`, las tablas DynamoDB, las llaves almacenadas en S3 y los eventos recientes de SQS.
2. **Documentación interactiva Swagger / OpenAPI:** Abre [`http://localhost:8080/docs`](http://localhost:8080/docs)

---

## 5. Ejecución de Pruebas Automatizadas (AWS Emulator + Multi-Cloud)

El proyecto incluye una suite de integración con `pytest` que valida ambos CRUDs, la lectura del manifiesto desde S3, el procesamiento asíncrono del Worker por SQS y la **portabilidad Multi-Cloud** tanto con `aws-emulator` como con el adaptador agnóstico `generic-local`:

```bash
docker compose exec -e EXPECT_WORKER=true backend pytest -v
```

### Demostración de cambio de proveedor Multi-Cloud (sin cambiar código)

Para ejecutar toda la aplicación en modo agnóstico sin depender de AWS Emulator:

```bash
CLOUD_PROVIDER=generic-local docker compose up -d backend
```

Para volver al modo AWS Emulator oficial:

```bash
CLOUD_PROVIDER=aws-emulator docker compose up -d backend
```

### Detener y limpiar el entorno

```bash
docker compose down -v
```

---

## 6. Regenerar los PDFs (Opcional)

Si editas cualquiera de los diagramas en `docs/diagrams/*.mmd` o los documentos fuente en `docs/sources/`, puedes volver a compilar ambos PDFs con:

```bash
python docs/sources/build_pdfs.py
```

---

## 7. Estructura del Proyecto

```text
ArquiSoft_CloudComputing/
├── docker-compose.yml              # Orquestación VPC (public_subnet + private_subnet internal)
├── .env.example                    # Variables de entorno Multi-Cloud
├── emulator/                       # Dockerfile + entrypoint del AWS Emulator oficial
├── backend/                        # FastAPI + Clean Architecture (domain, services, adapters, api, tests)
├── worker/                         # Consumidor SQS que simula CodePipeline + Fargate
├── frontend/                       # Nginx Gateway + Dashboard Web SaaS
├── infra/aws-reference/            # Terraform VPC Multi-AZ, Fargate TaskDef y CodePipeline JSON
└── docs/
    ├── diagrams/                   # 10 diagramas Mermaid (.mmd) + SVG: Alto nivel, C4 y UML Paquetes
    ├── sources/                    # Fuentes HTML/CSS y compilador build_pdfs.py
    ├── Informe_CloudComputing_G3final.pdf
    ├── CloudComputing_MultiCloud_sustentacion.pptx
    └── Presentacion_CloudComputing_MultiCloud.pdf
```
