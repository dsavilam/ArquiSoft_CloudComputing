const API = '/api';

let projectsCache = [];
let deploymentsCache = [];

function showToast(msg, isError = false) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.background = isError ? '#dc2626' : '#0284c7';
  el.classList.remove('hidden');
  setTimeout(() => el.classList.add('hidden'), 3200);
}

async function apiFetch(path, options = {}) {
  const resp = await fetch(`${API}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!resp.ok) {
    const errText = await resp.text();
    throw new Error(errText || `HTTP ${resp.status}`);
  }
  if (resp.status === 204) return null;
  return resp.json();
}

// Tabs
document.querySelectorAll('.tab').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach((t) => t.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
  });
});

async function refreshAll() {
  try {
    const [projects, deployments, cloudStatus, eventsData] = await Promise.all([
      apiFetch('/projects'),
      apiFetch('/deployments'),
      apiFetch('/cloud/status'),
      apiFetch('/events'),
    ]);

    projectsCache = projects;
    deploymentsCache = deployments;

    document.getElementById('provider-pill').textContent = `Adapter: ${cloudStatus.active_provider}`;
    document.getElementById('stat-projects').textContent = projects.length;
    document.getElementById('stat-deployments').textContent = deployments.length;
    document.getElementById('stat-s3').textContent = (cloudStatus.s3_artifacts || []).length;
    document.getElementById('stat-sqs').textContent = eventsData.stats?.recent_published_count ?? 0;

    renderProjects();
    renderProjectDropdown();
    renderDeployments();
    renderTelemetry(cloudStatus, eventsData);
  } catch (err) {
    showToast(`Error cargando API: ${err.message}`, true);
  }
}

function renderProjects() {
  const container = document.getElementById('projects-list');
  if (!projectsCache.length) {
    container.innerHTML = `<p class="entity-desc">No hay proyectos aún. Crea uno o usa <strong>Cargar datos demo</strong>.</p>`;
    return;
  }
  container.innerHTML = projectsCache.map((p) => `
    <div class="entity-item">
      <div class="entity-top">
        <span class="entity-title">${p.name}</span>
        <span class="badge badge-aws">${p.cloud_provider}</span>
      </div>
      <p class="entity-desc">${p.description}</p>
      <div class="badges">
        <span class="badge badge-model">${p.service_model}</span>
        <span class="badge">${p.multi_cloud_strategy}</span>
        <span class="badge">${p.target_region}</span>
        <span class="badge">VPC ${p.vpc_cidr}</span>
        <span class="badge">Owner: ${p.owner}</span>
      </div>
      <div class="actions">
        <button class="btn btn-outline btn-sm" onclick="editProject('${p.id}')">Editar</button>
        <button class="btn btn-danger btn-sm" onclick="deleteProject('${p.id}')">Eliminar</button>
      </div>
    </div>
  `).join('');
}

function renderProjectDropdown() {
  const sel = document.getElementById('dep-project');
  const currentVal = sel.value;
  if (!projectsCache.length) {
    sel.innerHTML = `<option value="">-- Primero crea un CloudProject --</option>`;
    return;
  }
  sel.innerHTML = projectsCache
    .map((p) => `<option value="${p.id}">${p.name} (${p.cloud_provider} · ${p.service_model})</option>`)
    .join('');
  if (currentVal && projectsCache.some((p) => p.id === currentVal)) {
    sel.value = currentVal;
  }
}

function renderDeployments() {
  const container = document.getElementById('deployments-list');
  if (!deploymentsCache.length) {
    container.innerHTML = `<p class="entity-desc">Sin despliegues registrados. Lanza uno para guardar el manifiesto en S3 y procesarlo vía SQS.</p>`;
    return;
  }
  const projMap = Object.fromEntries(projectsCache.map((p) => [p.id, p.name]));
  container.innerHTML = deploymentsCache.map((d) => `
    <div class="entity-item">
      <div class="entity-top">
        <span class="entity-title">${projMap[d.project_id] || d.project_id} — v${d.version}</span>
        <span class="badge badge-${d.status.toLowerCase()}">${d.status}</span>
      </div>
      <p class="entity-desc">${d.notes}</p>
      <div class="badges">
        <span class="badge badge-model">${d.environment}</span>
        <span class="badge badge-aws">${d.compute_target}</span>
        <span class="badge">${d.pipeline_engine}</span>
        <span class="badge">S3: ${d.s3_artifact_key}</span>
      </div>
      <div class="actions">
        <button class="btn btn-outline btn-sm" onclick="viewManifest('${d.id}')">Ver Manifiesto S3</button>
        <button class="btn btn-outline btn-sm" onclick="editDeployment('${d.id}')">Editar</button>
        <button class="btn btn-danger btn-sm" onclick="deleteDeployment('${d.id}')">Eliminar</button>
      </div>
    </div>
  `).join('');
}

function renderTelemetry(cloudStatus, eventsData) {
  const vpc = cloudStatus.vpc_topology;
  document.getElementById('vpc-view').innerHTML = `
    <div class="subnet-card subnet-public">
      <strong>Subnet Pública (${vpc.public_subnet.cidr})</strong>
      <p class="entity-desc">${vpc.public_subnet.internet_access}</p>
      <div class="badges">${vpc.public_subnet.components.map((c) => `<span class="badge badge-deployed">${c}</span>`).join('')}</div>
    </div>
    <div class="subnet-card subnet-private">
      <strong>Subnet Privada (${vpc.private_subnet.cidr} · internal: true)</strong>
      <p class="entity-desc">${vpc.private_subnet.internet_access}</p>
      <div class="badges">${vpc.private_subnet.components.map((c) => `<span class="badge badge-aws">${c}</span>`).join('')}</div>
    </div>
  `;

  const s3List = document.getElementById('s3-list');
  const keys = cloudStatus.s3_artifacts || [];
  s3List.innerHTML = keys.length
    ? keys.map((k) => `<li>s3://clouddeploy-artifacts/${k}</li>`).join('')
    : `<li style="color:#93a6c9;">(Bucket vacío — crea un despliegue para subir un manifiesto)</li>`;

  document.getElementById('sqs-stats').textContent = JSON.stringify(cloudStatus.cloud_resources, null, 2);

  const evList = document.getElementById('events-list');
  const events = eventsData.events || [];
  evList.innerHTML = events.length
    ? events.map((ev) => `
      <div class="event-row">
        <strong>${ev.event_type}</strong> · <span style="color:#93a6c9;">${ev.timestamp}</span>
        <div style="color:#cbd5e1;margin-top:0.25rem;">${JSON.stringify(ev.payload)}</div>
      </div>
    `).join('')
    : `<p class="entity-desc">Aún no se han publicado eventos en SQS.</p>`;
}

// CRUD CloudProject handlers
document.getElementById('project-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const id = document.getElementById('proj-id').value;
  const payload = {
    name: document.getElementById('proj-name').value.trim(),
    description: document.getElementById('proj-desc').value.trim(),
    service_model: document.getElementById('proj-model').value,
    cloud_provider: document.getElementById('proj-cloud').value,
    multi_cloud_strategy: document.getElementById('proj-strategy').value,
    target_region: document.getElementById('proj-region').value.trim(),
    vpc_cidr: document.getElementById('proj-vpc').value.trim(),
    owner: document.getElementById('proj-owner').value.trim(),
  };

  try {
    if (id) {
      await apiFetch(`/projects/${id}`, { method: 'PUT', body: JSON.stringify(payload) });
      showToast('CloudProject actualizado en DynamoDB');
    } else {
      await apiFetch('/projects', { method: 'POST', body: JSON.stringify(payload) });
      showToast('CloudProject creado en DynamoDB + evento SQS');
    }
    resetProjectForm();
    await refreshAll();
  } catch (err) {
    showToast(err.message, true);
  }
});

window.editProject = (id) => {
  const p = projectsCache.find((x) => x.id === id);
  if (!p) return;
  document.getElementById('proj-id').value = p.id;
  document.getElementById('proj-name').value = p.name;
  document.getElementById('proj-desc').value = p.description;
  document.getElementById('proj-model').value = p.service_model;
  document.getElementById('proj-cloud').value = p.cloud_provider;
  document.getElementById('proj-strategy').value = p.multi_cloud_strategy;
  document.getElementById('proj-region').value = p.target_region;
  document.getElementById('proj-vpc').value = p.vpc_cidr;
  document.getElementById('proj-owner').value = p.owner;
  document.getElementById('project-form-title').textContent = 'Editar CloudProject';
  document.getElementById('proj-submit-btn').textContent = 'Guardar Cambios';
  document.getElementById('proj-cancel-btn').classList.remove('hidden');
};

function resetProjectForm() {
  document.getElementById('project-form').reset();
  document.getElementById('proj-id').value = '';
  document.getElementById('proj-region').value = 'us-east-1';
  document.getElementById('proj-vpc').value = '10.0.0.0/16';
  document.getElementById('proj-owner').value = 'Daniel Santiago Ávila';
  document.getElementById('project-form-title').textContent = 'Nuevo CloudProject';
  document.getElementById('proj-submit-btn').textContent = 'Crear Proyecto';
  document.getElementById('proj-cancel-btn').classList.add('hidden');
}
document.getElementById('proj-cancel-btn').addEventListener('click', resetProjectForm);

window.deleteProject = async (id) => {
  try {
    await apiFetch(`/projects/${id}`, { method: 'DELETE' });
    showToast('CloudProject eliminado');
    await refreshAll();
  } catch (err) {
    showToast(err.message, true);
  }
};

// CRUD DeploymentArtifact handlers
document.getElementById('deployment-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const id = document.getElementById('dep-id').value;
  const replicas = parseInt(document.getElementById('dep-replicas').value, 10) || 2;

  try {
    if (id) {
      const payload = {
        version: document.getElementById('dep-version').value.trim(),
        environment: document.getElementById('dep-env').value,
        compute_target: document.getElementById('dep-compute').value,
        pipeline_engine: document.getElementById('dep-pipeline').value,
        status: document.getElementById('dep-status').value,
        notes: document.getElementById('dep-notes').value.trim(),
      };
      await apiFetch(`/deployments/${id}`, { method: 'PUT', body: JSON.stringify(payload) });
      showToast('DeploymentArtifact actualizado');
    } else {
      const payload = {
        project_id: document.getElementById('dep-project').value,
        version: document.getElementById('dep-version').value.trim(),
        environment: document.getElementById('dep-env').value,
        compute_target: document.getElementById('dep-compute').value,
        pipeline_engine: document.getElementById('dep-pipeline').value,
        manifest: { cpu: '512', memory: '1024', replicas, subnet_tier: 'private' },
        notes: document.getElementById('dep-notes').value.trim(),
      };
      await apiFetch('/deployments', { method: 'POST', body: JSON.stringify(payload) });
      showToast('Despliegue encolado en SQS y manifiesto subido a S3');
      setTimeout(refreshAll, 2600);
    }
    resetDeploymentForm();
    await refreshAll();
  } catch (err) {
    showToast(err.message, true);
  }
});

window.editDeployment = (id) => {
  const d = deploymentsCache.find((x) => x.id === id);
  if (!d) return;
  document.getElementById('dep-id').value = d.id;
  document.getElementById('dep-project').value = d.project_id;
  document.getElementById('dep-version').value = d.version;
  document.getElementById('dep-env').value = d.environment;
  document.getElementById('dep-compute').value = d.compute_target;
  document.getElementById('dep-pipeline').value = d.pipeline_engine;
  document.getElementById('dep-status').value = d.status;
  document.getElementById('dep-notes').value = d.notes;
  document.getElementById('dep-status-wrap').style.display = 'block';
  document.getElementById('dep-form-title').textContent = 'Editar DeploymentArtifact';
  document.getElementById('dep-submit-btn').textContent = 'Guardar Cambios';
  document.getElementById('dep-cancel-btn').classList.remove('hidden');
};

function resetDeploymentForm() {
  document.getElementById('deployment-form').reset();
  document.getElementById('dep-id').value = '';
  document.getElementById('dep-version').value = '1.0.0';
  document.getElementById('dep-replicas').value = 2;
  document.getElementById('dep-status-wrap').style.display = 'none';
  document.getElementById('dep-form-title').textContent = 'Nuevo Despliegue (S3 + SQS + Worker)';
  document.getElementById('dep-submit-btn').textContent = 'Lanzar Despliegue';
  document.getElementById('dep-cancel-btn').classList.add('hidden');
}
document.getElementById('dep-cancel-btn').addEventListener('click', resetDeploymentForm);

window.deleteDeployment = async (id) => {
  try {
    await apiFetch(`/deployments/${id}`, { method: 'DELETE' });
    showToast('Despliegue y manifiesto S3 eliminados');
    await refreshAll();
  } catch (err) {
    showToast(err.message, true);
  }
};

window.viewManifest = async (id) => {
  try {
    const data = await apiFetch(`/deployments/${id}/manifest`);
    document.getElementById('manifest-pre').textContent = JSON.stringify(data, null, 2);
    document.getElementById('manifest-modal').classList.remove('hidden');
  } catch (err) {
    showToast(err.message, true);
  }
};

document.getElementById('modal-close').addEventListener('click', () => {
  document.getElementById('manifest-modal').classList.add('hidden');
});

document.getElementById('btn-refresh-all').addEventListener('click', refreshAll);

document.getElementById('btn-seed-demo').addEventListener('click', async () => {
  try {
    const p1 = await apiFetch('/projects', {
      method: 'POST',
      body: JSON.stringify({
        name: 'Javeriana Pay Gateway',
        description: 'Pasarela de pagos serverless contenerizada en AWS Fargate con réplica DR en GCP',
        service_model: 'PaaS',
        cloud_provider: 'AWS',
        multi_cloud_strategy: 'Active-Passive-DR',
        target_region: 'us-east-1',
        vpc_cidr: '10.0.0.0/16',
        owner: 'Daniel Santiago Ávila',
      }),
    });
    const p2 = await apiFetch('/projects', {
      method: 'POST',
      body: JSON.stringify({
        name: 'Analytics Lakehouse Multi-Cloud',
        description: 'Ingesta de eventos en AWS S3 + analítica BigQuery en GCP (estrategia Best-of-Breed)',
        service_model: 'SaaS',
        cloud_provider: 'GCP',
        multi_cloud_strategy: 'Best-of-Breed',
        target_region: 'us-central1',
        vpc_cidr: '10.20.0.0/16',
        owner: 'Katherine Sofía Bravo',
      }),
    });
    await apiFetch('/deployments', {
      method: 'POST',
      body: JSON.stringify({
        project_id: p1.id,
        version: '2.1.0',
        environment: 'prod',
        compute_target: 'AWS Fargate',
        pipeline_engine: 'AWS CodePipeline',
        manifest: { cpu: '1024', memory: '2048', replicas: 3, subnet_tier: 'private' },
        notes: 'Release inicial automatizado con CodePipeline -> ECS Fargate',
      }),
    });
    await apiFetch('/deployments', {
      method: 'POST',
      body: JSON.stringify({
        project_id: p2.id,
        version: '1.0.4',
        environment: 'staging',
        compute_target: 'Multi-Cloud Container',
        pipeline_engine: 'GitHub Actions',
        manifest: { cpu: '512', memory: '1024', replicas: 2, subnet_tier: 'private' },
        notes: 'Despliegue portátil Multi-Cloud con contenedores OCI',
      }),
    });
    showToast('Datos demo cargados — el Worker procesará los despliegues vía SQS');
    await refreshAll();
    setTimeout(refreshAll, 3000);
  } catch (err) {
    showToast(err.message, true);
  }
});

refreshAll();
