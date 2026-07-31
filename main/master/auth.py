#!/usr/bin/env python3
"""JWT Authentication for Workhorse Master Dashboard."""

import jwt, json
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from flask import request, jsonify

class AuthManager:
    def __init__(self, secret_key: str = None, token_expiry_hours: int = 24):
        if secret_key is None:
            config_path = Path(__file__).parent.parent / "cluster_config.json"
            with open(config_path) as f:
                config = json.load(f)
            secret_key = config.get("jwt_secret", "change-me")
        self.secret_key = secret_key
        self.token_expiry = timedelta(hours=token_expiry_hours)

    def generate_token(self, username: str, role: str = "user") -> str:
        payload = {"username": username, "role": role,
                   "exp": datetime.utcnow() + self.token_expiry,
                   "iat": datetime.utcnow(), "iss": "workhorse-master"}
        return jwt.encode(payload, self.secret_key, algorithm="HS256")

    def decode_token(self, token: str) -> dict:
        try:
            return jwt.decode(token, self.secret_key, algorithms=["HS256"], options={"verify_exp": True})
        except jwt.ExpiredSignatureError:
            raise ValueError("Token expired")
        except jwt.InvalidTokenError as e:
            raise ValueError(f"Invalid token: {e}")

auth_manager = AuthManager()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Authentication required"}), 401
        token = auth_header.replace("Bearer ", "")
        try:
            payload = auth_manager.decode_token(token)
            request.user = payload.get("username", "unknown")
            request.role = payload.get("role", "user")
        except ValueError as e:
            return jsonify({"error": str(e)}), 401
        return f(*args, **kwargs)
    return decorated

USERS = {"admin": {"password": "admin123", "role": "admin"},
         "user": {"password": "user123", "role": "user"}}

def verify_credentials(username: str, password: str):
    user = USERS.get(username)
    if user and user["password"] == password:
        return {"username": username, "role": user["role"]}
    return None