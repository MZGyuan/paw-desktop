from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from .storage import Repository, now
from .config import Settings, settings
from .adapters.sources import SourceRegistry

PERSPECTIVES=['domestic','international','academic','industry','engineering','commercial']
class ResearchWorkflow:
    def __init__(self, repo:Repository, config:Settings=settings, sources:SourceRegistry|None=None):
        self.repo=repo; self.config=config; self.sources=sources or SourceRegistry.default(); self.pool=ThreadPoolExecutor(max_workers=config.max_parallel_collections)
    def start(self,topic_id,mode='initial',prevent_overlap=False):
        run=self.repo.create_run_if_idle(topic_id,mode) if prevent_overlap else self.repo.create_run(topic_id,mode)
        if not run:return None
        self.pool.submit(self.execute,run['id']); return run
    def execute(self,run_id):
        run=self.repo.get_run(run_id); topic=self.repo.get_topic(run['topic_id'])
        try:
            self.repo.set_run(run_id,status='running',stage='planning',checkpoint={'schema_version':'1.0','topic':topic['topic']})
            if self.repo.get_run(run_id)['cancel_requested']: return self._cancel(run_id)
            self.repo.set_run(run_id,stage='collecting')
            # Deterministic baseline evidence: preserves topic/plan locally without inventing external facts.
            plan=(f"Research topic: {topic['topic']}\nObjective: {topic['objective'] or 'not specified'}\n"
                  f"Selected perspectives: {', '.join(topic['perspectives'])}\n"
                  "This is a local deterministic research-plan record, not external evidence.")
            self.repo.archive_document(url=None,title='Research plan (deterministic)',content=plan.encode(),source_type='generated_plan',scope='local',language='en',topic_id=topic['id'],run_id=run_id,mime_type='text/plain')
            failures=[]
            if self.config.enable_network_collection:
                candidates, failures = self.sources.search(topic['topic'], self.config.max_results_per_query, self.config.allowed_source_adapters)
                for candidate in candidates:
                    if self.repo.get_run(run_id)['cancel_requested']: return self._cancel(run_id)
                    self.repo.archive_document(url=candidate.url,title=candidate.title,content=candidate.archive_bytes(),source_type=candidate.source_type,scope=candidate.geographic_scope,language=candidate.language,publisher=candidate.publisher,publication_date=candidate.publication_date,topic_id=topic['id'],run_id=run_id,mime_type='application/json')
            self.repo.set_run(run_id,stage='synthesizing')
            docs=self.repo.documents_for_topic(topic['id']); previous=self.repo.reports(topic['id']); kind='incremental' if run['mode']=='incremental' else 'initial'
            lines=[f'# {topic["topic"]}', '', f'> Report type: deterministic {kind} digest', '> AI synthesis is disabled; no paid model calls were made.', '', '## Research objective',topic['objective'] or 'Not specified.','', '## Evidence inventory']
            for d in docs: lines.append(f'- [{d["id"]}] {d["title"]} — {d["source_type"]}; access: {d["access_status"]}.')
            lines += ['', '## Findings', 'This deterministic digest does not generate factual conclusions beyond archived evidence metadata.', '', '## Limitations']
            lines += ['Network collection was disabled for this run.' if not self.config.enable_network_collection else 'Collected academic records are metadata/abstract-level evidence unless original full text was separately archived.']
            if failures:
                lines += ['', '## Source failures'] + [f"- {item['adapter_id']}: {item['error']}" for item in failures]
            lines += ['', '## Unresolved questions', '- Which accessible primary materials should be downloaded and archived next?', '', '## References']
            lines += [f'- [{d["id"]}] {d["title"]}' for d in docs]
            report=self.repo.save_report(topic['id'],run_id,kind,'\n'.join(lines)+'\n')
            self.repo.set_run(run_id,status='completed',stage='completed',completed_at=now(),checkpoint={'report_id':report['id'],'document_count':len(docs),'failed_sources':failures})
            self.repo.event('research.run.completed',run_id,{'run_id':run_id,'report_id':report['id']})
        except Exception as e:
            self.repo.set_run(run_id,status='failed',stage='failed',completed_at=now(),errors=[str(e)]); self.repo.event('research.run.failed',run_id,{'run_id':run_id,'error':str(e)})
    def _cancel(self,run_id): self.repo.set_run(run_id,status='cancelled',stage='cancelled',completed_at=now())
