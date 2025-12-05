import ssl
import socket
import threading
import json
import os
import sys
from protocol import send_json, JsonReader

SERVER_HOST = os.environ.get('CHAT_HOST', '127.0.0.1')
SERVER_PORT = int(os.environ.get('CHAT_PORT', '8443'))
SERVER_CERT = os.environ.get('CHAT_CERT', os.path.join(os.path.dirname(__file__), '../server/certs/server.crt'))

class Client:
    def __init__(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        # Trust the server's self-signed certificate
        ctx.load_verify_locations(SERVER_CERT)
        ctx.verify_mode = ssl.CERT_REQUIRED
        raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.conn = ctx.wrap_socket(raw, server_hostname='securechat')
        self.conn.connect((SERVER_HOST, SERVER_PORT))
        self.reader = JsonReader(self.conn)
        self.username = None
        self.current_room = None

    def send(self, obj):
        send_json(self.conn, obj)

    def run(self):
        print("Connected. Type /help for commands.")
        t = threading.Thread(target=self._recv_loop, daemon=True)
        t.start()
        try:
            while True:
                line = sys.stdin.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                if line.startswith('/'):
                    self._handle_command(line)
                else:
                    self.send({"type": "client", "op": "message", "data": {"text": line}})
        except KeyboardInterrupt:
            pass
        finally:
            try:
                self.send({"type": "client", "op": "quit", "data": {}})
            except Exception:
                pass
            self.conn.close()

    def _recv_loop(self):
        try:
            while True:
                msg = self.reader.read()
                self._handle_incoming(msg)
        except Exception as e:
            print(f"[DISCONNECTED] {e}")

    def _handle_incoming(self, msg):
        t = msg.get('type')
        if t == 'system':
            print(f"[SYSTEM] {msg.get('msg')}")
        elif t == 'error':
            print(f"[ERROR] {msg.get('msg')}")
        elif t == 'rooms':
            print("[ROOMS]")
            for r, n in msg.get('rooms', {}).items():
                print(f" - {r} ({n} online)")
        elif t == 'event':
            ev = msg.get('event')
            if ev == 'message':
                room = msg.get('room')
                sender = msg.get('from')
                text = msg.get('text')
                print(f"[{room}] {sender}: {text}")
            elif ev == 'join':
                room = msg.get('room')
                user = msg.get('user')
                print(f"[{room}] * {user} joined *")

    def _handle_command(self, line: str):
        parts = line.split()
        cmd = parts[0][1:]
        args = parts[1:]
        if cmd == 'help':
            print("""
Commands:
  /register <username> <password>  - create an account
  /login <username> <password>     - log in
  /join <room>                     - join or create a room
  /rooms                           - list rooms
  /quit                            - disconnect
(Anything else you type sends a message to the current room.)
            """.strip())
        elif cmd == 'register' and len(args) >= 2:
            self.send({"type": "client", "op": "register", "data": {"username": args[0], "password": " ".join(args[1:])}})
        elif cmd == 'login' and len(args) >= 2:
            self.username = args[0]
            self.send({"type": "client", "op": "login", "data": {"username": args[0], "password": " ".join(args[1:])}})
        elif cmd == 'join' and len(args) >= 1:
            self.current_room = args[0]
            self.send({"type": "client", "op": "join", "data": {"room": args[0]}})
        elif cmd == 'rooms':
            self.send({"type": "client", "op": "list_rooms", "data": {}})
        elif cmd == 'quit':
            self.send({"type": "client", "op": "quit", "data": {}})
            self.conn.close()
            os._exit(0)
        else:
            print("Unknown command. Type /help.")

if __name__ == '__main__':
    Client().run()
