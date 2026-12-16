from __future__ import annotations

import os

import uvicorn


def run() -> None:
    """Start Knowledge Studio on its dedicated localhost port.

    Personal Notes owns 7863.  Knowledge Studio defaults to 7864 so it can be
    operated independently while PAW keeps the module disabled until the
    Personal Notes authorization/revocation integration is complete.
    """
    host = os.getenv("PKS_HOST", "127.0.0.1")
    if host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("Personal Knowledge Studio only supports localhost binding.")
    uvicorn.run("app.main:app", host=host, port=int(os.getenv("PKS_PORT", "7864")), reload=False)


if __name__ == "__main__":
    run()