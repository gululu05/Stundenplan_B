"""Entry point for the ski day recommendation application.

Start with: python src/main.py
"""

import logging
import os

import uvicorn

from webapp.api import create_app


def main() -> None:
    """Start the web application."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    # Local default: only reachable from this computer. Docker sets HOST=0.0.0.0.
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))

    uvicorn.run(create_app(), host=host, port=port)


if __name__ == "__main__":
    main()
