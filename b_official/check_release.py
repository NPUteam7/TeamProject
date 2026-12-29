"""Run in a trusted fresh extraction after validating both ZIP hashes."""
from pathlib import Path
from hashlib import sha256
import json

root = Path(__file__).resolve().parent
manifest = json.loads((root / "release.json").read_bytes())
for name, digest in manifest["files"].items():
    if sha256((root / name).read_bytes()).hexdigest() != digest:
        raise SystemExit("release mismatch: " + name)
print(manifest["policy"], len(manifest["files"]), "file fingerprints OK")
