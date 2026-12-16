from __future__ import annotations
import httpx
import pytest
from app.adapters.sources import ArxivAdapter, CrossrefAdapter, OpenAlexAdapter, SafeHttpFetcher, SourceAccessError, SourceRegistry
from app.config import Settings
from app.storage import Repository
from app.workflows import ResearchWorkflow

def client_for(handler): return httpx.Client(transport=httpx.MockTransport(handler))

def test_academic_adapters_normalize_fixture_responses():
    def handler(request):
        if 'openalex' in str(request.url): return httpx.Response(200,json={'results':[{'id':'https://openalex.org/W1','display_name':'Open title','doi':'https://doi.org/10.1/x','publication_date':'2026-01-02','language':'en','authorships':[{'author':{'display_name':'Ada'}}],'primary_location':{'source':{'display_name':'Journal'}}}]})
        if 'crossref' in str(request.url): return httpx.Response(200,json={'message':{'items':[{'DOI':'10.2/y','title':['Cross title'],'publisher':'Publisher','published':{'date-parts':[[2025,2,3]]},'author':[{'given':'Grace','family':'Hopper'}]}]}})
        return httpx.Response(200,content=b'''<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/1</id><title>Arxiv title</title><published>2024-01-01T00:00:00Z</published><updated>2024-01-01T00:00:00Z</updated><summary>abstract</summary><author><name>Lin</name></author><link title="pdf" href="https://arxiv.org/pdf/1"/></entry></feed>''')
    assert OpenAlexAdapter(client_for(handler)).search('x',1)[0].title=='Open title'
    assert CrossrefAdapter(client_for(handler)).search('x',1)[0].authors==('Grace Hopper',)
    assert ArxivAdapter(client_for(handler)).search('x',1)[0].title=='Arxiv title'

def test_safe_fetcher_rejects_local_url_before_request(monkeypatch):
    monkeypatch.setattr('socket.getaddrinfo',lambda *args,**kwargs:[(None,None,None,None,('127.0.0.1',0))])
    with pytest.raises(SourceAccessError): SafeHttpFetcher.validate_url('http://example.test/a')
    with pytest.raises(SourceAccessError): SafeHttpFetcher.validate_url('http://localhost/a')

def test_network_enabled_workflow_archives_fixture_metadata(tmp_path):
    class FixtureAdapter:
        adapter_id='fixture'
        def search(self,query,limit):
            from app.adapters.sources import SourceCandidate
            return [SourceCandidate('fixture','academic_metadata','Fixture paper','https://example.test/paper',publisher='Fixture Lab',publication_date='2026-01-01',summary='fixture')]
    repo=Repository(tmp_path/'research.sqlite3'); topic=repo.create_topic('fixture topic',None,['academic']); run=repo.create_run(topic['id'],'initial')
    config=Settings(root_dir=tmp_path,enable_network_collection=True,allowed_source_adapters=('fixture',),max_results_per_query=1)
    ResearchWorkflow(repo,config,SourceRegistry({'fixture':FixtureAdapter()})).execute(run['id'])
    docs=repo.documents_for_topic(topic['id'])
    assert repo.get_run(run['id'])['status']=='completed'
    assert any(d['title']=='Fixture paper' and d['source_type']=='academic_metadata' for d in docs)