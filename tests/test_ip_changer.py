import unittest
from unittest.mock import patch

from client.zte_client import ZteF609Client
from core.ip_changer import change_public_ip, is_first_octet_allowed


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class FakeRouterClient:
    def __init__(self, reachability: list[bool], wan_ips: list[str | None]) -> None:
        self.reachability = iter(reachability)
        self.wan_ips = iter(wan_ips)
        self.reboot_count = 0
        self.clear_count = 0

    def reboot(self) -> None:
        self.reboot_count += 1
        self.clear_session()

    def clear_session(self) -> None:
        self.clear_count += 1

    def is_reachable(self) -> bool:
        return next(self.reachability)

    def login(self) -> None:
        pass

    def get_wan_connection_info(self):
        return type("WanInfo", (), {"ip_v4_address": next(self.wan_ips)})()

    @staticmethod
    def is_public_ipv4(address: str | None) -> bool:
        return ZteF609Client.is_public_ipv4(address)


class FirstOctetRuleTests(unittest.TestCase):
    def test_whitelist_and_blacklist(self) -> None:
        self.assertTrue(is_first_octet_allowed("36.1.2.3", "whitelist", ["36"]))
        self.assertFalse(is_first_octet_allowed("110.1.2.3", "whitelist", ["36"]))
        self.assertFalse(is_first_octet_allowed("36.1.2.3", "blacklist", ["36"]))
        self.assertTrue(is_first_octet_allowed("110.1.2.3", "blacklist", ["36"]))

    def test_invalid_ipv4_does_not_match(self) -> None:
        for address in (None, "", "36.invalid", "999.1.2.3", "2001:db8::1"):
            self.assertFalse(is_first_octet_allowed(address, "whitelist", ["36"]))

    def test_invalid_rules_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            is_first_octet_allowed("36.1.2.3", "cidr", ["36"])
        with self.assertRaises(ValueError):
            is_first_octet_allowed("36.1.2.3", "whitelist", [])
        with self.assertRaises(ValueError):
            is_first_octet_allowed("36.1.2.3", "whitelist", [""])
        with self.assertRaises(ValueError):
            is_first_octet_allowed("36.1.2.3", "whitelist", ["036"])


class PublicIpChangerTests(unittest.TestCase):
    def run_with_fake_clock(self, client: FakeRouterClient, attempts: int) -> str | None:
        clock = FakeClock()
        with (
            patch("core.ip_changer.time.monotonic", clock.monotonic),
            patch("core.ip_changer.time.sleep", clock.sleep),
        ):
            return change_public_ip(
                client,
                "whitelist",
                ["36"],
                max_attempts=attempts,
                progress_callback=lambda _message: None,
            )

    def test_reboots_again_after_rejected_ip(self) -> None:
        client = FakeRouterClient(
            reachability=[False, True, True],
            wan_ips=[None, "110.1.2.3", "36.4.5.6"],
        )

        result = self.run_with_fake_clock(client, attempts=2)

        self.assertEqual(result, "36.4.5.6")
        self.assertEqual(client.reboot_count, 2)
        self.assertEqual(client.clear_count, 2)

    def test_attempt_exhaustion(self) -> None:
        client = FakeRouterClient(
            reachability=[True, True],
            wan_ips=["110.1.2.3", "110.4.5.6"],
        )

        result = self.run_with_fake_clock(client, attempts=2)

        self.assertIsNone(result)
        self.assertEqual(client.reboot_count, 2)


if __name__ == "__main__":
    unittest.main()
