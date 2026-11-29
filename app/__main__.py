"""Local launcher for manual smoke runs.

Host and port come from environment variables only; nothing is hard-coded.
"""
import os

import uvicorn

if __name__ == "__main__":
    host = os.environ.get("APP_HOST", "localhost")
    port = int(os.environ.get("APP_PORT", "8000"))
    uvicorn.run("app.main:app", host=host, port=port)
