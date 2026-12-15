from __future__ import annotations

import json
import shutil
import subprocess
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse

from .config import settings
from .core import SharedIntegrationCore
from .lifecycle import ModuleLifecycle, ModuleLifecycleError


core = SharedIntegrationCore(settings.database_path)
core.seed_modules([
    {"module_id": "memos", "name": "Memos 笔记引擎", "base_url": settings.memos_url, "health_path": "/", "launch_path": "/", "project_path": None, "python_path": None, "entry_path": None, "managed": 0, "enabled": 1, "authorization_domain": None, "capabilities": ["note_editor"]},
    {"module_id": "personal_notes", "name": "个人记录", "base_url": settings.personal_notes_url, "health_path": "/health", "launch_path": "/", "project_path": r"E:\Productivity\Personal_Notes_Studio", "python_path": r"E:\Productivity\Personal_Notes_Studio\.venv\Scripts\python.exe", "entry_path": r"E:\Productivity\Personal_Notes_Studio\run.py", "managed": 1, "enabled": 1, "authorization_domain": "personal_notes", "capabilities": ["memos_adapter", "knowledge_asset_export", "periodic_review", "authorized_grants"]},
    {"module_id": "research", "name": "专题研究", "base_url": settings.research_url, "health_path": "/health", "launch_path": "/", "project_path": r"E:\Productivity\AI_Research_Studio", "python_path": r"E:\Productivity\AI_Research_Studio\.venv\Scripts\python.exe", "entry_path": r"E:\Productivity\AI_Research_Studio\run.py", "managed": 1, "enabled": 1, "authorization_domain": None, "capabilities": ["topic_research", "authorized_personal_notes_import", "reports"]},
    {"module_id": "blog", "name": "Blog", "base_url": settings.blog_url, "health_path": "/health", "launch_path": "/", "project_path": r"E:\Productivity\AI_Blog_Studio", "python_path": r"E:\Productivity\AI_Blog_Studio\.venv\Scripts\python.exe", "entry_path": r"E:\Productivity\AI_Blog_Studio\run.py", "managed": 1, "enabled": 1, "authorization_domain": None, "capabilities": ["author_workspace", "hugo_staging"]},
    {"module_id": "podcast", "name": "Podcast", "base_url": settings.podcast_url, "health_path": "/api/v1/health", "launch_path": "/", "project_path": r"E:\Productivity\AI_Podcast_Studio", "python_path": r"E:\Productivity\AI_Podcast_Studio\.venv\Scripts\python.exe", "entry_path": r"E:\Productivity\AI_Podcast_Studio\run.py", "managed": 1, "enabled": 1, "authorization_domain": None, "capabilities": ["recording", "transcript", "export"]},
    {"module_id": "knowledge", "name": "个人知识库", "base_url": "http://127.0.0.1:7864", "health_path": "/health", "launch_path": "/", "project_path": r"E:\Productivity\Personal_Knowledge_Studio", "python_path": r"E:\Productivity\Personal_Knowledge_Studio\.venv\Scripts\python.exe", "entry_path": r"E:\Productivity\Personal_Knowledge_Studio\run.py", "managed": 0, "enabled": 0, "authorization_domain": None, "capabilities": ["local_hybrid_retrieval", "rag_fallback"]},
])
lifecycle = ModuleLifecycle(core)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    lifecycle.shutdown_owned()


app = FastAPI(title="PAW V0.1 Alpha", version="0.1.1-alpha", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)


def request_json(method: str, url: str, **kwargs):
    try:
        response = httpx.request(method, url, timeout=20, trust_env=False, **kwargs)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(502, f"模块请求失败：{error}") from error


def lifecycle_http_error(error: ModuleLifecycleError, status_code: int = 503) -> HTTPException:
    return HTTPException(
        status_code,
        {
            "module_id": error.module_id,
            "message": str(error),
            "startup_log": str(error.log_path) if error.log_path else None,
            "retryable": True,
        },
    )


def ensure_module_available(module_id: str) -> None:
    module = core.module(module_id)
    if not module:
        raise HTTPException(404, "模块不存在")
    if lifecycle.health(module)["state"] != "available":
        try:
            lifecycle.start(module_id)
        except ModuleLifecycleError as error:
            raise lifecycle_http_error(error) from error


@app.get("/health")
def health():
    return {"status": "ok", "module_id": "paw_desktop", "version": "0.1.1-alpha", "local_only": settings.host in {"127.0.0.1", "localhost"}}


@app.get("/api/v1/modules")
def modules():
    states = {item["module_id"]: item for item in lifecycle.all_health()}
    return [{**module, "health": states[module["module_id"]]} for module in core.modules()]


@app.post("/api/v1/modules/{module_id}/start")
def start_module(module_id: str):
    try:
        return lifecycle.start(module_id)
    except KeyError:
        raise HTTPException(404, "模块不存在")
    except ModuleLifecycleError as error:
        raise lifecycle_http_error(error, 409) from error


@app.post("/api/v1/modules/{module_id}/stop")
def stop_module(module_id: str):
    try:
        return lifecycle.stop(module_id)
    except ModuleLifecycleError as error:
        raise lifecycle_http_error(error, 409) from error


@app.get("/api/v1/assets")
def assets():
    return core.assets()


@app.post("/api/v1/assets/personal-notes/sync")
def sync_personal_note_assets():
    items = request_json("GET", f"{settings.personal_notes_url}/api/v1/knowledge-assets")
    registered = [core.register_asset(source_module="personal_notes", source_asset_id=item["asset_id"], content_hash=item.get("content_hash"), privacy_level=item.get("privacy_level"), provenance={"source_note_id": item.get("source_note_id"), "version": item.get("version"), "source": "personal_notes_api"}) for item in items]
    return {"registered": registered}


@app.post("/api/v1/personal-notes/grants")
def create_personal_notes_grant(body: dict):
    owner_token = str(body.get("owner_token", ""))
    if not owner_token:
        raise HTTPException(400, "需要 Personal Notes owner token；该 token 不会由 PAW Desktop 持久化")
    payload = {key: body[key] for key in ("asset_id", "grantee_module", "scope", "expires_at", "note") if body.get(key) is not None}
    result = request_json("POST", f"{settings.personal_notes_url}/api/v1/integration/grants", headers={"X-PAW-Owner-Token": owner_token}, json=payload)
    core.audit("shared.grant.created_via_authority", "personal_notes", {"asset_id": payload.get("asset_id"), "consumer": payload.get("grantee_module"), "scope": payload.get("scope")})
    return result


@app.post("/api/v1/personal-notes/grants/{grant_id}/revoke")
def revoke_personal_notes_grant(grant_id: str, body: dict):
    owner_token = str(body.get("owner_token", ""))
    if not owner_token:
        raise HTTPException(400, "需要 Personal Notes owner token；该 token 不会由 PAW Desktop 持久化")
    result = request_json("POST", f"{settings.personal_notes_url}/api/v1/integration/grants/{grant_id}/revoke", headers={"X-PAW-Owner-Token": owner_token})
    core.audit("shared.grant.revoked_via_authority", "personal_notes", {"grant_id_redacted": True})
    return result


@app.post("/api/v1/research/topics")
def create_research_topic(body: dict):
    ensure_module_available("research")
    return request_json("POST", f"{settings.research_url}/api/v1/topics", json={"topic": body.get("topic", "").strip(), "objective": body.get("objective"), "perspectives": body.get("perspectives") or ["engineering"]})


@app.post("/api/v1/research/topics/{topic_id}/import-personal-note")
def import_personal_note(topic_id: str, body: dict):
    # Capability is forwarded once to the existing Research contract, never stored by this hub.
    ensure_module_available("research")
    result = request_json("POST", f"{settings.research_url}/api/v1/topics/{topic_id}/personal-notes/import", json={"asset_id": body.get("asset_id"), "grant_id": body.get("grant_id")})
    core.audit("shared.personal_notes.import_requested", "research", {"topic_id": topic_id, "asset_id": body.get("asset_id")})
    return result


@app.get("/api/v1/research/topics")
def research_topics():
    ensure_module_available("research")
    return request_json("GET", f"{settings.research_url}/api/v1/topics")


@app.get("/api/v1/research/documents")
def research_documents():
    ensure_module_available("research")
    return request_json("GET", f"{settings.research_url}/api/v1/documents")


@app.post("/api/v1/feedback")
def feedback(body: dict):
    category = str(body.get("category", "usability"))
    content = str(body.get("content", "")).strip()
    if not content:
        raise HTTPException(422, "反馈内容不能为空")
    return core.submit_feedback(category, content, {"module_states": lifecycle.all_health()})


@app.get("/api/v1/feedback")
def feedback_list():
    return core.feedback()


@app.get("/api/v1/feedback/export.json")
def feedback_json():
    return core.feedback()


@app.get("/api/v1/feedback/export.md", response_class=PlainTextResponse)
def feedback_markdown():
    return "\n\n".join(f"## {item['created_at']} · {item['category']} · {item['status']}\n\n{item['content']}" for item in core.feedback()) or "# PAW Feedback Inbox\n\n暂无反馈。"


@app.post("/api/v1/maintenance/backup")
def backup():
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = settings.data_dir / "backups" / f"paw_desktop_{stamp}.sqlite3"
    return {"backup_path": str(core.backup(target))}


@app.get("/", response_class=HTMLResponse)
def ui():
    return HTML


HTML = r'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>PAW V0.1 Alpha</title><style>
:root{--bg:#f5f7fb;--card:#fff;--ink:#18202b;--muted:#697586;--line:#dbe2ea;--accent:#1769e0;--ok:#14804a;--warn:#b7791f;--bad:#c53030}*{box-sizing:border-box}body{margin:0;font:14px system-ui,'Microsoft YaHei',sans-serif;background:var(--bg);color:var(--ink)}header{height:58px;background:#122033;color:#fff;display:flex;align-items:center;padding:0 20px;gap:12px}header b{font-size:18px}.sub{color:#bfcee0;font-size:12px}.layout{display:grid;grid-template-columns:220px 1fr;min-height:calc(100vh - 58px)}nav{padding:14px;border-right:1px solid var(--line);background:#fff}nav button{width:100%;border:0;background:transparent;padding:10px;text-align:left;border-radius:7px;color:var(--ink);cursor:pointer}nav button:hover,nav button.active{background:#e8f0ff;color:#1254b5}main{padding:22px;max-width:1250px}.page{display:none}.page.active{display:block}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(245px,1fr));gap:14px}.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:15px;box-shadow:0 1px 2px #00000008}.card h3{margin:0 0 8px}.muted{color:var(--muted)}.status{font-size:12px;font-weight:700}.available{color:var(--ok)}.stopped,.partial{color:var(--warn)}.failed,.unavailable{color:var(--bad)}button,input,textarea,select{font:inherit}button.action{border:0;background:var(--accent);color:#fff;padding:8px 12px;border-radius:6px;cursor:pointer}button.ghost{border:1px solid var(--line);background:#fff;padding:7px 10px;border-radius:6px;cursor:pointer}input,textarea,select{width:100%;border:1px solid var(--line);border-radius:6px;padding:8px;margin:4px 0 10px}textarea{min-height:95px}table{width:100%;border-collapse:collapse;background:#fff}th,td{padding:8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}.row{display:flex;gap:10px;flex-wrap:wrap}.notice{border-left:4px solid var(--accent);background:#eaf2ff;padding:10px}.hidden{display:none}code{font-size:12px;word-break:break-all}@media(max-width:760px){.layout{grid-template-columns:1fr}nav{display:flex;overflow:auto;gap:4px;border-right:0;border-bottom:1px solid var(--line);padding:6px}nav button{min-width:max-content}main{padding:14px}}</style></head><body>
<header><b>PAW V0.1 Alpha</b><span class="sub">本地优先 · 个人数据不离开本机 · 安全授权上下文</span></header><div class="layout"><nav id="nav"></nav><main>
<section id="工作台" class="page active"><h1>工作台</h1><p class="muted">关闭此窗口不会自动停止由 PAW 启动的模块；可在“系统设置”安全停止 PAW 所拥有的进程。</p><div id="modules" class="grid"></div></section>
<section id="专题研究" class="page"><h1>专题研究</h1><div class="grid"><div class="card"><h3>创建研究主题</h3><input id="topic" placeholder="研究主题"><textarea id="objective" placeholder="研究目标（可选）"></textarea><button class="action" onclick="createTopic()">创建主题</button></div><div class="card"><h3>从个人记录授权导入</h3><p class="muted">grant 仅在本次请求中使用，不由桌面保存。</p><select id="asset"></select><input id="topicId" placeholder="Research topic ID"><input id="grantId" type="password" placeholder="grant ID（能力秘密）"><button class="action" onclick="importNote()">导入为研究证据</button></div></div><h3>研究主题</h3><div id="topics"></div><h3>研究证据</h3><div id="documents"></div></section>
<section id="个人记录" class="page"><h1>个人记录</h1><div class="notice">日常创建、编辑与保存由 Memos 完成。PAW 不复制编辑器。</div><p><button class="action" onclick="openModule('memos')">打开 Memos</button> <button class="ghost" onclick="openModule('personal_notes')">打开个人记录服务</button> <button class="ghost" onclick="syncAssets()">刷新可授权资产元数据</button></p><div id="assetList"></div></section>
<section id="个人知识库" class="page"><h1>个人知识库</h1><p class="notice">当前模块因历史端口冲突已禁用自动启动。不会自动把已撤销授权的个人记录加入 RAG、缓存、导出或派生报告。</p><p class="muted">可在系统设置中检查其状态；完成独立端口配置与访问策略审查后再启用。</p></section>
<section id="Blog" class="page"><h1>Blog</h1><p>仅打开实际可用的本地 Blog Studio；不自动发布。</p><button class="action" onclick="openModule('blog')">打开 Blog Studio</button></section>
<section id="Podcast" class="page"><h1>Podcast</h1><p>仅打开实际可用的本地 Podcast Studio。若未配置 Provider，模块仍会明确报告其可用状态与限制。</p><button class="action" onclick="openModule('podcast')">打开 Podcast Studio</button></section>
<section id="周期总结" class="page"><h1>周期总结</h1><p>Personal Notes 的确定性周报可通过其服务界面/API 使用。不会默认调用付费模型。</p><button class="action" onclick="openModule('personal_notes')">打开个人记录与回顾</button></section>
<section id="日常任务" class="page"><h1>日常任务</h1><p class="notice">日常任务模块尚未实现，因此不会伪造可用功能。当前可独立使用已运行的记录、研究、Blog 与 Podcast 模块。</p></section>
<section id="使用反馈" class="page"><h1>使用反馈</h1><div class="card"><select id="feedbackCategory"><option value="bug">Bug</option><option value="usability">易用性问题</option><option value="requirement">新需求</option><option value="ai_quality">AI 输出质量</option><option value="performance">性能问题</option></select><textarea id="feedbackContent" placeholder="描述实际使用中的问题、需求或建议。不会自动修改生产代码。"></textarea><button class="action" onclick="submitFeedback()">提交反馈</button> <button class="ghost" onclick="window.open('/api/v1/feedback/export.md')">导出 Markdown</button> <button class="ghost" onclick="window.open('/api/v1/feedback/export.json')">导出 JSON</button></div><div id="feedbackList"></div></section>
<section id="系统设置" class="page"><h1>系统设置</h1><div class="card"><h3>Personal Notes 授权管理</h3><p class="muted">owner token 只用于本次请求，不写入 PAW Desktop 数据库。撤销只阻断未来从 Personal Notes 读取；不会删除此前已获授权归档的 Research 历史证据。</p><input id="ownerToken" type="password" placeholder="PNS_OWNER_TOKEN"><select id="grantAsset"></select><select id="scope"><option value="content">content</option><option value="metadata">metadata</option></select><button class="action" onclick="createGrant()">创建 Research 授权</button><input id="revokeGrant" type="password" placeholder="要撤销的 grant ID"><button class="ghost" onclick="revokeGrant()">撤销授权</button><pre id="grantOutput"></pre></div><div class="card"><h3>备份</h3><p class="muted">桌面配置、共享元数据、桌面审计和反馈会备份；Personal Notes/Research 用户数据已由发布前恢复快照单独保护。</p><button class="action" onclick="backup()">备份桌面数据</button><pre id="backupOutput"></pre></div></section>
</main></div><script>
const pages=['工作台','专题研究','个人记录','个人知识库','Blog','Podcast','周期总结','日常任务','使用反馈','系统设置'];const nav=document.querySelector('#nav');
nav.innerHTML=pages.map((p,i)=>`<button class="${i?'':'active'}" onclick="showPage('${p}',this)">${p}</button>`).join('');
async function showPage(id,button){document.querySelectorAll('.page').forEach(x=>x.classList.remove('active'));document.getElementById(id).classList.add('active');document.querySelectorAll('nav button').forEach(x=>x.classList.remove('active'));button.classList.add('active');await refresh();if(id==='专题研究')await refreshResearch();}
async function api(url,opt={}){let r=await fetch(url,{headers:{'Content-Type':'application/json'},...opt});let text=await r.text();let body=text?JSON.parse(text):{};if(!r.ok){let detail=body.detail||text;if(typeof detail==='object')throw Object.assign(new Error(detail.message||'请求失败'),{detail});throw new Error(detail)}return body}
function statusLabel(s){let map={available:'可用',starting:'正在启动',stopped:'已停止',partial:'部分可用',unavailable:'不可用',failed:'失败'};return map[s]||s}
function errorMessage(error){let d=error.detail;if(d?.startup_log)return `${error.message}\n\n可重试；启动日志：\n${d.startup_log}`;return error.message}
async function refresh(){try{let [mods,assets,feedback]=await Promise.all([api('/api/v1/modules'),api('/api/v1/assets'),api('/api/v1/feedback')]);document.querySelector('#modules').innerHTML=mods.map(m=>`<div class="card"><h3>${m.name}</h3><div class="status ${m.health.state}">${statusLabel(m.health.state)}</div><p class="muted">${m.capabilities.join(' · ')}</p>${m.health.diagnostics?.reason?`<p class="muted">最近诊断：${m.health.diagnostics.reason}</p>`:''}<button class="ghost" onclick="openModule('${m.module_id}')">打开</button> ${m.managed?`<button class="ghost" onclick="startModule('${m.module_id}')">启动</button><button class="ghost" onclick="stopModule('${m.module_id}')">停止（仅 PAW 所有）</button>`:''}</div>`).join('');let opts=assets.filter(x=>x.source_module==='personal_notes').map(x=>`<option value="${x.source_asset_id}">${x.source_asset_id}</option>`).join('')||'<option>请先刷新资产</option>';['asset','grantAsset'].forEach(id=>document.getElementById(id).innerHTML=opts);document.querySelector('#assetList').innerHTML=assets.map(a=>`<div class="card"><b>${a.source_asset_id}</b><br><span class="muted">${a.privacy_level||'unknown'} · ${a.status}</span><br><code>${a.content_hash||''}</code></div>`).join('');document.querySelector('#feedbackList').innerHTML=feedback.map(x=>`<div class="card"><b>${x.category}</b> · ${x.status}<br>${x.content}<br><span class="muted">${x.created_at}</span></div>`).join('')}catch(e){console.error(e)}}
async function refreshResearch(){let topicsNode=document.querySelector('#topics'),docsNode=document.querySelector('#documents');topicsNode.innerHTML='<p class="muted">正在连接专题研究服务…</p>';docsNode.innerHTML='';try{let [topics,docs]=await Promise.all([api('/api/v1/research/topics'),api('/api/v1/research/documents')]);topicsNode.innerHTML='<table><tr><th>ID</th><th>主题</th><th>状态</th></tr>'+topics.map(x=>`<tr><td><code>${x.id}</code></td><td>${x.topic}</td><td>${x.status}</td></tr>`).join('')+'</table>';docsNode.innerHTML='<table><tr><th>标题</th><th>来源</th><th>说明</th></tr>'+docs.filter(x=>x.source_type==='personal_notes_authorized').map(x=>`<tr><td>${x.title}</td><td>${x.source_type}</td><td>历史授权副本；撤销后不会自动删除，且本 Alpha 不会自动纳入 RAG/导出。</td></tr>`).join('')+'</table>'}catch(e){topicsNode.innerHTML=`<p class="notice">专题研究服务不可用：${errorMessage(e)}</p>`}}
async function startModule(id){try{await api('/api/v1/modules/'+id+'/start',{method:'POST'});await refresh()}catch(e){alert(errorMessage(e))}} async function stopModule(id){try{await api('/api/v1/modules/'+id+'/stop',{method:'POST'});await refresh()}catch(e){alert(errorMessage(e))}}
async function openModule(id){let target=window.open('about:blank','_blank');try{let m=(await api('/api/v1/modules')).find(x=>x.module_id===id);if(m.health.state!=='available'&&m.managed){await startModule(id);m=(await api('/api/v1/modules')).find(x=>x.module_id===id)}if(m.health.state==='available'){if(target)target.location=m.base_url+m.launch_path;else window.location=m.base_url+m.launch_path}else{if(target)target.close();alert('模块当前不可用：'+statusLabel(m.health.state))}}catch(e){if(target)target.close();alert(errorMessage(e))}}
async function syncAssets(){try{await api('/api/v1/assets/personal-notes/sync',{method:'POST'});refresh()}catch(e){alert(errorMessage(e))}} async function createTopic(){try{let x=await api('/api/v1/research/topics',{method:'POST',body:JSON.stringify({topic:topic.value,objective:objective.value})});topicId.value=x.id;refreshResearch()}catch(e){alert(errorMessage(e))}} async function importNote(){try{let x=await api('/api/v1/research/topics/'+topicId.value+'/import-personal-note',{method:'POST',body:JSON.stringify({asset_id:asset.value,grant_id:grantId.value})});grantId.value='';alert('已导入证据：'+x.document_id);refreshResearch()}catch(e){alert(errorMessage(e))}}
async function createGrant(){try{let x=await api('/api/v1/personal-notes/grants',{method:'POST',body:JSON.stringify({owner_token:ownerToken.value,asset_id:grantAsset.value,grantee_module:'research',scope:scope.value,note:'PAW Desktop explicit authorization'})});grantOutput.textContent='Grant 已创建。请复制后仅用于一次明确的 Research 导入：\n'+JSON.stringify(x,null,2)}catch(e){alert(e.message)}} async function revokeGrant(){try{let x=await api('/api/v1/personal-notes/grants/'+revokeGrant.value+'/revoke',{method:'POST',body:JSON.stringify({owner_token:ownerToken.value})});revokeGrant.value='';grantOutput.textContent=JSON.stringify(x,null,2)}catch(e){alert(e.message)}}
async function submitFeedback(){try{await api('/api/v1/feedback',{method:'POST',body:JSON.stringify({category:feedbackCategory.value,content:feedbackContent.value})});feedbackContent.value='';refresh()}catch(e){alert(e.message)}} async function backup(){try{backupOutput.textContent=JSON.stringify(await api('/api/v1/maintenance/backup',{method:'POST'}),null,2)}catch(e){alert(e.message)}}refresh();
</script></body></html>'''


def run() -> None:
    if settings.host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("PAW Desktop only supports localhost binding in Alpha.")
    # pythonw.exe provides no stdout/stderr; Uvicorn's default console log
    # configuration assumes those streams exist and crashes before binding.
    uvicorn.run(app, host=settings.host, port=settings.port, log_config=None, access_log=False)
