"""Single-file chat UI served at the root path."""
_UI_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WB AI</title>
<style>
:root{--bg:#0d0f14;--panel:#151922;--panel2:#1c2230;--text:#e6e9ef;--muted:#8b95a7;--accent:#5b8def;--border:#232a38;--danger:#e05b6b}
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--text);height:100vh;display:flex}
aside{width:260px;min-width:260px;background:var(--panel);border-right:1px solid var(--border);display:flex;flex-direction:column}
main{flex:1;display:flex;flex-direction:column;min-width:0}
header{padding:14px 18px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:10px}
header h1{font-size:16px;margin:0;font-weight:600}
header .dot{width:8px;height:8px;border-radius:50%;background:#4ade80}
#convList{flex:1;overflow:auto;padding:8px}
.convItem{padding:8px 10px;border-radius:8px;cursor:pointer;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.convItem:hover{background:var(--panel2)}
.convItem.active{background:var(--panel2);border:1px solid var(--border)}
#newConv{background:var(--accent);color:#fff;border:0;border-radius:8px;padding:10px;cursor:pointer;margin:10px;font-weight:500}
.panel{width:280px;min-width:280px;background:var(--panel);border-left:1px solid var(--border);display:flex;flex-direction:column;overflow-y:auto}
.panel section{padding:12px;border-bottom:1px solid var(--border)}
.panel h3{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:0 0 8px}
.skill,.plugin{display:flex;align-items:center;gap:8px;padding:6px 0;font-size:13px;cursor:pointer}
.skill input,.plugin input{accent-color:var(--accent)}
.skill span,.plugin span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#messages{flex:1;overflow-y:auto;padding:20px;display:flex;flex-direction:column;gap:14px}
.msg{max-width:80%;padding:10px 14px;border-radius:14px;font-size:14px;line-height:1.5;white-space:pre-wrap;word-wrap:break-word}
.msg.user{align-self:flex-end;background:var(--accent);color:#fff;border-radius:14px 14px 4px 14px}
.msg.assistant{align-self:flex-start;background:var(--panel2);border:1px solid var(--border);border-radius:14px 14px 14px 4px}
.msg.system{background:transparent;border:1px dashed var(--border);color:var(--muted);align-self:center;max-width:90%}
#composer{display:flex;gap:10px;padding:12px 16px;border-top:1px solid var(--border);align-items:flex-end}
#composer textarea{flex:1;background:var(--panel2);border:1px solid var(--border);color:var(--text);border-radius:10px;padding:10px 12px;resize:none;min-height:44px;font:inherit}
#send{background:var(--accent);border:0;color:#fff;border-radius:10px;padding:10px 18px;cursor:pointer;font-weight:500}
#send:disabled{opacity:.5;cursor:default}
#meta{font-size:11px;color:var(--muted)}
select,button.small{background:var(--panel2);border:1px solid var(--border);color:var(--text);border-radius:8px;padding:6px 10px;font-size:13px;cursor:pointer}
.actions{display:flex;gap:8px;flex-wrap:wrap}
@media(max-width:900px){aside,.panel{display:none}}
</style>
</head>
<body>
<aside>
  <div style="padding:14px;font-weight:600">WB AI</div>
  <button id="newConv">+ New chat</button>
  <div id="convList"></div>
</aside>
<main>
  <header>
    <span class="dot"></span>
    <strong id="title">WB AI</strong>
    <span id="meta"></span>
    <span style="flex:1"></span>
    <select id="modelSelect"></select>
  </header>
  <div id="messages"></div>
  <div id="composer">
    <textarea id="input" placeholder="Message WB AI (Ctrl+Enter to send)" rows="1"></textarea>
    <button id="send">Send</button>
  </div>
</main>
<aside class="panel">
  <section>
    <h3>Models</h3>
    <div class="actions" id="modelList"></div>
  </section>
  <section>
    <h3>Skills</h3>
    <div id="skillsList"></div>
  </section>
  <section>
    <h3>Plugins</h3>
    <div id="pluginsList"></div>
  </section>
  <section>
    <h3>Library</h3>
    <div class="actions" id="libList"></div>
  </section>
</aside>
<script>
const $ = s => document.querySelector(s);
const state = {convId: null, model: null, skills: [], plugins: [], models: []};
const esc = s => String(s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));

async function api(path, opts={}) {
  const r = await fetch(path, {headers: {'Content-Type':'application/json'}, ...opts});
  if (!r.ok) throw new Error(await r.text());
  return r.status === 204 ? null : r.json();
}

async function loadModels() {
  state.models = await api('/api/models');
  const sel = $('#modelSelect');
  sel.innerHTML = '';
  for (const m of state.models) {
    const o = document.createElement('option');
    o.value = m.id; o.textContent = m.name + ' [' + m.state + ']';
    sel.appendChild(o);
  }
  if (state.models.length) { state.model = state.model || state.models[0].id; sel.value = state.model; }
  renderModelList();
}

async function loadSkills() { state.skills = await api('/api/skills'); renderSkills(); }
async function loadPlugins() { state.plugins = await api('/api/plugins'); renderPlugins(); }
async function loadLibrary() {
  const items = await api('/api/library');
  $('#libList').innerHTML = items.slice(0, 8).map(i =>
    `<div class="skill" style="cursor:pointer" onclick="openFile('${i.path}')"><span>${esc(i.title)}</span><em>${i.kind}</em></div>`
  ).join('') || '<div style="font-size:12px;color:#8b95a7">empty</div>';
}

function renderModelList() {
  $('#modelList').innerHTML = state.models.map(m =>
    `<div class="skill" style="cursor:pointer" onclick="loadModel('${m.id}')">
      <span>${esc(m.name)}</span><em>${m.backend}</em></div>`).join('');
}
async function loadModel(id) {
  await api('/api/models/' + encodeURIComponent(id) + '/load', {method:'POST'});
  await loadModels();
}
function renderSkills() {
  $('#skillsList').innerHTML = state.skills.map(s => `
    <label class="skill"><input type="checkbox" ${s.enabled ? 'checked' : ''}
      onchange="toggleSkill('${s.id}', this.checked)">
      <span>${esc(s.name)}</span></label>`).join('') || '<div style="font-size:12px;color:#8b95a7">no skills</div>';
}
async function toggleSkill(id, on) {
  const cur = state.skills.find(s => s.id === id);
  await api(`/api/skills/${id}/toggle`, {method:'POST'});
  await loadSkills();
}
function renderPlugins() {
  $('#pluginsList').innerHTML = state.plugins.map(p => `
    <label class="plugin"><input type="checkbox" ${p.manifest.enabled ? 'checked' : ''}
      onchange="togglePlugin('${p.id}', this.checked)">
      <span>${esc(p.name)}</span></label>`).join('') || '<div style="font-size:12px;color:#8b95a7">no plugins</div>';
}
async function togglePlugin(id, on) {
  await api(`/api/plugins/${id}/toggle`, {method:'POST'});
  await loadPlugins();
}
async function loadConversations() {
  const convs = await api('/api/conversations');
  $('#convList').innerHTML = convs.slice(0, 30).map(c =>
    `<div class="convItem ${c.id === state.convId ? 'active' : ''}" onclick="openConv('${c.id}')">${esc(c.title)}</div>`).join('');
}
function openConv(id) { state.convId = id; loadMessages(); loadConversations(); }
function newChat() { state.convId = null; $('#messages').innerHTML = ''; $('#title').textContent = 'WB AI'; loadConversations(); }

async function loadMessages() {
  if (!state.convId) return;
  const c = await api('/api/conversations/' + state.convId);
  $('#title').textContent = c.title;
  renderMessages(c.messages);
}
function renderMessages(msgs) {
  const box = $('#messages');
  box.innerHTML = '';
  for (const m of msgs) {
    const d = document.createElement('div');
    d.className = 'msg ' + (m.role === 'user' ? 'user' : 'assistant');
    d.textContent = m.content;
    box.appendChild(d);
  }
  box.scrollTop = box.scrollHeight;
}
$('#newConv').onclick = newChat;
$('#send').onclick = send;
$('#input').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } });
$('#modelSelect').onchange = e => { state.model = e.target.value; };

async function send() {
  const text = $('#input').value.trim();
  if (!text) return;
  if (!state.model) { alert('No model loaded. Add one in Models first.'); return; }
  $('#input').value = '';
  const box = $('#messages');
  box.innerHTML += `<div class="msg user"></div>`;
  const lastUser = box.lastChild;
  lastUser.textContent = text;
  box.innerHTML += `<div class="msg assistant">...</div>`;
  const lastAsst = box.lastChild;
  box.scrollTop = box.scrollHeight;
  $('#send').disabled = true;
  try {
    const body = {model: state.model, message: text, conversation_id: state.convId};
    const c = await api('/api/chat', {method:'POST', body: JSON.stringify(body)});
    lastUser.textContent = text;
    lastAsst.textContent = c.message.content;
    state.convId = c.conversation_id;
    await loadConversations();
  } catch (err) {
    lastAsst.textContent = 'Error: ' + err.message;
  } finally {
    $('#send').disabled = false;
    box.scrollTop = box.scrollHeight;
  }
}

async function refresh() { await Promise.all([loadModels(), loadSkills(), loadPlugins(), loadLibrary()]); }
refresh();
loadConversations();
setInterval(loadModels, 10000);
</script>
</body>
</html>
"""
