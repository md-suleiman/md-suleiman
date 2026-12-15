"""Create a static emergency fallback from a previously validated public snapshot."""
from pathlib import Path
import sys
import gzip
import json

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "scripts"), str(root / "netlify" / "lib")]
from render import make_files

if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "data/profile.json"
    files = make_files(json.loads(path.read_bytes()))
    target = root / "artifacts/seed.gz"
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(gzip.compress(files.encode(), mtime=0))
    print("Bundled validated fallback", path.name, target.stat().st_size, "bytes")
