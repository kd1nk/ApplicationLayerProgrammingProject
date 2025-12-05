import ssl
import socket
import threading
import json
import os
from typing import Dict

from protocol import send_json, JsonReader
from auth import AuthStore

# We deliberately avoid external dependencies; using Python stdlib ssl for TLS.

class Server:
    def __init__(self, config_path: str):
        with open(config_path, 'r') as f:
            cfg = json.load(f)
        self.host = cfg['host']
        self.port = cfg['port']
        self.users_db_path = cfg['users_db']
        self.default_rooms = cfg['default_rooms']
        self.cert_file = cfg['cert_file']
        self.key_file = cfg['key_file']
        self.auth = AuthStore(os.path.join(os.path.dirname(__file__), self.users_db_path))
        self.rooms: Dict[str, set] = {r: set() for r in self.default_rooms}
        self.lock = threading.RLock()

        # TLS context
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.load_cert_chain(certfile=os.path.join(os.path.dirname(__file__), self.cert_file),
                                     keyfile=os.path.join(os.path.dirname(__file__), self.key_file))
        # Harden TLS defaults a bit
        self.context.minimum_version = ssl.TLSVersion.TLSv1_2

    def start(self):
        bindsock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        bindsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        bindsock.bind((self.host, self.port))
        bindsock.listen(100)
        print(f"[SERVER] Listening on {self.host}:{self.port} (TLS)")
        while True:
            conn, addr = bindsock.accept()
            try:
                tls_conn = self.context.wrap_socket(conn, server_side=True)
            except ssl.SSLError as e:
                print(f"[SERVER] TLS handshake failed from {addr}: {e}")
                conn.close()
                continue
            print(f"[SERVER] New connection from {addr}")
            t = threading.Thread(target=self.handle_client, args=(tls_conn, addr), daemon=True)
            t.start()

    def handle_client(self, conn: ssl.SSLSocket, addr):
        reader = JsonReader(conn)
        username = None
        current_room = None
        def send(obj):
            try:
                send_json(conn, obj)
            except Exception as e:
                print(f"[SERVER] Send error to {addr}: {e}")
        # Greeting
        send({"type": "system", "msg": "Welcome to SecureChat! Use /register or /login."})
        try:
            while True:
                msg = reader.read()
                mtype = msg.get('type')
                if mtype != 'client':
                    continue
                op = msg.get('op')
                data = msg.get('data', {})

                if op == 'register':
                    ok = self.auth.register(data['username'], data['password'])
                    if ok:
                        send({"type": "system", "msg": "Registered. Now /login."})
                    else:
                        send({"type": "error", "msg": "Username already exists."})

                elif op == 'login':
                    if self.auth.verify(data['username'], data['password']):
                        username = data['username']
                        send({"type": "system", "msg": f"Logged in as {username}"})
                    else:
                        send({"type": "error", "msg": "Invalid credentials."})

                elif op == 'join':
                    if not username:
                        send({"type": "error", "msg": "Login first."})
                        continue
                    room = data['room']
                    with self.lock:
                        if room not in self.rooms:
                            self.rooms[room] = set()
                        # Remove from previous
                        if current_room:
                            self.rooms[current_room].discard(conn)
                        self.rooms[room].add(conn)
                        current_room = room
                    send({"type": "system", "msg": f"Joined room '{room}'"})
                    # Announce
                    self.broadcast(room, {"type": "event", "event": "join", "room": room, "user": username})

                elif op == 'list_rooms':
                    with self.lock:
                        sizes = {r: len(clients) for r, clients in self.rooms.items()}
                    send({"type": "rooms", "rooms": sizes})

                elif op == 'message':
                    if not username:
                        send({"type": "error", "msg": "Login first."})
                        continue
                    if not current_room:
                        send({"type": "error", "msg": "Join a room with /join <room>."})
                        continue
                    text = data['text']
                    evt = {"type": "event", "event": "message", "room": current_room, "from": username, "text": text}
                    self.broadcast(current_room, evt)

                elif op == 'quit':
                    send({"type": "system", "msg": "Goodbye."})
                    break

        except Exception as e:
            print(f"[SERVER] Client {addr} disconnected: {e}")
        finally:
            with self.lock:
                for r in list(self.rooms.keys()):
                    self.rooms[r].discard(conn)
            try:
                conn.close()
            except Exception:
                pass

    def broadcast(self, room: str, obj: Dict):
        with self.lock:
            targets = list(self.rooms.get(room, set()))
        for c in targets:
            try:
                send_json(c, obj)
            except Exception as e:
                print(f"[SERVER] Broadcast error: {e}")

if __name__ == '__main__':
    cfg_path = os.path.join(os.path.dirname(__file__), 'config.json')
    s = Server(cfg_path)
    s.start()
