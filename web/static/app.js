const API = 'http://127.0.0.1:8717/api';

async function api(path) {
  const r = await fetch(`${API}${path}`);
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json();
}

async function apiAction(method, path, body) {
  const r = await fetch(`${API}${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json();
}

// --- Router ---
function render(html) {
  document.getElementById('content').innerHTML = html;
}

function showError(msg) {
  document.getElementById('content').innerHTML = `<div class="error">${msg}</div>`;
}

async function route(hash) {
  const [page, ...rest] = hash.replace('#/', '').split('/');
  document.querySelectorAll('.nav-link').forEach(el => el.classList.toggle('active', el.dataset.page === page || (!page && el.dataset.page === 'overview')));

  try {
    if (page === 'platforms') return await renderPlatforms();
    if (page === 'discover') return await renderDiscover();
    if (page === 'skills') return await renderSkills();
    if (page === 'matrix') return await renderMatrix();
    if (page === 'collections') return await renderCollections();
    if (page === 'collection' && rest[0]) return await renderCollectionDetail(rest[0]);
    if (page === 'skill' && rest[0]) return await renderSkillDetail(rest[0]);
    await renderOverview();
  } catch (e) {
    showError(`请求失败: ${e.message}`);
  }
}

window.addEventListener('hashchange', () => route(window.location.hash));
route(window.location.hash || '#/');

// --- Overview ---
async function renderOverview() {
  const [ov, platforms] = await Promise.all([api('/overview'), api('/platforms')]);
  const detected = platforms.filter(p => p.is_detected);
  render(`
    <h2>概览</h2>
    <div class="grid-4">
      <div class="card"><h3>平台总数</h3><div class="stat">${ov.platforms.total}</div></div>
      <div class="card"><h3>已检测</h3><div class="stat">${ov.platforms.detected}</div></div>
      <div class="card"><h3>Skills 总数</h3><div class="stat">${ov.skills.total}</div></div>
      <div class="card"><h3>安装记录</h3><div class="stat">${ov.installations}</div></div>
    </div>
    <div class="card">
      <h3>已检测平台</h3>
      <p>${detected.map(p => `<span class="badge installed">${p.display_name}</span>`).join(' ') || '无'}</p>
    </div>
    <div class="card">
      <h3>扫描中心库</h3>
      <p>Central skills: <strong>${ov.skills.central}</strong></p>
      <button class="btn-primary mt-12" onclick="rescan()">重新扫描</button>
    </div>
  `);
}

async function rescan() {
  const b = document.querySelector('.btn-primary');
  b.textContent = '扫描中...'; b.disabled = true;
  try {
    const r = await apiAction('POST', '/scan');
    render(`<div class="card"><h3>扫描完成</h3><p>共发现 <strong>${r.skills_found}</strong> 个 skill</p><button class="btn-primary mt-12" onclick="route(window.location.hash)">刷新</button></div>`);
  } catch (e) { showError('扫描失败: ' + e.message); }
}

// --- Platforms ---
async function renderPlatforms() {
  const platforms = await api('/platforms');
  render(`
    <h2>运行平台</h2>
    ${platforms.map(p => `
      <div class="card flex">
        <span class="platform-dot ${p.is_detected ? 'detected' : 'missing'}"></span>
        <div style="flex:1">
          <strong>${p.display_name}</strong>
          <div style="font-size:12px;color:#86868b">${p.id}</div>
        </div>
        <span class="badge ${p.is_detected ? 'installed' : 'not-installed'}">${p.is_detected ? '已检测' : '未检测'}</span>
        <div style="font-size:12px;color:#86868b;max-width:280px;word-break:break-all">${p.expanded_global_skills_dir || p.global_skills_dir}</div>
      </div>
    `).join('')}
  `);
}

// --- Discover ---
async function renderDiscover() {
  const [rootsResp, resultsResp] = await Promise.all([
    fetch(`${API}/scan-roots`),
    fetch(`${API}/discover/projects/results`),
  ]);
  const roots = await rootsResp.json();
  const discovered = await resultsResp.json();

  render(`
    <h2>项目发现</h2>
    <section class="card">
      <h3>扫描根目录</h3>
      <div id="scan-roots-list">
        ${roots.length === 0 ? '<p style="color:#86868b">尚未添加扫描根目录</p>' : roots.map(r => `
          <div style="display:flex;align-items:center;gap:8px;margin:4px 0;padding:4px 0;border-bottom:1px solid #f0f0f2">
            <input type="checkbox" ${r.is_active ? 'checked' : ''}
              onchange="toggleScanRoot(${r.id}, this.checked)">
            <strong>${r.label || r.path}</strong>
            <span style="color:#86868b;font-size:12px;flex:1;overflow:hidden;text-overflow:ellipsis">${r.path}</span>
            ${r.is_builtin ? '<span class="badge installed">内置</span>' : `<button class="btn-sm btn-outline" onclick="deleteScanRoot(${r.id})" style="color:#ff3b30">✕</button>`}
          </div>
        `).join('')}
      </div>
      <div style="margin-top:12px;display:flex;gap:8px">
        <input id="new-root-path" placeholder="/path/to/projects" style="flex:1;padding:6px 10px;border:1px solid #d2d2d7;border-radius:6px">
        <button class="btn-primary" onclick="addScanRoot()">添加根目录</button>
      </div>
    </section>

    <section class="card" style="margin-top:16px">
      <h3>项目扫描</h3>
      <p style="color:#86868b;font-size:13px">递归扫描根目录下的项目级 Skills（支持 Claude Code、Cursor、Qwen、Obsidian 等）</p>
      <div style="margin-top:8px">
        <button class="btn-primary" id="scan-btn" onclick="startProjectScan()">开始扫描</button>
        <button class="btn-outline" onclick="cancelProjectScan()" style="margin-left:8px">取消</button>
      </div>
      <div id="scan-progress" style="margin-top:12px"></div>
    </section>

    <section class="card" style="margin-top:16px">
      <h3>已发现的项目 Skills (${discovered.length})</h3>
      ${discovered.length === 0 ? '<p style="color:#86868b">尚未发现项目级 Skills。添加扫描根目录并运行扫描。</p>' :
        discovered.map(s => `
          <div style="padding:10px 0;border-bottom:1px solid #f0f0f2">
            <div style="display:flex;justify-content:space-between;align-items:center">
              <div>
                <strong>${s.name}</strong>
                <span class="badge ${s.platform_id === 'obsidian' ? 'external' : 'installed'}">${s.platform_id}</span>
              </div>
              <button class="btn-sm btn-primary" onclick="importSkill('${s.id}', 'central')">导入到中央库</button>
            </div>
            ${s.description ? `<p style="color:#666;font-size:13px;margin:4px 0 0">${s.description}</p>` : ''}
            <div style="font-size:11px;color:#999;margin-top:2px">${s.project_name} — ${s.dir_path}</div>
          </div>
        `).join('')}
    </section>

    <section class="card" style="margin-top:16px">
      <h3>Agent 发现（旧版）</h3>
      <p style="color:#86868b;font-size:13px">扫描 Home 目录下未识别的全局 Skills 目录</p>
      <button class="btn-outline" onclick="runAgentDiscover()" style="margin-top:8px">扫描 Agent</button>
      <div id="agent-discover-results" style="margin-top:8px"></div>
    </section>
  `);
}

window.toggleScanRoot = async (id, active) => {
  await apiAction('PUT', `/scan-roots/${id}`, { is_active: active });
  route('#/discover');
};

window.deleteScanRoot = async (id) => {
  try {
    await apiAction('DELETE', `/scan-roots/${id}`);
    route('#/discover');
  } catch (e) { showError('删除失败: ' + e.message); }
};

window.addScanRoot = async () => {
  const path = document.getElementById('new-root-path').value.trim();
  if (!path) return;
  try {
    await apiAction('POST', '/scan-roots', { path });
    route('#/discover');
  } catch (e) { showError('添加失败: ' + e.message); }
};

let scanSource = null;
window.startProjectScan = () => {
  const prog = document.getElementById('scan-progress');
  prog.innerHTML = '<span style="color:#0071e3">扫描中...</span>';
  scanSource = new EventSource(`${API}/discover/projects`);

  scanSource.addEventListener('found', (e) => {
    const d = JSON.parse(e.data);
    const el = document.createElement('div');
    el.style.cssText = 'padding:4px 0;font-size:13px';
    el.innerHTML = `✓ <strong>${d.project_name}</strong> (${d.skills.length} skills)`;
    prog.appendChild(el);
  });

  scanSource.addEventListener('complete', (e) => {
    const d = JSON.parse(e.data);
    prog.innerHTML = `<div style="color:#34c759;font-weight:500">✓ 扫描完成: ${d.total_projects} 个项目, ${d.total_skills} 个 Skills</div>`;
    scanSource.close();
    scanSource = null;
    setTimeout(() => route('#/discover'), 1500);
  });

  scanSource.addEventListener('error', (e) => {
    try {
      const d = JSON.parse(e.data);
      prog.innerHTML = `<div style="color:#ff3b30">错误: ${d.message}</div>`;
    } catch {
      prog.innerHTML = '<div style="color:#ff3b30">扫描出错或已取消</div>';
    }
    scanSource.close();
    scanSource = null;
  });

  scanSource.onerror = () => {
    if (scanSource) { scanSource.close(); scanSource = null; }
    if (!prog.querySelector('[style*="color"]')) {
      prog.innerHTML = '<div style="color:#86868b">扫描已取消</div>';
    }
  };
};

window.cancelProjectScan = () => {
  if (scanSource) { scanSource.close(); scanSource = null; }
  fetch(`${API}/discover/projects/cancel`, { method: 'POST' });
  const prog = document.getElementById('scan-progress');
  if (prog) prog.innerHTML = '<span style="color:#86868b">已取消</span>';
};

window.importSkill = async (skillId, target) => {
  try {
    const resp = await fetch(`${API}/discover/projects/import`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ skill_id: skillId, target }),
    });
    if (resp.ok) {
      const data = await resp.json();
      alert(`导入成功: ${data.skill_id} → ${data.target}`);
      route('#/discover');
    } else {
      const err = await resp.json();
      alert('导入失败: ' + (err.detail || resp.statusText));
    }
  } catch (e) { showError('导入失败: ' + e.message); }
};

// Legacy agent discover (kept for backward compatibility)
window.runAgentDiscover = async function() {
  const el = document.getElementById('agent-discover-results');
  el.innerHTML = '扫描中...';
  try {
    const r = await apiAction('POST', '/discover/scan');
    const all = r.candidates || [];
    if (all.length === 0) {
      el.innerHTML = '<p style="color:#86868b">没有发现新的 Agent 目录。</p>';
      return;
    }
    el.innerHTML = `
      <p>发现 <strong>${all.length}</strong> 个未识别的 Agent 目录：</p>
      ${all.map(a => `
        <div style="display:flex;align-items:center;gap:8px;padding:4px 0">
          <strong>${a.display_name}</strong>
          <span style="color:#86868b;font-size:12px">${a.global_skills_dir}</span>
          <button class="btn-sm btn-outline" onclick="removeAgent('${a.agent_id}')" style="color:#ff3b30">✕</button>
        </div>
      `).join('')}
      <button class="btn-primary" onclick="confirmAll()" style="margin-top:8px">确认添加全部</button>
    `;
  } catch (e) { el.innerHTML = '<span style="color:#ff3b30">扫描失败: ' + e.message + '</span>'; }
};

window.removeAgent = async function(id) {
  await apiAction('POST', '/discover/confirm', { agent_ids: [], remove_ids: [id] });
  runAgentDiscover();
};

window.confirmAll = async function() {
  const r = await apiAction('POST', '/discover/scan');
  const ids = (r.candidates || []).map(a => a.agent_id);
  if (ids.length === 0) return;
  await apiAction('POST', '/discover/confirm', { agent_ids: ids, remove_ids: [] });
  route('#/platforms');
};

// --- Skills Library ---
async function renderSkills(query) {
  const skills = query ? (await apiAction('POST', '/skills/search', { query })) : (await api('/skills'));
  render(`
    <h2>Skills 库</h2>
    <div class="flex mb-12">
      <input type="text" id="skill-search" placeholder="搜索 skill..." value="${query || ''}">
      <button class="btn-primary" onclick="searchSkills()">搜索</button>
      <button class="btn-outline" onclick="route('#/skills')">清除</button>
    </div>
    ${skills.length === 0 ? '<div class="card"><p>没有找到 skill</p></div>' : skills.map(s => `
      <div class="card">
        <div class="flex">
          <div style="flex:1">
            <a href="#/skill/${s.id}" style="font-weight:600;color:#0071e3;text-decoration:none">${s.name || s.id}</a>
            <div style="font-size:12px;color:#86868b;margin-top:4px">${s.description ? s.description.slice(0,100) : ''}</div>
          </div>
          <span class="badge ${s.is_central ? 'installed' : 'external'}">${s.is_central ? 'Central' : s.source_platform_id}</span>
          <span class="badge ${s.link_type}">${s.link_type}</span>
          ${!s.is_central ? `<button class="btn-sm btn-primary" onclick="centralize('${s.id}')">归入中央</button>` : ''}
        </div>
      </div>
    `).join('')}
  `);
}

window.searchSkills = function() {
  const q = document.getElementById('skill-search').value;
  route(`#/skills${q ? '/' + encodeURIComponent(q) : ''}`);
};

window.centralize = async function(id) {
  try {
    await apiAction('POST', `/skills/${id}/centralize`);
    route('#/skills');
  } catch (e) { showError('归入中央失败: ' + e.message); }
};

// --- Skill Detail ---
async function renderSkillDetail(id) {
  const [skill, content] = await Promise.all([
    api(`/skills/${id}`).catch(() => null),
    api(`/skills/${id}/content`).catch(() => null),
  ]);
  render(`
    <h2>${skill?.name || id}</h2>
    <div class="card">
      <h3>元数据</h3>
      <div class="detail-grid">
        <div class="detail-row"><div class="label">ID</div><div class="value">${id}</div></div>
        <div class="detail-row"><div class="label">来源</div><div class="value">${skill?.source_platform_id || '-'}</div></div>
        <div class="detail-row"><div class="label">Central</div><div class="value">${skill?.is_central ? '是' : '否'}</div></div>
        <div class="detail-row"><div class="label">链接类型</div><div class="value">${skill?.link_type || '-'}</div></div>
        <div class="detail-row"><div class="label">路径</div><div class="value">${skill?.dir_path || '-'}</div></div>
        <div class="detail-row"><div class="label">Checksum</div><div class="value" style="font-size:11px">${skill?.checksum?.slice(0, 16) || '-'}...</div></div>
      </div>
    </div>
    ${skill && skill.description ? `<div class="card"><h3>描述</h3><p>${skill.description}</p></div>` : ''}
    ${content ? `<div class="card"><h3>SKILL.md 原文</h3><pre class="skill-content">${escapeHtml(content.content)}</pre></div>` : '<div class="card"><p>无法读取 SKILL.md 内容</p></div>'}
    <button class="btn-outline mt-12" onclick="route('#/skills')">← 返回库</button>
  `);
}

// --- Install Matrix (with batch install) ---
async function renderMatrix() {
  const data = await api('/install-matrix');
  const platforms = data.platforms.filter(p => p.id !== 'central');
  render(`
    <h2>安装矩阵</h2>
    ${data.skills.length === 0 ? '<div class="card"><p>暂无 central skills。先扫描或导入 skill。</p></div>' : `
    <div class="card" style="margin-bottom:12px">
      <div style="display:flex;align-items:center;gap:12px">
        <label style="display:flex;align-items:center;gap:4px;font-size:13px">
          <input type="checkbox" id="select-all-skills" onchange="toggleAllSkills(this.checked)">
          全选 Skills
        </label>
        <label style="display:flex;align-items:center;gap:4px;font-size:13px">
          <input type="checkbox" id="select-all-platforms" onchange="toggleAllPlatforms(this.checked)">
          全选 Platforms
        </label>
        <button class="btn-primary" onclick="batchInstallSelected()" id="batch-btn">批量安装选中项</button>
        <span id="batch-result" style="font-size:13px;color:#86868b"></span>
      </div>
    </div>
    <div style="overflow-x:auto">
    <table>
      <thead><tr>
        <th><input type="checkbox" onchange="toggleAllSkills(this.checked)"></th>
        <th>Skill</th>
        ${platforms.map(p => `<th>${p.display_name}</th>`).join('')}
      </tr></thead>
      <tbody>
        ${data.skills.map(skill => `
          <tr>
            <td><input type="checkbox" class="skill-cb" data-skill="${skill.skill_id}"></td>
            <td><a href="#/skill/${skill.skill_id}" style="color:#0071e3;text-decoration:none;font-weight:500">${skill.name || skill.skill_id}</a></td>
            ${platforms.map(p => {
              const st = skill.platforms[p.id] || { status: 'not_installed' };
              const isInstalled = st.status === 'installed';
              return `<td>
                <div style="display:flex;align-items:center;gap:4px">
                  ${!isInstalled ? `<input type="checkbox" class="platform-cb" data-skill="${skill.skill_id}" data-agent="${p.id}">` : ''}
                  <span class="badge ${st.status}">${statusLabel(st)}</span>
                </div>
              </td>`;
            }).join('')}
          </tr>
        `).join('')}
      </tbody>
    </table>
    </div>`}
    <p style="font-size:12px;color:#86868b;margin-top:16px">${data.skills.length} central skills × ${platforms.length} 平台 — 勾选未安装的单元格，点击"批量安装"</p>
  `);
}

window.toggleAllSkills = function(checked) {
  document.querySelectorAll('.skill-cb').forEach(cb => cb.checked = checked);
};

window.toggleAllPlatforms = function(checked) {
  document.querySelectorAll('.platform-cb').forEach(cb => cb.checked = checked);
};

window.batchInstallSelected = async function() {
  const checks = document.querySelectorAll('.platform-cb:checked');
  if (checks.length === 0) {
    document.getElementById('batch-result').textContent = '请先勾选要安装的单元格';
    return;
  }
  const skillSet = new Set();
  const agentSet = new Set();
  checks.forEach(cb => {
    skillSet.add(cb.dataset.skill);
    agentSet.add(cb.dataset.agent);
  });
  const btn = document.getElementById('batch-btn');
  btn.textContent = '安装中...'; btn.disabled = true;
  try {
    const result = await apiAction('POST', '/installations/batch', {
      skill_ids: [...skillSet],
      agent_ids: [...agentSet],
    });
    const msg = `成功: ${result.succeeded.length}, 失败: ${result.failed.length}`;
    document.getElementById('batch-result').innerHTML =
      `<span style="color:${result.failed.length ? '#ff3b30' : '#34c759'}">${msg}</span>`;
    if (result.failed.length > 0) {
      console.log('Batch install failures:', result.failed);
    }
    setTimeout(() => route('#/matrix'), 2000);
  } catch (e) {
    document.getElementById('batch-result').textContent = '批量安装失败: ' + e.message;
  }
  btn.textContent = '批量安装选中项'; btn.disabled = false;
};

function statusLabel(s) {
  if (s.status === 'installed') return s.mode || 'installed';
  if (s.status === 'external') return '外部';
  return '未安装';
}

function escapeHtml(s) {
  const d = document.createElement('div');
  d.textContent = s;
  return d.innerHTML;
}

// --- Collections ---
async function renderCollections() {
  const [colls, platformsResp, skillsResp] = await Promise.all([
    fetch(`${API}/collections`),
    fetch(`${API}/platforms`),
    fetch(`${API}/skills`),
  ]);
  const collections = await colls.json();
  const platforms = (await platformsResp.json()).filter(p => p.id !== 'central' && p.is_detected);
  const allSkills = await skillsResp.json();
  const centralSkills = allSkills.filter(s => s.is_central);

  render(`
    <h2>技能集合</h2>

    <section class="card">
      <h3>创建新集合</h3>
      <div style="display:flex;gap:8px;margin-top:8px">
        <input id="new-coll-name" placeholder="集合名称" style="flex:1;max-width:240px;padding:6px 10px;border:1px solid #d2d2d7;border-radius:6px">
        <input id="new-coll-desc" placeholder="描述（可选）" style="flex:1;max-width:300px;padding:6px 10px;border:1px solid #d2d2d7;border-radius:6px">
        <button class="btn-primary" onclick="createCollection()">创建</button>
      </div>
    </section>

    <section class="card" style="margin-top:16px">
      <h3>导入集合 JSON</h3>
      <div style="margin-top:8px">
        <textarea id="import-json" rows="3" placeholder='{"name":"...","skills":["skill-a","skill-b"]}' style="width:100%;padding:8px;border:1px solid #d2d2d7;border-radius:6px;font-family:monospace;font-size:12px"></textarea>
        <button class="btn-outline" onclick="importCollectionJson()" style="margin-top:8px">导入</button>
      </div>
    </section>

    <section class="card" style="margin-top:16px">
      <h3>已有集合 (${collections.length})</h3>
      ${collections.length === 0 ? '<p style="color:#86868b">暂无集合。创建或导入一个。</p>' :
        collections.map(c => `
          <div style="padding:10px 0;border-bottom:1px solid #f0f0f2;display:flex;align-items:center;gap:12px">
            <div style="flex:1">
              <a href="#/collection/${c.id}" style="font-weight:600;color:#0071e3;text-decoration:none">${c.name}</a>
              <span style="color:#86868b;font-size:12px;margin-left:8px">${c.item_count || 0} skills</span>
            </div>
            ${c.description ? `<span style="color:#666;font-size:13px">${c.description.slice(0,60)}</span>` : ''}
            <button class="btn-sm btn-outline" onclick="deleteCollection('${c.id}')" style="color:#ff3b30">删除</button>
          </div>
        `).join('')}
    </section>

    ${centralSkills.length > 0 && platforms.length > 0 ? `
    <section class="card" style="margin-top:16px">
      <h3>快速批量安装</h3>
      <p style="color:#86868b;font-size:13px;margin-bottom:8px">选择多个 Skill 和多个目标平台，一键批量安装</p>
      <div style="display:flex;gap:16px;flex-wrap:wrap">
        <div style="flex:1;min-width:200px">
          <label style="font-size:12px;color:#86868b;display:block;margin-bottom:4px">Skills</label>
          <div style="max-height:160px;overflow-y:auto;border:1px solid #e5e5e7;border-radius:6px;padding:6px">
            ${centralSkills.map(s => `
              <label style="display:block;font-size:13px;padding:2px 0">
                <input type="checkbox" class="quick-skill" value="${s.id}"> ${s.name || s.id}
              </label>
            `).join('')}
          </div>
        </div>
        <div style="min-width:160px">
          <label style="font-size:12px;color:#86868b;display:block;margin-bottom:4px">目标平台</label>
          <div style="border:1px solid #e5e5e7;border-radius:6px;padding:6px">
            ${platforms.map(p => `
              <label style="display:block;font-size:13px;padding:2px 0">
                <input type="checkbox" class="quick-agent" value="${p.id}"> ${p.display_name}
              </label>
            `).join('')}
          </div>
        </div>
      </div>
      <button class="btn-primary" onclick="quickBatchInstall()" style="margin-top:12px">批量安装</button>
      <span id="quick-result" style="margin-left:12px;font-size:13px"></span>
    </section>` : ''}
  `);
}

window.createCollection = async function() {
  const name = document.getElementById('new-coll-name').value.trim();
  if (!name) return alert('请输入集合名称');
  const desc = document.getElementById('new-coll-desc').value.trim();
  try {
    await apiAction('POST', '/collections', { name, description: desc });
    route('#/collections');
  } catch (e) { alert('创建失败: ' + e.message); }
};

window.deleteCollection = async function(id) {
  if (!confirm('确认删除此集合？')) return;
  try {
    await apiAction('DELETE', `/collections/${id}`);
    route('#/collections');
  } catch (e) { alert('删除失败: ' + e.message); }
};

window.importCollectionJson = async function() {
  const text = document.getElementById('import-json').value.trim();
  if (!text) return;
  try {
    const data = JSON.parse(text);
    const r = await apiAction('POST', '/collections/import', { data });
    alert(`导入成功: ${r.name}, 已导入: ${r.imported.length}, 跳过: ${r.skipped.length}`);
    route('#/collections');
  } catch (e) { alert('导入失败: ' + e.message); }
};

window.quickBatchInstall = async function() {
  const skills = [...document.querySelectorAll('.quick-skill:checked')].map(cb => cb.value);
  const agents = [...document.querySelectorAll('.quick-agent:checked')].map(cb => cb.value);
  if (skills.length === 0 || agents.length === 0) {
    document.getElementById('quick-result').textContent = '请选择至少一个 Skill 和一个平台';
    return;
  }
  const el = document.getElementById('quick-result');
  el.textContent = '安装中...';
  try {
    const r = await apiAction('POST', '/installations/batch', { skill_ids: skills, agent_ids: agents });
    el.innerHTML = `<span style="color:${r.failed.length ? '#ff3b30' : '#34c759'}">成功: ${r.succeeded.length}, 失败: ${r.failed.length}</span>`;
  } catch (e) { el.textContent = '安装失败: ' + e.message; }
};

// --- Collection Detail ---
async function renderCollectionDetail(id) {
  const [coll, platformsResp, skillsResp] = await Promise.all([
    fetch(`${API}/collections/${id}`),
    fetch(`${API}/platforms`),
    fetch(`${API}/skills`),
  ]);
  if (!coll.ok) return showError('集合不存在');
  const c = await coll.json();
  const platforms = (await platformsResp.json()).filter(p => p.id !== 'central' && p.is_detected);
  const allSkills = (await skillsResp.json()).filter(s => s.is_central);
  const itemIds = new Set((c.items || []).map(i => i.skill_id));
  const availableSkills = allSkills.filter(s => !itemIds.has(s.id));

  render(`
    <h2>${c.name}</h2>
    <div class="card">
      <h3>基本信息</h3>
      <div class="detail-grid">
        <div class="detail-row"><div class="label">ID</div><div class="value">${c.id}</div></div>
        <div class="detail-row"><div class="label">描述</div><div class="value">${c.description || '-'}</div></div>
        <div class="detail-row"><div class="label">创建时间</div><div class="value">${c.created_at?.slice(0,19).replace('T',' ') || '-'}</div></div>
        <div class="detail-row"><div class="label">Skills 数量</div><div class="value">${(c.items || []).length}</div></div>
      </div>
    </div>

    <section class="card" style="margin-top:16px">
      <h3>集合中的 Skills</h3>
      ${(c.items || []).length === 0 ? '<p style="color:#86868b">集合为空，添加一些 Skill 吧。</p>' :
        (c.items || []).map(item => `
          <div style="padding:8px 0;border-bottom:1px solid #f0f0f2;display:flex;align-items:center;gap:8px">
            <a href="#/skill/${item.skill_id}" style="font-weight:500;color:#0071e3;text-decoration:none;flex:1">${item.skill_id}</a>
            <button class="btn-sm btn-outline" onclick="removeCollItem('${id}','${item.skill_id}')" style="color:#ff3b30">移除</button>
          </div>
        `).join('')}
      ${availableSkills.length > 0 ? `
      <div style="margin-top:12px;display:flex;gap:8px;align-items:center">
        <select id="add-skill-select" style="padding:6px 10px;border:1px solid #d2d2d7;border-radius:6px;flex:1;max-width:280px">
          ${availableSkills.map(s => `<option value="${s.id}">${s.name || s.id}</option>`).join('')}
        </select>
        <button class="btn-primary btn-sm" onclick="addCollItem('${id}')">添加到集合</button>
      </div>` : ''}
    </section>

    <section class="card" style="margin-top:16px">
      <h3>一键安装到平台</h3>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        ${platforms.map(p => `
          <label style="font-size:13px;display:flex;align-items:center;gap:4px">
            <input type="checkbox" class="coll-install-agent" value="${p.id}"> ${p.display_name}
          </label>
        `).join('')}
        <button class="btn-primary" onclick="installCollection('${id}')" id="coll-install-btn">安装</button>
        <span id="coll-install-result" style="font-size:13px"></span>
      </div>
    </section>

    <section class="card" style="margin-top:16px">
      <h3>导出 / 导入</h3>
      <div style="display:flex;gap:12px;align-items:center">
        <button class="btn-outline" onclick="exportCollection('${id}')">导出 JSON</button>
        <span id="export-output" style="font-size:12px;color:#86868b"></span>
      </div>
      <div id="export-json-box" style="display:none;margin-top:12px">
        <textarea id="export-json-text" rows="4" readonly style="width:100%;font-family:monospace;font-size:12px;padding:8px;border:1px solid #d2d2d7;border-radius:6px"></textarea>
        <button class="btn-outline btn-sm" onclick="copyExportJson()" style="margin-top:4px">复制到剪贴板</button>
      </div>
    </section>

    <button class="btn-outline mt-12" onclick="route('#/collections')">← 返回集合列表</button>
  `);
}

window.addCollItem = async function(collId) {
  const sel = document.getElementById('add-skill-select');
  const skillId = sel.value;
  if (!skillId) return;
  try {
    await apiAction('POST', `/collections/${collId}/items`, { skill_id: skillId });
    route(`#/collection/${collId}`);
  } catch (e) { alert('添加失败: ' + e.message); }
};

window.removeCollItem = async function(collId, skillId) {
  try {
    await apiAction('DELETE', `/collections/${collId}/items/${skillId}`);
    route(`#/collection/${collId}`);
  } catch (e) { alert('移除失败: ' + e.message); }
};

window.installCollection = async function(collId) {
  const agents = [...document.querySelectorAll('.coll-install-agent:checked')].map(cb => cb.value);
  if (agents.length === 0) {
    document.getElementById('coll-install-result').textContent = '请选择目标平台';
    return;
  }
  const btn = document.getElementById('coll-install-btn');
  btn.textContent = '安装中...'; btn.disabled = true;
  try {
    const r = await apiAction('POST', `/collections/${collId}/install`, { agent_ids: agents });
    const el = document.getElementById('coll-install-result');
    el.innerHTML = `<span style="color:${r.failed?.length ? '#ff3b30' : '#34c759'}">成功: ${r.succeeded?.length || 0}, 失败: ${r.failed?.length || 0}</span>`;
  } catch (e) {
    document.getElementById('coll-install-result').textContent = '安装失败: ' + e.message;
  }
  btn.textContent = '安装'; btn.disabled = false;
};

window.exportCollection = async function(collId) {
  try {
    const r = await fetch(`${API}/collections/${collId}/export`);
    const data = await r.json();
    document.getElementById('export-json-text').value = JSON.stringify(data, null, 2);
    document.getElementById('export-json-box').style.display = 'block';
  } catch (e) { alert('导出失败: ' + e.message); }
};

window.copyExportJson = function() {
  const text = document.getElementById('export-json-text').value;
  navigator.clipboard.writeText(text).then(
    () => { document.getElementById('export-output').textContent = '已复制'; },
    () => { document.getElementById('export-output').textContent = '复制失败'; }
  );
};
