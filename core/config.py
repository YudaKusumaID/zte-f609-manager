# core/config.py

import json
import os
from dataclasses import dataclass
from typing import Dict, Any

CONFIG_FILE_NAME = "zte_config.json"

@dataclass
class AppConfig:
    """Mewakili konfigurasi aplikasi yang dimuat."""
    ip: str
    username: str
    password: str

def load_config() -> AppConfig:
    """
    Memuat konfigurasi dari zte_config.json.
    Jika file tidak ada atau rusak, akan kembali ke nilai default.
    """
    default_config = {
        "ip": "192.168.1.1",
        "username": "admin",
        "password": "admin"
    }
    
    if os.path.exists(CONFIG_FILE_NAME):
        try:
            with open(CONFIG_FILE_NAME, 'r') as f:
                user_config = json.load(f)
                # Gabungkan dengan default untuk memastikan semua kunci ada
                config_data = {**default_config, **user_config}
                return AppConfig(**config_data)
        except (json.JSONDecodeError, TypeError):
            # Jika file rusak atau formatnya salah, gunakan default
            return AppConfig(**default_config)
            
    return AppConfig(**default_config)

def save_config(config: AppConfig) -> None:
    """Menyimpan objek AppConfig ke file zte_config.json."""
    config_dict = {
        "ip": config.ip,
        "username": config.username,
        "password": config.password
    }
    with open(CONFIG_FILE_NAME, 'w') as f:
        json.dump(config_dict, f, indent=4)