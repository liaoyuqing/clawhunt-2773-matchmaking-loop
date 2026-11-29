"""Local launcher for manual smoke runs.

Host and port come from environment variables only; nothing is hard-coded.
When APP_HOST is unset the ASGI server falls back to its own default loopback.
"""
import os

import uvicorn

if __name__ == "__main__":
    host = os.environ.get("APP_HOST")  # unset -> uvicorn default loopback
    port = int(os.environ.get("APP_PORT", "8000"))
    kwargs = {"port": port}
    if host:
        kwargs["host"] = host
    uvicorn.run("app.main:app", **kwargs)
