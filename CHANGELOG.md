# Changelog

## 0.1.1-alpha

- Added per-module startup locks so concurrent open/start and Research proxy requests cannot create duplicate child processes.
- Added module `enabled` enforcement, structured Chinese lifecycle diagnostics, persisted startup-log paths, and a safe failure path when another process owns a configured module port.
- Added Windows desktop single-instance protection and an existing-Hub health/identity check before binding port `7870`.
- Deferred Research API loading until the user opens the 专题研究 page; dashboard refresh no longer starts Research implicitly.
- Replaced the deprecated FastAPI shutdown event with a lifespan handler and expanded lifecycle/desktop regression coverage.

## 0.1.0-alpha

- Added PAW Desktop Hub, compatibility Shared Integration Core, lifecycle controls, feedback inbox and backup entry.
- Preserved Personal Notes as the authoritative Personal Notes grant ledger.
- Added Chinese daily-use navigation and real module status reporting.
