"""Send one command to the Claude Revit bridge running inside Revit.
usage: python revit.py '{"cmd":"ping"}'
"""
import json, socket, sys


def call(obj, timeout=1500):
    s = socket.create_connection(("127.0.0.1", 48884), timeout=10)
    s.settimeout(timeout)
    s.sendall((json.dumps(obj) + "\n").encode())
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = s.recv(65536)
        if not chunk:
            break
        buf += chunk
    s.close()
    return json.loads(buf.decode())


if __name__ == "__main__":
    arg = sys.argv[1]
    if arg.endswith(".json"):
        arg = open(arg).read()
    print(json.dumps(call(json.loads(arg)), indent=1))
