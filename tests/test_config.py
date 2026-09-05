import json
import unittest
from pathlib import Path
from unittest.mock import Mock

from core.config import AppConfig, ConfigError, load_config, save_config


class ConfigTests(unittest.TestCase):
    def test_missing_config_uses_blank_credentials(self) -> None:
        path = Mock(spec=Path)
        path.exists.return_value = False

        config = load_config(path)

        self.assertEqual(config.ip, "192.168.1.1")
        self.assertEqual(config.username, "")
        self.assertEqual(config.password, "")

    def test_invalid_config_is_reported(self) -> None:
        path = Mock(spec=Path)
        path.exists.return_value = True
        path.read_text.return_value = "[]"
        path.name = "config.json"

        with self.assertRaisesRegex(ConfigError, "JSON object"):
            load_config(path)

    def test_save_and_load_round_trip(self) -> None:
        expected = AppConfig("192.168.1.1", "user", "secret")
        path = Mock(spec=Path)

        save_config(expected, path)
        serialized = path.write_text.call_args.args[0]
        path.exists.return_value = True
        path.read_text.return_value = serialized
        path.name = "config.json"
        actual = load_config(path)

        self.assertEqual(actual, expected)
        self.assertEqual(json.loads(serialized)["password"], "secret")


if __name__ == "__main__":
    unittest.main()
