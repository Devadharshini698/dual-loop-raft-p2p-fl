"""Dashboard-only adapter. Import the repository runtime without duplicating evidence."""
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
if not (PROJECT / "src").is_dir():
    raise RuntimeError(f"Cannot locate the original project at {PROJECT}")
sys.path.insert(1, str(PROJECT))
