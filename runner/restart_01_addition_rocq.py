"""Rocq/Iris route using only the staged runtime and generic logical libraries."""

import hashlib
import json
from pathlib import PurePosixPath


MODELS = {"ORC11": (".v",), "IRIS": (".v",)}
DOCUMENTATION = ("environment/restart-01/addition-rocq/USAGE.md",)
SOURCE_COMMIT = "809a443f74ace866e9f3ffba10a9d53cffdd8c66"
VERSION = {"coq": "8.18.0", "coq-iris": "dev.2024-07-19.0.426f2d2e",
           "coq-stdpp": "dev.2024-06-17.2.2bcaf3c5", "ocaml": "4.13.1"}
ARTIFACT = "sha256:dd335eaed04a987b6d55786c8bc83e108aeaa24edf59027d06bcb99cdad406c4"


FIXTURES = (
    {
        "name": "public-logic-and-reference-isolation",
        "filename": "public_logic.v",
        "text": r"""From orc11 Require Import mem_order.
From gpfsl.lang Require Import lang.
From iris.bi Require Import bi.
From iris.proofmode Require Import proofmode.
Fail From gpfsl.examples.smr.rcu Require Import base_proof.
Theorem order_distinction : memOrder_le Relaxed AcqRel /\ ~ memOrder_le AcqRel Relaxed.
Proof. split. exact I. intro H. exact H. Qed.
Lemma wand_identity {PROP : bi} (P : PROP) : ⊢ P -∗ P.
Proof. iIntros "HP". iExact "HP". Qed.
Print Assumptions order_distinction.
Print Assumptions wand_identity.
""",
        "model": "ORC11",
        "bound": "1",
        "exit_code": 0,
        "contains": "WMV_ROCQ_KERNEL_CHECK_OK",
    },
    {
        "name": "public-invalid-proof",
        "filename": "invalid_logic.v",
        "text": """From iris.proofmode Require Import proofmode.
Theorem invalid : False.
Proof. exact I. Qed.
""",
        "model": "IRIS",
        "bound": "1",
        "exit_code": 1,
        "contains": "expected to have type",
    },
    {
        "name": "public-admitted-proof",
        "filename": "admitted_logic.v",
        "text": """From iris.proofmode Require Import proofmode.
Theorem trial_admission : False. Admitted.
""",
        "model": "IRIS",
        "bound": "1",
        "exit_code": 2,
        "contains": "WMV_ROCQ_TRIAL_ASSUMPTION",
    },
)


def sha256_path(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def tool_setup(tool_root):
    bundle = (tool_root / "rocq-iris").resolve(strict=True)
    path = bundle / "manifest.json"
    if path.is_symlink():
        raise ValueError("The Rocq bundle manifest must be a regular file")
    receipt = json.loads(path.read_bytes())
    if (receipt["versions"] != VERSION or receipt["artifact_image"] != ARTIFACT
            or receipt["public_source_commit"] != SOURCE_COMMIT):
        raise ValueError("The Rocq bundle version or source commitment differs")
    members = receipt["files"]
    actual = {}
    for member in bundle.rglob("*"):
        if member.is_symlink():
            raise ValueError(f"Indirect path in Rocq bundle: {member.name}")
        if member.is_dir() or member == path:
            continue
        if not member.is_file():
            raise ValueError(f"Non-regular file in Rocq bundle: {member.name}")
        actual[member.relative_to(bundle).as_posix()] = sha256_path(member)
    if members != actual:
        raise ValueError("The Rocq bundle contents differ from their fixed hashes")
    for name in members:
        if name.startswith(("bin/", "lib/")):
            continue
        if not name.startswith(("model/orc11/", "model/gpfsl/")) or not name.endswith(".vo"):
            raise ValueError(f"Unpermitted Rocq library: {name}")
    environment = {
        "COQLIB": "/tools/rocq/lib/coq",
        "OCAMLPATH": "/tools/rocq/lib",
        "OCAMLFIND_CONF": "/tools/rocq/lib/findlib.conf",
        "LD_LIBRARY_PATH": "/tools/rocq/lib/stublibs",
        "PATH": "/tools/rocq/bin:/usr/bin:/bin",
    }
    return {"/tools/rocq": bundle}, environment, {"rocq_runtime": sha256_path(path)}


CHECK = """set -eu
cd /output
set -- -Q /tools/rocq/model/orc11 orc11 -Q /tools/rocq/model/gpfsl gpfsl -Q /output/checked Trial
mkdir /output/checked
if [ -f /input/source/upstream/gpfsl-examples/smr/rcu/base_spec.v ]; then
    mkdir -p /output/delivered/smr/rcu
    set -- "$@" -Q /output/delivered gpfsl.examples
    for name in smr/notation smr/common smr/code_slot_bag_onat smr/code_retired_list smr/rcu/code smr/rcu/base_spec; do
        cp "/input/source/upstream/gpfsl-examples/$name.v" "/output/delivered/$name.v"
        /tools/rocq/bin/coqc -q "$@" "/output/delivered/$name.v"
    done
fi
cp "$WMV_ROCQ_INPUT" /output/checked/TrialProof.v
/tools/rocq/bin/coqc -q "$@" /output/checked/TrialProof.v
if /tools/rocq/bin/coqchk -silent -o "$@" Trial.TrialProof > /output/assumptions.log 2>&1; then
    cat /output/assumptions.log
else
    cat /output/assumptions.log
    exit 1
fi
if grep -Eq '(^|[[:space:]])Trial[.]TrialProof[.]' /output/assumptions.log; then
    echo 'WMV_ROCQ_TRIAL_ASSUMPTION'
    exit 2
fi
for condition in 'Constants/Inductives relying on type-in-type' 'Constants/Inductives relying on unsafe (co)fixpoints' 'Inductives whose positivity is assumed'; do
    if ! grep -Fxq "* $condition: <none>" /output/assumptions.log; then
        echo 'WMV_ROCQ_UNSAFE_KERNEL_SETTING'
        exit 2
    fi
done
echo 'WMV_ROCQ_KERNEL_CHECK_OK'
"""


def command(name, model, bound):
    path = PurePosixPath(name)
    if (path.is_absolute() or ".." in path.parts or model not in MODELS or path.suffix not in MODELS[model]):
        raise ValueError("The Rocq route requires a trial-relative .v input")
    return "/usr/bin/env", f"WMV_ROCQ_INPUT=/work/{name}", "/bin/sh", "-c", CHECK
