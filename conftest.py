"""Make src/ importable for the test suite without relying on an editable
install (whose .pth activation has proven unreliable on some macOS/Python
combinations due to provenance xattrs)."""

import sys
from pathlib import Path

SRC = Path(__file__).parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
