"""Local encrypted configuration: bot token + Telegram user id."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional


def config_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    path = Path(base) / "TGSPainter"
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    return config_dir() / "config.bin"


def _machine_key() -> bytes:
    node = uuid.getnode().to_bytes(6, "big", signed=False)
    marker = f"{platform.system()}|{platform.node()}|{platform.machine()}".encode("utf-8")
    return hashlib.sha256(b"tgs-painter-v1|" + node + b"|" + marker).digest()


def _xor_stream(data: bytes, key: bytes) -> bytes:
    extended = (key * ((len(data) // len(key)) + 1))[: len(data)]
    return bytes(a ^ b for a, b in zip(data, extended))


def _encrypt(plaintext: bytes) -> bytes:
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except Exception:
        AESGCM = None

    if AESGCM is not None:
        key = _machine_key()
        aes = AESGCM(key)
        nonce = os.urandom(12)
        ciphertext = aes.encrypt(nonce, plaintext, None)
        return b"A1" + nonce + ciphertext
    key = _machine_key()
    nonce = os.urandom(12)
    body = _xor_stream(plaintext, key + nonce)
    digest = hashlib.sha256(key + nonce + body).digest()[:16]
    return b"X1" + nonce + digest + body


def _decrypt(blob: bytes) -> bytes:
    if blob.startswith(b"A1"):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        key = _machine_key()
        aes = AESGCM(key)
        nonce = blob[2:14]
        ciphertext = blob[14:]
        return aes.decrypt(nonce, ciphertext, None)
    if blob.startswith(b"X1"):
        key = _machine_key()
        nonce = blob[2:14]
        digest = blob[14:30]
        body = blob[30:]
        expected = hashlib.sha256(key + nonce + body).digest()[:16]
        if digest != expected:
            raise ValueError("config digest mismatch")
        return _xor_stream(body, key + nonce)
    raise ValueError("unknown config format")


@dataclass
class AppConfig:
    bot_token: str = ""
    user_id: int = 0
    paint_mode: str = "solid"
    color_hex: str = "#FFFFFF"
    gradient_key: str = "sunset"
    gradient_animated: bool = False
    theme: str = "dark"
    accent: str = "#7C4DFF"
    low_end_mode: bool = False
    animations_enabled: bool = True
    language: str = "ru"
    output_dir: str = ""
    completed_onboarding: bool = False
    last_text_pack: str = "blackhole"
    extra: dict = field(default_factory=dict)

    def is_valid_for_upload(self) -> bool:
        return bool(self.bot_token) and self.user_id > 0


def load_config() -> AppConfig:
    path = config_path()
    if not path.exists():
        return AppConfig()
    try:
        plaintext = _decrypt(path.read_bytes())
        data = json.loads(plaintext.decode("utf-8"))
    except Exception:
        return AppConfig()
    cfg = AppConfig()
    for key, value in data.items():
        if hasattr(cfg, key):
            setattr(cfg, key, value)
    return cfg


def save_config(cfg: AppConfig) -> None:
    path = config_path()
    payload = json.dumps(asdict(cfg), ensure_ascii=False).encode("utf-8")
    path.write_bytes(_encrypt(payload))


def reset_config() -> None:
    path = config_path()
    if path.exists():
        try:
            path.unlink()
        except OSError:
            pass
