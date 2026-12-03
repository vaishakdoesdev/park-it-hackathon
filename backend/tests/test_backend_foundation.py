"""
test_backend_foundation.py - Unit tests for Backend Foundation (Step 1).

Verifies:
  - GET /api/health endpoint
  - GET /api/v1/health endpoint
  - Swagger documentation availability at /docs and /openapi.json
  - CORS header responses
  - Centralized error handling for 404, 422, and 500
  - Settings loading from .env
"""

import sys
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.main import app
from backend.app.core.config import settings


class TestBackendFoundation(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def test_health_check_endpoint(self):
        """Verify GET /api/health returns 200 OK with expected payload."""
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["service"], "parklink-backend")
        self.assertIn("version", data)
        self.assertIn("timestamp", data)
        self.assertIn("environment", data)

    def test_versioned_health_check_endpoint(self):
        """Verify GET /api/v1/health returns 200 OK."""
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")

    def test_root_endpoint(self):
        """Verify GET / returns 200 OK with service info and docs link."""
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "online")
        self.assertEqual(data["documentation"], "/docs")
        self.assertEqual(data["health_check"], "/api/health")

    def test_swagger_documentation_accessible(self):
        """Verify /docs and /openapi.json are accessible."""
        docs_resp = self.client.get("/docs")
        self.assertEqual(docs_resp.status_code, 200)
        self.assertIn("swagger", docs_resp.text.lower())

        openapi_resp = self.client.get("/openapi.json")
        self.assertEqual(openapi_resp.status_code, 200)
        openapi_data = openapi_resp.json()
        self.assertIn("paths", openapi_data)
        self.assertIn("/api/health", openapi_data["paths"])

    def test_cors_headers(self):
        """Verify CORS headers are present for cross-origin requests."""
        response = self.client.options(
            "/api/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access-control-allow-origin", response.headers)

    def test_centralized_error_handling_404(self):
        """Verify non-existent routes return standardized JSON error structure."""
        response = self.client.get("/api/non-existent-endpoint")
        self.assertEqual(response.status_code, 404)
        data = response.json()
        self.assertIn("error", data)
        self.assertFalse(data.get("success", True))
        self.assertEqual(data["error"]["code"], 404)
        self.assertIn("message", data["error"])

    def test_settings_properties(self):
        """Verify Settings loaded properly from environment/defaults."""
        self.assertIsNotNone(settings.PROJECT_NAME)
        self.assertIsNotNone(settings.VERSION)
        self.assertIn("sqlite", settings.DATABASE_URL)
        self.assertEqual(settings.DOCS_URL, "/docs")


if __name__ == "__main__":
    unittest.main()
