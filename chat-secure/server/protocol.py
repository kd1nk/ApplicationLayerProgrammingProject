
import json
import socket
from typing import Any, Dict

ENCODING = 'utf-8'

def send_json(sock: socket.socket, obj: Dict[str, Any]) -> None:
    data = (json.dumps(obj) + "\n").encode(ENCODING)
    sock.sendall(data)

class JsonReader:
    def __init__(self, sock: socket.socket):
        self.file = sock.makefile('r', encoding=ENCODING, newline='\n')
    def read(self) -> Dict[str, Any]:
        line = self.file.readline()
        if not line:
            raise ConnectionError('Server disconnected')
        return json.loads(line)



