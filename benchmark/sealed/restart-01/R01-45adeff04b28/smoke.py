"""Check the pinned source and run a normal, bounded FIFO replay."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def main(source):
    here = Path(__file__).resolve().parent
    options = json.loads((here / "model.json").read_text(encoding="utf-8"))
    order = options["phase2_publish"]
    if order not in {"seq_cst", "release"}:
        raise ValueError("invalid phase-two publication order")

    with TemporaryDirectory(prefix="bounded-fifo-") as directory:
        work = Path(directory)
        for filename, expected in options["sources"].items():
            data = (source / filename).read_bytes()
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"unexpected SHA-256 for {filename}")
            destination = work / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)

        if order == "release":
            header = work / "wfring_cas2.h"
            data = header.read_bytes()
            operation = b"atomic_store(&phase2->seq2, seq);"
            if data.count(operation) != 1:
                raise ValueError("phase-two publication must occur at exactly one source site")
            changed = b"atomic_store_explicit(&phase2->seq2, seq, memory_order_release);"
            header.write_bytes(data.replace(operation, changed))

        shutil.copyfile(here / "smoke.c", work / "smoke.c")
        subprocess.run(
            ["gcc", "-std=gnu11", "-O2", "-mcx16", "smoke.c", "-latomic", "-o", "smoke"],
            cwd=work,
            check=True,
        )
        subprocess.run([str(work / "smoke")], cwd=work, check=True, timeout=10)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
