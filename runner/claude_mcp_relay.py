"""Copy MCP stdio frames between Claude Code and the runner's UNIX socket."""

import os
import socket
import sys
import threading


def pump(read, write, done):
    try:
        while chunk := read(65536):
            write(chunk)
    except OSError:
        pass
    finally:
        done()


def main():
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.connect(sys.argv[1])

    def write_stdout(chunk):
        view = memoryview(chunk)
        while view:
            view = view[os.write(1, view):]

    def stdin_closed():
        try:
            connection.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    upstream = threading.Thread(target=pump, args=(lambda size: os.read(0, size), connection.sendall, stdin_closed),
                                daemon=True)
    upstream.start()
    pump(connection.recv, write_stdout, lambda: None)


if __name__ == "__main__":
    main()
