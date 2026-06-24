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
  render(`<h2>发现 Agent</h2><div class="loading"><button class="btn-primary" onclick="runDiscover()">开始扫描</button><p style="margin-top:12px;color:#86868b">扫描 Home 目录下未识别的 Skills 目录</p></div>`);
}

window.runDiscover = async function() {
  render(`<h2>发现 Agent</h2><div class="loading">扫描中...</div>`);
  try {
    const r = await apiAction('POST', '/discover/scan');
    const all = r.candidates || [];
    render(`
      <h2>发现 Agent</h2>
      ${all.length === 0 ? '<div class="card"><p>没有发现新的 Agent 目录。</p></div>' : `
      <div class="card">
        <p style="margin-bottom:12px">发现 <strong>${all.length}</strong> 个未识别的 Agent 目录：</p>
        ${all.map(a => `
          <div class="flex" style="padding:8px 0;border-bottom:1px solid #f0f0f2" data-aid="${a.agent_id}">
            <span style="flex:1">
              <strong>${a.display_name}</strong>
              <div style="font-size:12px;color:#86868b">${a.global_skills_dir} (${a.skill_count}个skill)</div>
            </span>
            <button class="btn-sm btn-outline" onclick="removeAgent('${a.agent_id}')" style="color:#ff3b30">× 移除</button>
          </div>
        `).join('')}
      </div>
      <button class="btn-primary" onclick="confirmAll()">确认添加全部 ${all.length} 个</button>
      `}
    `);
  } catch (e) { showError('扫描失败: ' + e.message); }
};

window.removeAgent = async function(id) {
  await apiAction('POST', '/discover/confirm', { agent_ids: [], remove_ids: [id] });
  runDiscover();
};

window.confirmAll = async function() {
  const r = await apiAction('POST', '/discover/scan');
  const ids = (r.candidates || []).map(a => a.agent_id);
  if (ids.length === 0) return route('#/platforms');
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

// --- Install Matrix ---
async function renderMatrix() {
  const data = await api('/install-matrix');
  const platforms = data.platforms.filter(p => p.id !== 'central');
  render(`
    <h2>安装矩阵</h2>
    ${data.skills.length === 0 ? '<div class="card"><p>暂无 central skills。先扫描或导入 skill。</p></div>' : `
    <div style="overflow-x:auto">
    <table>
      <thead><tr><th>Skill</th>${platforms.map(p => `<th>${p.display_name}</th>`).join('')}</tr></thead>
      <tbody>
        ${data.skills.map(skill => `
          <tr>
            <td><a href="#/skill/${skill.skill_id}" style="color:#0071e3;text-decoration:none;font-weight:500">${skill.name || skill.skill_id}</a></td>
            ${platforms.map(p => {
              const st = skill.platforms[p.id] || { status: 'not_installed' };
              return `<td><span class="badge ${st.status}">${statusLabel(st)}</span></td>`;
            }).join('')}
          </tr>
        `).join('')}
      </tbody>
    </table>
    </div>`}
    <p style="font-size:12px;color:#86868b;margin-top:16px">${data.skills.length} central skills × ${platforms.length} 平台</p>
  `);
}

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
