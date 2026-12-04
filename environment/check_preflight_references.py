"""Verify the archived preflight references and, optionally, their tool Git objects."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from urllib.parse import urlsplit


ARCHIVE = Path(__file__).resolve().parents[1] / "references" / "preflight"
CHECKOUTS = {
    "tokio-rs/loom": "loom",
    "rust-lang/miri": "miri",
    "MPI-SWS/genmc": "genmc",
    "hernanponcedeleon/Dat3M": "dat3m",
}


def verify(tool_root):
    manifest = (ARCHIVE / "manifest.json").read_bytes()
    rows = json.loads(manifest)
    paths = set()
    heads = {}
    results = []
    for row in rows:
        path = (ARCHIVE / row["file"]).resolve()
        if not path.is_relative_to(ARCHIVE) or path in paths:
            raise ValueError(f"Invalid or duplicate archive path: {row['file']}")
        paths.add(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != row["sha256"]:
            raise ValueError(f"SHA-256 mismatch: {row['file']}")

        git_object = None
        url = urlsplit(row["url"])
        parts = url.path.strip("/").split("/", 3)
        project = "/".join(parts[:2])
        if tool_root is not None and url.hostname == "raw.githubusercontent.com" and project in CHECKOUTS:
            _, _, revision, original = parts
            checkout = tool_root / CHECKOUTS[project]
            if project not in heads:
                heads[project] = subprocess.check_output(
                    ["git", "-C", checkout, "rev-parse", "HEAD"], text=True
                ).strip()
            if revision != row["commit"] or revision != heads[project]:
                raise ValueError(f"Pinned revision differs from checkout: {row['file']}")
            git_object = f"{revision}:{original}"
            source = subprocess.check_output(["git", "-C", checkout, "show", git_object])
            if hashlib.sha256(source).hexdigest() != digest:
                raise ValueError(f"Git object differs from archive: {row['file']}")
        results.append({"file": row["file"], "sha256": digest, "git_object": git_object})
    return {"manifest_sha256": hashlib.sha256(manifest).hexdigest(), "files": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool-root", type=Path, help="Directory containing the pinned tool checkouts")
    args = parser.parse_args()
    print(json.dumps(verify(args.tool_root), indent=2))
