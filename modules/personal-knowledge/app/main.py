from __future__ import annotations
import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, Field
from app.adapters import BlogStudioAdapter, PersonalNotesAuthorizedAdapter, ResearchStudioAdapter
from app.core import KnowledgeRepository
from app.revocation import PersonalNotesReconciliationScheduler

DATA_DIR = Path(os.getenv("PKS_DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
repo = KnowledgeRepository(DATA_DIR)


def personal_notes_adapter() -> PersonalNotesAuthorizedAdapter:
    return PersonalNotesAuthorizedAdapter(os.getenv("PKS_PERSONAL_NOTES_URL", "http://127.0.0.1:7863"))


def reconciliation_interval_seconds() -> int:
    try:
        return int(os.getenv("PKS_PERSONAL_NOTES_RECONCILE_SECONDS", "300"))
    except ValueError as exc:
        raise RuntimeError("PKS_PERSONAL_NOTES_RECONCILE_SECONDS must be an integer") from exc


def reconcile_personal_notes_imports_now() -> dict:
    adapter = personal_notes_adapter()
    return repo.reconcile_personal_notes_authorizations(adapter.revocation_status)


reconciliation_scheduler = PersonalNotesReconciliationScheduler(reconcile_personal_notes_imports_now, reconciliation_interval_seconds())


@asynccontextmanager
async def lifespan(_app: FastAPI):
    reconciliation_scheduler.start()
    try:
        yield
    finally:
        reconciliation_scheduler.stop()


app = FastAPI(title="Personal Knowledge Studio", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)

class RegisterRequest(BaseModel):
    file_path: str
    source_module: str = "manual"
    source_asset_id: str | None = None
    title: str | None = None
    privacy_level: str = "private"
    permissions: list[str] = Field(default_factory=lambda: ["owner"])
    archive_copy: bool = True
    tags: list[str] = Field(default_factory=list)
class SearchRequest(BaseModel):
    query: str
    mode: str = "hybrid"
    limit: int = Field(default=8, ge=1, le=50)
    principal: str = "owner"
class QueryRequest(SearchRequest):
    use_mock_llm: bool = False
class ReviewRequest(BaseModel):
    start_at: str
    end_at: str
    principal: str = "owner"
class FolderSourceRequest(BaseModel):
    root_path: str
    recursive: bool = True
    max_files: int = Field(default=1000, ge=1, le=100000)
    max_file_size_bytes: int = Field(default=10 * 1024 * 1024, ge=1, le=1024 * 1024 * 1024)
    allowed_extensions: list[str] = Field(default_factory=list)
    privacy_level: str = "private"
    permissions: list[str] = Field(default_factory=lambda: ["owner"])
class RemovalApprovalRequest(BaseModel):
    confirmation_token: str = Field(min_length=1)
class PersonalNotesImportRequest(BaseModel):
    asset_id: str = Field(min_length=1)
    grant_id: str = Field(min_length=1)

def configured_sources():
    return {
        "research": ResearchStudioAdapter(),
        "blog": BlogStudioAdapter(),
    }

@app.get('/health')
def health(): return {'status': 'ok', 'module_id': 'knowledge', 'version': '0.1.0', 'data_dir': str(DATA_DIR)}
@app.get('/api/v1/module')
def module(): return {'module_id': 'knowledge', 'module_name': 'Personal Knowledge Studio', 'version': '0.1.0', 'api_version': 'v1'}
@app.get('/api/v1/capabilities')
def capabilities(): return {'capabilities': ['knowledge_assets','hybrid_retrieval','citations','rag_fallback','periodic_review']}
@app.get('/api/v1/sources')
def sources():
    persisted = {item['source_id']: item for item in repo.list_source_statuses()}
    output = []
    for source_id, adapter in configured_sources().items():
        health = adapter.health_check()
        repo.update_source_status(source_id, adapter.base_url, health['status'], error=health.get('reason'))
        output.append({**health, 'sync': repo.get_source_status(source_id) or persisted.get(source_id)})
    return output
@app.get('/api/v1/sources/{source_id}/status')
def source_status(source_id: str):
    adapter = configured_sources().get(source_id)
    if not adapter: raise HTTPException(404, 'Source not found')
    health = adapter.health_check()
    repo.update_source_status(source_id, adapter.base_url, health['status'], error=health.get('reason'))
    return {**health, 'sync': repo.get_source_status(source_id)}
@app.post('/api/v1/sources/{source_id}/sync')
def sync_source(source_id: str):
    adapter = configured_sources().get(source_id)
    if not adapter: raise HTTPException(404, 'Source not found')
    status = adapter.health_check()
    if status['status'] != 'available':
        raise HTTPException(503, status.get('reason', 'Source unavailable'))
    try:
        assets = adapter.list_assets()
    except (ValueError, __import__('httpx').HTTPError) as exc:
        raise HTTPException(502, f'Metadata synchronization failed: {exc}')
    # Metadata discovery is intentionally non-ingesting until an explicit export/content contract is verified.
    snapshot = repo.record_source_snapshot(source_id, adapter.base_url, assets, adapter.get_sync_cursor())
    return {'source_id': source_id, 'status': 'metadata_discovered', **snapshot, 'assets': assets}
@app.post('/api/v1/sources/folders')
def register_folder_source(request: FolderSourceRequest):
    try:
        return repo.register_folder_source(Path(request.root_path), recursive=request.recursive, max_files=request.max_files,
                                           max_file_size_bytes=request.max_file_size_bytes,
                                           allowed_extensions=request.allowed_extensions or None,
                                           privacy_level=request.privacy_level, permissions=request.permissions)
    except Exception as exc: raise HTTPException(400, str(exc))
@app.get('/api/v1/sources/folders')
def folder_sources(): return repo.list_folder_sources()
@app.get('/api/v1/sources/folders/{folder_id}/files')
def folder_source_files(folder_id: str):
    try: return repo.list_folder_source_files(folder_id)
    except KeyError: raise HTTPException(404, 'Folder source not found')
@app.get('/api/v1/sources/folders/{folder_id}/check')
def check_folder_source(folder_id: str):
    try: return repo.check_folder_source(folder_id)
    except KeyError: raise HTTPException(404, 'Folder source not found')
@app.post('/api/v1/sources/folders/{folder_id}/pause')
def pause_folder_source(folder_id: str):
    try: return repo.set_folder_source_state(folder_id, 'pause')
    except KeyError: raise HTTPException(404, 'Folder source not found')
@app.post('/api/v1/sources/folders/{folder_id}/resume')
def resume_folder_source(folder_id: str):
    try: return repo.set_folder_source_state(folder_id, 'resume')
    except KeyError: raise HTTPException(404, 'Folder source not found')
@app.delete('/api/v1/sources/folders/{folder_id}', status_code=204)
def remove_folder_source(folder_id: str):
    try: repo.remove_folder_source(folder_id)
    except KeyError: raise HTTPException(404, 'Folder source not found')
@app.post('/api/v1/sources/folders/{folder_id}/sync')
def sync_folder_source(folder_id: str):
    try: return repo.start_folder_sync_job(folder_id)
    except KeyError: raise HTTPException(404, 'Folder source not found')
    except RuntimeError as exc: raise HTTPException(409, str(exc))
    except Exception as exc: raise HTTPException(400, str(exc))
@app.post('/api/v1/assets')
def register(request: RegisterRequest):
    try: return {'asset_id': repo.register_file(Path(request.file_path), source_module=request.source_module, source_asset_id=request.source_asset_id, title=request.title, privacy_level=request.privacy_level, permissions=request.permissions, archive_copy=request.archive_copy, tags=request.tags)}
    except Exception as exc: raise HTTPException(400, str(exc))
@app.post('/api/v1/imports/personal-notes')
def import_personal_note(request: PersonalNotesImportRequest):
    try:
        payload = personal_notes_adapter().fetch_authorized_asset(request.asset_id, request.grant_id)
        asset_id = repo.register_authorized_personal_note(payload)
        job_id = repo.index(asset_id)
        return {"asset_id": asset_id, "index_job_id": job_id, "source_module": "personal_notes"}
    except __import__('httpx').HTTPStatusError as exc:
        status = exc.response.status_code
        detail = "Personal Notes 授权已失效或不允许导入" if status in {401, 403, 404} else "Personal Notes 授权资产请求失败"
        raise HTTPException(status, detail) from exc
    except (ValueError, __import__('httpx').HTTPError) as exc:
        raise HTTPException(422, str(exc)) from exc
@app.post('/api/v1/imports/personal-notes/reconcile')
def reconcile_personal_notes_imports():
    return reconcile_personal_notes_imports_now()
@app.get('/api/v1/assets')
def assets(principal: str='owner'): return repo.list_assets(principal)
@app.get('/api/v1/assets/removed')
def removed_assets(principal: str='owner'): return repo.list_removed_assets(principal)
@app.post('/api/v1/assets/{asset_id}/restore')
def restore_asset(asset_id: str):
    try: return repo.restore_removed_asset(asset_id)
    except KeyError: raise HTTPException(404, 'Asset not found')
    except ValueError as exc: raise HTTPException(400, str(exc))
@app.get('/api/v1/assets/{asset_id}/removal-impact')
def removal_impact(asset_id: str):
    try: return repo.removal_impact(asset_id)
    except KeyError: raise HTTPException(404, 'Asset not found')
@app.post('/api/v1/assets/{asset_id}/removal-requests')
def create_removal_request(asset_id: str):
    try: return repo.create_removal_request(asset_id)
    except KeyError: raise HTTPException(404, 'Asset not found')
    except RuntimeError as exc: raise HTTPException(409, str(exc))
    except ValueError as exc: raise HTTPException(400, str(exc))
@app.get('/api/v1/removal-requests/{request_id}')
def removal_request(request_id: str):
    result = repo.get_removal_request(request_id)
    if not result: raise HTTPException(404, 'Removal request not found')
    return result
@app.post('/api/v1/removal-requests/{request_id}/cancel')
def cancel_removal_request(request_id: str):
    try: return repo.cancel_removal_request(request_id)
    except KeyError: raise HTTPException(404, 'Removal request not found')
    except ValueError as exc: raise HTTPException(400, str(exc))
@app.post('/api/v1/removal-requests/{request_id}/approve')
def approve_removal_request(request_id: str, request: RemovalApprovalRequest):
    try: return repo.approve_removal_request(request_id, request.confirmation_token)
    except KeyError: raise HTTPException(404, 'Removal request not found')
    except PermissionError as exc: raise HTTPException(403, str(exc))
    except ValueError as exc: raise HTTPException(400, str(exc))
@app.get('/api/v1/assets/{asset_id}')
def asset(asset_id: str):
    result=repo.get_asset(asset_id)
    if not result: raise HTTPException(404, 'Asset not found')
    return result
@app.get('/api/v1/assets/{asset_id}/content')
def content(asset_id: str, principal: str='owner'):
    result=repo.get_asset(asset_id)
    if not result or result['source_status'] != 'active' or principal not in __import__('json').loads(result['access_permissions_json']): raise HTTPException(404, 'Asset not found')
    return FileResponse(result['original_file_uri'])
@app.post('/api/v1/index/jobs')
def index(asset_id: str):
    try: return {'job_id': repo.index(asset_id)}
    except Exception as exc: raise HTTPException(400, str(exc))
@app.get('/api/v1/index/jobs')
def jobs(): return repo.list_jobs()
@app.get('/api/v1/index/jobs/{job_id}')
def job(job_id: str):
    result = repo.get_job(job_id)
    if not result: raise HTTPException(404, 'Job not found')
    return result
@app.post('/api/v1/index/jobs/{job_id}/cancel')
def cancel_job(job_id: str):
    result = repo.request_job_cancel(job_id)
    if not result: raise HTTPException(404, 'Job not found')
    return result
@app.post('/api/v1/index/jobs/{job_id}/retry')
def retry_job(job_id: str):
    try: return repo.retry_job(job_id)
    except KeyError: raise HTTPException(404, 'Job not found')
    except RuntimeError as exc: raise HTTPException(409, str(exc))
    except ValueError as exc: raise HTTPException(400, str(exc))
@app.post('/api/v1/search')
def search(request: SearchRequest): return repo.search(request.query, principal=request.principal, mode=request.mode, limit=request.limit)
@app.post('/api/v1/query')
def query(request: QueryRequest):
    results=repo.search(request.query, principal=request.principal, mode=request.mode, limit=request.limit)
    citations=[repo.citation(x) for x in results]
    if not results: return {'mode':'retrieval_only','answer':'证据不足：在获授权知识范围内没有找到支持该问题的记录。','evidence':[], 'citations':[]}
    answer = ('Mock 解释：以下内容仅基于检索到的原始记录。\n\n' if request.use_mock_llm else '未启用 LLM；返回获授权证据摘录。\n\n') + '\n\n'.join(f"[{i+1}] {x['text'][:500]}" for i,x in enumerate(results))
    return {'mode':'mock_rag' if request.use_mock_llm else 'retrieval_only','answer':answer,'evidence':results,'citations':citations}
@app.get('/api/v1/citations/{citation_id}')
def citation(citation_id: str):
    with repo.connect() as con: row=con.execute('SELECT * FROM citations WHERE citation_id=?',(citation_id,)).fetchone()
    if not row: raise HTTPException(404,'Citation not found')
    return dict(row)
@app.post('/api/v1/reviews')
def review(request: ReviewRequest): return repo.review(request.start_at,request.end_at,request.principal)
@app.get('/api/v1/reviews')
def reviews():
    with repo.connect() as con: return [dict(x) for x in con.execute('SELECT * FROM reviews ORDER BY created_at DESC')]
@app.get('/api/v1/maintenance/status')
def maintenance(): return {'database':str(repo.db_path),'backup_dir':str(repo.backups),'fts':'sqlite_fts5'}
@app.post('/api/v1/maintenance/runs')
def backup(): return {'backup_path':str(repo.backup())}
@app.get('/', response_class=HTMLResponse)
def ui(): return '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>Personal Knowledge Studio</title><body><h1>个人知识工作室</h1><p>本地优先 · 证据检索 · 默认私有</p><p>使用 <a href="/api/docs">API 文档</a>；UI V0.1 通过 API 提供搜索、问答、知识库和回顾功能。</p></body></html>'''