"""Run unchanged dashboard tests with a fresh working-directory fixture on managed Windows."""
from pathlib import Path
import sys
import uuid

import pytest


class FixtureDirectory:
    @pytest.fixture
    def tmp_path(self):
        # The managed Windows account cannot enumerate pytest's mode-0700 directories.
        path = Path(__file__).resolve().parent / ("fixture-" + uuid.uuid4().hex)
        path.mkdir()
        return path


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    tests = ("test_observatory_api.py", "test_overview.py", "test_protocol_ui.py", "test_archive.py", "test_release.py", "test_refinements.py")
    paths = [str(root / "checks" / item) for item in tests]
    raise SystemExit(pytest.main(["-q", "-p", "no:cacheprovider", "--tb=short", *paths],
                                plugins=[FixtureDirectory()]))
