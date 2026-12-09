import os
import threading

import uvicorn

from src.internal_api import app as internal_app
from src.mcp_server import build_app


def main() -> None:
    mcp_port = int(os.environ.get("MCP_PORT", "8080"))
    internal_port = int(os.environ.get("INTERNAL_PORT", "8081"))

    def serve_internal() -> None:
        uvicorn.run(internal_app, host="0.0.0.0", port=internal_port, log_level="info")

    thread = threading.Thread(target=serve_internal, daemon=True)
    thread.start()
    uvicorn.run(build_app(), host="0.0.0.0", port=mcp_port, log_level="info")


if __name__ == "__main__":
    main()
