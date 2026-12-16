# Personal Knowledge Studio

See [docs/README.md](docs/README.md). Version 0.1.0, local-first baseline.

## Local runtime

- Default binding: `http://127.0.0.1:7864`.
- Port `7863` belongs to Personal Notes and must not be used by this module.
- Override only for isolated local development with `PKS_HOST` and `PKS_PORT`, or
  `scripts\run.ps1 -Port <port>`.
- This port separation alone does **not** enable Personal Notes content import.
  Personal Notes authorization, revocation, RAG/cache/export exclusion, and
  end-to-end tests must be implemented before PAW enables this module.

## Release preflight

Run `Set-ExecutionPolicy -Scope Process Bypass`, then
`scripts\release-preflight.ps1` before a release candidate. See
[`docs/RELEASE_PREFLIGHT.md`](docs/RELEASE_PREFLIGHT.md) for required test,
real-process E2E, cleanup, and evidence gates. This does not enable PAW
Knowledge.