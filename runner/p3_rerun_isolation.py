"""Start a P3b App Server with only its session home and runtime files readable."""

import ctypes
import os
from pathlib import Path
import platform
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


def restrict(session_home, control):
    if sys.platform != "linux" or platform.machine() not in {"x86_64", "aarch64"}:
        raise RuntimeError("P3b filesystem isolation requires Linux Landlock")
    libc = ctypes.CDLL(None, use_errno=True)
    abi = checked(libc, 444, 0, 0, 1)
    if abi < 3:
        raise RuntimeError("P3b requires Landlock ABI 3 or later")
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


def main():
    home, control, *command = sys.argv[1:]
    session_home = Path(home)
    for key in ("OPENAI_API_KEY", "CODEX_API_KEY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
        os.environ.pop(key, None)
    os.environ.update(HOME=str(session_home), CODEX_HOME=str(session_home / ".codex"),
                      TMPDIR=str(session_home / "tmp"), XDG_CONFIG_HOME=str(session_home / ".config"),
                      XDG_DATA_HOME=str(session_home / ".local/share"), PATH="/usr/local/bin:/usr/bin:/bin")
    restrict(session_home, Path(control))
    os.execvp(command[0], command)


if __name__ == "__main__":
    main()
