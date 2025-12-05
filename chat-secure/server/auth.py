import json
import os
import base64
import secrets
from typing import Optional, Dict
import hashlib
from threading import RLock

# Simple JSON-based credential store with PBKDF2-HMAC password hashing.

class AuthStore:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._lock = RLock()
        # Ensure file exists
        if not os.path.exists(self.db_path):
            with open(self.db_path, 'w') as f:
                json.dump({"users": {}}, f)

    def _load(self) -> Dict:
        with open(self.db_path, 'r') as f:
            return json.load(f)

    def _save(self, data: Dict) -> None:
        with open(self.db_path, 'w') as f:
            json.dump(data, f, indent=2)

    def _hash_password(self, password: str, salt: bytes) -> str:
        # PBKDF2-HMAC-SHA256
        dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 150_000, dklen=32)
        return base64.b64encode(dk).decode('ascii')

    def register(self, username: str, password: str) -> bool:
        with self._lock:
            data = self._load()
            users = data.get('users', {})
            if username in users:
                return False
            salt = secrets.token_bytes(16)
            salt_b64 = base64.b64encode(salt).decode('ascii')
            pwd_hash = self._hash_password(password, salt)
            users[username] = {
                'salt': salt_b64,
                'pwd_hash': pwd_hash,
            }
            data['users'] = users
            self._save(data)
            return True

    def verify(self, username: str, password: str) -> bool:
        with self._lock:
            data = self._load()
            users = data.get('users', {})
            rec = users.get(username)
            if not rec:
                return False
            salt = base64.b64decode(rec['salt'])
            expected = rec['pwd_hash']
            actual = self._hash_password(password, salt)
            return secrets.compare_digest(expected, actual)
