"""Check fixed wCQ inputs and emit annotated GCC/x86-64 assembly."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
INPUTS = HERE.parents[2] / "benchmark" / "sealed" / "restart-01"
CASES = ("R01-4dba891c965e", "R01-45adeff04b28")
PUBLICATION = b"atomic_store(&phase2->seq2, seq);"
RELEASE = b"atomic_store_explicit(&phase2->seq2, seq, memory_order_release);"
WRAPPERS = """\
#include "wfring_cas2.h"

_Static_assert(LFATOMIC_WIDTH == 64 && LFATOMIC_BIG_WIDTH == 128, "x86-64");
_Static_assert(WFRING_DELAY == 16 && WFRING_PATIENCE_ENQ == 16 &&
               WFRING_PATIENCE_DEQ == 64, "case bounds");

void enqueue(struct wfring *ring, size_t value, struct wfring_state *state)
{
    wfring_enqueue(ring, 4, value, false, state);
}

size_t dequeue(struct wfring *ring, struct wfring_state *state)
{
    return wfring_dequeue(ring, 4, false, state);
}

lfatomic_big_t split_load(_Atomic(lfatomic_big_t) *pair)
{
    return __lfaba_load(pair, memory_order_acquire);
}

lfatomic_big_t wide_load(_Atomic(lfatomic_big_t) *pair)
{
    return __lfaba_load_atomic(pair, memory_order_acquire);
}

lfatomic_t help_phase2(_Atomic(lfatomic_big_t) *pair, lfatomic_big_t gp)
{
    return __wfring_load_global_help_phase2(pair, gp);
}

bool slow_inc(_Atomic(lfatomic_big_t) *global, _Atomic(lfatomic_t) *local,
              lfatomic_t *prev, _Atomic(lfsatomic_t) *threshold,
              struct wfring_phase2 *phase2)
{
    return __wfring_slow_inc(global, local, prev, threshold, phase2);
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="a new directory under /tmp")
    args = parser.parse_args()
    models = [json.loads((INPUTS / case / "model.json").read_bytes()) for case in CASES]
    if {item["phase2_publish"] for item in models} != {"seq_cst", "release"}:
        raise ValueError("unexpected phase2 publication pair")
    if {key: value for key, value in models[0].items() if key != "phase2_publish"} != {
        key: value for key, value in models[1].items() if key != "phase2_publish"
    }:
        raise ValueError("the case models differ beyond the publication order")

    args.output.mkdir()
    subprocess.run(["gcc", "--version"], check=True)
    for case, model in zip(CASES, models):
        work = args.output / case
        work.mkdir()
        for filename, expected in model["sources"].items():
            source = (args.source / filename).read_bytes()
            digest = hashlib.sha256(source).hexdigest()
            if digest != expected:
                raise ValueError(f"{case} {filename}: expected {expected}, got {digest}")
            print(f"{case} {digest} {filename}", flush=True)
            if filename == "wfring_cas2.h":
                if source.count(PUBLICATION) != 1:
                    raise ValueError("phase2 publication site must occur once")
                if model["phase2_publish"] == "release":
                    source = source.replace(PUBLICATION, RELEASE)
            destination = work / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source)

        (work / "tso_wrappers.c").write_text(WRAPPERS, encoding="utf-8")
        command = ["gcc", "-std=gnu11", "-O2", "-mcx16", "-g", "-S", "-fverbose-asm",
                   "tso_wrappers.c", "-o", "tso_wrappers.s"]
        print(f"{work}: {' '.join(command)}", flush=True)
        subprocess.run(command, check=True, cwd=work)


if __name__ == "__main__":
    main()
