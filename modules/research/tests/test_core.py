from pathlib import Path
from app.storage import Repository
from app.workflows import ResearchWorkflow
def test_topic_document_dedupe_report_and_backup(tmp_path:Path):
    repo=Repository(tmp_path/'research.sqlite3'); topic=repo.create_topic('test topic','objective',['academic']); run=repo.create_run(topic['id'],'initial')
    a=repo.archive_document(url='https://example.test/a',title='A',content=b'alpha',source_type='fixture',topic_id=topic['id'],run_id=run['id']); b=repo.archive_document(url='https://example.test/b',title='B',content=b'alpha',source_type='fixture',topic_id=topic['id'],run_id=run['id'])
    assert a[0]==b[0] and b[1] is True
    assert repo.search_documents('alpha')[0]['id'] == a[0]
    assert any(event[0]=='research.document.archived' for event in __import__('sqlite3').connect(tmp_path/'research.sqlite3').execute('SELECT event_type FROM events'))
    report=repo.save_report(topic['id'],run['id'],'initial','# report\n'); assert (tmp_path/report['path']).exists(); assert repo.backup().exists()
def test_workflow_generates_traceable_deterministic_digest(tmp_path:Path):
    repo=Repository(tmp_path/'research.sqlite3'); topic=repo.create_topic('cryogenic detector',None,['academic','industry']); run=repo.create_run(topic['id'],'initial'); ResearchWorkflow(repo).execute(run['id'])
    result=repo.get_run(run['id']); assert result['status']=='completed'; reports=repo.reports(topic['id']); assert len(reports)==1; assert 'AI synthesis is disabled' in (tmp_path/reports[0]['path']).read_text(encoding='utf-8')