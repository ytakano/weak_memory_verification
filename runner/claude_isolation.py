"""Start Claude Code with only its session home, the fixed CLI and runtime files readable."""

import ctypes
import os
from pathlib import Path
import platform
import stat
import sys


EXECUTE = 1 << 0
WRITE_FILE = 1 << 1
READ_FILE = 1 << 2
READ_DIR = 1 << 3
REMOVE_AND_CREATE = sum(1 << bit for bit in range(4, 13))
REFER = 1 << 13
TRUNCATE = 1 << 14
IOCTL_DEV = 1 << 15
RUNTIME_DIRECTORIES = ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc/ssl", "/etc/pki",
                       "/etc/ca-certificates")
RUNTIME_FILES = ("/etc/hosts", "/etc/resolv.conf", "/etc/nsswitch.conf", "/etc/gai.conf",
                 "/etc/localtime", "/etc/ld.so.cache", "/etc/passwd", "/etc/group", "/dev/urandom")


class PathRule(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]


def checked(libc, number, *arguments):
    result = libc.syscall(number, *arguments)
    if result < 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))
    return result


def restrict(session_home, control, cli):
    if sys.platform != "linux" or platform.machine() not in {"x86_64", "aarch64"}:
        raise RuntimeError("Trial filesystem isolation requires Linux Landlock")
    libc = ctypes.CDLL(None, use_errno=True)
    abi = checked(libc, 444, 0, 0, 1)
    if abi < 3:
        raise RuntimeError("Trial isolation requires Landlock ABI 3 or later")
    handled = EXECUTE | WRITE_FILE | READ_FILE | READ_DIR | REMOVE_AND_CREATE | REFER | TRUNCATE
    if abi >= 5:
        handled |= IOCTL_DEV
    masks = ctypes.c_uint64(handled)
    rules = checked(libc, 444, ctypes.byref(masks), ctypes.sizeof(masks), 0)

    runtime = {Path(path).resolve(): EXECUTE | READ_FILE | READ_DIR for path in RUNTIME_DIRECTORIES
               if Path(path).is_dir()}
    # The resolver may point at a per-service file under /run. Only that file is exposed.
    runtime.update({Path(path).resolve(): READ_FILE for path in RUNTIME_FILES if Path(path).is_file()
                    or Path(path).is_char_device()})
    if Path("/dev/null").is_char_device():
        runtime[Path("/dev/null")] = READ_FILE | WRITE_FILE
    runtime[cli] = EXECUTE | READ_FILE
    runtime[session_home.resolve(strict=True)] = handled & ~(EXECUTE | IOCTL_DEV)
    runtime[control.resolve(strict=True)] = READ_FILE | READ_DIR
    try:
        for path, access in runtime.items():
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                checked(libc, 445, rules, 1, ctypes.byref(PathRule(access, fd)), 0)
            finally:
                os.close(fd)
        if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
        checked(libc, 446, rules, 0)
    finally:
        os.close(rules)
    return abi


def read_token(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "r", encoding="ascii") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise SystemExit("The login token must be a private regular file owned by the operator")
        token = source.read().strip()
    if not token or any(character.isspace() for character in token):
        raise SystemExit("The login token file must hold one token")
    return token


def main():
    home, control, token_file, cli, *command = sys.argv[1:]
    session_home, cli = Path(home), Path(cli).resolve(strict=True)
    for key in tuple(os.environ):
        if key.startswith(("ANTHROPIC_", "CLAUDE_CODE_USE_", "AWS_", "GOOGLE_")) or key in (
            "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDECODE", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR",
        ):
            del os.environ[key]
    if token_file != "-":
        os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = read_token(token_file)
    os.environ.update(HOME=str(session_home), CLAUDE_CONFIG_DIR=str(session_home / ".claude"),
                      TMPDIR=str(session_home / "tmp"), XDG_CONFIG_HOME=str(session_home / ".config"),
                      XDG_DATA_HOME=str(session_home / ".local/share"),
                      XDG_CACHE_HOME=str(session_home / ".cache"),
                      XDG_STATE_HOME=str(session_home / ".local/state"))
    restrict(session_home, Path(control), cli)
    os.execv(command[0], command)


if __name__ == "__main__":
    main()
