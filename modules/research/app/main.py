from __future__ import annotations
from pathlib import Path
from .config import settings
from .storage import Repository
from .workflows import ResearchWorkflow, PERSPECTIVES
from .scheduler import SchedulerService
from .adapters.personal_notes import PersonalNotesClient, PersonalNotesImportError
from .services.personal_notes_import import PersonalNotesImportService
repo=Repository(settings.database_path); workflow=ResearchWorkflow(repo)
scheduler=SchedulerService(repo,workflow)
personal_notes_importer=PersonalNotesImportService(repo,PersonalNotesClient(settings.personal_notes_url))

def create_app():
    try:
        from fastapi import FastAPI, HTTPException
        from fastapi.responses import FileResponse, HTMLResponse
    except ImportError as e: raise RuntimeError('Web dependencies are not installed. Run scripts\\setup.ps1.') from e
    app=FastAPI(title='AI Research Studio',version='0.1.0',docs_url='/api/docs',openapi_url='/api/openapi.json')
    @app.on_event('startup')
    def start_scheduler():
        if settings.scheduler_enabled: scheduler.start()
    @app.on_event('shutdown')
    def stop_scheduler(): scheduler.stop()
    @app.get('/health')
    def health(): return {'status':'ok','version':'0.1.0','local_only':settings.host in ('127.0.0.1','localhost'),'ai_enabled':settings.enable_ai}
    @app.get('/api/v1/module')
    def module(): import json; return json.loads((settings.root_dir/'module.json').read_text(encoding='utf-8'))
    @app.get('/api/v1/capabilities')
    def capabilities(): return {'perspectives':PERSPECTIVES,'network_collection_enabled':settings.enable_network_collection,'ai_enabled':False,'source_adapters':workflow.sources.statuses(settings.allowed_source_adapters)}
    @app.get('/api/v1/sources')
    def sources(): return workflow.sources.statuses(settings.allowed_source_adapters)
    @app.post('/api/v1/topics')
    def create_topic(body:dict): return repo.create_topic(body.get('topic','').strip(),body.get('objective'),body.get('perspectives') or PERSPECTIVES) if body.get('topic','').strip() else (_ for _ in ()).throw(HTTPException(400,'topic is required'))
    @app.get('/api/v1/topics')
    def topics(): return repo.list_topics()
    @app.get('/api/v1/topics/{topic_id}')
    def topic(topic_id:str):
        r=repo.get_topic(topic_id)
        if not r: raise HTTPException(404,'topic not found')
        return r
    @app.patch('/api/v1/topics/{topic_id}')
    def patch_topic(topic_id:str,body:dict):
        updated=repo.update_topic(topic_id,topic=body.get('topic'),objective=body.get('objective'),perspectives=body.get('perspectives'),status=body.get('status'))
        if not updated: raise HTTPException(404,'topic not found')
        return updated
    @app.post('/api/v1/topics/{topic_id}/runs')
    def start(topic_id:str,body:dict|None=None):
        if not repo.get_topic(topic_id): raise HTTPException(404,'topic not found')
        return workflow.start(topic_id,(body or {}).get('mode','initial'))
    @app.get('/api/v1/runs/{run_id}')
    def run(run_id:str):
        r=repo.get_run(run_id)
        if not r: raise HTTPException(404,'run not found')
        return r
    @app.get('/api/v1/runs/{run_id}/status')
    def status(run_id:str): return run(run_id)
    @app.post('/api/v1/runs/{run_id}/cancel')
    def cancel(run_id:str): repo.cancel(run_id); return {'run_id':run_id,'cancel_requested':True}
    @app.post('/api/v1/schedules')
    def create_schedule(body:dict):
        if not repo.get_topic(body.get('topic_id','')): raise HTTPException(404,'topic not found')
        frequency=body.get('frequency','manual')
        if frequency not in {'once','daily','weekly','monthly','custom','manual'}: raise HTTPException(400,'invalid frequency')
        try:return scheduler.create(body['topic_id'],frequency,body.get('interval_minutes'))
        except ValueError as error: raise HTTPException(400,str(error)) from error
    @app.get('/api/v1/schedules')
    def schedules(): return repo.list_schedules()
    @app.patch('/api/v1/schedules/{schedule_id}')
    def patch_schedule(schedule_id:str,body:dict):
        try: updated=scheduler.update(schedule_id,frequency=body.get('frequency'),interval_minutes=body.get('interval_minutes'),enabled=body.get('enabled'))
        except ValueError as error: raise HTTPException(400,str(error)) from error
        if not updated: raise HTTPException(404,'schedule not found')
        return updated
    @app.get('/api/v1/scheduler/status')
    def scheduler_status(): return scheduler.status()
    @app.post('/api/v1/scheduler/dispatch')
    def scheduler_dispatch(): return {'actions':scheduler.dispatch_due()}
    @app.get('/api/v1/documents')
    def documents(q:str=''): return repo.search_documents(q)
    @app.get('/api/v1/documents/{doc_id}')
    def document(doc_id:str):
        d=next((x for x in repo.search_documents('') if x['id']==doc_id),None)
        if not d: raise HTTPException(404,'document not found')
        return d
    @app.get('/api/v1/documents/{doc_id}/content')
    def content(doc_id:str):
        d=document(doc_id); path=(settings.data_dir/d['extracted_path']).resolve()
        if settings.data_dir.resolve() not in path.parents or not path.is_file(): raise HTTPException(404,'content unavailable')
        return FileResponse(path,media_type='text/plain')
    @app.post('/api/v1/topics/{topic_id}/personal-notes/import')
    def import_personal_note(topic_id:str,body:dict):
        asset_id=str(body.get('asset_id','')).strip(); grant_id=str(body.get('grant_id','')).strip()
        if not asset_id or not grant_id: raise HTTPException(400,'asset_id and grant_id are required')
        try: return personal_notes_importer.import_asset(topic_id,asset_id,grant_id)
        except LookupError as error: raise HTTPException(404,str(error)) from error
        except PersonalNotesImportError as error: raise HTTPException(403,str(error)) from error
    @app.get('/api/v1/reports')
    def reports(topic_id:str|None=None): return repo.reports(topic_id)
    @app.get('/api/v1/reports/{report_id}')
    def report(report_id:str):
        r=repo.get_report(report_id)
        if not r: raise HTTPException(404,'report not found')
        return r
    @app.get('/api/v1/reports/{report_id}/export')
    def export(report_id:str):
        r=report(report_id); p=(settings.data_dir/r['path']).resolve()
        if settings.data_dir.resolve() not in p.parents: raise HTTPException(404,'invalid report path')
        return FileResponse(p,filename=p.name,media_type='text/markdown')
    @app.get('/api/v1/reports/{report_id}/package')
    def research_package(report_id:str):
        r=report(report_id); topic_record=repo.get_topic(r['topic_id']); docs=repo.documents_for_topic(r['topic_id']); markdown=(settings.data_dir/r['path']).read_text(encoding='utf-8')
        return {'schema_version':'1.0','package_type':'research_package','research_topic':topic_record['topic'],'research_objective':topic_record['objective'],'report_id':r['id'],'report_version':r['version'],'report_kind':r['kind'],'created_at':r['created_at'],'markdown':markdown,'important_evidence':[{'evidence_id':d['id'],'title':d['title'],'source_url':d['url']} for d in docs],'source_asset_ids':['asset_'+d['id'] for d in docs],'limitations':['Deterministic digest unless AI is explicitly enabled and independently recorded.']}
    @app.get('/api/v1/knowledge/assets')
    def assets(): return [{'asset_id':'asset_'+d['id'],'document_id':d['id'],'schema_version':'1.0','title':d['title'],'source_module':'research','provenance':__import__('json').loads(d['metadata'])} for d in repo.search_documents('')]
    @app.get('/api/v1/usage')
    def usage(): return repo.usage()
    @app.get('/',response_class=HTMLResponse)
    def ui(): return '''<html><head><title>AI Research Studio</title><style>body{font:15px system-ui;max-width:900px;margin:3rem auto;padding:0 1rem}input,textarea,button{padding:.6rem;margin:.25rem;width:100%}button{width:auto}pre{background:#f4f4f4;padding:1rem;white-space:pre-wrap}</style></head><body><h1>AI Research Studio</h1><p>本地优先 · 证据归档 · AI 默认禁用</p><input id="topic" placeholder="输入研究主题"><textarea id="objective" placeholder="可选研究目标"></textarea><button onclick="go()">开始确定性研究</button><pre id="out">准备就绪</pre><script>async function go(){let b={topic:topic.value,objective:objective.value};let t=await fetch('/api/v1/topics',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(x=>x.json());let r=await fetch('/api/v1/topics/'+t.id+'/runs',{method:'POST'}).then(x=>x.json());out.textContent='已开始：'+r.id;}</script></body></html>'''
    return app
def run():
    import uvicorn; uvicorn.run(create_app(),host=settings.host,port=settings.port)
