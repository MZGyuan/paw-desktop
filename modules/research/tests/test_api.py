from __future__ import annotations
import time
from fastapi.testclient import TestClient
from app.main import create_app

def completed_run(client: TestClient, run_id: str) -> dict:
    for _ in range(100):
        result=client.get(f'/api/v1/runs/{run_id}').json()
        if result['status'] in {'completed','failed','cancelled'}:
            return result
        time.sleep(0.02)
    raise AssertionError('run did not finish')

def test_local_api_topic_run_report_schedule_and_package():
    client=TestClient(create_app())
    assert client.get('/health').json()['status']=='ok'
    assert client.get('/api/v1/module').json()['module_id']=='research'
    topic=client.post('/api/v1/topics',json={'topic':'API integration fixture','objective':'local test','perspectives':['academic']}).json()
    updated=client.patch(f"/api/v1/topics/{topic['id']}",json={'objective':'updated'}).json()
    assert updated['objective']=='updated'
    schedule=client.post('/api/v1/schedules',json={'topic_id':topic['id'],'frequency':'weekly'}).json()
    assert client.patch(f"/api/v1/schedules/{schedule['id']}",json={'enabled':False}).json()['enabled']==0
    run=client.post(f"/api/v1/topics/{topic['id']}/runs",json={'mode':'initial'}).json()
    assert completed_run(client,run['id'])['status']=='completed'
    reports=client.get('/api/v1/reports',params={'topic_id':topic['id']}).json()
    assert len(reports)==1
    report_id=reports[0]['id']
    assert client.get(f'/api/v1/reports/{report_id}/export').status_code==200
    package=client.get(f'/api/v1/reports/{report_id}/package').json()
    assert package['package_type']=='research_package'
    assert package['report_id']==report_id
    assert client.get('/').status_code==200
    assert client.get('/api/v1/documents/not-found/content').status_code==404