from __future__ import annotations
from pathlib import Path
import httpx
class PersonalKnowledgeClient:
    def __init__(self, base_url: str='http://127.0.0.1:7863'): self.base_url=base_url.rstrip('/')
    def _request(self, method: str, path: str, **kwargs):
        response=httpx.request(method, self.base_url+path, timeout=30, **kwargs); response.raise_for_status(); return response.json()
    def health_check(self): return self._request('GET','/health')
    def register_asset(self, file_path: str|Path, **kwargs): return self._request('POST','/api/v1/assets',json={'file_path':str(file_path),**kwargs})
    def get_asset(self, asset_id: str): return self._request('GET',f'/api/v1/assets/{asset_id}')
    def list_assets(self, principal='owner'): return self._request('GET','/api/v1/assets',params={'principal':principal})
    def start_indexing(self, asset_id: str): return self._request('POST','/api/v1/index/jobs',params={'asset_id':asset_id})
    def search(self, query: str, **kwargs): return self._request('POST','/api/v1/search',json={'query':query,**kwargs})
    def query(self, query: str, **kwargs): return self._request('POST','/api/v1/query',json={'query':query,**kwargs})
    def request_review(self,start_at:str,end_at:str,**kwargs): return self._request('POST','/api/v1/reviews',json={'start_at':start_at,'end_at':end_at,**kwargs})