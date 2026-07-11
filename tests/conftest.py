"""
tests/conftest.py
Puts youtube/ on sys.path once so `import v2` resolves to youtube/v2
throughout the test suite, without relying on tests/v2/ being importable
as a package (that directory name collides with youtube/v2 by design —
both are named "v2" — so it must NOT have its own __init__.py, or pytest's
module cache will bind the name "v2" to the test package instead of the
source package).
"""

import sys
from pathlib import Path

YOUTUBE_DIR = Path(__file__).parent.parent / "youtube"
if str(YOUTUBE_DIR) not in sys.path:
    sys.path.insert(0, str(YOUTUBE_DIR))
