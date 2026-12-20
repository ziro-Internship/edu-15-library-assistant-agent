
"""Build the SQLite library database from synthetic JSON data."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.tools.database import DB_PATH, build_database


if __name__ == "__main__":
    build_database()
    print(f"Library database created successfully: {DB_PATH}")
