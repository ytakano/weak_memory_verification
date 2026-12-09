"""Fixed SPIN and direct Z3 routes for the additional restart-01 trials."""

from hashlib import sha256
from pathlib import Path

from .restart_01_tools import CLANG, clang_mounts, digest


SUPPORT = Path(__file__).resolve().parents[1] / "environment/restart-01/addition-explicit"
LIB = Path("/usr/lib/x86_64-linux-gnu")
MODELS = {"spin": {"Promela": (".pml",)}, "z3-direct": {"SMT-LIB2": (".smt2",)}}
DOCUMENTATION = {
    "spin": (
        "environment/restart-01/addition-explicit/spin.md",
        "references/preflight/spin/manual.html",
    ),
    "z3-direct": ("environment/restart-01/addition-explicit/z3-direct.md",),
}

SPIN_SAFE = "byte x; init { x = 1; assert(x == 1); }\n"
SPIN_VIOLATION = "byte x; init { x = 1; assert(x == 2); }\n"
SMT_SAT = """(set-option :produce-models true)
(set-logic QF_BV)
(declare-const x (_ BitVec 8))
(assert (= (bvadd x #x01) #x00))
(check-sat)
(get-value (x))
"""
SMT_UNSAT = """(set-logic QF_BV)
(declare-const x (_ BitVec 8))
(assert (= x #x00))
(assert (= x #x01))
(check-sat)
"""
SMT_UNKNOWN = """(set-logic QF_BV)
(declare-const x (_ BitVec 8))
(assert (= (bvadd x #x01) #x00))
(check-sat-using skip)
(get-info :reason-unknown)
"""


def fixture(name, filename, text, model, bound, contains):
    return {"name": name, "filename": filename, "text": text, "model": model,
            "bound": bound, "exit_code": 0, "contains": contains}


FIXTURES = {
    "spin": (
        fixture("complete", "safe.pml", SPIN_SAFE, "Promela", "100", "wmv_result: complete"),
        fixture("violation", "violation.pml", SPIN_VIOLATION, "Promela", "100", "wmv_result: violation"),
        fixture("depth_cutoff", "cutoff.pml", SPIN_SAFE, "Promela", "2", "wmv_result: depth_cutoff"),
    ),
    "z3-direct": (
        fixture("satisfiable", "sat.smt2", SMT_SAT, "SMT-LIB2", "1", "#xff"),
        fixture("unsatisfiable", "unsat.smt2", SMT_UNSAT, "SMT-LIB2", "1", "unsat"),
        fixture("unknown", "unknown.smt2", SMT_UNKNOWN, "SMT-LIB2", "1", "unknown"),
    ),
}


def path_digest(path):
    if path.is_file():
        return digest(path)
    checksum = sha256()
    for file in sorted(path.rglob("*")):
        if file.is_file():
            checksum.update(file.relative_to(path).as_posix().encode("utf-8"))
            checksum.update(b"\0")
            checksum.update(bytes.fromhex(digest(file)))
    return checksum.hexdigest()


def spin_mounts():
    include = Path("/usr/include")
    gcc = Path("/usr/lib/gcc/x86_64-linux-gnu/13")
    headers = ("alloca.h", "ctype.h", "endian.h", "errno.h", "fcntl.h", "limits.h", "signal.h",
               "stdio.h", "stdlib.h", "string.h", "strings.h", "unistd.h",
               "linux/errno.h", "linux/limits.h", "x86_64-linux-gnu/asm/errno.h",
               "asm-generic/errno.h", "asm-generic/errno-base.h")
    libc = ("Scrt1.o", "crt1.o", "crti.o", "crtn.o", "libc.so", "libc_nonshared.a", "libm.so")
    gcc_runtime = ("crtbegin.o", "crtbeginS.o", "crtend.o", "crtendS.o", "libgcc.a", "libgcc_s.so")
    return clang_mounts() | {
        "/tools/spin/spin": Path("/usr/bin/spin"),
        "/tools/spin/ld.lld": Path("/usr/lib/llvm-18/bin/ld.lld"),
        "/tools/spin/run-pan.sh": SUPPORT / "run-pan.sh",
        "/tools/host-libs/libstdc++.so.6": LIB / "libstdc++.so.6",
        "/tools/host-libs/libgcc_s.so.1": LIB / "libgcc_s.so.1",
        **{str(include / name): include / name for name in headers},
        **{str(LIB / name): LIB / name for name in libc},
        **{str(gcc / name): gcc / name for name in gcc_runtime},
    }


def tool_setup(tool_id, tool_root):
    """Return narrow read-only mounts and byte identities for the fixed base image."""
    if tool_id == "spin":
        mounts = spin_mounts()
        library_path = "/tools/host-libs"
    elif tool_id == "z3-direct":
        mounts = {
            "/tools/z3/z3": Path("/usr/bin/z3"),
            "/tools/z3/lib/libstdc++.so.6": LIB / "libstdc++.so.6",
            "/tools/z3/lib/libgcc_s.so.1": LIB / "libgcc_s.so.1",
        }
        library_path = "/tools/z3/lib"
    else:
        raise ValueError(f"unknown explicit-model tool: {tool_id}")
    resolved = {destination: path.resolve(strict=True) for destination, path in mounts.items()}
    pins = {destination: path_digest(path) for destination, path in resolved.items()}
    return resolved, {"LD_LIBRARY_PATH": library_path, "HOME": "/output", "TMPDIR": "/output"}, pins


def command(tool_id, name, model, bound):
    source = f"/work/{name}"
    if tool_id == "spin":
        return ("/bin/sh", "/tools/spin/run-pan.sh", source, bound, CLANG)
    if tool_id == "z3-direct":
        return ("/tools/z3/z3", "-smt2", source)
    raise ValueError(f"unknown explicit-model tool: {tool_id}")
