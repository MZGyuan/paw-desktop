# Release preflight

Run this Windows-only preflight from the PKS project before a release candidate, commit intended for release, or any proposal to change PAW Knowledge lifecycle status:

```powershell
cd modules\personal-knowledge
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\release-preflight.ps1
```

If the current shell has a restrictive execution policy, invoke it without changing any persistent policy:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\release-preflight.ps1
```

The script uses the checked project virtual environments and writes UTF-8 logs to a newly created temporary directory. Pass `-LogDirectory <absolute-path>` to retain evidence in a specific release workspace.

## Required gates

The preflight fails unless all of the following succeed in order:

1. The complete PKS pytest suite: `.\.venv\Scripts\python.exe -m pytest -q -ra`.
2. The complete Personal Notes pytest suite: `..\personal-notes\.venv\Scripts\python.exe -m pytest -q -ra`.
3. The isolated real-process Personal Notes authorization/revocation E2E: `scripts\verify_personal_notes_revocation_e2e.py`.

The E2E gate requires all three pieces of evidence:

```text
"status": "E2E_PASS"
E2E_CLEANUP_ROOT_REMAINS=False
exit code 0
```

The E2E starts isolated localhost services on ports `17863` and `17864`, uses temporary data only, verifies grant/import/search/citation/review/revocation/reconciliation, stops its complete service process trees, confirms those ports are released, and removes its temporary root. Do not run it while another process owns either port.

`PREFLIGHT_PASS` is the only success result. Preserve the reported log directory with the release evidence.

Passing this preflight does **not** authorize enabling PAW Knowledge. `knowledge.enabled` and `knowledge.managed` must remain disabled until the separate PAW lifecycle smoke coverage and release approval criteria are satisfied.