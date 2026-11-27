let sid = null;
let busy = false;
const $ = (id) => document.getElementById(id);
async function api(path, options = {}) {
  const response = await fetch(path, {credentials: 'same-origin', ...options,
    headers: {'Content-Type': 'application/json', ...(options.headers || {})}});
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `请求失败：${response.status}`);
  return data;
}
function bubble(role, text, result = null) {
  const box = document.createElement('article'); box.className = `message ${role}`;
  const label = document.createElement('div'); label.className = 'role';
  label.textContent = role === 'user' ? '你' : '出行助手';
  const body = document.createElement('div'); body.className = 'content'; body.textContent = text;
  box.append(label, body);
  if (result?.traces?.length || result?.events?.length) {
    const details = document.createElement('details'); const summary = document.createElement('summary');
    summary.textContent = `查看 ${result.traces?.length || 0} 次工具调用与执行记录`;
    const pre = document.createElement('pre'); pre.textContent = JSON.stringify({status: result.status, events: result.events, traces: result.traces, metrics: result.metrics}, null, 2);
    details.append(summary, pre); box.append(details);
  }
  for (const file of result?.files || []) {
    // Only application-generated relative download paths are allowed.
    if (!/^\/api\/sessions\/[a-f0-9-]+\/files\/[a-f0-9]{32}$/.test(file.url)) continue;
    const a = document.createElement('a'); a.className = 'download'; a.href = file.url;
    a.textContent = `下载：${file.filename}`; box.append(a);
  }
  $('messages').append(box); $('messages').scrollTop = $('messages').scrollHeight;
}
function renderState(state = {}) {
  const labels = {origin: '起点', destination: '终点', weather_place: '天气地点'};
  const lines = [`状态版本：${state.revision || 0}`, `日期：${state.target_date || '当前'}`];
  for (const [role, label] of Object.entries(labels)) if (state[role]) lines.push(`${label}：${state[role].address}`);
  if (state.wants_route) lines.push(`方式：${state.mode === 'walking' ? '步行' : '驾车'}`);
  $('trip-state').textContent = lines.join('\n'); $('candidates').replaceChildren();
  for (const [role, candidates] of Object.entries(state.pending || {})) {
    const title = document.createElement('p'); title.textContent = `请确认${labels[role]}：`; $('candidates').append(title);
    for (const place of candidates) {
      const button = document.createElement('button'); button.textContent = place.address;
      button.onclick = () => sendMessage(`确认${labels[role]}：${place.address}`, {role, candidate_id: place.id});
      $('candidates').append(button);
    }
  }
  if (Object.keys(state.pending || {}).length) $('state-panel').open = true;
}
function setBusy(value) {
  busy = value;
  document.querySelectorAll('button,textarea').forEach((el) => el.disabled = value);
  $('status').textContent = value ? '正在处理；完成后会显示工具记录…' : '';
}
async function refreshSessions() {
  const {sessions} = await api('/api/sessions'); $('sessions').replaceChildren();
  for (const item of sessions) {
    const b = document.createElement('button'); b.textContent = item.title;
    b.className = item.id === sid ? 'active' : ''; b.disabled = busy;
    b.onclick = () => select(item.id).catch(showError); $('sessions').append(b);
  }
  return sessions;
}
async function select(id) {
  if (busy) return;
  const session = await api(`/api/sessions/${id}`); sid = id;
  localStorage.setItem('travel_sid', sid); $('messages').replaceChildren();
  if (!session.turns.length) bubble('assistant', '请给出城市或明确的起终点。查询结果可以继续追问并导出。');
  for (const row of session.turns) { bubble('user', row.message); bubble('assistant', row.response.content, row.response); }
  renderState(session.state);
  await refreshSessions();
}
async function createSession() {
  if (busy) return;
  const result = await api('/api/sessions', {method:'POST', body:'{}'}); await select(result.session_id);
}
function showError(error) { $('status').textContent = error.message; }
$('new').onclick = () => createSession().catch(showError);
document.querySelectorAll('[data-example]').forEach((el) => el.onclick = () => { $('input').value = el.dataset.example; $('input').focus(); });
async function sendMessage(message, selection = null) {
  if (!message || busy || !sid) return;
  const sessionId = sid; const requestId = crypto.randomUUID(); setBusy(true); bubble('user', message); $('input').value = '';
  try {
    const result = await api(`/api/sessions/${sessionId}/chat`, {method:'POST', body: JSON.stringify({message, request_id:requestId, selection})});
    bubble('assistant', result.content, result);
    renderState(result.state);
  } catch (error) {
    // Do not auto-retry a possibly completed side effect with a new request ID.
    bubble('assistant', `请求未确认：${error.message}。请先刷新会话检查结果，再决定是否重试。`);
  } finally { setBusy(false); await refreshSessions().catch(showError); }
}
$('chat').onsubmit = async (event) => { event.preventDefault(); await sendMessage($('input').value.trim()); };
$('input').onkeydown = (event) => { if (event.ctrlKey && event.key === 'Enter') $('chat').requestSubmit(); };
(async () => {
  const health = await api('/api/health');
  $('mode').textContent = (health.mode === 'demo' ? '模拟模式 · 数据不可用于真实出行' : '真实模式 · 使用在线接口') + (health.engine === 'baseline' ? ' · 基线版本' : ' · 行程状态已启用');
  const sessions = await refreshSessions(); const saved = localStorage.getItem('travel_sid');
  if (sessions.length) await select(sessions.some(s => s.id === saved) ? saved : sessions[0].id);
  else await createSession();
})().catch(showError);
