
# fix_protocol_client.py
import os

content = """import json
import socket
from typing import Any, Dict

ENCODING = 'utf-8'

def send_json(sock: socket.socket, obj: Dict[str, Any]) -> None:
    data = (json.dumps(obj) + "\\n").encode(ENCODING)
    sock.sendall(data)

class JsonReader:
    def __init__(self, sock: socket.socket):
        self.file = sock.makefile('r', encoding=ENCODING, newline='\\n')
    def read(self) -> Dict[str, Any]:
        line = self.file.readline()
        if not line:
            raise ConnectionError('Server disconnected')
        return json.loads(line)
"""

# Write with explicit UTF-8 and Unix newlines to avoid hidden chars
with open("protocol.py", "w", encoding="utf-8", newline="\n") as f:
    f.write(content)

print("client\\protocol.py overwritten cleanly.")
