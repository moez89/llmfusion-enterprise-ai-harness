"""Operator console for LLM Fusion (enterprise trial).

Serves a single same-origin HTML page at /fusion-admin that drives the
existing /v1/admin/* API. No build step, no CDN — works on Railway as-is.

The operator pastes the deployment gateway key into the page; it is kept in
sessionStorage only (never sent anywhere except as the Authorization header
to this same origin) and cleared on tab close.
"""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(include_in_schema=False)

_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LLM Fusion — Operator Console</title>
<style>
  :root { --blue:#4a90e2; --ink:#1c2733; --mut:#5b6b7c; --line:#dfe6ee; --bg:#f7fafc; --card:#fff;
          --ok:#1d7a46; --bad:#b3261e; }
  * { box-sizing:border-box } body { margin:0; font:14px/1.5 system-ui,Segoe UI,Roboto,sans-serif;
        color:var(--ink); background:var(--bg) }
  header { background:#fff; border-bottom:1px solid var(--line); padding:12px 20px;
        display:flex; gap:12px; align-items:center }
  header h1 { font-size:16px; margin:0 } header .sub { color:var(--mut) }
  main { max-width:1080px; margin:0 auto; padding:20px }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px;
        padding:16px; margin-bottom:16px }
  .card h2 { font-size:14px; margin:0 0 10px; text-transform:uppercase; letter-spacing:.04em;
        color:var(--mut) }
  input,select,button { font:inherit; padding:7px 10px; border:1px solid var(--line);
        border-radius:7px; background:#fff }
  button { background:var(--blue); color:#fff; border:none; cursor:pointer }
  button.ghost { background:#fff; color:var(--blue); border:1px solid var(--blue) }
  button.danger { background:#fff; color:var(--bad); border:1px solid var(--bad) }
  button:disabled { opacity:.5; cursor:default }
  .row { display:flex; gap:8px; flex-wrap:wrap; align-items:center; margin-bottom:8px }
  table { width:100%; border-collapse:collapse; font-size:13px }
  th,td { text-align:left; padding:7px 8px; border-bottom:1px solid var(--line); vertical-align:top }
  th { color:var(--mut); font-weight:600 }
  .pill { display:inline-block; padding:1px 9px; border-radius:99px; font-size:12px }
  .pill.on { background:#e6f4ec; color:var(--ok) } .pill.off { background:#fdecea; color:var(--bad) }
  #banner { display:none; margin:0 0 12px; padding:9px 12px; border-radius:8px;
        background:#fdecea; color:var(--bad); border:1px solid #f5c6c2 }
  code, .mono { font-family:ui-monospace,Consolas,monospace; font-size:12px }
  .kv { display:grid; grid-template-columns:auto 1fr; gap:4px 14px }
  .kv b { color:var(--mut); font-weight:600 }
  details pre { background:#0f1720; color:#d7e3ee; padding:10px; border-radius:8px;
        overflow:auto; max-height:340px }
</style>
</head>
<body>
<header>
  <h1>LLM Fusion</h1><span class="sub">Operator Console — audit · vault · orgs · BYOK</span>
</header>
<main>
  <div id="banner"></div>

  <div class="card">
    <h2>Connect</h2>
    <div class="row">
      <input id="key" type="password" placeholder="FUSION_GATEWAY_KEY" style="min-width:320px">
      <button id="connect">Connect</button>
      <button id="forget" class="ghost">Forget key</button>
      <span class="sub" id="connState"></span>
    </div>
    <div class="sub">The key stays in this tab (sessionStorage) and is only sent as the
      Authorization header to this same origin.</div>
  </div>

  <div class="card">
    <h2>Audit chain</h2>
    <div class="kv" id="audit"></div>
    <div class="row" style="margin-top:10px">
      <button id="export" class="ghost">Download export (JSON)</button>
      <button id="refresh" class="ghost">Refresh</button>
    </div>
  </div>

  <div class="card">
    <h2>Vault sessions</h2>
    <table><thead><tr><th>session</th><th>tokens</th></tr></thead>
      <tbody id="vault"></tbody></table>
  </div>

  <div class="card">
    <h2>Usage by org (PAYG attribution)</h2>
    <table><thead><tr><th>org</th><th>model</th><th>requests</th>
      <th>prompt tokens</th><th>completion tokens</th></tr></thead>
      <tbody id="usage"></tbody></table>
  </div>

  <div class="card">
    <h2>Orgs</h2>
    <div class="row">
      <input id="newOrg" placeholder="org id (e.g. acme)">
      <input id="newOrgName" placeholder="display name">
      <button id="createOrg">Create org</button>
    </div>
    <table><thead><tr>
      <th>org</th><th>status</th><th>gateway key</th><th>BYOK</th><th>actions</th>
    </tr></thead><tbody id="orgs"></tbody></table>
  </div>
</main>
<script>
const $ = s => document.querySelector(s);
const KEY = () => sessionStorage.getItem('fgw_key') || '';
const setKey = v => v ? sessionStorage.setItem('fgw_key', v) : sessionStorage.removeItem('fgw_key');
// All values interpolated below come from the same-origin admin API and are
// operator-entered; escape them anyway so a rogue org_id/display_name cannot
// inject markup into the console.
const esc = s => String(s ?? '').replace(/[&<>"']/g,
  c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function banner(msg){ const b=$('#banner'); if(!msg){b.style.display='none';return;}
  b.style.display='block'; b.textContent=msg; }

async function api(path, opts={}){
  const headers = { ...(opts.json ? {'Content-Type':'application/json'} : {}) };
  if (KEY()) headers['Authorization'] = 'Bearer ' + KEY();
  const r = await fetch(path, { ...opts, headers,
    body: opts.json ? JSON.stringify(opts.json) : undefined });
  const text = await r.text();
  let body; try { body = JSON.parse(text); } catch { body = text; }
  if (!r.ok) throw new Error((body && body.error && body.error.message) || r.status + ' ' + text.slice(0,140));
  return body;
}

async function loadAll(){
  banner('');
  const st = await api('/v1/admin/audit/status');
  $('#audit').innerHTML =
    `<b>store</b><span>${esc(st.store)}</span><b>rows</b><span>${esc(st.rows)}</span>` +
    `<b>chain valid</b><span>${st.valid ? 'yes (full recompute)' : 'NO — seq ' + esc(st.first_bad_seq)}</span>` +
    `<b>verified rows</b><span>${esc(st.verified_rows ?? st.rows)}</span>` +
    `<b>head</b><span class="mono">${esc((st.head||'').slice(0,24))}…</span>`;
  $('#connState').textContent = 'connected';

  const us = await api('/v1/admin/usage');
  $('#usage').innerHTML = (us.orgs||[]).map(u =>
    `<tr><td class="mono">${esc(u.org_id)}</td><td>${esc(u.model)}</td><td>${esc(u.requests)}</td>` +
    `<td>${esc(u.prompt_tokens)}</td><td>${esc(u.completion_tokens)}</td></tr>`).join('')
    || '<tr><td colspan="5">no usage yet</td></tr>';

  const vs = await api('/v1/admin/vault/stats');
  $('#vault').innerHTML = (vs.sessions||[]).map(s =>
    `<tr><td class="mono">${esc(s.session_key)}</td><td>${esc(s.tokens)}</td></tr>`).join('')
    || '<tr><td colspan="2">no sessions</td></tr>';

  const og = await api('/v1/admin/orgs');
  $('#orgs').innerHTML = (og.orgs||[]).map(o => `<tr>
    <td><b>${esc(o.org_id)}</b><br><span class="sub">${esc(o.display_name||'')}</span></td>
    <td><span class="pill ${o.enabled?'on':'off'}">${o.enabled?'enabled':'disabled'}</span></td>
    <td class="mono">${esc(o.gateway_key_masked)}</td>
    <td>${o.byok_configured ? 'configured' : 'platform pool'}</td>
    <td>
      <button class="ghost" data-act="rotate" data-org="${esc(o.org_id)}">rotate key</button>
      <button class="ghost" data-act="byok" data-org="${esc(o.org_id)}">set BYOK</button>
      <button class="danger" data-act="clearByok" data-org="${esc(o.org_id)}">clear BYOK</button>
      <button class="ghost" data-act="toggle" data-org="${esc(o.org_id)}" data-on="${!o.enabled}">
        ${o.enabled?'disable':'enable'}</button>
    </td></tr>`).join('') || '<tr><td colspan="5">no orgs yet — create one above</td></tr>';
}

// Delegated handlers — org ids travel in data-org, never interpolated into JS.
$('#orgs').addEventListener('click', async ev => {
  const btn = ev.target.closest('button[data-act]');
  if (!btn) return;
  const id = btn.dataset.org;
  try {
    if (btn.dataset.act === 'rotate') await rotate(id);
    else if (btn.dataset.act === 'byok') await byok(id);
    else if (btn.dataset.act === 'clearByok') await clearByok(id);
    else if (btn.dataset.act === 'toggle') await toggle(id, btn.dataset.on === 'true');
  } catch(e) { banner(e.message); }
});

window.rotate = async id => {
  const r = await api(`/v1/admin/orgs/${id}/rotate`, {method:'POST'});
  prompt('NEW gateway key (shown once — copy it into the customer config):', r.gateway_key);
  loadAll();
};
window.byok = async id => {
  const k = prompt('Provider API key to store encrypted for this org (empty cancels):');
  if (k === null || k === '') return;
  await api(`/v1/admin/orgs/${id}/byok`, {method:'PUT', json:{api_key:k}});
  loadAll();
};
window.clearByok = async id => {
  if (!confirm('Clear BYOK for ' + id + '? The org falls back to the platform pool.')) return;
  await api(`/v1/admin/orgs/${id}/byok`, {method:'DELETE'});
  loadAll();
};
window.toggle = async (id, on) => {
  await api(`/v1/admin/orgs/${id}/${on?'enable':'disable'}`, {method:'POST'});
  loadAll();
};

$('#connect').onclick = async () => { setKey($('#key').value.trim()); $('#key').value='';
  try { await loadAll(); } catch(e){ banner('Connect failed: ' + e.message); } };
$('#forget').onclick = () => { setKey(''); $('#connState').textContent=''; $('#key').value=''; };
$('#refresh').onclick = () => loadAll().catch(e=>banner(e.message));
$('#export').onclick = async () => {
  const r = await api('/v1/admin/audit/export?limit=5000');
  const blob = new Blob([JSON.stringify(r,null,2)], {type:'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'fusion-audit-export.json'; a.click();
};
$('#createOrg').onclick = async () => {
  const id = $('#newOrg').value.trim(); if(!id) return;
  const r = await api('/v1/admin/orgs', {method:'POST',
    json:{org_id:id, display_name:$('#newOrgName').value.trim()}});
  prompt('Org created. Gateway key (shown once — copy it into the customer config):',
    r.gateway_key || '(org already existed — rotate to issue a new key)');
  $('#newOrg').value=''; $('#newOrgName').value=''; loadAll();
};

if (KEY()) loadAll().catch(e=>banner(e.message));
</script>
</body>
</html>
"""


@router.get("/fusion-admin", response_class=HTMLResponse)
async def fusion_admin_page() -> HTMLResponse:
    return HTMLResponse(_PAGE)
