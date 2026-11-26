# Guion Sugerido para Video / Sustentación (14 – 16 minutos)

**Tema:** Cloud Computing Services — Modelos de servicio (IaaS, PaaS, SaaS) y estrategias Multi-Cloud  
**Equipo:** Daniel Santiago Ávila, Katherine Sofía Bravo y Juan Sebastián Álvarez  
**Universidad:** Pontificia Universidad Javeriana — Arquitectura de Software

---

## Bloque 1: Fundamentos de Cloud, Modelos de Servicio y Multi-Cloud (0:00 – 4:30) — *Integrante 1*
1. **¿Qué es Cloud Computing?** (Diapositivas 1–2): Definición NIST, 5 características esenciales y tipos de nube (Pública, Privada, Híbrida, Comunitaria y Multi-Cloud).
2. **Modelos de Servicio IaaS, PaaS y SaaS** (Diapositiva 3): Explicar con la infografía de Responsabilidad Compartida qué gestiona el proveedor vs. el cliente en cada capa.
3. **Estrategias Multi-Cloud** (Diapositiva 4): Active-Active, Active-Passive (DR), Best-of-Breed, Cloud Bursting, mitigación de *vendor lock-in* y casos reales de la industria (Netflix, Spotify, Mercado Libre, Capital One).

## Bloque 2: Hyperscalers, OpenStack y Fundamentos de AWS (4:30 – 9:30) — *Integrante 2*
4. **Los 4 Grandes Proveedores y OpenStack** (Diapositivas 5–6): Comparativa AWS, Azure, GCP y OCI; explicar cómo **OpenStack** (Nova, Neutron, Swift/Cinder, Keystone) representa la anatomía abierta de cómputo/red/almacenamiento/identidad sobre la que se conceptualizan las nubes modernas, y anunciar el foco en **AWS**.
5. **Evolución de AWS y su Importancia** (Diapositiva 7): De IaaS puro (S3/EC2 en 2006) hacia PaaS/Serverless (**AWS Fargate**, **AWS CodePipeline**, Lambda) y el impacto en Time-to-Market y resiliencia.
6. **Gobernanza, Identidad y Redes en AWS** (Diapositivas 8–9):
   - **Auth/IAM** (Users, Roles, STS, Policies, Least Privilege).
   - **AWS Organizations & Cuentas** (Management Account, OUs, Dev/QA/Prod, SCPs).
   - **Regiones, Zonas de Disponibilidad (AZs) y creación de una VPC**: cómo se configuran las **Subnets Públicas** (Route Table → Internet Gateway) frente a las **Subnets Privadas** (sin acceso entrante desde Internet, salida vía NAT Gateway).
7. **Ejemplos clave: AWS Fargate y AWS CodePipeline** (Diapositiva 10): Explicar el flujo Source → Build → Deploy automatizado sobre contenedores serverless sin administrar servidores EC2.

## Bloque 3: Emulación Local, Matrices y Demostración en Vivo (9:30 – 15:30) — *Integrante 3*
8. **LocalStack vs. AWS Emulator Oficial (`aws/aws-emulator`)** (Diapositiva 11): Explicar por qué usamos el nuevo emulador oficial de AWS (modelos Smithy en Rust, sin cuenta AWS, Docker, alta fidelidad en DynamoDB/S3/SQS y su alcance documentado frente a IAM/VPC).
9. **Síntesis de Matrices y Arquitectura C4/UML** (Diapositivas 12–16): Resumir SOLID (especialmente DIP con adaptadores Multi-Cloud), Atributos de Calidad, Tácticas, Patrones, Mercado Laboral y mostrar rápidamente los diagramas C4 (Contexto, Contenedores, Componentes, Dinámico y Despliegue).
10. **Demo en Vivo con Docker + AWS Emulator** (Diapositiva 17 — compartir pantalla):
    - Mostrar `docker compose ps` (evidenciando `clouddeploy-aws-emulator`, `clouddeploy-api`, `clouddeploy-pipeline-worker` y `clouddeploy-gateway-ui`).
    - Abrir `http://localhost:8080`:
      1. Crear, editar y eliminar un **CloudProject** (Entidad 1 en DynamoDB).
      2. Crear un **DeploymentArtifact** (Entidad 2 en DynamoDB + manifiesto JSON en S3 + evento en SQS).
      3. Mostrar cómo el Worker consume SQS y cambia el estado automáticamente de `QUEUED` → `BUILDING` → `DEPLOYED`.
      4. Hacer clic en **"Ver Manifiesto S3"** y mostrar la pestaña **Topología VPC & AWS Emulator** (Subnets Pública/Privada, objetos S3 y eventos SQS).
      5. Mostrar brevemente Swagger (`http://localhost:8080/docs`) y el resultado de `pytest` validando tanto `aws-emulator` como `generic-local` (portabilidad Multi-Cloud).
11. **Cierre y Conclusiones** (Diapositiva 18).
