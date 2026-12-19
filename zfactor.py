"""Command-line entry point. Existing hosts can still import xfactor."""
from pathlib import Path
import sys

if __name__ == "__main__" and (sys.flags.isolated or getattr(sys.flags, "safe_path", False)):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from xfactor import cli


if __name__ == "__main__":
    cli()
