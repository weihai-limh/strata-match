"""
管理页面路由 - Phase 3: SP-P4
提供资源管理 / Job 管理 / 概览页面。
"""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

ADMIN_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>strata-match Admin</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,-apple-system,sans-serif;background:#f0f2f5;color:#333}
.header{background:#1a1a2e;color:#fff;padding:16px 24px;display:flex;justify-content:space-between;align-items:center}
.header h1{font-size:20px}
.nav{display:flex;gap:8px}
.nav a{color:#aab;text-decoration:none;padding:8px 16px;border-radius:6px;transition:.2s}
.nav a:hover,.nav a.active{color:#fff;background:#16213e}
.container{max-width:1200px;margin:24px auto;padding:0 24px}
.panel{display:none}
.panel.active{display:block}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:24px}
.card{background:#fff;padding:20px;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.1)}
.card .num{font-size:32px;font-weight:700;color:#1a1a2e}
.card .label{color:#888;margin-top:4px}
.section{background:#fff;border-radius:8px;padding:20px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,.1)}
.section h2{font-size:16px;margin-bottom:12px;padding-bottom:8px;border-bottom:1px solid #eee}
table{width:100%;border-collapse:collapse}
th,td{padding:10px 12px;text-align:left;border-bottom:1px solid #f0f0f0}
th{background:#fafafa;font-weight:600;font-size:13px;color:#666}
tbody tr:hover{background:#f5f7fa}
.tag{display:inline-block;padding:2px 8px;border-radius:4px;font-size:12px;background:#e6f7ff;color:#1890ff;margin:2px}
.badge{padding:2px 8px;border-radius:10px;font-size:12px}
.badge.active{background:#e6fffb;color:#13c2c2}
.badge.closed{background:#fff1f0;color:#f5222d}
.btn{padding:6px 12px;border:none;border-radius:4px;cursor:pointer;font-size:13px}
.btn-primary{background:#1890ff;color:#fff}
.btn-danger{background:#f5222d;color:#fff}
.btn:hover{opacity:.85}
.empty{text-align:center;color:#999;padding:40px}
</style></head>
<body>
<div class="header">
  <h1>strata-match Admin v0.1.1</h1>
  <div class="nav">
    <a href="#" class="active" data-panel="overview">概览</a>
    <a href="#" data-panel="resources">资源管理</a>
    <a href="#" data-panel="jobs">Job管理</a>
    <a href="#" data-panel="users">用户管理</a>
    <a href="#" data-panel="ingestion">数据摄取</a>
    <a href="#" data-panel="review">内容审核</a>
  </div>
</div>
<div class="container">
  <div id="overview" class="panel active">
    <div class="cards">
      <div class="card"><div class="num" id="count-prompts">-</div><div class="label">Prompts</div></div>
      <div class="card"><div class="num" id="count-tools">-</div><div class="label">Tools</div></div>
      <div class="card"><div class="num" id="count-assets">-</div><div class="label">Assets</div></div>
      <div class="card"><div class="num" id="count-jobs-active">-</div><div class="label">活跃Job</div></div>
      <div class="card"><div class="num" id="count-skills">-</div><div class="label">Skills-Prompts</div></div>
    </div>
    <div class="section"><h2>服务状态</h2><span style="color:#52c41a">● 运行中</span></div>
  </div>
  <div id="resources" class="panel">
    <div class="section">
      <h2>资源管理</h2>
      <p style="margin-bottom:12px">通过 API 进行 CRUD 操作：</p>
      <p><b>Prompts:</b> <code>GET/POST/PATCH/DELETE /api/v1/prompts/{type}</code></p>
      <p><b>Skills-Prompts:</b> <code>GET/POST/PATCH/DELETE /api/v1/skills-prompt</code></p>
      <p><b>Tools:</b> <code>GET/POST/PATCH/DELETE /api/v1/tools</code></p>
      <p><b>Assets:</b> <code>GET/POST/PATCH/DELETE /api/v1/assets</code></p>
      <p><b>Tags:</b> <code>GET/POST/PATCH/DELETE /api/v1/tags</code></p>
    </div>
  </div>
  <div id="jobs" class="panel">
    <div class="section">
      <h2>Job列表</h2>
      <div id="jobs-content"><div class="empty">加载中...</div></div>
    </div>
  </div>
  <div id="users" class="panel">
    <div class="section">
      <h2>用户管理</h2>
      <div style="margin-bottom:12px">
        <input id="newUserId" placeholder="sm-{uuid}" style="padding:6px 10px;border:1px solid #ddd;border-radius:4px;width:220px">
        <input id="newUserName" placeholder="显示名称" style="padding:6px 10px;border:1px solid #ddd;border-radius:4px;width:160px">
        <button class="btn btn-primary" onclick="createUser()">创建用户</button>
      </div>
      <div id="users-content"><div class="empty">加载中...</div></div>
    </div>
  </div>
  <div id="ingestion" class="panel">
    <div class="section">
      <h2>数据摄取 — JSONL 上传</h2>
      <div style="margin-bottom:12px">
        <input type="file" id="jsonlFile" accept=".jsonl" style="padding:6px">
        <button class="btn btn-primary" onclick="uploadJsonl()">上传入库</button>
        <span id="uploadStatus" style="margin-left:12px;color:#888"></span>
      </div>
      <div id="ingestion-content"><div class="empty">暂无摄取记录</div></div>
    </div>
  </div>
  <div id="review" class="panel">
    <div class="section">
      <h2>内容审核</h2>
      <p style="color:#888">通过 /api/v1/prompts 和 /api/v1/skills-prompt API 查询 review_status='auto_pending' 内容并逐条审核。</p>
      <div id="review-content"><div class="empty">加载中...</div></div>
    </div>
  </div>
</div>
<script>
const BASE='/api/v1';
async function loadOverview(){
  try{
    const[p,t,a,j,s]=await Promise.all([
      fetch(BASE+'/prompts/role_play').then(r=>r.json()),
      fetch(BASE+'/tools').then(r=>r.json()),
      fetch(BASE+'/assets').then(r=>r.json()),
      fetch(BASE+'/jobs').then(r=>r.json()),
      fetch(BASE+'/skills-prompt').then(r=>r.json())
    ]);
    document.getElementById('count-prompts').textContent=p.total||0;
    document.getElementById('count-tools').textContent=t.total||0;
    document.getElementById('count-assets').textContent=a.total||0;
    document.getElementById('count-skills').textContent=s.total||0;
    const activeJobs=(j.items||[]).filter(x=>x.status==='active').length;
    document.getElementById('count-jobs-active').textContent=activeJobs;
  }catch(e){console.error(e)}
}
async function loadJobs(){
  try{
    const r=await fetch(BASE+'/jobs?page_size=50');
    const data=await r.json();
    const items=data.items||[];
    if(!items.length){document.getElementById('jobs-content').innerHTML='<div class="empty">暂无Job</div>';return}
    let html='<table><thead><tr><th>Job ID</th><th>来源</th><th>状态</th><th>步骤</th><th>意图</th><th>操作</th></tr></thead><tbody>';
    items.forEach(j=>{
      html+=`<tr><td>${j.id}</td><td>${j.source_type}</td>
        <td><span class="badge ${j.status}">${j.status}</span></td>
        <td>${j.total_steps||0}</td><td>${(j.user_ask||'').slice(0,40)}</td>
        <td>${j.status==='active'?`<button class="btn btn-danger" onclick="closeJob('${j.id}')">关闭</button>`:''}</td></tr>`;
    });
    html+='</tbody></table>';
    document.getElementById('jobs-content').innerHTML=html;
  }catch(e){document.getElementById('jobs-content').innerHTML='<div class="empty">加载失败</div>'}
}
async function closeJob(id){
  await fetch(BASE+'/jobs/'+id+'/close',{method:'POST'});
  loadJobs();loadOverview();
}
async function loadUsers(){
  try{
    const r=await fetch('/api/v1/users');
    const data=await r.json();
    if(!data.length){document.getElementById('users-content').innerHTML='<div class="empty">暂无用户</div>';return}
    let html='<table><thead><tr><th>ID</th><th>显示名</th><th>状态</th><th>创建时间</th><th>操作</th></tr></thead><tbody>';
    data.forEach(u=>{
      html+=`<tr><td>${u.id}</td><td>${u.display_name||'-'}</td>
        <td><span class="badge ${u.enabled?'active':''}">${u.enabled?'启用':'禁用'}</span></td>
        <td>${u.created_at||'-'}</td>
        <td>${u.enabled?`<button class="btn btn-danger" onclick="toggleUser('${u.id}',false)">禁用</button>`:`<button class="btn btn-primary" onclick="toggleUser('${u.id}',true)">启用</button>`}
        <button class="btn btn-danger" onclick="delUser('${u.id}')">删除</button></td></tr>`;
    });
    html+='</tbody></table>';
    document.getElementById('users-content').innerHTML=html;
  }catch(e){document.getElementById('users-content').innerHTML='<div class="empty">加载失败</div>'}
}
async function createUser(){
  const id=document.getElementById('newUserId').value;
  const dn=document.getElementById('newUserName').value;
  if(!id.startsWith('sm-')){alert('ID需以sm-开头');return}
  await fetch('/api/v1/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,display_name:dn})});
  loadUsers();loadOverview();
}
async function toggleUser(id,enable){
  await fetch('/api/v1/users/'+id+'/'+(enable?'enable':'disable'),{method:'PUT'});
  loadUsers();
}
async function delUser(id){
  if(!confirm('删除用户 '+id+'?'))return;
  await fetch('/api/v1/users/'+id,{method:'DELETE'});
  loadUsers();loadOverview();
}
document.querySelectorAll('.nav a').forEach(a=>a.addEventListener('click',e=>{
  e.preventDefault();
  document.querySelectorAll('.nav a').forEach(x=>x.classList.remove('active'));
  a.classList.add('active');
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('active'));
  document.getElementById(a.dataset.panel).classList.add('active');
  if(a.dataset.panel==='overview')loadOverview();
  if(a.dataset.panel==='jobs')loadJobs();
  if(a.dataset.panel==='users')loadUsers();
  if(a.dataset.panel==='ingestion')loadIngestionJobs();
  if(a.dataset.panel==='review')loadReviewQueue();
}));
async function uploadJsonl(){
  const f=document.getElementById('jsonlFile').files[0];
  if(!f){alert('请选择 .jsonl 文件');return}
  const form=new FormData();form.append('file',f);
  document.getElementById('uploadStatus').textContent='上传中...';
  const r=await fetch('/api/v1/ingest',{method:'POST',body:form});
  const d=await r.json();
  document.getElementById('uploadStatus').textContent=`导入完成: ${d.imported}/${d.total_lines} 行, 失败 ${d.failed}`;
  loadIngestionJobs();
}
async function loadIngestionJobs(){
  try{
    const r=await fetch('/api/v1/ingest');
    if(r.status===404){document.getElementById('ingestion-content').innerHTML='<div class="empty">ingestion_jobs API 待实现</div>';return}
  }catch(e){}
  document.getElementById('ingestion-content').innerHTML='<div class="empty">上传 JSONL 文件自动入库。通过 /admin/review 审核。</div>';
}
async function loadReviewQueue(){
  document.getElementById('review-content').innerHTML='<div class="empty">查询 auto_pending 内容按审核状态筛选</div>';
}
loadOverview();
</script>
</body></html>"""


@router.get("/admin", response_class=HTMLResponse)
@router.get("/admin/", response_class=HTMLResponse)
@router.get("/admin/overview", response_class=HTMLResponse)
@router.get("/admin/resources", response_class=HTMLResponse)
@router.get("/admin/jobs", response_class=HTMLResponse)
@router.get("/admin/users", response_class=HTMLResponse)
@router.get("/admin/ingestion", response_class=HTMLResponse)
@router.get("/admin/review", response_class=HTMLResponse)
async def admin_panel():
    return HTMLResponse(content=ADMIN_HTML)
