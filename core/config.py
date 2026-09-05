import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

CONFIG_FILE = Path(__file__).resolve().parent.parent / "zte_config.json"


class ConfigError(ValueError):
    """Raised when the local configuration file is invalid."""


@dataclass
class AppConfig:
    """Local router connection settings."""

    ip: str = "192.168.1.1"
    username: str = ""
    password: str = ""


def load_config(path: Path = CONFIG_FILE) -> AppConfig:
    """Load local settings, using blank credentials when no file exists."""
    if not path.exists():
        return AppConfig()

    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ConfigError(f"Could not read {path.name}: {error}") from error

    if not isinstance(data, dict):
        raise ConfigError(f"{path.name} must contain a JSON object.")

    defaults = AppConfig()
    values = {
        field: data.get(field, getattr(defaults, field)) for field in ("ip", "username", "password")
    }
    if not all(isinstance(value, str) for value in values.values()):
        raise ConfigError(f"The ip, username, and password in {path.name} must be strings.")
    if not values["ip"].strip():
        raise ConfigError(f"The router ip in {path.name} cannot be empty.")
    return AppConfig(**values)


def save_config(config: AppConfig, path: Path = CONFIG_FILE) -> None:
    """Save router settings as plaintext JSON in the local configuration file."""
    path.write_text(json.dumps(asdict(config), indent=4) + "\n", encoding="utf-8")
