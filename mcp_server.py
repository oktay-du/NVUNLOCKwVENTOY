"""Source checkout entry point."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
if __name__ == "__main__":
    import runpy
    runpy.run_path(str(Path(__file__).resolve().parent / "src" / "mcp_server.py"), run_name="__main__")
else:
    from src.mcp_server import *
