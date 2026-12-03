"""
main.py - Backend Entry Point.

Run this script to launch the PARKLINK FastAPI backend server:
    python backend/main.py
"""

import sys
from pathlib import Path
import uvicorn

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.config import settings


def main() -> None:
    """Launch the Uvicorn ASGI server."""
    print("=" * 65)
    print(f"  Starting {settings.PROJECT_NAME} v{settings.VERSION}")
    print(f"  Environment  : {settings.ENVIRONMENT}")
    print(f"  Server URL   : http://{settings.HOST}:{settings.PORT}")
    print(f"  Health Check : http://{settings.HOST}:{settings.PORT}/api/health")
    print(f"  Swagger Docs : http://{settings.HOST}:{settings.PORT}{settings.DOCS_URL}")
    print("=" * 65)

    uvicorn.run(
        "backend.app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info",
    )


if __name__ == "__main__":
    main()
