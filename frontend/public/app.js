const API = '/api';

let projectsCache = [];
let deploymentsCache = [];
let pollTimer = null;

function showToast(msg, isError = false) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.borderLeftColor = isError ? '#EF4444' : '#FF9900';
  el.classList.remove('hidden');
  setTimeout(() => el.classList.add('hidden'), 3400);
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

function switchTab(tabName) {
  document.querySelectorAll('.nav-tab').forEach((t) => t.classList.remove('active'));
  document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
  const btn = document.querySelector(`.nav-tab[data-tab="${tabName}"]`);
  const panel = document.getElementById(`tab-${tabName}`);
  if (btn) btn.classList.add('active');
  if (panel) panel.classList.add('active');
}

document.querySelectorAll('.nav-tab').forEach((btn) => {
  btn.addEventListener('click', () => switchTab(btn.dataset.tab));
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

    const deployedCount = deployments.filter((d) => d.status === 'DEPLOYED').length;
    const activeCount = deployments.filter((d) => d.status === 'QUEUED' || d.status === 'BUILDING').length;
    const s3Count = (cloudStatus.s3_artifacts || []).length;
    const sqsCount = eventsData.stats?.recent_published_count ?? 0;

    // Topbar & KPIs
    document.getElementById('provider-pill').textContent = `${cloudStatus.active_provider} :9297 ONLINE`;
    document.getElementById('stat-projects').textContent = projects.length;
    document.getElementById('stat-deployments').textContent = deployments.length;
    document.getElementById('stat-deployed-count').textContent = deployedCount;
    document.getElementById('stat-s3').textContent = s3Count;
    document.getElementById('stat-sqs').textContent = sqsCount;
    document.getElementById('tab-count-projects').textContent = projects.length;
    document.getElementById('tab-count-deployments').textContent = deployments.length;

    // VPC live counters
    const ddbTables = cloudStatus.cloud_resources?.services?.dynamodb_tables?.length ?? 2;
    document.getElementById('vpc-ddb-count').textContent = `${ddbTables} tablas (${projects.length + deployments.length} items)`;
    document.getElementById('vpc-s3-count').textContent = `${s3Count} objetos JSON`;
    document.getElementById('vpc-sqs-count').textContent = `${sqsCount} eventos`;

    // Live Pipeline Visual Banner
    updatePipelineBanner(s3Count, sqsCount, deployedCount, activeCount);

    renderCharts();
    renderProjects();
    renderProjectDropdown();
    renderDeployments();
    renderInspector(cloudStatus, eventsData);

    // Auto-poll mientras haya despliegues en progreso
    if (activeCount > 0 && !pollTimer) {
      pollTimer = setInterval(refreshAll, 1400);
    } else if (activeCount === 0 && pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  } catch (err) {
    showToast(`Error conectando con API: ${err.message}`, true);
  }
}

function updatePipelineBanner(s3Count, sqsCount, deployedCount, activeCount) {
  document.getElementById('pipe-s3-meta').textContent = `${s3Count} manifiestos guardados`;
  document.getElementById('pipe-sqs-meta').textContent =
    activeCount > 0 ? `⚙️ Procesando ${activeCount} en cola...` : `${sqsCount} eventos auditados`;
  document.getElementById('pipe-fargate-meta').textContent = `${deployedCount} releases DEPLOYED`;

  const sqsNode = document.getElementById('stage-sqs');
  const fgNode = document.getElementById('stage-fargate');
  if (activeCount > 0) {
    sqsNode.className = 'pipe-node active';
    fgNode.className = 'pipe-node active';
  } else {
    sqsNode.className = 'pipe-node done';
    fgNode.className = 'pipe-node done';
  }
}

function renderCharts() {
  // 1. Barras por proveedor Multi-Cloud
  const providers = [
    { key: 'AWS', label: 'AWS', color: '#FF9900' },
    { key: 'Azure', label: 'Azure', color: '#0078D4' },
    { key: 'GCP', label: 'GCP', color: '#4285F4' },
    { key: 'OCI', label: 'OCI', color: '#C74634' },
  ];
  const total = Math.max(projectsCache.length, 1);
  document.getElementById('chart-providers').innerHTML = providers.map((pr) => {
    const count = projectsCache.filter((p) => p.cloud_provider === pr.key).length;
    const pct = Math.round((count / total) * 100);
    return `
      <div class="bar-row">
        <span>${pr.label}</span>
        <div class="bar-track">
          <div class="bar-fill" style="width:${Math.max(pct, count ? 10 : 0)}%;background:${pr.color};"></div>
        </div>
        <span style="text-align:right;">${count}</span>
      </div>
    `;
  }).join('');

  // 2. Donut SVG para IaaS / PaaS / SaaS
  const models = [
    { key: 'IaaS', color: '#FF9900', count: projectsCache.filter((p) => p.service_model === 'IaaS').length },
    { key: 'PaaS', color: '#0073BB', count: projectsCache.filter((p) => p.service_model === 'PaaS').length },
    { key: 'SaaS', color: '#1D8102', count: projectsCache.filter((p) => p.service_model === 'SaaS').length },
  ];
  const sum = models.reduce((acc, m) => acc + m.count, 0);
  const r = 40;
  const circ = 2 * Math.PI * r;
  let offset = 0;

  let circles = `<circle cx="56" cy="56" r="${r}" fill="none" stroke="#EAEDED" stroke-width="18"></circle>`;
  if (sum > 0) {
    circles += models.map((m) => {
      if (!m.count) return '';
      const dash = (m.count / sum) * circ;
      const seg = `<circle cx="56" cy="56" r="${r}" fill="none" stroke="${m.color}" stroke-width="18" stroke-dasharray="${dash} ${circ - dash}" stroke-dashoffset="${-offset}" transform="rotate(-90 56 56)"></circle>`;
      offset += dash;
      return seg;
    }).join('');
  }
  document.getElementById('chart-models-donut').innerHTML = `
    <svg viewBox="0 0 112 112" width="112" height="112">
      ${circles}
      <text x="56" y="53" text-anchor="middle" font-size="18" font-weight="900" fill="#232F3E">${sum}</text>
      <text x="56" y="67" text-anchor="middle" font-size="9" font-weight="700" fill="#545B64">PROYECTOS</text>
    </svg>
  `;

  document.getElementById('chart-models-legend').innerHTML = models.map((m) => {
    const pct = sum ? Math.round((m.count / sum) * 100) : 0;
    return `
      <div class="leg-item">
        <div class="leg-left"><span class="leg-dot" style="background:${m.color}"></span>${m.key}</div>
        <span><strong>${m.count}</strong> (${pct}%)</span>
      </div>
    `;
  }).join('');
}

function providerClass(provider) {
  return `prov-${provider.toLowerCase()}`;
}
function providerTag(provider) {
  return `tag-${provider.toLowerCase()}`;
}

function renderProjects() {
  const container = document.getElementById('projects-list');
  if (!projectsCache.length) {
    container.innerHTML = `<p class="ec-desc">No hay proyectos aún. Haz clic en <strong>⚡ Cargar Demo Multi-Cloud</strong> arriba para poblar el escenario de presentación.</p>`;
    return;
  }
  container.innerHTML = projectsCache.map((p) => `
    <div class="entity-card ${providerClass(p.cloud_provider)}">
      <div class="ec-top">
        <span class="ec-title">${p.name}</span>
        <span class="aws-tag ${providerTag(p.cloud_provider)}">${p.cloud_provider}</span>
      </div>
      <p class="ec-desc">${p.description}</p>
      <div class="badges">
        <span class="aws-tag tag-model">${p.service_model}</span>
        <span class="aws-tag tag-blue">${p.multi_cloud_strategy}</span>
        <span class="aws-tag">🌎 ${p.target_region}</span>
        <span class="aws-tag">VPC ${p.vpc_cidr}</span>
        <span class="aws-tag">👤 ${p.owner}</span>
      </div>
      <div class="actions">
        <button class="btn btn-aws-orange btn-sm" onclick="quickDeployForProject('${p.id}')">🚀 Desplegar</button>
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

function statusBadgeClass(st) {
  if (st === 'DEPLOYED') return 'tag-green';
  if (st === 'QUEUED' || st === 'BUILDING') return 'tag-aws';
  return 'tag-red';
}

function buildStepper(status) {
  const s1 = 'done';
  let s2 = '';
  let s3 = '';
  if (status === 'QUEUED') {
    s2 = 'running';
  } else if (status === 'BUILDING') {
    s2 = 'running';
  } else if (status === 'DEPLOYED') {
    s2 = 'done';
    s3 = 'done';
  } else {
    s2 = 'done';
    s3 = 'warn';
  }
  return `
    <div class="dep-stepper">
      <div class="step-pill ${s1}">1. S3 Manifest ✓</div>
      <div class="step-pill ${s2}">2. SQS Build ${s2 === 'done' ? '✓' : '⚙'}</div>
      <div class="step-pill ${s3}">3. ${status}</div>
    </div>
  `;
}

function computeIcon(target) {
  if (target === 'AWS Fargate') return 'icons/aws/fargate.svg';
  if (target === 'Amazon EC2') return 'icons/aws/ec2.svg';
  if (target === 'AWS Lambda') return 'icons/aws/lambda.svg';
  return 'icons/aws/aws-cloud.svg';
}

function renderDeployments() {
  const container = document.getElementById('deployments-list');
  if (!deploymentsCache.length) {
    container.innerHTML = `<p class="ec-desc">Sin despliegues aún. Lanza uno para ver el flujo S3 + SQS + Worker en acción.</p>`;
    return;
  }
  const projMap = Object.fromEntries(projectsCache.map((p) => [p.id, p]));
  container.innerHTML = deploymentsCache.map((d) => {
    const proj = projMap[d.project_id];
    const provCls = proj ? providerClass(proj.cloud_provider) : 'prov-aws';
    return `
      <div class="entity-card ${provCls}">
        <div class="ec-top">
          <div class="title-with-ico">
            <img src="${computeIcon(d.compute_target)}" alt="${d.compute_target}" class="ico-svc" />
            <span class="ec-title">${proj ? proj.name : d.project_id} — <code>v${d.version}</code></span>
          </div>
          <span class="aws-tag ${statusBadgeClass(d.status)}">${d.status}</span>
        </div>
        <p class="ec-desc">${d.notes}</p>
        ${buildStepper(d.status)}
        <div class="badges">
          <span class="aws-tag tag-model">env: ${d.environment}</span>
          <span class="aws-tag tag-aws inline-flex"><img src="${computeIcon(d.compute_target)}" class="ico-tag" alt="" /> ${d.compute_target}</span>
          <span class="aws-tag tag-blue inline-flex"><img src="icons/aws/codepipeline.svg" class="ico-tag" alt="" /> ${d.pipeline_engine}</span>
          <span class="aws-tag inline-flex"><img src="icons/aws/s3.svg" class="ico-tag" alt="" /> ${d.s3_artifact_key}</span>
        </div>
        <div class="actions">
          <button class="btn btn-aws-orange btn-sm" onclick="viewManifest('${d.id}', '${d.s3_artifact_key}')"><img src="icons/aws/s3.svg" class="ico-tag" alt="" /> Ver Manifiesto S3</button>
          <button class="btn btn-outline btn-sm" onclick="editDeployment('${d.id}')">Editar / Rollback</button>
          <button class="btn btn-danger btn-sm" onclick="deleteDeployment('${d.id}')">Eliminar</button>
        </div>
      </div>
    `;
  }).join('');
}

function renderInspector(cloudStatus, eventsData) {
  const s3List = document.getElementById('s3-list');
  const keys = cloudStatus.s3_artifacts || [];
  const keyToDep = Object.fromEntries(deploymentsCache.map((d) => [d.s3_artifact_key, d.id]));
  s3List.innerHTML = keys.length
    ? keys.map((k) => `
      <li class="s3-row">
        <span>s3://clouddeploy-artifacts/${k}</span>
        ${keyToDep[k] ? `<button class="btn btn-outline btn-sm" onclick="viewManifest('${keyToDep[k]}', '${k}')">Inspeccionar</button>` : ''}
      </li>
    `).join('')
    : `<li class="ec-desc">Bucket vacío — lanza un despliegue para almacenar un manifiesto JSON en S3.</li>`;

  document.getElementById('sqs-stats').textContent = JSON.stringify(cloudStatus.cloud_resources, null, 2);

  const evList = document.getElementById('events-list');
  const events = eventsData.events || [];
  evList.innerHTML = events.length
    ? events.map((ev) => `
      <div class="event-item ${ev.event_type.startsWith('PROJECT') ? 'ev-proj' : ''}">
        <div><strong>${ev.event_type}</strong></div>
        <div class="event-meta">${ev.timestamp} · id=${ev.entity_id}</div>
        <div style="margin-top:4px;font-size:0.77rem;color:#334155;">${JSON.stringify(ev.payload)}</div>
      </div>
    `).join('')
    : `<p class="ec-desc">Sin eventos SQS recientes aún.</p>`;
}

// ==================== CRUD HANDLERS ====================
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
      showToast('✅ CloudProject actualizado en Amazon DynamoDB');
    } else {
      await apiFetch('/projects', { method: 'POST', body: JSON.stringify(payload) });
      showToast('✅ CloudProject creado en DynamoDB + evento enviado a SQS');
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
  switchTab('projects');
};

function resetProjectForm() {
  document.getElementById('project-form').reset();
  document.getElementById('proj-id').value = '';
  document.getElementById('proj-region').value = 'us-east-1';
  document.getElementById('proj-vpc').value = '10.0.0.0/16';
  document.getElementById('proj-owner').value = 'Daniel Santiago Ávila';
  document.getElementById('project-form-title').textContent = 'Nuevo CloudProject (DynamoDB)';
  document.getElementById('proj-submit-btn').textContent = '+ Crear CloudProject';
  document.getElementById('proj-cancel-btn').classList.add('hidden');
}
document.getElementById('proj-cancel-btn').addEventListener('click', resetProjectForm);

window.deleteProject = async (id) => {
  try {
    await apiFetch(`/projects/${id}`, { method: 'DELETE' });
    showToast('🗑️ CloudProject eliminado de DynamoDB');
    await refreshAll();
  } catch (err) {
    showToast(err.message, true);
  }
};

window.quickDeployForProject = (projectId) => {
  switchTab('deployments');
  document.getElementById('dep-project').value = projectId;
  document.getElementById('dep-version').focus();
};

document.getElementById('deployment-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const id = document.getElementById('dep-id').value;
  const replicas = parseInt(document.getElementById('dep-replicas').value, 10) || 3;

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
      showToast('✅ DeploymentArtifact actualizado');
    } else {
      const payload = {
        project_id: document.getElementById('dep-project').value,
        version: document.getElementById('dep-version').value.trim(),
        environment: document.getElementById('dep-env').value,
        compute_target: document.getElementById('dep-compute').value,
        pipeline_engine: document.getElementById('dep-pipeline').value,
        manifest: { cpu: '512', memory: '1024', replicas, subnet_tier: 'private-multi-az' },
        notes: document.getElementById('dep-notes').value.trim(),
      };
      await apiFetch('/deployments', { method: 'POST', body: JSON.stringify(payload) });
      showToast('🚀 Manifiesto subido a S3 y evento encolado en SQS — Worker procesando...');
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
  document.getElementById('dep-form-title').textContent = 'Editar / Rollback DeploymentArtifact';
  document.getElementById('dep-submit-btn').textContent = 'Guardar Cambios';
  document.getElementById('dep-cancel-btn').classList.remove('hidden');
  switchTab('deployments');
};

function resetDeploymentForm() {
  document.getElementById('deployment-form').reset();
  document.getElementById('dep-id').value = '';
  document.getElementById('dep-version').value = '1.0.0';
  document.getElementById('dep-replicas').value = 3;
  document.getElementById('dep-status-wrap').style.display = 'none';
  document.getElementById('dep-form-title').textContent = 'Lanzar DeploymentArtifact';
  document.getElementById('dep-submit-btn').textContent = '🚀 Lanzar Despliegue';
  document.getElementById('dep-cancel-btn').classList.add('hidden');
}
document.getElementById('dep-cancel-btn').addEventListener('click', resetDeploymentForm);

window.deleteDeployment = async (id) => {
  try {
    await apiFetch(`/deployments/${id}`, { method: 'DELETE' });
    showToast('🗑️ Despliegue y objeto S3 eliminados');
    await refreshAll();
  } catch (err) {
    showToast(err.message, true);
  }
};

window.viewManifest = async (id, key = '') => {
  try {
    const data = await apiFetch(`/deployments/${id}/manifest`);
    document.getElementById('manifest-subtitle').textContent = key ? `s3://clouddeploy-artifacts/${key}` : `Deployment ID: ${id}`;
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

async function loadRichDemoScenario() {
  try {
    const demoProjects = [
      {
        name: 'Javeriana Pay Core (Fargate)',
        description: 'Pasarela transaccional PaaS en AWS Fargate Multi-AZ con recuperación ante desastres (DR) en GCP.',
        service_model: 'PaaS',
        cloud_provider: 'AWS',
        multi_cloud_strategy: 'Active-Passive-DR',
        target_region: 'us-east-1',
        vpc_cidr: '10.0.0.0/16',
        owner: 'Daniel Santiago Ávila',
      },
      {
        name: 'Data Lakehouse Analytics',
        description: 'Ingesta de eventos en Amazon S3 + analítica masiva BigQuery en GCP (estrategia Best-of-Breed).',
        service_model: 'SaaS',
        cloud_provider: 'GCP',
        multi_cloud_strategy: 'Best-of-Breed',
        target_region: 'us-central1',
        vpc_cidr: '10.20.0.0/16',
        owner: 'Katherine Sofía Bravo',
      },
      {
        name: 'Enterprise Identity & ERP Bridge',
        description: 'Integración híbrida Entra ID + APIs contenerizadas Active-Active entre Azure y AWS.',
        service_model: 'PaaS',
        cloud_provider: 'Azure',
        multi_cloud_strategy: 'Active-Active',
        target_region: 'eastus2',
        vpc_cidr: '10.30.0.0/16',
        owner: 'Juan Sebastián Álvarez',
      },
      {
        name: 'HPC Financial Risk Cluster',
        description: 'Clúster IaaS de cómputo intensivo Bare Metal en Oracle Cloud con Cloud Bursting hacia AWS EC2.',
        service_model: 'IaaS',
        cloud_provider: 'OCI',
        multi_cloud_strategy: 'Cloud-Bursting',
        target_region: 'us-ashburn-1',
        vpc_cidr: '10.40.0.0/16',
        owner: 'Equipo ArquiSoft PUJ',
      },
    ];

    const createdProjects = [];
    for (const proj of demoProjects) {
      createdProjects.push(await apiFetch('/projects', { method: 'POST', body: JSON.stringify(proj) }));
    }

    const demoDeps = [
      {
        project_id: createdProjects[0].id,
        version: '2.4.0',
        environment: 'prod',
        compute_target: 'AWS Fargate',
        pipeline_engine: 'AWS CodePipeline',
        manifest: { cpu: '1024', memory: '2048', replicas: 4, subnet_tier: 'private-multi-az', vpc: '10.0.0.0/16' },
        notes: 'Release productivo automatizado: CodePipeline -> ECR -> AWS Fargate',
      },
      {
        project_id: createdProjects[1].id,
        version: '1.8.2',
        environment: 'prod',
        compute_target: 'Multi-Cloud Container',
        pipeline_engine: 'GitHub Actions',
        manifest: { cpu: '512', memory: '1024', replicas: 3, subnet_tier: 'private', sync: 'S3->BigQuery' },
        notes: 'Pipeline Multi-Cloud Best-of-Breed (AWS S3 + GCP BigQuery)',
      },
      {
        project_id: createdProjects[2].id,
        version: '3.0.1',
        environment: 'staging',
        compute_target: 'AWS Lambda',
        pipeline_engine: 'AWS CodePipeline',
        manifest: { memory: '512', replicas: 2, auth: 'IAM-Role-OIDC' },
        notes: 'Validación de identidad federada SSO en entorno staging',
      },
      {
        project_id: createdProjects[3].id,
        version: '1.1.0',
        environment: 'qa',
        compute_target: 'Amazon EC2',
        pipeline_engine: 'GitLab CI',
        manifest: { instance_type: 'c7i.xlarge', replicas: 2, subnet_tier: 'private' },
        notes: 'Prueba de elasticidad IaaS con bursting de cómputo',
      },
    ];

    for (const dep of demoDeps) {
      await apiFetch('/deployments', { method: 'POST', body: JSON.stringify(dep) });
    }

    showToast('⚡ Escenario Multi-Cloud cargado (4 proyectos + 4 despliegues en S3/SQS)');
    await refreshAll();
  } catch (err) {
    showToast(`Error cargando demo: ${err.message}`, true);
  }
}

document.getElementById('btn-seed-top').addEventListener('click', loadRichDemoScenario);
document.getElementById('btn-seed-demo').addEventListener('click', loadRichDemoScenario);

document.getElementById('btn-quick-deploy').addEventListener('click', async () => {
  if (!projectsCache.length) {
    await loadRichDemoScenario();
    return;
  }
  const target = projectsCache[0];
  const minor = deploymentsCache.length + 1;
  try {
    await apiFetch('/deployments', {
      method: 'POST',
      body: JSON.stringify({
        project_id: target.id,
        version: `2.${minor}.0`,
        environment: 'prod',
        compute_target: 'AWS Fargate',
        pipeline_engine: 'AWS CodePipeline',
        manifest: { cpu: '1024', memory: '2048', replicas: 3, subnet_tier: 'private-multi-az' },
        notes: `Despliegue en vivo para demostración en clase (#${minor})`,
      }),
    });
    showToast(`🚀 Despliegue v2.${minor}.0 enviado a S3 + SQS — observa la transición en vivo`);
    await refreshAll();
  } catch (err) {
    showToast(err.message, true);
  }
});

refreshAll();
