"""Print the API's OpenAPI schema. The frontend turns it into TypeScript types."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
# Building the schema opens no connections, so placeholder addresses are enough.
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://unused")
os.environ.setdefault("REDIS_URL", "redis://unused")

from app.main import app  # noqa: E402

print(json.dumps(app.openapi(), indent=2))
