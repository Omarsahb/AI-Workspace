"""Single-file chat UI served at the root path (Claude-style)."""
_UI_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WB AI</title>
<style>
:root{
  --bg:#ffffff; --sidebar:#f7f7f5; --chat:#ffffff; --text:#1f2328; --muted:#6b7280;
  --border:#e5e5e5; --hover:#f1f1f1; --accent:#0b6bcb; --accent-hover:#0a5fb0;
  --bubble:#f4f4f4; --user-bg:#0b6bcb; --user-text:#ffffff; --radius:16px;
}
*{box-sizing:border-box}
html,body{height:100%;margin:0}
body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
     background:var(--chat);color:var(--text);font-size:15px;line-height:1.55;overflow:hidden}
.app{display:flex;height:100vh;width:100vw}
/* ---- sidebar ---- */
.sidebar{width:280px;flex:0 0 280px;background:var(--sidebar);border-right:1px solid var(--border);
  display:flex;flex-direction:column;transition:width .18s ease;overflow:hidden}
.sidebar.collapsed{width:0;flex:0 0 0;border-right:0}
.sidebar .top{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--border)}
.logo{font-weight:700;font-size:15px;letter-spacing:-.01em;white-space:nowrap}
.sidebar .newbtn{margin:10px 12px;background:var(--hover);border:1px solid transparent;color:var(--text);
  border-radius:8px;padding:9px 12px;font-size:14px;cursor:pointer;text-align:left;font-weight:500}
.sidebar .newbtn:hover{background:#e9e9e9}
.sidebar .nav{flex:1;overflow:auto;padding:8px}
.navLabel{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);
  padding:12px 10px 6px;font-weight:600}
.conv{padding:7px 10px;border-radius:8px;font-size:13.5px;cursor:pointer;display:flex;gap:8px;
  align-items:center;white-space:nowrap;overflow:hidden}
.conv:hover{background:var(--hover)}
.conv.active{background:var(--hover);font-weight:500}
.conv .ico{opacity:.6;font-size:12px;width:14px;text-align:center}
.conv .txt{overflow:hidden;text-overflow:ellipsis}
.sidebar .foot{padding:10px;border-top:1px solid var(--border);font-size:11.5px;color:var(--muted)}
/* ---- main ---- */
.main{flex:1;display:flex;flex-direction:column;min-width:0;position:relative}
.topbar{height:52px;flex:0 0 52px;display:flex;align-items:center;gap:10px;padding:0 14px;
  border-bottom:1px solid var(--border);background:var(--chat)}
.topbar .menu{width:34px;height:34px;border:0;background:transparent;border-radius:8px;cursor:pointer;
  font-size:18px;display:none;color:var(--text)}
.topbar .title{font-size:14px;font-weight:600;flex:1;white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis}
.topbar .pill{font-size:12px;color:var(--muted);background:var(--hover);border-radius:999px;
  padding:4px 10px;white-space:nowrap}
.modelselect{font-size:13px;padding:6px 8px;border:1px solid var(--border);border-radius:8px;
  background:var(--chat);color:var(--text);cursor:pointer}
.messages{flex:1;overflow-y:auto;padding:24px 0 20px;scroll-behavior:smooth}
.messages-inner{max-width:760px;margin:0 auto;padding:0 24px;display:flex;flex-direction:column;gap:22px}
.empty{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;
  padding:48px 24px 32px;gap:10px;flex:1}
.empty h1{font-size:26px;font-weight:650;letter-spacing:-.02em;margin:0}
.empty p{color:var(--muted);font-size:14px;max-width:460px;margin:0}
.suggest{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;
  max-width:760px;margin:26px auto 0;padding:0 24px;width:100%}
.suggest button{text-align:left;background:var(--chat);border:1px solid var(--border);
  border-radius:var(--radius);padding:12px 14px;cursor:pointer;font-size:13.5px;line-height:1.4;
  color:var(--text)}
.suggest button:hover{border-color:#c9c9c9;background:var(--hover)}
/* ---- messages ---- */
.msg{display:flex;flex-direction:column;gap:6px;min-width:0}
.msg .who{font-size:12px;color:var(--muted);font-weight:500}
.bubble{display:inline-block;max-width:100%;white-space:pre-wrap;word-wrap:break-word;
  overflow-wrap:anywhere;border-radius:var(--radius);padding:12px 15px;font-size:15px;
  line-height:1.55;position:relative}
.bubble.user{background:var(--user-bg);color:var(--user-text);border-top-right-radius:4px}
.bubble.assistant{background:var(--bubble);border:1px solid var(--border);border-top-left-radius:4px}
.bubble.user p,.bubble.assistant p{margin:0}
.bubble.assistant .mc{border:1px solid var(--border);border-radius:12px;padding:12px;margin:10px 0}
.bubble.assistant .mc code{background:#e9e9e9;padding:1px 4px;border-radius:4px;font-size:13px}
.bubble.assistant pre{background:#1f2328;color:#e6e6e6;padding:12px;border-radius:12px;
  overflow:auto;font-size:13px}
.bubble.assistant pre code{background:none;padding:0;color:inherit}
.bubble.assistant table{border-collapse:collapse;margin:10px 0;font-size:14px}
.bubble.assistant th,.bubble.assistant td{border:1px solid var(--border);padding:6px 10px;text-align:left}
.bubble.assistant blockquote{border-left:3px solid var(--border);margin:10px 0;padding:2px 12px;color:var(--muted)}
.bubble.assistant img{max-width:100%;border-radius:12px;border:1px solid var(--border)}
.bubble.assistant ol,.bubble.assistant ul{margin:8px 0;padding-left:22px}
.bubble.assistant li{margin:3px 0}
/* image card */
.imgcard{border:1px solid var(--border);border-radius:14px;overflow:hidden;background:var(--chat);
  margin:8px 0;max-width:100%}
.imgcard .imgwrap{background:#f0f0f0;display:flex;align-items:center;justify-content:center;
  min-height:180px;max-height:420px;position:relative}
.imgcard img{max-width:100%;max-height:420px;display:block;object-fit:contain}
.imgcard .placeholder{position:absolute;inset:0;display:flex;align-items:center;
  justify-content:center;color:var(--muted);font-size:14px;padding:20px;text-align:center}
.imgcard .cap{font-size:12px;color:var(--muted);padding:8px 12px;border-top:1px solid var(--border);
  background:#fafafa;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bubble.loading{opacity:.7}
.typing{display:inline-flex;gap:4px;padding:6px 4px}
.typing i{width:6px;height:6px;border-radius:50%;background:#888;animation:blink 1.2s infinite}
.typing i:nth-child(2){animation-delay:.2s}
.typing i:nth-child(3){animation-delay:.4s}
@keyframes blink{0%,60%,100%{opacity:.35}30%{opacity:1}}
/* ---- composer ---- */
.composer{padding:0 24px 18px}
.composer .box{max-width:760px;margin:0 auto;border:1px solid var(--border);border-radius:18px;
  background:var(--chat);box-shadow:0 1px 4px rgba(0,0,0,.04)}
.composer .box:focus-within{border-color:#b9b9b9}
#input{width:100%;border:0;outline:0;resize:none;min-height:52px;max-height:240px;padding:14px 16px;
  font:inherit;font-size:15px;color:var(--text);background:transparent;line-height:1.45}
#input::placeholder{color:#8a8a8a}
.composer .row{display:flex;align-items:center;gap:8px;padding:6px 8px 10px;border-top:1px solid var(--border)}
.composer .hint{font-size:11.5px;color:var(--muted);margin-left:auto}
.composer .hint kbd{background:var(--hover);border:1px solid var(--border);border-radius:4px;
  padding:1px 5px;font-size:10px}
.btn{display:inline-flex;align-items:center;gap:6px;border:0;border-radius:10px;padding:8px 12px;
  font-size:13.5px;cursor:pointer;font-weight:500;background:var(--hover);color:var(--text)}
.btn.primary{background:var(--accent);color:#fff}
.btn.primary:hover{background:var(--accent-hover)}
.btn:disabled{opacity:.5;cursor:default}
/* modal */
.modal{position:fixed;inset:0;background:rgba(0,0,0,.35);display:none;align-items:center;
  justify-content:center;z-index:50}
.modal.open{display:flex}
.modal .sheet{background:var(--chat);border-radius:16px;width:min(640px,92vw);padding:20px;
  box-shadow:0 20px 60px rgba(0,0,0,.3)}
.modal h3{margin:0 0 12px;font-size:17px}
.modal .row{display:flex;gap:10px;margin-bottom:10px}
.modal input[type=text]{flex:1;border:1px solid var(--border);border-radius:8px;padding:9px 11px;
  font:inherit;font-size:14px;background:var(--chat);color:var(--text)}
.modal input[type=number]{width:90px;border:1px solid var(--border);border-radius:8px;
  padding:9px 11px;font:inherit;font-size:14px}
.modal label{font-size:13px;color:var(--muted);display:block;margin:8px 0 4px}
.modal .btns{display:flex;justify-content:flex-end;gap:8px;margin-top:14px}
/* toast */
.toast{position:fixed;bottom:24px;left:50%;transform:translateX(-50%) translateY(20px);
  background:#1f2328;color:#fff;padding:10px 16px;border-radius:10px;font-size:13px;
  opacity:0;transition:.2s;z-index:99;pointer-events:none}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
@media(max-width:1000px){.sidebar{width:0;flex:0 0 0;border-right:0}
  .sidebar.open{position:fixed;inset:0 auto 0 0;z-index:60;box-shadow:0 0 30px rgba(0,0,0,.2)}}
@media(max-width:700px){.modelselect,.topbar .pill{display:none}}
</style>
</head>
<body>
<div class="app">
  <aside class="sidebar" id="sidebar">
    <div class="top">
      <span class="logo">WB AI</span>
    </div>
    <button class="newbtn" id="newBtn">+ New chat</button>
    <div class="nav" id="nav">
      <div class="navLabel">Chats</div>
      <div id="convList"></div>
    </div>
    <div class="foot" id="foot">Local-first AI assistant</div>
  </aside>

  <div class="main">
    <div class="topbar">
      <button class="menu" id="menuBtn">☰</button>
      <div class="title" id="title">New chat</div>
      <span class="pill" id="modelPill">no model</span>
      <select class="modelselect" id="modelSelect"></select>
    </div>

    <div class="messages" id="messages">
      <div class="messages-inner" id="messagesInner">
        <div class="empty" id="empty">
          <h1>How can I help you?</h1>
          <p>Ask anything, or generate an image. Models load automatically.</p>
        </div>
      </div>
    </div>

    <div class="composer">
      <div class="box">
        <textarea id="input" rows="1" placeholder="Message WB AI..."></textarea>
        <div class="row">
          <button class="btn" id="imgBtn" title="Generate an image">✨ Generate image</button>
          <span class="hint"><kbd>Enter</kbd> send · <kbd>Shift</kbd>+<kbd>Enter</kbd> newline</span>
        </div>
      </div>
    </div>
  </div>
</div>

<div class="modal" id="imgModal">
  <div class="sheet">
    <h3>Generate an image</h3>
    <label>Prompt</label>
    <input type="text" id="imgPrompt" placeholder="Describe the image you want...">
    <div class="row">
      <label>Width</label><input type="number" id="imgW" value="512" min="64" max="1024" step="32">
      <label>Height</label><input type="number" id="imgH" value="512" min="64" max="1024" step="32">
    </div>
    <label>Seed (optional)</label>
    <input type="text" id="imgSeed" placeholder="leave blank for random">
    <div class="btns">
      <button class="btn" id="imgCancel">Cancel</button>
      <button class="btn primary" id="imgGo">Generate</button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const $ = s => document.querySelector(s);
const state = {convId: null, model: null, models: [], skills: [], plugins: [], busy: false};
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.classList.remove('show'), 2600);
}

async function api(path, opts={}) {
  const r = await fetch(path, {headers: {'Content-Type': 'application/json'}, ...opts});
  if (!r.ok) throw new Error(await r.text());
  return r.status === 204 ? null : r.json();
}

/* ---------- model / sidebar ---------- */
async function loadModels() {
  try {
    state.models = await api('/api/models');
    console.log('Models loaded:', state.models);
  } catch (e) { console.error('Failed to load models:', e); return; }
  const sel = $('#modelSelect');
  const prev = sel.value;
  sel.innerHTML = '';
  for (const m of state.models) {
    const o = document.createElement('option');
    o.value = m.id;
    o.textContent = m.name + '  (' + m.backend + ', ' + m.state + ')';
    sel.appendChild(o);
  }
  if (!state.model || !state.models.some(m => m.id === state.model)) {
    state.model = state.models.length ? state.models[0].id : null;
  }
  if (state.model) sel.value = state.model;
  else sel.innerHTML = '<option value="">no model</option>';
  $('#modelPill').textContent = state.model ? 'ready' : 'no model';
  loadModelsList();
}
async function loadModelsList() {
  const host = $('#modelListHost');
  if (!host) return;
  host.innerHTML = state.models.map(m =>
    `<div style="display:flex;justify-content:space-between;gap:8px;padding:6px 0;font-size:13px">
      <span style="overflow:hidden;text-overflow:ellipsis">${esc(m.name)}</span>
      <span style="color:var(--muted)">${m.backend}</span></div>`).join('')
    || '<div style="font-size:12.5px;color:var(--muted)">No models. Add one via API.</div>';
}

async function loadConversations() {
  try {
    const convs = await api('/api/conversations');
    const host = $('#convList');
    if (!convs.length) { host.innerHTML = '<div style="font-size:12.5px;color:var(--muted);padding:8px 10px">No chats yet</div>'; return; }
    host.innerHTML = convs.slice(0, 50).map(c =>
      `<div class="conv ${c.id === state.convId ? 'active' : ''}" data-id="${c.id}">
        <span class="ico">●</span><span class="txt">${esc(c.title)}</span></div>`).join('');
    host.querySelectorAll('.conv').forEach(el => el.onclick = () => openConv(el.dataset.id));
  } catch (e) {}
}

function openConv(id) {
  state.convId = id;
  loadMessages();
  loadConversations();
  $('#title').textContent = 'Chat';
}
function newChat() {
  state.convId = null;
  $('#messagesInner').innerHTML = '';
  const emp = $('#empty');
  if (emp) emp.style.display = 'flex';
  if (emp) $('#messagesInner').appendChild(emp);
  $('#title').textContent = 'New chat';
  loadConversations();
}

async function loadMessages() {
  if (!state.convId) return;
  try {
    const c = await api('/api/conversations/' + state.convId);
    $('#title').textContent = c.title || 'Chat';
    renderMessages(c.messages);
  } catch (e) { toast('Could not load chat: ' + e.message); }
}

/* ---------- rendering ---------- */
function scrollToBottom() {
  const el = $('#messages');
  el.scrollTop = el.scrollHeight;
}

function renderMessages(msgs) {
  const inner = $('#messagesInner');
  inner.innerHTML = '';
  const emp = $('#empty');
  if (emp) emp.style.display = 'none';
  for (const m of msgs) {
    inner.appendChild(renderMessage(m));
  }
  scrollToBottom();
}

function renderMessage(m) {
  const wrap = document.createElement('div');
  wrap.className = 'msg';
  if (m.role === 'system') {
    wrap.innerHTML = `<div class="bubble assistant" style="background:transparent;border-style:dashed;
      font-size:13px;color:var(--muted)">${esc(m.content)}</div>`;
    return wrap;
  }
  const who = document.createElement('div');
  who.className = 'who';
  who.textContent = m.role === 'user' ? 'You' : 'WB AI';
  wrap.appendChild(who);
  const b = document.createElement('div');
  b.className = 'bubble ' + (m.role === 'user' ? 'user' : 'assistant');

  if (m.role === 'assistant' && m.meta && m.meta.attachments && m.meta.attachments.length) {
    for (const att of m.meta.attachments) {
      if (att.kind === 'image' && att.path) {
        const card = document.createElement('div');
        card.className = 'imgcard';
        card.innerHTML = `<div class="imgwrap">
            <img src="/library/${encodeURIComponent(att.url || att.path.split("library/").pop())}" alt="${esc(att.title || 'image')}"
                 onerror="this.style.display='none'">
          </div>
          <div class="cap">${esc(att.title || 'image')}</div>`;
        b.appendChild(card);
      }
    }
  }

  if (m.content) {
    const p = document.createElement('p');
    p.textContent = m.content;
    b.appendChild(p);
  }
  if (m.tool_calls && m.tool_calls.length) {
    const box = document.createElement('div');
    box.className = 'mc';
    box.innerHTML = '<b>Tool calls</b><br>' + m.tool_calls.map(t =>
      `• ${esc(t.name || 'tool')}${t.arguments ? ': ' + esc(JSON.stringify(t.arguments)) : ''}`).join('<br>');
    b.appendChild(box);
  }
  wrap.appendChild(b);
  return wrap;
}

/* ---------- sending ---------- */
async function send() {
  const input = $('#input');
  const text = input.value.trim();
  if (!text || state.busy) return;
  if (!state.model) {
    await loadModels();
    if (!state.model && state.models.length) {
      state.model = state.models[0].id;
    }
  }
  if (!state.model) { toast('No model selected. Add one via API first.'); return; }

  const inner = $('#messagesInner');
  const emp = $('#empty');
  if (emp) emp.style.display = 'none';

  // user bubble
  const u = document.createElement('div');
  u.className = 'msg';
  u.innerHTML = `<div class="who">You</div>
    <div class="bubble user"><p></p></div>`;
  u.querySelector('.bubble p').textContent = text;
  inner.appendChild(u);

  // assistant placeholder
  const a = document.createElement('div');
  a.className = 'msg';
  a.innerHTML = `<div class="who">WB AI</div>
    <div class="bubble assistant loading"><div class="typing"><i></i><i></i><i></i></div></div>`;
  inner.appendChild(a);
  scrollToBottom();

  input.value = '';
  input.style.height = 'auto';

  const body = {
    model: state.model,
    message: text,
    conversation_id: state.convId || undefined,
    skill_ids: [],
    plugin_ids: [],
  };
  state.busy = true;
  $('#sendBtn').disabled = true;
  try {
    const data = await api('/api/chat', {method: 'POST', body: JSON.stringify(body)});
    a.querySelector('.bubble').className = 'bubble assistant';
    a.querySelector('.bubble').textContent = data.message.content;
    if (data.attachments && data.attachments.length) {
      a.querySelector('.bubble').appendChild(renderAttachments(data.attachments));
    }
    if (data.conversation_id) {
      state.convId = data.conversation_id;
      $('#title').textContent = text.slice(0, 40) || 'New chat';
      loadConversations();
    }
  } catch (err) {
    a.querySelector('.bubble').className = 'bubble assistant';
    a.querySelector('.bubble').textContent = 'Error: ' + err.message;
  } finally {
    state.busy = false;
    $('#sendBtn').disabled = false;
    scrollToBottom();
  }
}

function renderAttachments(items) {
  const host = document.createElement('div');
  for (const it of items) {
    if (it.kind === 'image' && it.path) {
      const card = document.createElement('div');
      card.className = 'imgcard';
      card.innerHTML = `<div class="imgwrap"><img src="/library/${encodeURIComponent(it.url || it.path.split("library/").pop())}"
        alt="${esc(it.title || 'image')}"></div>
        <div class="cap">${esc(it.title || 'image')} · ${it.width}x${it.height}</div>`;
      host.appendChild(card);
    }
  }
  return host;
}

/* ---------- image modal ---------- */
function openImgModal() { $('#imgModal').classList.add('open'); }
function closeImgModal() { $('#imgModal').classList.remove('open'); }

async function doGenerate() {
  const prompt = $('#imgPrompt').value.trim();
  if (!prompt) { toast('Enter a prompt first.'); return; }
  const width = parseInt($('#imgW').value, 10) || 512;
  const height = parseInt($('#imgH').value, 10) || 512;
  const seed = $('#imgSeed').value.trim() || undefined;
  const btn = $('#imgGo');
  btn.disabled = true;
  btn.textContent = 'Generating...';
  try {
    const res = await api('/api/generate-image', {
      method: 'POST',
      body: JSON.stringify({prompt, width, height, seed}),
    });
    const data = await res.json();
    closeImgModal();
    $('#imgPrompt').value = '';
    // append image as assistant message
    const inner = $('#messagesInner');
    inner.innerHTML = '';
    $('#empty').style.display = 'none';
    const wrap = document.createElement('div');
    wrap.className = 'msg';
    wrap.innerHTML = `<div class="who">You</div>
      <div class="bubble user"><p></p></div>`;
    wrap.querySelector('.bubble p').textContent = prompt;
    inner.appendChild(wrap);

    const a = document.createElement('div');
    a.className = 'msg';
    a.innerHTML = `<div class="who">WB AI</div>
      <div class="bubble assistant"></div>`;
    a.querySelector('.bubble').appendChild(renderAttachments([data.item]));
    inner.appendChild(a);
    scrollToBottom();
    loadConversations();
    toast('Image generated');
  } catch (err) {
    toast('Generation failed: ' + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Generate';
  }
}

/* ---------- wiring ---------- */
$('#newBtn').onclick = newChat;
$('#menuBtn').onclick = () => $('#sidebar').classList.toggle('open');
$('#modelSelect').onchange = e => { state.model = e.target.value; };
$('#input').addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    send();
  }
});
$('#imgBtn').onclick = openImgModal;
$('#imgCancel').onclick = closeImgModal;
$('#imgGo').onclick = doGenerate;
$('#imgModal').addEventListener('click', e => { if (e.target.id === 'imgModal') closeImgModal(); });
$('#input').addEventListener('input', function () {
  this.style.height = 'auto';
  this.style.height = Math.min(this.scrollHeight, 240) + 'px';
});

/* keep a send button near the composer */
(function ensureSendBtn() {
  const row = document.querySelector('.composer .row');
  if (!row) return;
  const b = document.createElement('button');
  b.id = 'sendBtn';
  b.className = 'btn primary';
  b.textContent = 'Send';
  b.onclick = send;
  row.insertBefore(b, row.firstChild);
})();

/* ---------- boot ---------- */
async function refreshAll() {
  await loadModels();
  await loadConversations();
}
refreshAll();
setInterval(loadModels, 15000);
</script>
</body>
</html>
"""
