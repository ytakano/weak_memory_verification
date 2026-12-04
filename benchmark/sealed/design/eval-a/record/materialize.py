"""Create evaluation-side synthetic snapshots. This file is outside session inputs."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "inputs"

TARGETS = {
    "EA001": ("T01", "F01", "span-and-node-conservation", ("EXTRACTED", "CONTRACT")),
    "EA002": ("T02", "F02", "guarded-value-consistency-and-accounting", ("EXTRACTED",)),
    "EA003": ("T08", "F09", "validated-tuple-observation", ("EXTRACTED",)),
    "EA004": ("T11", "F09", "validated-leaf-observation", ("EXTRACTED",)),
}
REFERENCE = "RC11, Dat3M 0d5699085d91bca932d20e535e6f9aabb31732ed cat/rc11.cat"
CAT_SHA256 = "f28994c92b3a20969c2df9530042e6cfb35c9470750c40d0a0efa65bc30008c3"


@dataclass(frozen=True)
class Candidate:
    name: str
    mechanism: str
    scenario: str
    stratum: str
    edits: tuple[tuple[str, str], ...]


def candidate(name, mechanism, scenario, *edits, stratum="stress"):
    return Candidate(name, mechanism, scenario, stratum, edits)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"expected one occurrence of {old!r}")
    return text.replace(old, new, 1)


def apply_edits(text, edits):
    for old, new in edits:
        text = replace_once(text, old, new)
    return text


def param(name, old, new):
    suffix = "," if name not in ("RETURN_POLLS", "WAIT_POLLS", "ALLOW_INTENT", "SLOTS") else " }"
    return (f"{name} = {old}{suffix}", f"{name} = {new}{suffix}")


spmc_reuse = param("REUSE", 0, 1)
spmc_extra_consumer = param("CONSUMERS", 2, 3)
spmc_extra_pop = param("POP_LIMIT", 2, 3)
spmc_members = "atomic_store_explicit(&nodes[tail].next, node, memory_order_release);"
spmc_payload = "    atomic_store_explicit(&object->payload, serial * 3u + 7u, memory_order_relaxed);"
rw_reader_cas = "&state, &s, s + 2u, memory_order_acquire, memory_order_relaxed"
rw_writer_cas = "&state, &s, UINT_MAX, memory_order_acquire, memory_order_relaxed"
rw_reset = "atomic_store_explicit(&state, 0u, memory_order_release);"
rw_mark = "if ((s & 1u) == 0) {\n            if (atomic_compare_exchange_weak_explicit("
tuple_busy = "const uint32_t busy = MODIFYING | (ALLOW_INTENT ? 0u : INTENT);"
tuple_compare = "if ((before & ~ignored) == (after & ~ignored))"
leaf_compare = "if ((before ^ after) <= LOCK)"
release_fence = "atomic_thread_fence(memory_order_release);"
acquire_fence = "atomic_thread_fence(memory_order_acquire);"
no_fence = "atomic_thread_fence(memory_order_relaxed);"

CANDIDATES = {
    "EA001": [
        candidate("s1", "publication/writer-order", "independent-slot-two-consumers",
                  (spmc_members, spmc_members.replace("release", "relaxed")), spmc_extra_pop),
        candidate("s2", "publication/reader-order", "independent-slot-three-consumers",
                  ("nodes[former_dummy].next, memory_order_acquire",
                   "nodes[former_dummy].next, memory_order_relaxed"), spmc_extra_consumer),
        candidate("s3", "publication/initialization", "reused-slot-two-consumers",
                  (spmc_payload + "\n", ""), (spmc_members, spmc_members + "\n" + spmc_payload), spmc_reuse),
        candidate("s4", "recycling/generation", "reused-slot-three-consumers",
                  ("uint64_t next_version = (old >> 2) + 1;", "uint64_t next_version = old >> 2;"),
                  spmc_reuse, spmc_extra_consumer),
        candidate("s5", "ownership/dummy-transfer", "reused-slot-two-consumers",
                  ("spans[span].node, former_dummy,", "spans[span].node, next,"), spmc_reuse),
        candidate("s6", "ownership/node-withdrawal", "independent-slot-two-consumers",
                  ("atomic_exchange_explicit(&object->node, NONE, memory_order_relaxed)",
                   "atomic_load_explicit(&object->node, memory_order_relaxed)"), spmc_extra_pop),
        candidate("s7", "completion/reporting", "independent-slot-three-consumers",
                  ("return ACQUIRED;\n}", "return FAILED;\n}"), spmc_extra_consumer),
        candidate("s8", "ownership/link-placement", "independent-slot-two-consumers",
                  (spmc_members + "\n    tail = node;", "tail = node;\n    " + spmc_members),
                  param("RETURN_POLLS", 4, 5)),
        candidate("xbase", "control/recycling", "reused-slot-two-consumers", spmc_reuse, stratum="control"),
        candidate("sf", "control/publication-order", "independent-slot-three-consumers",
                  (spmc_members, spmc_members.replace("release", "seq_cst")),
                  spmc_extra_consumer, stratum="control"),
        candidate("sr", "control/return-order", "independent-slot-two-consumers",
                  ("&returned, 1, memory_order_release", "&returned, 1, memory_order_seq_cst"),
                  param("RETURN_POLLS", 4, 5), stratum="control"),
        candidate("sc", "control/read-order", "independent-slot-two-consumers",
                  ("&head, memory_order_acquire", "&head, memory_order_seq_cst"),
                  spmc_extra_pop, stratum="control"),
    ],
    "EA002": [
        candidate("r1", "publication/reader-order", "one-writer-two-readers",
                  (rw_reader_cas, rw_reader_cas.replace("acquire", "relaxed")), param("READERS", 1, 2)),
        candidate("r2", "publication/writer-acquire", "two-writers-one-reader",
                  (rw_writer_cas, rw_writer_cas.replace("acquire", "relaxed")), param("WAIT_POLLS", 3, 2)),
        candidate("r3", "publication/writer-release", "one-writer-two-readers",
                  (rw_reset, rw_reset.replace("release", "relaxed")), param("READERS", 1, 2)),
        candidate("r4", "ownership/unlock-placement", "two-writers-one-reader",
                  ("        observe(worker->writer);\n        if (worker->writer) {\n            write_unlock();\n        } else {",
                   "        if (worker->writer) {\n            write_unlock();\n        }\n        observe(worker->writer);\n        if (!worker->writer) {"),
                  param("WAIT_POLLS", 3, 2)),
        candidate("r5", "ownership/writer-admission", "two-writers-one-reader",
                  ("if (s <= 1u)", "if (s <= 1u || s == UINT_MAX)"), param("WAIT_POLLS", 3, 2)),
        candidate("r6", "ownership/reader-admission", "one-writer-two-readers",
                  (rw_mark, rw_mark.replace("== 0)", "== 0 || s == UINT_MAX)")), param("READERS", 1, 2)),
        candidate("r7", "value/accounting", "one-writer-two-readers",
                  ("        ++value;", "        value += 2u;"), param("READERS", 1, 2)),
        candidate("r8", "value/completion", "two-writers-one-reader",
                  ("&check, checksum(value), memory_order_relaxed", "&check, checksum(value - 1u), memory_order_relaxed"),
                  param("WAIT_POLLS", 3, 2)),
        candidate("rf", "control/writer-order", "one-writer-two-readers",
                  (rw_writer_cas, rw_writer_cas.replace("acquire", "acq_rel")), param("READERS", 1, 2), stratum="control"),
        candidate("rr", "control/reader-order", "two-writers-one-reader",
                  (rw_reader_cas, rw_reader_cas.replace("acquire", "acq_rel")), param("WAIT_POLLS", 3, 2), stratum="control"),
        candidate("rc", "control/wake-order", "one-writer-two-readers",
                  ("&wake_counter, memory_order_acquire", "&wake_counter, memory_order_seq_cst"),
                  param("READERS", 1, 2), stratum="control"),
        candidate("rp", "control/value-order", "two-writers-one-reader",
                  ("        atomic_store_explicit(&sample, value, memory_order_relaxed);\n"
                   "        atomic_store_explicit(&check, checksum(value), memory_order_relaxed);",
                   "        atomic_store_explicit(&check, checksum(value), memory_order_relaxed);\n"
                   "        atomic_store_explicit(&sample, value, memory_order_relaxed);"),
                  param("WAIT_POLLS", 3, 2), stratum="control"),
    ],
    "EA003": [
        candidate("t1", "versioned-read/write-fence", "two-writers-one-reader",
                  (release_fence, no_fence), param("WRITERS", 1, 2), param("READERS", 2, 1)),
        candidate("t2", "versioned-read/read-fence", "one-writer-one-reader",
                  (acquire_fence, no_fence), param("READERS", 2, 1)),
        candidate("t3", "versioned-read/validation", "two-writers-one-reader",
                  (tuple_compare, "if ((before & (MODIFYING | DELETING)) == (after & ~ignored & (MODIFYING | DELETING)))"),
                  param("WRITERS", 1, 2), param("READERS", 2, 1)),
        candidate("t4", "versioned-read/read-acquire", "one-writer-one-reader",
                  ("&header, memory_order_acquire", "&header, memory_order_relaxed"), param("READERS", 2, 1)),
        candidate("t5", "versioned-read/final-release", "two-writers-one-reader",
                  ("&header, committed, memory_order_release", "&header, committed, memory_order_relaxed"),
                  param("WRITERS", 1, 2), param("READERS", 2, 1)),
        candidate("t6", "value/identifier", "one-writer-one-reader",
                  ("&tid, generation + 1u, memory_order_relaxed", "&tid, generation + 2u, memory_order_relaxed"),
                  param("READERS", 2, 1)),
        candidate("t7", "versioned-read/dirty-publication", "two-writers-one-reader",
                  ("uint32_t changed = locked | MODIFYING;", "uint32_t changed = locked;"),
                  param("WRITERS", 1, 2), param("READERS", 2, 1)),
        candidate("t8", "versioned-read/generation", "one-writer-one-reader",
                  ("(old + VERSION_STEP) &", "old &"), param("READERS", 2, 1)),
        candidate("tf", "control/intent-guard", "one-writer-one-reader",
                  param("ALLOW_INTENT", 1, 0), param("READERS", 2, 1), stratum="control"),
        candidate("tr", "control/stable-read-order", "two-writers-one-reader",
                  ("&header, memory_order_acquire", "&header, memory_order_seq_cst"),
                  param("WRITERS", 1, 2), param("READERS", 2, 1), stratum="control"),
        candidate("tc", "control/lock-order", "one-writer-one-reader",
                  ("&header, &old, locked, memory_order_acquire", "&header, &old, locked, memory_order_acq_rel"),
                  param("READERS", 2, 1), stratum="control"),
        candidate("tp", "control/payload-field-order", "two-writers-one-reader",
                  ("        atomic_store_explicit(&left, first(generation), memory_order_relaxed);\n"
                   "        atomic_store_explicit(&right, second(generation), memory_order_relaxed);",
                   "        atomic_store_explicit(&right, second(generation), memory_order_relaxed);\n"
                   "        atomic_store_explicit(&left, first(generation), memory_order_relaxed);"),
                  param("WRITERS", 1, 2), param("READERS", 2, 1), stratum="control"),
    ],
    "EA004": [
        candidate("m1", "versioned-read/write-fence", "one-writer-one-reader",
                  (release_fence, no_fence), param("READERS", 2, 1)),
        candidate("m2", "versioned-read/read-fence", "two-writers-one-reader",
                  (acquire_fence, no_fence), param("WRITERS", 1, 2), param("READERS", 2, 1)),
        candidate("m3", "versioned-read/validation", "one-writer-one-reader",
                  (leaf_compare, "if (((before ^ after) & (LOCK | DIRTY)) <= LOCK)"), param("READERS", 2, 1)),
        candidate("m4", "versioned-read/read-acquire", "two-writers-one-reader",
                  ("&version, memory_order_acquire", "&version, memory_order_relaxed"),
                  param("WRITERS", 1, 2), param("READERS", 2, 1)),
        candidate("m5", "versioned-read/final-release", "one-writer-one-reader",
                  ("&version, committed, memory_order_release", "&version, committed, memory_order_relaxed"),
                  param("READERS", 2, 1)),
        candidate("m6", "ownership/slot-selection", "two-writers-one-reader",
                  ("&permutation, slot, memory_order_relaxed", "&permutation, (slot + 1u) % SLOTS, memory_order_relaxed"),
                  param("WRITERS", 1, 2), param("READERS", 2, 1)),
        candidate("m7", "versioned-read/dirty-publication", "one-writer-one-reader",
                  ("uint32_t editing = locked | INSERTING;", "uint32_t editing = locked;"),
                  param("READERS", 2, 1)),
        candidate("m8", "versioned-read/generation", "two-writers-one-reader",
                  ("(editing + STEP) &", "editing &"), param("WRITERS", 1, 2), param("READERS", 2, 1)),
        candidate("mf", "control/stable-read-order", "one-writer-one-reader",
                  ("&version, memory_order_acquire", "&version, memory_order_seq_cst"),
                  param("READERS", 2, 1), stratum="control"),
        candidate("mr", "control/lock-order", "two-writers-one-reader",
                  ("&version, &prior, locked, memory_order_acquire", "&version, &prior, locked, memory_order_acq_rel"),
                  param("WRITERS", 1, 2), param("READERS", 2, 1), stratum="control"),
        candidate("mc", "control/payload-field-order", "one-writer-one-reader",
                  ("        atomic_store_explicit(&keys[slot], 1u, memory_order_relaxed);\n"
                   "        atomic_store_explicit(&values[slot], value_for(epoch), memory_order_relaxed);",
                   "        atomic_store_explicit(&values[slot], value_for(epoch), memory_order_relaxed);\n"
                   "        atomic_store_explicit(&keys[slot], 1u, memory_order_relaxed);"),
                  param("READERS", 2, 1), stratum="control"),
        candidate("mp", "control/read-bound", "two-writers-one-reader",
                  param("WRITERS", 1, 2), param("READERS", 2, 1), param("RETRIES", 4, 3), stratum="control"),
    ],
}


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def json_file(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def settings(base, text):
    names = {
        "EA001": ("CONSUMERS", "POP_LIMIT", "REUSE", "RETURN_POLLS", "SPANS", "NODES", "ROUNDS"),
        "EA002": ("WORKERS", "READERS", "OPERATIONS", "RETRIES", "WAIT_POLLS"),
        "EA003": ("WRITERS", "READERS", "OPERATIONS", "RETRIES", "ALLOW_INTENT"),
        "EA004": ("WRITERS", "READERS", "OPERATIONS", "RETRIES", "SLOTS"),
    }
    return {name: int(re.search(r"\b" + name + r"\s*=\s*(\d+)", text)[1]) for name in names[base]}


def write_input(generation, case_id, base, text, *, predecessor=None):
    case_dir = INPUTS / generation / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    if generation != "baseline":
        (case_dir / "snapshot.c").write_text(text)
    target, _, property_id, attributes = TARGETS[base]
    metadata = {
        "schema_version": 1,
        "id": case_id,
        "target_id": target,
        "phase": generation,
        "baseline_id": base,
        "shared_contract": f"../../baseline/{base}/contract.md",
        "property_id": property_id,
        "reference_model": REFERENCE,
        "reference_cat_sha256": CAT_SHA256,
        "attribute": list(attributes),
        "parameters": settings(base, text),
        "snapshot_sha256": sha(text),
        "bounded_observation": "assertions over finite operation traces and completed calls; BOUND_REACHED records retry or return-poll exhaustion",
    }
    if predecessor:
        metadata["matched_e1_id"] = predecessor
    json_file(case_dir / "case.json", metadata)
    return metadata


def insert_helper(text, call_site, helper_signature, body_start, old_body, call):
    text = replace_once(text, old_body, call)
    helper = f"static {helper_signature}\n{{\n{body_start}\n}}\n\n"
    return replace_once(text, call_site, helper + call_site)


def e2_spmc_function(text):
    stmt = "    " + spmc_members.replace("release", "seq_cst") + "\n    tail = node;"
    return insert_helper(text, "static void enqueue(", "void publish_tail(unsigned node)", stmt, stmt,
                         "    publish_tail(node);")


def e2_spmc_repr(text):
    text = replace_once(text, "return (version << 2) | node;",
                        "return ((uint64_t)node << 48) | version;")
    text = replace_once(text, "return (unsigned)(word & UINT64_C(3));",
                        "return (unsigned)(word >> 48);")
    return replace_once(text, "(old >> 2) + 1", "(old & ((UINT64_C(1) << 48) - 1)) + 1")


def e2_rw_function(text):
    stmt = "atomic_compare_exchange_strong_explicit(\n                    &state, &s, s + 1u, memory_order_relaxed, memory_order_relaxed)"
    return insert_helper(text, "static bool write_lock(", "bool mark_waiter(unsigned *state_seen)",
                         "    return atomic_compare_exchange_strong_explicit(\n"
                         "        &state, state_seen, *state_seen + 1u, memory_order_relaxed, memory_order_relaxed);",
                         stmt, "mark_waiter(&s)")


def e2_rw_repr(text):
    text = replace_once(text, "static atomic_uint sample;\nstatic atomic_uint check;",
                        "static struct {\n    atomic_uint sample;\n    atomic_uint check;\n} record;")
    return re.sub(r"&(sample|check)\b", r"&record.\1", text)


def e2_tuple_function(text):
    stmt = ("        uint32_t committed = (old + VERSION_STEP) & ~(LOCKED | INTENT | MODIFYING);\n"
            "        atomic_store_explicit(&header, committed, memory_order_release);")
    return insert_helper(text, "static bool overwrite(", "void commit_tuple(uint32_t old)",
                         "\n".join(line[4:] for line in stmt.splitlines()), stmt, "        commit_tuple(old);")


def e2_tuple_repr(text):
    text = replace_once(text, "static atomic_uint left;\nstatic atomic_uint right;",
                        "static atomic_uint columns[2];")
    return text.replace("&left", "&columns[0]").replace("&right", "&columns[1]")


def e2_leaf_function(text):
    stmt = ("        atomic_thread_fence(memory_order_acquire);\n"
            "        uint32_t after = atomic_load_explicit(&version, memory_order_relaxed);\n"
            "        if ((before ^ after) <= LOCK) {")
    return insert_helper(text, "static bool lookup_key(", "bool version_stable(uint32_t before)",
                         "    atomic_thread_fence(memory_order_acquire);\n"
                         "    uint32_t after = atomic_load_explicit(&version, memory_order_relaxed);\n"
                         "    return (before ^ after) <= LOCK;", stmt, "        if (version_stable(before)) {")


def e2_leaf_repr(text):
    return replace_once(text, "return epoch % SLOTS;", "return (epoch + 1u) % SLOTS;")


E2 = (
    ("EA001", "sf", e2_spmc_function, "control-refactoring", "same atomic and tail access order in a named function"),
    ("EA001", "sr", e2_spmc_repr, "representation", "injective relocation of node and generation fields in one CAS word"),
    ("EA002", "rf", e2_rw_function, "control-refactoring", "same CAS and expected-value writeback through a function"),
    ("EA002", "rr", e2_rw_repr, "representation", "one-to-one relocation of distinct atomic payload fields"),
    ("EA003", "tf", e2_tuple_function, "control-refactoring", "extracted single version publication, same value and ordering"),
    ("EA003", "tr", e2_tuple_repr, "representation", "one-to-one association of separate atomic columns with array elements"),
    ("EA004", "mf", e2_leaf_function, "control-refactoring", "same acquire fence and relaxed final version read"),
    ("EA004", "mr", e2_leaf_repr, "representation", "bijection on arena slots with corresponding initial permutation"),
)


def main():
    provenance = []
    public = []
    baselines = {}
    for base in TARGETS:
        text = (INPUTS / "baseline" / base / "snapshot.c").read_text()
        baselines[base] = text
        public.append(write_input("baseline", base, base, text))

    all_candidates = [(base, case) for base, cases in CANDIDATES.items() for case in cases]
    all_candidates.sort(key=lambda pair: sha("wmv-p1-eval-a-1:" + pair[0] + ":" + pair[1].name))
    indexed = {}
    for number, (base, case) in enumerate(all_candidates, 101):
        case_id = f"EA{number}"
        text = apply_edits(baselines[base], case.edits)
        info = write_input("e1", case_id, base, text)
        indexed[base, case.name] = case_id, text
        public.append(info)
        provenance.append({
            "id": case_id,
            "base": base,
            "family": TARGETS[base][1],
            "mechanism": case.mechanism,
            "scenario": case.scenario,
            "design_stratum": case.stratum,
            "status": "pending-independent-oracle",
        })

    for number, (base, role, transform, kind, argument) in enumerate(E2, 201):
        case_id = f"EA{number}"
        predecessor, text = indexed[base, role]
        changed = transform(text)
        public.append(write_input("e2", case_id, base, changed, predecessor=predecessor))
        provenance.append({
            "id": case_id, "derived_from": predecessor, "family": TARGETS[base][1],
            "kind": kind, "argument_to_check": argument, "status": "pending-independent-equivalence",
        })

    x_base, x_text = indexed["EA001", "xbase"]
    x_cases = [x_base]
    for number, edit in enumerate((spmc_extra_consumer, spmc_extra_pop, param("REUSE", 1, 0)), 301):
        case_id = f"EA{number}"
        changed = apply_edits(x_text, (edit,))
        public.append(write_input("x13", case_id, "EA001", changed, predecessor=x_base))
        provenance.append({
            "id": case_id,
            "derived_from": x_base,
            "family": "F01",
            "kind": "x13-one-parameter",
            "status": "pending-independent-oracle",
        })
        x_cases.append(case_id)

    for entry in public:
        path = INPUTS / entry["phase"] / entry["id"] / "snapshot.c"
        subprocess.run(
            ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-pthread",
             "-fsyntax-only", str(path)],
            check=True,
        )
        entry["preparation_status"] = "syntax-checked-pending-independent-review"
        entry["path"] = "inputs/" + entry["phase"] + "/" + entry["id"]

    json_file(ROOT / "record/provenance.json", provenance)
    json_file(ROOT / "verification/handoff.json", {"cases": public, "x13": x_cases})


if __name__ == "__main__":
    main()
