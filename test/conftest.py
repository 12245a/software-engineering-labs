"""Make the desktop project's flat modules importable in pytest."""

from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
source = root / "code"
if not (source / "ticketing.py").is_file():
    source = root / "project" / "code"
sys.path.insert(0, str(source))
