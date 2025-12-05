from typing import Dict, Set, Optional
from threading import RLock

class RoomManager:
    def __init__(self, initial_rooms=None):
        self.rooms: Dict[str, Set[object]] = {}
        self._lock = RLock()
        if initial_rooms:
            for r in initial_rooms:
                self.rooms[r] = set()

    def ensure_room(self, room: str):
        with self._lock:
            if room not in self.rooms:
                self.rooms[room] = set()

    def join(self, room: str, conn: object, prev_room: Optional[str]) -> str:
        """Add conn to room, remove from prev_room, return current room name."""
        with self._lock:
            self.ensure_room(room)
            if prev_room and prev_room in self.rooms:
                self.rooms[prev_room].discard(conn)
            self.rooms[room].add(conn)
            return room

    def leave(self, conn: object):
        with self._lock:
            for r in list(self.rooms.keys()):
                self.rooms[r].discard(conn)

    def list_rooms(self) -> Dict[str, int]:
        with self._lock:
            return {r: len(clients) for r, clients in self.rooms.items()}

    def broadcast(self, room: str, obj: dict, send_func):
        with self._lock:
            targets = list(self.rooms.get(room, set()))
        for c in targets:
            try:
                send_func(c, obj)
            except Exception:
                pass
