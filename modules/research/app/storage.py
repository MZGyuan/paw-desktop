from __future__ import annotations
import hashlib, json, shutil, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path

def now() -> str: return datetime.now(timezone.utc).isoformat()
def uid(prefix: str) -> str: return f"{prefix}_{uuid.uuid4().hex}"
_UNSET = object()

class Repository:
    def __init__(self, db_path: Path):
        self.db_path = db_path; db_path.parent.mkdir(parents=True, exist_ok=True); self._migrate()
    def _connect(self):
        c = sqlite3.connect(self.db_path); c.row_factory = sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c
    def _migrate(self):
        with self._connect() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS topics(id TEXT PRIMARY KEY, topic TEXT NOT NULL, objective TEXT, perspectives TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active');
            CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, topic_id TEXT NOT NULL REFERENCES topics(id), mode TEXT NOT NULL, status TEXT NOT NULL, stage TEXT NOT NULL, cancel_requested INTEGER NOT NULL DEFAULT 0, started_at TEXT NOT NULL, completed_at TEXT, errors TEXT NOT NULL DEFAULT '[]', checkpoint TEXT NOT NULL DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, sha256 TEXT UNIQUE, url TEXT, title TEXT NOT NULL, publisher TEXT, publication_date TEXT, retrieved_at TEXT NOT NULL, source_type TEXT NOT NULL, geographic_scope TEXT NOT NULL, language TEXT, mime_type TEXT, original_path TEXT, extracted_path TEXT, access_status TEXT NOT NULL, metadata TEXT NOT NULL DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS topic_documents(topic_id TEXT NOT NULL REFERENCES topics(id), document_id TEXT NOT NULL REFERENCES documents(id), first_run_id TEXT NOT NULL REFERENCES runs(id), PRIMARY KEY(topic_id,document_id));
            CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, topic_id TEXT NOT NULL REFERENCES topics(id), run_id TEXT NOT NULL REFERENCES runs(id), kind TEXT NOT NULL, version INTEGER NOT NULL, path TEXT NOT NULL, created_at TEXT NOT NULL, previous_report_id TEXT, UNIQUE(topic_id,version));
            CREATE TABLE IF NOT EXISTS schedules(id TEXT PRIMARY KEY, topic_id TEXT NOT NULL REFERENCES topics(id), frequency TEXT NOT NULL, interval_minutes INTEGER, enabled INTEGER NOT NULL DEFAULT 1, last_run_at TEXT, next_run_at TEXT, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, event_type TEXT NOT NULL, schema_version TEXT NOT NULL, occurred_at TEXT NOT NULL, correlation_id TEXT, payload TEXT NOT NULL, delivered_at TEXT);
            CREATE VIRTUAL TABLE IF NOT EXISTS document_fts USING fts5(document_id UNINDEXED,title,content);
            ''')
            c.execute("INSERT OR IGNORE INTO schema_migrations VALUES(1,?)", (now(),))
    def create_topic(self, topic:str, objective:str|None, perspectives:list[str]) -> dict:
        i=uid('topic'); t=now()
        with self._connect() as c: c.execute("INSERT INTO topics VALUES(?,?,?,?,?,?,?)",(i,topic,objective,json.dumps(perspectives,ensure_ascii=False),t,t,'active'))
        self.event('research.topic.created',i,{'topic_id':i}); return self.get_topic(i)
    def get_topic(self, i):
        with self._connect() as c:
            r=c.execute("SELECT * FROM topics WHERE id=?",(i,)).fetchone()
            if not r: return None
            d=dict(r); d['perspectives']=json.loads(d['perspectives']); return d
    def list_topics(self):
        with self._connect() as c: return [self.get_topic(r['id']) for r in c.execute("SELECT id FROM topics ORDER BY created_at DESC")]
    def update_topic(self, i, *, topic=None, objective=None, perspectives=None, status=None):
        current=self.get_topic(i)
        if not current: return None
        values={
            'topic': topic if topic is not None else current['topic'],
            'objective': objective if objective is not None else current['objective'],
            'perspectives': json.dumps(perspectives if perspectives is not None else current['perspectives'],ensure_ascii=False),
            'status': status if status is not None else current['status'],
            'updated_at': now(),
        }
        with self._connect() as c:c.execute("UPDATE topics SET topic=:topic,objective=:objective,perspectives=:perspectives,status=:status,updated_at=:updated_at WHERE id=:id",{**values,'id':i})
        return self.get_topic(i)
    def create_run(self, topic_id, mode):
        i=uid('run'); t=now()
        with self._connect() as c:c.execute("INSERT INTO runs(id,topic_id,mode,status,stage,started_at) VALUES(?,?,?,?,?,?)",(i,topic_id,mode,'queued','queued',t))
        self.event('research.run.started',i,{'run_id':i,'topic_id':topic_id}); return self.get_run(i)
    def create_run_if_idle(self, topic_id, mode):
        """Create a run only when this topic has no queued/running run."""
        i=uid('run'); t=now()
        with self._connect() as c:
            active=c.execute("SELECT id FROM runs WHERE topic_id=? AND status IN ('queued','running') LIMIT 1",(topic_id,)).fetchone()
            if active:return None
            c.execute("INSERT INTO runs(id,topic_id,mode,status,stage,started_at) VALUES(?,?,?,?,?,?)",(i,topic_id,mode,'queued','queued',t))
        self.event('research.run.started',i,{'run_id':i,'topic_id':topic_id,'trigger':'scheduler'}); return self.get_run(i)
    def get_run(self,i):
        with self._connect() as c:
            r=c.execute("SELECT * FROM runs WHERE id=?",(i,)).fetchone()
            if not r:return None
            d=dict(r); d['errors']=json.loads(d['errors']); d['checkpoint']=json.loads(d['checkpoint']); d['cancel_requested']=bool(d['cancel_requested']); return d
    def set_run(self,i,**values):
        if 'checkpoint' in values and isinstance(values['checkpoint'],dict):
            values['checkpoint']=json.dumps(values['checkpoint'],ensure_ascii=False)
        if 'errors' in values and isinstance(values['errors'],list):
            values['errors']=json.dumps(values['errors'],ensure_ascii=False)
        cols=', '.join(f'{k}=?' for k in values);
        with self._connect() as c:c.execute(f"UPDATE runs SET {cols} WHERE id=?",(*values.values(),i))
    def cancel(self,i): self.set_run(i,cancel_requested=1)
    def archive_document(self, *, url:str|None=None,title:str,content:bytes,source_type:str,scope:str='unknown',language:str|None=None,publisher:str|None=None,publication_date:str|None=None,topic_id:str,run_id:str,mime_type='text/html',metadata:dict|None=None,dedupe_identity:str|None=None):
        content_hash=hashlib.sha256(content).hexdigest(); document_key=hashlib.sha256(f'{dedupe_identity}\0{content_hash}'.encode('utf-8')).hexdigest() if dedupe_identity else content_hash; root=self.db_path.parent; orig=root/'documents'/content_hash[:2]/f'{content_hash}.bin'; ext=root/'extracted'/f'{content_hash}.txt'; orig.parent.mkdir(parents=True,exist_ok=True); ext.parent.mkdir(parents=True,exist_ok=True)
        with self._connect() as c:
            old=c.execute("SELECT id FROM documents WHERE sha256=?",(document_key,)).fetchone()
            if old:
                if metadata:
                    current=c.execute("SELECT metadata FROM documents WHERE id=?",(old['id'],)).fetchone()
                    merged={**json.loads(current['metadata']),**metadata}
                    merged.pop("authorization_grant_id", None)
                    c.execute("UPDATE documents SET metadata=? WHERE id=?",(json.dumps(merged,ensure_ascii=False),old['id']))
                c.execute("INSERT OR IGNORE INTO topic_documents VALUES(?,?,?)",(topic_id,old['id'],run_id)); return old['id'],True
        orig.write_bytes(content); text=content.decode('utf-8','replace'); ext.write_text(text,encoding='utf-8'); i=uid('doc')
        with self._connect() as c:
            c.execute("INSERT INTO documents VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(i,document_key,url,title,publisher,publication_date,now(),source_type,scope,language,mime_type,str(orig.relative_to(root)),str(ext.relative_to(root)),'archived',json.dumps(metadata or {},ensure_ascii=False)))
            c.execute("INSERT INTO topic_documents VALUES(?,?,?)",(topic_id,i,run_id)); c.execute("INSERT INTO document_fts(document_id,title,content) VALUES(?,?,?)",(i,title,text))
        self.event('research.document.archived',run_id,{'document_id':i}); self.event('knowledge.asset.registered',run_id,{'asset_id':f'asset_{i}','document_id':i}); return i,False
    def documents_for_topic(self,topic_id):
        with self._connect() as c:return [dict(x) for x in c.execute("SELECT d.* FROM documents d JOIN topic_documents td ON td.document_id=d.id WHERE td.topic_id=? ORDER BY d.retrieved_at DESC",(topic_id,))]
    def search_documents(self,q=''):
        with self._connect() as c:
            if q:return [dict(x) for x in c.execute("SELECT d.* FROM document_fts f JOIN documents d ON d.id=f.document_id WHERE document_fts MATCH ?",(q,))]
            return [dict(x) for x in c.execute("SELECT * FROM documents ORDER BY retrieved_at DESC")]
    def save_report(self,topic_id,run_id,kind,content):
        root=self.db_path.parent; rows=[]
        with self._connect() as c: rows=c.execute("SELECT id,version FROM reports WHERE topic_id=? ORDER BY version DESC",(topic_id,)).fetchall()
        version=(rows[0]['version'] if rows else 0)+1; i=uid('report'); p=root/'reports'/topic_id; p.mkdir(parents=True,exist_ok=True); path=p/f'{version:03d}_{kind}.md'; path.write_text(content,encoding='utf-8')
        with self._connect() as c:c.execute("INSERT INTO reports VALUES(?,?,?,?,?,?,?,?)",(i,topic_id,run_id,kind,version,str(path.relative_to(root)),now(),rows[0]['id'] if rows else None))
        self.event('research.report.generated',run_id,{'report_id':i}); return self.get_report(i)
    def get_report(self,i):
        with self._connect() as c:
            r=c.execute("SELECT * FROM reports WHERE id=?",(i,)).fetchone()
            return dict(r) if r else None
    def reports(self,topic_id=None):
        with self._connect() as c:return [dict(x) for x in c.execute("SELECT * FROM reports " + ("WHERE topic_id=? " if topic_id else "") + "ORDER BY created_at DESC",(topic_id,) if topic_id else ())]
    def create_schedule(self, topic_id, frequency, interval_minutes=None, next_run_at=None):
        i=uid('schedule'); created=now()
        with self._connect() as c:c.execute("INSERT INTO schedules VALUES(?,?,?,?,?,?,?,?)",(i,topic_id,frequency,interval_minutes,1,None,next_run_at,created))
        return self.get_schedule(i)
    def get_schedule(self, i):
        with self._connect() as c:
            row=c.execute("SELECT * FROM schedules WHERE id=?",(i,)).fetchone()
            return dict(row) if row else None
    def list_schedules(self):
        with self._connect() as c:return [dict(x) for x in c.execute("SELECT * FROM schedules ORDER BY created_at DESC")]
    def update_schedule(self, i, *, frequency=_UNSET, interval_minutes=_UNSET, enabled=_UNSET, next_run_at=_UNSET, last_run_at=_UNSET):
        current=self.get_schedule(i)
        if not current:return None
        with self._connect() as c:c.execute("UPDATE schedules SET frequency=?,interval_minutes=?,enabled=?,next_run_at=?,last_run_at=? WHERE id=?",(frequency if frequency is not _UNSET else current['frequency'],interval_minutes if interval_minutes is not _UNSET else current['interval_minutes'],int(enabled) if enabled is not _UNSET else current['enabled'],next_run_at if next_run_at is not _UNSET else current['next_run_at'],last_run_at if last_run_at is not _UNSET else current['last_run_at'],i))
        return self.get_schedule(i)
    def due_schedules(self, current_time):
        with self._connect() as c:return [dict(x) for x in c.execute("SELECT * FROM schedules WHERE enabled=1 AND next_run_at IS NOT NULL AND next_run_at<=? ORDER BY next_run_at",(current_time,))]
    def event(self,event_type,correlation_id,payload):
        with self._connect() as c:c.execute("INSERT INTO events VALUES(?,?,?,?,?,?,NULL)",(uid('evt'),event_type,'1.0',now(),correlation_id,json.dumps(payload,ensure_ascii=False)))
    def usage(self):
        with self._connect() as c:return {'ai_enabled':False,'paid_calls':0,'documents':c.execute('SELECT count(*) FROM documents').fetchone()[0],'reports':c.execute('SELECT count(*) FROM reports').fetchone()[0]}
    def backup(self):
        target=self.db_path.parent/'backups'/f'research_{datetime.now().strftime("%Y%m%d_%H%M%S")}.sqlite3'; target.parent.mkdir(exist_ok=True); shutil.copy2(self.db_path,target); return target
