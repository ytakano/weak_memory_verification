"""Pinned herd7 model execution for the restart-01 additional training."""

from pathlib import Path, PurePosixPath
import re

from .restart_01_tools import digest, regular


VERSION = "7.54"
SOURCE_COMMIT = "dad7ad7a9be70bc4a5ab2a2b68190fb291c816df"
LKMM_COMMIT = "0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532"
MODELS = {"TSO": (".litmus",), "LKMM": (".litmus",)}
DOCUMENTATION = ("environment/restart-01/addition-herd/usage.md",)

LIB = "/tools/herd7/lib"
LKMM = "/tools/herd7/lkmm"
EXECUTABLE = "/tools/herd7/herd7"
LKMM_SHA256 = {
    "linux-kernel.cfg": "02b56963156fdbf6698e9474bc5fdfabf4dfe0107657196aae6ee03ec3d3c80d",
    "linux-kernel.cat": "ee621ddbc7b2f25c18c894a3df51e462b94c68a9b35e73d09c115aa0a8118f51",
    "linux-kernel.bell": "96ffc582257c362ed97fa2ab43995ac91aae46dffbacee71f2ce30ecaf65351b",
    "linux-kernel.def": "6706b18725a915c4802ea936b20f553543507aa7d4d568a3158afcac49af5ebd",
    "lock.cat": "7cacb8d6ab7c9f942f2acb9c80085eba330ea0378dcb8fa6348732bc511fafe3",
}


def tool_setup(tool_root):
    root = Path(tool_root).absolute() / "herd7"
    binary = root / "herd7"
    lib = root / "lib"
    lkmm = root / "lkmm"
    if root.resolve() != root or not regular(binary) or not binary.stat().st_mode & 0o111:
        raise ValueError("herd7 7.54 executable is unavailable")
    if not all(directory.is_dir() and directory.resolve() == directory for directory in (lib, lkmm)):
        raise ValueError("herd7 model libraries are unavailable")
    required = tuple(lib / name for name in ("x86tso.cat", "x86fences.cat", "cross.cat", "cos-opt.cat"))
    required += tuple(lkmm / name for name in LKMM_SHA256)
    if not all(regular(path) for path in required):
        raise ValueError("the required x86-TSO or LKMM files are unavailable")

    pins = {"herd7/executable": digest(binary)}
    for folder in (lib, lkmm):
        for path in sorted(folder.rglob("*")):
            if path.is_symlink() or not (path.is_dir() or regular(path)):
                raise ValueError(f"unexpected object in herd7 model library: {path.name}")
            if path.is_file():
                pins[f"herd7/{path.relative_to(root).as_posix()}"] = digest(path)
    if any(pins[f"herd7/lkmm/{name}"] != expected for name, expected in LKMM_SHA256.items()):
        raise ValueError("the LKMM inputs do not match the frozen Linux 5.4 model")
    return {EXECUTABLE: binary, LIB: lib, LKMM: lkmm}, {}, pins


def command(name, model, bound):
    path = PurePosixPath(name)
    if (path.is_absolute() or path.as_posix() != name or ".." in path.parts
            or path.suffix != ".litmus"):
        raise ValueError("herd7 requires a trial-relative .litmus input")
    if model not in MODELS or not re.fullmatch(r"[1-9][0-9]*", bound):
        raise ValueError("herd7 requires an admitted model and a positive unroll bound")
    options = ("-model", f"{LIB}/x86tso.cat")
    if model == "LKMM":
        options = ("-I", LKMM, "-conf", f"{LKMM}/linux-kernel.cfg",
                   "-bell", f"{LKMM}/linux-kernel.bell", "-macros", f"{LKMM}/linux-kernel.def",
                   "-model", f"{LKMM}/linux-kernel.cat")
    return (EXECUTABLE, "-I", LIB, *options, "-unroll", bound, "-o", "/output",
            "-show", "prop", f"/work/{name}")


TSO_SB = r"""X86 herd-public-SB
{ x=0; y=0; }
 P0          | P1          ;
 MOV [x],$1  | MOV [y],$1  ;
 MOV EAX,[y] | MOV EAX,[x] ;
exists (0:EAX=0 /\ 1:EAX=0)
"""
TSO_SB_FENCE = TSO_SB.replace("herd-public-SB", "herd-public-SB-fence").replace(
    " MOV EAX,[y]", " MFENCE      | MFENCE      ;\n MOV EAX,[y]"
)
LKMM_MP = r"""C herd-public-release-acquire
{}
P0(int *x, int *y) {
  WRITE_ONCE(*x, 1);
  smp_store_release(y, 1);
}
P1(int *x, int *y) {
  int r0 = smp_load_acquire(y);
  int r1 = READ_ONCE(*x);
}
exists (1:r0=1 /\ 1:r1=0)
"""
LKMM_MP_ONCE = (LKMM_MP.replace("herd-public-release-acquire", "herd-public-once")
                .replace("smp_store_release(y, 1)", "WRITE_ONCE(*y, 1)")
                .replace("smp_load_acquire(y)", "READ_ONCE(*y)"))

FIXTURES = tuple(
    {"name": name, "filename": f"{name}.litmus", "text": text, "model": model, "bound": "1",
     "exit_code": 0, "contains": contains}
    for name, text, model, contains in (
        ("sb", TSO_SB, "TSO", "Observation herd-public-SB Sometimes"),
        ("sb-fence", TSO_SB_FENCE, "TSO", "Observation herd-public-SB-fence Never"),
        ("mp", LKMM_MP, "LKMM", "Observation herd-public-release-acquire Never"),
        ("mp-once", LKMM_MP_ONCE, "LKMM", "Observation herd-public-once Sometimes"),
    )
)
