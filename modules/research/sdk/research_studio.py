from __future__ import annotations
import json, urllib.parse, urllib.request
class ResearchStudioClient:
    def __init__(self,base_url='http://127.0.0.1:7861'): self.base_url=base_url.rstrip('/')
    def _request(self,path,method='GET',body=None):
        data=json.dumps(body).encode() if body is not None else None; req=urllib.request.Request(self.base_url+path,data=data,method=method,headers={'Content-Type':'application/json'} if data else {})
        with urllib.request.urlopen(req,timeout=30) as r:return json.loads(r.read())
    def health_check(self): return self._request('/health')
    def create_topic(self,topic,objective=None,perspectives=None): return self._request('/api/v1/topics','POST',{'topic':topic,'objective':objective,'perspectives':perspectives})
    def list_topics(self): return self._request('/api/v1/topics')
    def start_research(self,topic_id,mode='initial'): return self._request(f'/api/v1/topics/{topic_id}/runs','POST',{'mode':mode})
    def get_run_status(self,run_id): return self._request(f'/api/v1/runs/{run_id}/status')
    def cancel_run(self,run_id): return self._request(f'/api/v1/runs/{run_id}/cancel','POST',{})
    def configure_schedule(self,topic_id,frequency='manual',interval_minutes=None): return self._request('/api/v1/schedules','POST',{'topic_id':topic_id,'frequency':frequency,'interval_minutes':interval_minutes})
    def search_documents(self,q=''): return self._request('/api/v1/documents?q='+urllib.parse.quote(q))
    def get_report(self,report_id): return self._request(f'/api/v1/reports/{report_id}')
    def export_research_package(self,report_id): return self._request(f'/api/v1/reports/{report_id}/package')
    def list_knowledge_assets(self): return self._request('/api/v1/knowledge/assets')
    def import_personal_note(self,topic_id,asset_id,grant_id): return self._request(f'/api/v1/topics/{topic_id}/personal-notes/import','POST',{'asset_id':asset_id,'grant_id':grant_id})
