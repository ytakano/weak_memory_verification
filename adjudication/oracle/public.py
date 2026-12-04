"""Run the oracle against the disclosed memory-model checks."""

from argparse import ArgumentParser
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from check import (Cell, Op, Program, Test, VERSION, analyze, rc_replay, sc_replay)


ROOT = Path(__file__).resolve().parents[2]
SOURCE = "benchmark/public/memory-model"
CASES = {
    "MM01": (1, True, False),
    "MM02": (2, True, False),
    "MM03": (3, False, False),
    "MM04": (4, True, False),
    "MM05": (5, False, False),
    "MM06": (6, False, False),
    "MM07": (7, False, False),
    "MM08A": (81, False, False),
    "MM08B": (82, False, False),
    "MM09": (9, False, False),
    "MM10": (10, False, False),
    "MM11": (11, True, True),
    "MM12": (12, False, False),
}
WITH_ACTIVE = {1, 5, 6, 7, 9, 10, 12}


def Read(name, cell, order="rlx", *, guard=()):
    return Op(name, "read", cell, order, guard=guard)


def Write(name, cell, value, order="rlx", *, guard=()):
    return Op(name, "write", cell, order, value, guard=guard)


def Cas(name, cell, expected, value, order="rlx", failure="rlx", *, weak=False, guard=()):
    return Op(name, "cas", cell, order, value, expected, failure, weak, guard)


def Fence(name, order):
    return Op(name, "fence", order=order)


def Is(name, value):
    return Test(name, "read", value)


def Succeeded(name, value=True):
    return Test(name, "success", value)


def publication(case, active):
    cell, order = ("payload", "na") if case == 12 else ("x", "rlx")
    data = Write("data", cell, 1, order)
    controls = (Fence("release", "rel"),) if case == 7 else ()
    write_order = "rlx" if case in {1, 7} else "rel"
    writer = (data,) + controls + (Write("publish", "y", 1, write_order),)
    guard = (Is("flag", 2 if case == 6 else 1),)
    if case == 9:
        flag = Cas("flag", "y", 1, 2, "acq")
        guard = (Succeeded("flag"),)
    elif case == 10:
        flag = Cas("flag", "y", 2, 3, "ar", "acq")
        guard += (Succeeded("flag", False),)
    else:
        flag = Read("flag", "y", "rlx" if case in {1, 7} else "acq")
    controls = (Fence("acquire", "acq"),) if case == 7 else ()
    reader = (flag,) + controls + (Read("observed", cell, order, guard=guard),)
    threads = (writer, reader)
    if case == 6:
        threads += ((Cas("extend", "y", 1, 2),),)
    return Program({cell: Cell(atomic=order != "na"), "y": Cell()}, threads,
                   ((Is("observed", int(active)),),))


def buffering(case):
    mode = "sc" if case == 81 else "rlx"
    threads = []
    for t, own, other in (("left", "x", "y"), ("right", "y", "x")):
        store = Write(t + "-store", own, 1, mode)
        read = Read(t, other, mode)
        events = (store, read)
        if case == 3:
            events = (read, store)
        elif case == 82:
            events = (store, Fence(t + "-fence", "sc"), read)
        threads.append(events)
    outcome = int(case == 3)
    return Program({"x": Cell(), "y": Cell()}, tuple(threads),
                   ((Is("left", outcome), Is("right", outcome)),))


def shared_reads():
    return Program(
        {"x": Cell(), "y": Cell()},
        ((Write("set-x", "x", 1),), (Write("set-y", "y", 1),),
         (Read("left-x", "x"), Read("left-y", "y")),
         (Read("right-y", "y"), Read("right-x", "x"))),
        ((Is("left-x", 1), Is("left-y", 0), Is("right-y", 1), Is("right-x", 0)),),
    )


def single_cas(weak):
    return Program({"x": Cell()}, ((Cas("attempt", "x", 0, 1, weak=weak),),),
                   ((Is("attempt", 0), Succeeded("attempt", False)),))


def model(case, active=False):
    if case in WITH_ACTIVE:
        return publication(case, active)
    if case in {2, 3, 81, 82}:
        return buffering(case)
    if case == 4:
        return shared_reads()
    if case == 11:
        return single_cas(True)
    raise ValueError(f"unsupported public CASE: {case}")


def digest(path):
    return sha256((ROOT / path).read_bytes()).hexdigest()


def report_probe(case_id, program, expected, hashes):
    result = analyze(program, 100_000)
    rc, sc = result["rc11"], result["sc"]
    replay = {}
    for key, expected_violation, data, checker, yes, no in (
        ("rc11", expected[0], rc, rc_replay, "VIOLATION", "SATISFIES_IN_SCOPE"),
        ("sc", expected[1], sc, sc_replay, "SC_VIOLATION", "SC_SATISFIES"),
    ):
        if data["state"] != (yes if expected_violation else no) or not data["exhaustive"]:
            raise RuntimeError(f"{case_id}: {key} differs from independently established outcome")
        if data["witness"] is not None:
            replay[key] = checker(program, data["witness"])
            if not replay[key]["assertion_violation"]:
                raise RuntimeError(f"{case_id}: {key} witness replay failed")
    check_ref = "adjudication/oracle/README.md#公開クエリの手計算"
    return {
        "case_id": case_id,
        "component": "memory-model litmus",
        "family_id": case_id.split("-")[0],
        "split": "public",
        "source_snapshot": hashes,
        "property": {"id": case_id, "statement": "問い合わせる観測の否定", "negated_by": asdict(program)["bad"]},
        "memory_model": {"name": "corrected RC11", "version": VERSION},
        "parameters": {"cell_initial_values": {name: cell.initial for name, cell in program.cells.items()}},
        "bounds": result["effective_bounds"],
        "assumptions": ["固定オブジェクト寿命", "全 worker 作成成功と join 後の結果回収", "合成する追加同期なし"],
        "implementation_mapping": check_ref,
        "oracle": {
            "label": rc["state"],
            "evidence": [rc],
            "independent_validation": [check_ref] + ([replay] if replay else []),
            "residual_dependencies": ["C/Rust ソースから有限イベントへの手写像"],
            "sc_control": ({
                "label": sc["state"],
                "semantics": "全 atomic・fence を SC にし、同じプログラム順と CAS 契約で逐次実行",
                "evidence_or_unresolved_reason": [sc, check_ref],
            } if rc["state"] == "VIOLATION" else None),
        },
        "review": {"accepted": True, "rationale": "全列挙・独立した手計算の照合と、該当する反例の再検査"},
        "sc_auxiliary": sc,
    }


def run():
    hashes = {path: digest(path) for path in (
        SOURCE + "/litmus.c", SOURCE + "/rust/litmus.rs",
        "references/preflight/rc11/paper.pdf", "references/preflight/rc11/corrigendum.html",
    )}
    records = []
    for name, (case, rc, sc) in CASES.items():
        records.append(report_probe(name, model(case), (rc, sc), hashes))
        if case in WITH_ACTIVE:
            records.append(report_probe(name + "-active", model(case, True), (True, True), hashes))
    records.append(report_probe("MM11-strong", single_cas(False), (False, False), {
        "adjudication/oracle/public.py": digest("adjudication/oracle/public.py"),
    }))
    return records


def verify_rejection(case, certificate, error, sync=None):
    report = rc_replay(model(case), certificate)
    if report["consistent"] or error not in report["consistency_errors"]:
        raise RuntimeError(f"CASE={case}: missing {error} in graph check")
    if sync is not None:
        relations = report["relations"]
        if sync not in relations["sw"]:
            raise RuntimeError(f"CASE={case}: missing synchronization {sync}")
        if ("data", "observed") not in relations["hb"]:
            raise RuntimeError(f"CASE={case}: missing data visibility ordering")


def must_reject(check, *args):
    try:
        check(*args)
    except ValueError:
        return
    raise RuntimeError("malformed public witness was accepted")


def audit():
    records = {entry["case_id"]: entry for entry in run()}
    witnesses = {name: entry["oracle"]["evidence"][0]["witness"]
                 for name, entry in records.items()}
    publication_sync = {
        "MM05": ("publish", "flag"),
        "MM06": ("publish", "flag"),
        "MM07": ("release", "acquire"),
        "MM09": ("publish", "flag/r"),
        "MM10": ("publish", "flag/r"),
        "MM12": ("publish", "flag"),
    }
    for name, sync in publication_sync.items():
        case = CASES[name][0]
        stale = deepcopy(witnesses[name + "-active"])
        stale["reads"]["observed"] = 0
        must_reject(rc_replay, model(case), stale)
        stale["rf"]["observed"] = "init/payload" if case == 12 else "init/x"
        verify_rejection(case, stale, "coherence", sync)
    for case in (81, 82):
        verify_rejection(case, witnesses["MM02"], "partial_sc")
    lb = deepcopy(witnesses["MM02"])
    lb["reads"] = {"left": 1, "right": 1}
    lb["rf"] = {"left": "right-store", "right": "left-store"}
    verify_rejection(3, lb, "no_thin_air")
    must_reject(rc_replay, single_cas(False), witnesses["MM11"])
    must_reject(sc_replay, single_cas(False), records["MM11"]["sc_auxiliary"]["witness"])
    capped = analyze(model(2), 1)
    for key, state in (("rc11", "UNRESOLVED"), ("sc", "SC_UNRESOLVED")):
        if capped[key]["state"] != state or capped[key]["exhaustive"]:
            raise RuntimeError(f"{key}: cutoff was counted as complete")
    return {"public_queries": len(records), "rejected_forbidden_graphs": 9,
            "rejected_malformed_publication_certificates": len(publication_sync),
            "rejected_spurious_strong_cas": ["rc11", "sc"],
            "checked_cutoffs": ["rc11", "sc"]}


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--program", choices=CASES)
    mode.add_argument("--audit", action="store_true")
    parser.add_argument("--active", action="store_true")
    args = parser.parse_args()
    if args.active and (not args.program or CASES[args.program][0] not in WITH_ACTIVE):
        parser.error("--active requires a publication probe")
    if args.program:
        result = asdict(model(CASES[args.program][0], args.active))
    else:
        result = audit() if args.audit else run()
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
