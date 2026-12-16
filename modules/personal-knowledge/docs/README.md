# Personal Knowledge Studio 0.1.0

## Start (Windows)

```powershell
cd modules\personal-knowledge
.\.venv\Scripts\python.exe -m pip install -e .[dev]
.\scripts\run.ps1
```

Open `http://127.0.0.1:7864/` or `http://127.0.0.1:7864/api/docs`.

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Release preflight

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\release-preflight.ps1
```

See [RELEASE_PREFLIGHT.md](RELEASE_PREFLIGHT.md). The preflight runs both full
pytest suites plus the isolated real-process Personal Notes revocation E2E and
requires its cleanup marker; passing it does not enable PAW Knowledge.

Original archival copies: `data/originals`; metadata/FTS: `data/metadata.sqlite3`; extracted text: `data/derived`; backups: `data/backups`.

For Personal Notes imports, PKS performs a startup reconciliation and then repeats status-only revocation checks every 300 seconds by default. Override the local interval with `PKS_PERSONAL_NOTES_RECONCILE_SECONDS` (minimum `30`). Any unavailable, malformed, unknown, expired, or revoked status fails closed and quarantines the imported PKS copy.

`PKS_PERSONAL_NOTES_URL` defaults to `http://127.0.0.1:7863` and may be overridden only with another localhost URL for isolated local testing.