#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Self-contained admin console HTML for the Gaokao 2027 content server.

No external CDN / frameworks: works offline on a LAN or behind any HTTPS proxy.
"""

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>2027 高考精读 · 管理后台</title>
<style>
:root{--bg:#0b1b3a;--panel:#132b56;--card:#162f5b;--line:#28457a;--gold:#f5c451;--green:#1b9e5a;--blue:#2574d6;--red:#e05a5a;--text:#e8f0ff;--muted:#9cb4dc}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif}
a{color:var(--gold);text-decoration:none}
button,input,select,textarea{font:inherit}
button{cursor:pointer;border:0;border-radius:8px;padding:8px 14px;background:var(--blue);color:#fff;transition:opacity .15s}
button:hover{opacity:.85}
button.ghost{background:transparent;border:1px solid var(--line);color:var(--text)}
button.green{background:var(--green)}
button.red{background:var(--red)}
button.gold{background:var(--gold);color:#1b2a49;font-weight:600}
button:disabled{opacity:.45;cursor:not-allowed}
input,select,textarea{background:#0e2144;border:1px solid var(--line);color:var(--text);border-radius:8px;padding:8px 10px;outline:none}
input:focus,select:focus,textarea:focus{border-color:var(--gold)}
#login{display:flex;align-items:center;justify-content:center;min-height:100vh}
.login-box{width:360px;background:var(--panel);border-radius:16px;padding:32px;box-shadow:0 18px 50px #0005}
.login-box h1{margin:0 0 6px;font-size:22px;color:var(--gold)}
.login-box p{margin:0 0 22px;color:var(--muted);font-size:13px}
.login-box input{width:100%;margin-bottom:14px}
.login-box button{width:100%;padding:10px}
#app{display:none;min-height:100vh}
header{height:58px;background:var(--panel);display:flex;align-items:center;padding:0 24px;gap:16px;border-bottom:1px solid var(--line)}
header h1{margin:0;font-size:18px;color:var(--gold);flex:1}
header .pill{background:#0e2144;border:1px solid var(--line);padding:4px 10px;border-radius:999px;color:var(--muted);font-size:12px}
main{display:flex}
nav{width:190px;flex:none;background:var(--panel);padding:16px 10px;min-height:calc(100vh - 58px)}
nav button{display:block;width:100%;text-align:left;background:transparent;color:var(--muted);margin-bottom:4px;padding:10px 14px;border-radius:8px}
nav button.active{background:var(--card);color:var(--gold);font-weight:600}
section{flex:1;padding:24px 28px;max-width:1400px}
h2{margin:0 0 16px;font-size:20px}
h3{margin:22px 0 10px;font-size:15px;color:var(--gold)}
.grid{display:grid;gap:14px}
.grid.cols4{grid-template-columns:repeat(4,1fr)}
.grid.cols2{grid-template-columns:1fr 1fr}
.stat{background:var(--card);border-radius:12px;padding:16px 18px}
.stat .k{color:var(--muted);font-size:12px}
.stat .v{font-size:28px;font-weight:700;color:var(--gold);margin-top:4px}
.stat .sub{font-size:12px;color:var(--muted)}
.panel{background:var(--card);border-radius:12px;padding:18px;margin-bottom:16px}
.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:14px}
.toolbar input,.toolbar select{min-width:140px}
.spacer{flex:1}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;white-space:nowrap}
tr:hover td{background:#ffffff08}
td .act{display:flex;gap:6px}
td .act button{padding:4px 9px;font-size:12px;white-space:nowrap}
.badge{display:inline-block;padding:2px 8px;border-radius:999px;background:#0e2144;color:var(--gold);font-size:11px}
.bar{height:8px;background:#0e2144;border-radius:99px;overflow:hidden;margin-top:6px}
.bar i{display:block;height:100%;background:var(--gold)}
.chart{display:flex;align-items:flex-end;gap:6px;height:150px;padding-top:10px}
.chart .col{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%}
.chart .col b{background:var(--gold);width:100%;max-width:34px;border-radius:4px 4px 0 0;min-height:2px}
.chart .col span{font-size:10px;color:var(--muted);margin-top:6px;white-space:nowrap}
.modal{position:fixed;inset:0;background:#0009;display:none;align-items:center;justify-content:center;z-index:20}
.modal.show{display:flex}
.modal .box{background:var(--panel);border-radius:14px;padding:22px;width:640px;max-width:95vw;max-height:90vh;overflow:auto}
.modal h3{margin:0 0 14px;font-size:18px}
.field{margin-bottom:12px}
.field label{display:block;color:var(--muted);font-size:12px;margin-bottom:4px}
.field input,.field select,.field textarea{width:100%}
.field textarea{min-height:62px;resize:vertical}
.toast{position:fixed;right:20px;bottom:20px;background:var(--green);color:#fff;padding:10px 16px;border-radius:8px;display:none;z-index:30;box-shadow:0 8px 24px #0006}
.toast.err{background:var(--red)}
.muted{color:var(--muted)}
code{background:#0e2144;padding:1px 6px;border-radius:4px;color:var(--gold)}
pre{background:#0e2144;padding:12px;border-radius:8px;overflow:auto;color:var(--muted);font-size:12px}
</style>
</head>
<body>
<div id="login">
  <div class="login-box">
    <h1>2027 高考精读</h1>
    <p>内容与管理后台 · 请输入管理员密码</p>
    <input id="pw" type="password" placeholder="管理员密码" autocomplete="current-password">
    <button class="gold" onclick="doLogin()">登录</button>
    <p id="loginErr" style="color:var(--red);margin-top:12px"></p>
  </div>
</div>
<div id="app">
  <header>
    <h1>2027 高考精读 · 管理后台</h1>
    <span class="pill" id="hdrStatus">连接中…</span>
    <button class="ghost" onclick="doLogout()">退出</button>
  </header>
  <main>
    <nav>
      <button data-tab="overview" class="active" onclick="tab('overview')">概览</button>
      <button data-tab="cards" onclick="tab('cards')">题库管理</button>
      <button data-tab="days" onclick="tab('days')">每日内容</button>
      <button data-tab="progress" onclick="tab('progress')">掌握记录</button>
      <button data-tab="devices" onclick="tab('devices')">设备</button>
      <button data-tab="system" onclick="tab('system')">系统</button>
    </nav>
    <section>
      <div id="tab-overview"></div>
      <div id="tab-cards" style="display:none"></div>
      <div id="tab-days" style="display:none"></div>
      <div id="tab-progress" style="display:none"></div>
      <div id="tab-devices" style="display:none"></div>
      <div id="tab-system" style="display:none"></div>
    </section>
  </main>
</div>
<div class="modal" id="modal"><div class="box" id="modalBox"></div></div>
<div class="toast" id="toast"></div>
<script>
const $ = id => document.getElementById(id);
let STATE = {cards:[], overview:null, day:new Date().toISOString().slice(0,10)};
const SUBJECTS = ['英语','语文','地理','数学','物理','化学'];
const FIELDS = ['id','subject','kind','front','phonetic','meaning','extra','tip'];
const esc = s => String(s??'').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

async function api(path, opts={}){
  opts.credentials = 'same-origin';
  if(opts.body && typeof opts.body !== 'string'){opts.body = JSON.stringify(opts.body); opts.headers={'Content-Type':'application/json'};}
  const r = await fetch(path, opts);
  if(r.status === 401){showLogin(); throw new Error('未登录');}
  const ct = r.headers.get('content-type')||'';
  const data = ct.includes('json') ? await r.json() : await r.text();
  if(!r.ok) throw new Error(data.error || data.detail || ('HTTP '+r.status));
  return data;
}
function toast(msg, err=false){const t=$('toast');t.textContent=msg;t.className='toast'+(err?' err':'');t.style.display='block';setTimeout(()=>t.style.display='none',3200);}
function showLogin(){$('login').style.display='flex';$('app').style.display='none';}
function showApp(){$('login').style.display='none';$('app').style.display='block';}
async function doLogin(){
  $('loginErr').textContent='';
  try{await api('/api/admin/login',{method:'POST',body:{password:$('pw').value}});$('pw').value='';showApp();refresh();}
  catch(e){$('loginErr').textContent=e.message;}
}
async function doLogout(){await api('/api/admin/logout',{method:'POST'});showLogin();}
$('pw').addEventListener('keydown', e=>{if(e.key==='Enter')doLogin();});

function tab(name){
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.tab===name));
  ['overview','cards','days','progress','devices','system'].forEach(t=>$('tab-'+t).style.display = t===name?'block':'none');
  if(name==='overview')loadOverview();
  if(name==='cards')loadCards();
  if(name==='days')loadDays();
  if(name==='progress')loadProgress();
  if(name==='devices')loadDevices();
  if(name==='system')loadSystem();
}
async function refresh(){
  try{await api('/api/admin/session');$('hdrStatus').textContent='已登录';tab('overview');}
  catch(e){showLogin();}
}
function closeModal(){$('modal').classList.remove('show');}

async function loadOverview(){
  const o = await api('/api/admin/overview'); STATE.overview=o;
  $('hdrStatus').textContent='距离高考 '+o.countdown_days+' 天';
  const max = Math.max(1,...o.trend_14d.map(x=>x.count));
  const bars = o.trend_14d.map(x=>`<div class="col" title="${x.date}: ${x.count}"><b style="height:${Math.max(2,x.count/max*120)}px"></b><span>${x.date.slice(5)}</span></div>`).join('');
  const subj = o.subjects.map(s=>`<div style="margin-bottom:10px"><div style="display:flex;justify-content:space-between"><span>${s.subject}</span><span class="muted">${s.mastered} / ${s.total}</span></div><div class="bar"><i style="width:${s.total?Math.round(s.mastered/s.total*100):0}%"></i></div></div>`).join('');
  $('tab-overview').innerHTML = `
    <h2>概览</h2>
    <div class="grid cols4">
      <div class="stat"><div class="k">距离 2027 高考</div><div class="v">${o.countdown_days}</div><div class="sub">目标 ${o.target}</div></div>
      <div class="stat"><div class="k">题库卡片 / 每日内容</div><div class="v">${o.total_cards}</div><div class="sub">${o.total_files} 份每日文件</div></div>
      <div class="stat"><div class="k">今日已掌握</div><div class="v">${o.today_mastered} / ${o.today_cards}</div><div class="sub">${o.today_date}</div></div>
      <div class="stat"><div class="k">累计掌握 / 活跃设备</div><div class="v">${o.mastered_unique_cards}</div><div class="sub">${o.mastered_events} 次上报 · ${o.active_devices} 台设备</div></div>
    </div>
    <div class="grid cols2" style="margin-top:16px">
      <div class="panel"><h3>近 14 天掌握上报</h3><div class="chart">${bars}</div></div>
      <div class="panel"><h3>各科掌握进度</h3>${subj}</div>
    </div>
    <div class="panel"><h3>运行目录</h3><pre>${esc(JSON.stringify(o.paths,null,2))}</pre></div>`;
}

async function loadCards(){
  const active = document.activeElement && document.activeElement.id === 'cq';
  const pos = active ? $('cq').selectionStart : 0;
  const q = $('cq')?$('cq').value:'', subj = $('cs')?$('cs').value:'';
  const cards = await api('/api/admin/cards');
  STATE.cards = cards;
  const filtered = cards.filter(c => (!subj||c.subject===subj) && (!q || JSON.stringify(c).toLowerCase().includes(q.toLowerCase())));
  const rows = filtered.map(c=>`<tr>
    <td><code>${esc(c.id)}</code></td><td><span class="badge">${esc(c.subject)}</span></td>
    <td>${esc(c.kind)}</td><td>${esc(c.front)}</td><td>${esc(c.meaning)}</td>
    <td><div class="act"><button onclick="editCard('${esc(c.id)}')">编辑</button><button class="red" onclick="delCard('${esc(c.id)}')">删除</button></div></td></tr>`).join('');
  $('tab-cards').innerHTML = `
    <h2>题库管理 <span class="muted" style="font-size:13px">共 ${cards.length} 张卡</span></h2>
    <div class="toolbar">
      <input id="cq" placeholder="搜索 ID / 内容…" value="${esc(q)}" oninput="loadCards()">
      <select id="cs" onchange="loadCards()"><option value="">全部科目</option>${SUBJECTS.map(s=>`<option ${s===subj?'selected':''}>${s}</option>`).join('')}</select>
      <div class="spacer"></div>
      <button class="green" onclick="editCard()">+ 新增卡片</button>
      <button onclick="importCards()">导入 JSON</button>
      <button class="ghost" onclick="location.href='/api/admin/cards/export'">导出 JSON</button>
      <button class="gold" onclick="generateDaily()">重新生成每日内容</button>
    </div>
    <div class="panel" style="padding:0;overflow:auto"><table><thead><tr><th>ID</th><th>科目</th><th>类型</th><th>正面</th><th>释义</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  if(active){$('cq').focus();try{$('cq').setSelectionRange(pos,pos);}catch(e){}}
}
function editCard(id){
  const c = id ? STATE.cards.find(x=>x.id===id) : {id:'',subject:'英语',kind:'',front:'',phonetic:'',meaning:'',extra:'',tip:''};
  const fields = FIELDS.map(k=>k==='subject'
    ? `<div class="field"><label>科目</label><select name="subject">${SUBJECTS.map(s=>`<option ${c.subject===s?'selected':''}>${s}</option>`).join('')}</select></div>`
    : `<div class="field"><label>${k}</label><input name="${k}" value="${esc(c[k])}" ${k==='id'&&id?'readonly':''}></div>`).join('');
  $('modalBox').innerHTML = `<h3>${id?'编辑卡片':'新增卡片'}</h3><div class="grid cols2">${fields}</div>
    <div style="margin-top:12px;display:flex;gap:8px;justify-content:flex-end"><button class="ghost" onclick="closeModal()">取消</button><button class="green" onclick="saveCard('${esc(id||'')}')">保存</button></div>`;
  $('modal').classList.add('show');
}
async function saveCard(oldId){
  const box=$('modalBox'), data={};
  box.querySelectorAll('[name]').forEach(e=>data[e.name]=e.value.trim());
  try{await api('/api/admin/cards'+(oldId?'/'+encodeURIComponent(oldId):''),{method:oldId?'PUT':'POST',body:data});closeModal();toast('已保存');loadCards();}
  catch(e){toast(e.message,true);}
}
async function delCard(id){
  if(!confirm('确定删除卡片 '+id+' ?'))return;
  try{await api('/api/admin/cards/'+encodeURIComponent(id),{method:'DELETE'});toast('已删除');loadCards();}catch(e){toast(e.message,true);}
}
function importCards(){
  $('modalBox').innerHTML = `<h3>导入题库 JSON</h3>
    <div class="field"><label>粘贴卡片数组（按 id 合并更新）</label><textarea id="impText" style="min-height:180px" placeholder='[{"id":"en-031","subject":"英语",...}]'></textarea></div>
    <label style="display:block;margin-bottom:12px"><input type="checkbox" id="impReplace"> 覆盖现有题库（危险）</label>
    <div style="display:flex;gap:8px;justify-content:flex-end"><button class="ghost" onclick="closeModal()">取消</button><button class="green" onclick="doImport()">导入</button></div>`;
  $('modal').classList.add('show');
}
async function doImport(){
  try{const arr=JSON.parse($('impText').value);const r=await api('/api/admin/cards/import',{method:'POST',body:{cards:arr,replace:$('impReplace').checked}});closeModal();toast('导入完成，当前共 '+r.total+' 张卡');loadCards();}
  catch(e){toast(e.message,true);}
}
async function generateDaily(){
  if(!confirm('根据当前题库重新生成全部每日内容？'))return;
  try{const r=await api('/api/admin/generate',{method:'POST',body:{builtin:true}});toast('已生成 '+r.days+' 天内容 / '+r.cards+' 张卡');loadOverview();}
  catch(e){toast(e.message,true);}
}

async function loadDays(){
  const day = $('dayPick')?$('dayPick').value:STATE.day; STATE.day=day;
  const data = await api('/api/admin/days?date='+encodeURIComponent(day));
  const rows = (data.cards||[]).map(c=>`<tr><td><code>${esc(c.id)}</code></td><td><span class="badge">${esc(c.subject)}</span></td><td>${esc(c.kind)}</td><td>${esc(c.front)}</td><td>${esc(c.phonetic)}</td><td>${esc(c.meaning)}</td><td>${esc(c.extra)}</td><td>${esc(c.tip)}</td></tr>`).join('');
  $('tab-days').innerHTML = `<h2>每日内容预览</h2>
    <div class="toolbar"><input id="dayPick" type="date" value="${esc(day)}" onchange="loadDays()"><span class="muted">${esc(data.title||'')}</span><div class="spacer"></div><button class="ghost" onclick="location.href='/content/${esc(day)}.json'">查看原始 JSON</button></div>
    <div class="panel" style="padding:0;overflow:auto"><table><thead><tr><th>ID</th><th>科目</th><th>类型</th><th>正面</th><th>音标</th><th>释义</th><th>补充</th><th>考点</th></tr></thead><tbody>${rows||'<tr><td colspan="8" class="muted">当天无内容</td></tr>'}</tbody></table></div>`;
}

async function loadProgress(){
  const day = $('pDay')?$('pDay').value:'', dev = $('pDev')?$('pDev').value:'';
  const rows = await api('/api/admin/progress?date='+encodeURIComponent(day)+'&device='+encodeURIComponent(dev));
  const trs = rows.slice(-300).reverse().map(r=>`<tr><td>${esc(r.date)}</td><td><code>${esc(r.id)}</code></td><td>${esc(r.device||r.client)}</td><td>${esc(r.client)}</td><td>${esc(r.received_at)}</td></tr>`).join('');
  $('tab-progress').innerHTML = `<h2>掌握记录 <span class="muted" style="font-size:13px">共 ${rows.length} 条</span></h2>
    <div class="toolbar"><input id="pDay" type="date" value="${esc(day)}" onchange="loadProgress()"><input id="pDev" placeholder="设备 / IP" value="${esc(dev)}" onchange="loadProgress()">
      <button class="ghost" onclick="location.href='/api/admin/progress/export.csv?date='+encodeURIComponent($('pDay').value)+'&device='+encodeURIComponent($('pDev').value)">导出 CSV</button>
      <div class="spacer"></div><button class="red" onclick="clearProgress()">清空记录</button></div>
    <div class="panel" style="padding:0;overflow:auto"><table><thead><tr><th>日期</th><th>卡片 ID</th><th>设备</th><th>客户端 IP</th><th>接收时间</th></tr></thead><tbody>${trs||'<tr><td colspan="5" class="muted">暂无记录</td></tr>'}</tbody></table></div>`;
}
async function clearProgress(){if(!confirm('确定清空全部掌握记录？此操作不可撤销'))return;try{await api('/api/admin/progress',{method:'DELETE',body:{confirm:true}});toast('已清空');loadProgress();}catch(e){toast(e.message,true);}}

async function loadDevices(){
  const rows = await api('/api/admin/devices');
  const trs = rows.map(d=>`<tr><td><code>${esc(d.device)}</code></td><td>${d.mastered_events}</td><td>${d.active_days}</td><td>${esc(d.last_ip)}</td><td>${esc(d.last_seen)}</td></tr>`).join('');
  $('tab-devices').innerHTML = `<h2>设备</h2><div class="panel" style="padding:0;overflow:auto"><table><thead><tr><th>设备标识</th><th>掌握上报</th><th>活跃天数</th><th>最近 IP</th><th>最后活跃</th></tr></thead><tbody>${trs||'<tr><td colspan="5" class="muted">暂无设备</td></tr>'}</tbody></table></div>`;
}

async function loadSystem(){
  const log = await api('/api/admin/audit');
  const tk = await api('/api/admin/device-token');
  const trs = log.map(a=>`<tr><td>${esc(a.ts)}</td><td><span class="badge">${esc(a.action)}</span></td><td>${esc(a.detail)}</td></tr>`).join('');
  const tokRow = tk.env_override
    ? `<p class="muted">当前令牌由环境变量 <code>GAOKAO_DEVICE_TOKEN</code> 指定，无法在后台修改。可在板子「设置 → 访问令牌 Token」里填入相同值。</p>`
    : `<div class="toolbar">
        <input id="dtv" value="${esc(tk.token)}" placeholder="6~128 位字母数字，留空则关闭校验">
        <button class="gold" onclick="saveDeviceToken('set')">保存令牌</button>
        <button onclick="saveDeviceToken('generate')">随机生成</button>
        <button onclick="saveDeviceToken('clear')">关闭校验</button>
      </div>`;
  $('tab-system').innerHTML = `<h2>系统</h2>
    <div class="panel"><h3>设备访问令牌 <span class="badge">${tk.enabled?'已启用':'未启用'}</span></h3>
      <p class="muted">启用后，板子读取每日内容和上报「会了」都需携带 <code>Authorization: Bearer &lt;令牌&gt;</code>；
      在 ESP32-P4 的「设置 → 访问令牌 Token」填入同一串即可。留空则关闭校验（兼容旧固件）。/health 始终公开。</p>
      ${tokRow}</div>
    <div class="panel"><h3>修改管理员密码</h3><div class="toolbar">
      <input id="np1" type="password" placeholder="新密码（至少 6 位）"><input id="np2" type="password" placeholder="再输一次"><button class="gold" onclick="changePw()">更新密码</button></div>
      <p class="muted">修改后所有已登录会话会立即失效。线上部署请配合 HTTPS（Caddy / Nginx）使用。</p></div>
    <div class="panel"><h3>设备端接口</h3>
      <pre>GET  /content/YYYY-MM-DD.json   每日 8 张卡
GET  /content/index.json         内容目录
POST /progress                   {"date":"...","id":"...","client":"..."}
GET  /health                     健康检查（无需令牌）
全部接口（除 /health）在启用令牌后需请求头 Authorization: Bearer &lt;令牌&gt;</pre></div>
    <div class="panel"><h3>操作日志（最近 ${log.length} 条）</h3><div style="overflow:auto"><table><thead><tr><th>时间</th><th>操作</th><th>详情</th></tr></thead><tbody>${trs||'<tr><td colspan="3" class="muted">暂无</td></tr>'}</tbody></table></div></div>`;
}
async function saveDeviceToken(action){
  const body = {action};
  if(action==='set') body.token = $('dtv').value;
  try{
    const r = await api('/api/admin/device-token',{method:'POST',body});
    toast(r.enabled?'设备令牌已保存，请把相同令牌填到板子设置页':'设备令牌校验已关闭');
    loadSystem();
  }catch(e){toast(e.message,true);}
}
async function changePw(){
  const a=$('np1').value,b=$('np2').value;
  if(a!==b||a.length<6){toast('两次输入不一致或少于 6 位',true);return;}
  try{await api('/api/admin/password',{method:'POST',body:{password:a}});toast('密码已更新，请重新登录');showLogin();}
  catch(e){toast(e.message,true);}
}
api('/api/admin/session').then(()=>{showApp();refresh();}).catch(()=>showLogin());
</script>
</body>
</html>
"""
