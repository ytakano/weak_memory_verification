"""Run bounded public API samples and positive branch-coverage controls."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CASES = ("R01-4dba891c965e", "R01-45adeff04b28")
PUBLICATION = "atomic_store(&phase2->seq2, seq);"


def insert_once(source, anchor, replacement):
    if source.count(anchor) != 1:
        raise ValueError(f"instrumentation site is missing or ambiguous: {anchor!r}")
    return source.replace(anchor, replacement)


def instrument(source, order):
    if order == "release":
        source = insert_once(
            source, PUBLICATION,
            "atomic_store_explicit(&phase2->seq2, seq, memory_order_release);",
        )
    elif order != "seq_cst":
        raise ValueError(f"unexpected publication order: {order}")

    # Hooks count control-flow events without changing the tested memory orders.
    for anchor, suffix in (
        ("if (phase2 == NULL) break;", "\n\t\twcq_count(PHASE2_ADDON);"),
        ("atomic_compare_exchange_strong(local, &cnt_inc, cnt);\n\t\t}",
         "\n"),
        ("if (threshold != NULL)\n\t\tatomic_fetch_sub_explicit", ""),
        ("\t\t\t\tentry = tcycle ^ eidx;", ""),
        ("\t__wfring_enqueue_slow(q, order, eidx, tail, nonempty, state);", ""),
        ("\treturn __wfring_dequeue_slow(q, order, head, nonempty, state);", ""),
        ("\t\t\tatomic_compare_exchange_strong(&curr->tail, &tail, tail ^ 0x1);", ""),
        ("\tif (curr != state) {\n\t\tsize_t eidx", ""),
    ):
        before, after = {
            "if (threshold != NULL)\n\t\tatomic_fetch_sub_explicit":
                ("\tWCQ_PHASE2_PUBLISHED(global);\n\n\t", ""),
            "\t\t\t\tentry = tcycle ^ eidx;":
                ("\t\t\t\tWCQ_ENTRY_PUBLISHED();\n", ""),
            "\t__wfring_enqueue_slow(q, order, eidx, tail, nonempty, state);":
                ("\twcq_count(ENQUEUE_SLOW);\n", ""),
            "\treturn __wfring_dequeue_slow(q, order, head, nonempty, state);":
                ("\twcq_count(DEQUEUE_SLOW);\n", ""),
            "\tif (curr != state) {\n\t\tsize_t eidx":
                ("\twcq_count(PERIODIC_CHECK);\n", ""),
        }.get(anchor, ("", suffix))
        source = insert_once(source, anchor, before + anchor + after)
    source = insert_once(
        source, "atomic_compare_exchange_strong(local, &cnt_inc, cnt);\n\t\t}",
        "if (atomic_compare_exchange_strong(local, &cnt_inc, cnt))\n"
        "\t\t\t\twcq_count(PHASE2_COMPLETE);\n\t\t}",
    )
    source = insert_once(
        source, "atomic_compare_exchange_strong(&curr->tail, &tail, tail ^ 0x1);",
        "if (atomic_compare_exchange_strong(&curr->tail, &tail, tail ^ 0x1))\n"
        "\t\t\t\twcq_count(LOOKUP_COMPLETE);",
    )
    source = insert_once(
        source, "\tstruct wfring_state * curr = atomic_load(&state->next);",
        "\twcq_count(LOOKUP);\n\tstruct wfring_state * curr = atomic_load(&state->next);",
    )
    source = insert_once(
        source, "\tif (curr != state) {\n\t\tsize_t eidx",
        "\tif (curr != state) {\n\t\twcq_count(PERIODIC_OTHER);\n\t\tsize_t eidx",
    )
    # Every iteration of a source loop on the public fast paths is counted.
    # A sample with any API over the cap is discarded as a whole.
    boundary = source.index("static inline void wfring_enqueue(struct")
    prefix, fast = source[:boundary], source[boundary:]
    fast = fast.replace("\tdo {\n", "\tdo {\n\t\twcq_count(ITERATION);\n")
    fast = fast.replace("retry:\n", "retry:\n\t\twcq_count(ITERATION);\n")
    prefix = insert_once(
        prefix, "while (!atomic_compare_exchange_weak_explicit(__wfring_pair_entry(&q->tail),"
        "\n\t\t\t&tail, head, memory_order_acq_rel, memory_order_acquire)) {",
        "while (!atomic_compare_exchange_weak_explicit(__wfring_pair_entry(&q->tail),"
        "\n\t\t\t&tail, head, memory_order_acq_rel, memory_order_acquire)) {"
        "\n\t\twcq_count(ITERATION);",
    )
    return prefix + fast


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local copy of the pinned lfqueue source")
    args = parser.parse_args()
    for case in CASES:
        model = json.loads(
            (ROOT / "benchmark" / "sealed" / "restart-01" / case / "model.json").read_bytes()
        )
        assert (model["order"], model["participants"], model["max_enqueues_each"],
                model["max_dequeues_each"], model["max_iterations_per_call"]) == (4, 2, 8, 8, 256)

        with tempfile.TemporaryDirectory(prefix="wcq-probe-") as directory:
            work = Path(directory)
            for filename, expected in model["sources"].items():
                data = (args.source / filename).read_bytes()
                if hashlib.sha256(data).hexdigest() != expected:
                    raise ValueError(f"unexpected SHA-256 for {filename}")
                if filename == "wfring_cas2.h":
                    data = instrument(data.decode(), model["phase2_publish"]).encode()
                destination = work / filename
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
            subprocess.run(
                ["gcc", "-std=gnu11", "-O2", "-mcx16", "-pthread", "-I", str(work),
                 str(HERE / "probe.c"), "-latomic", "-o", str(work / "probe")],
                check=True,
            )
            print(f"{case} {model['phase2_publish']}", flush=True)
            subprocess.run([str(work / "probe")], check=True, timeout=30)


if __name__ == "__main__":
    main()
