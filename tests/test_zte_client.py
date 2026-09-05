import unittest
from unittest.mock import Mock

import requests

from client.exceptions import ScrapingError
from client.zte_client import ZteF609Client


class ZteClientTests(unittest.TestCase):
    def test_public_ipv4_classification(self) -> None:
        self.assertTrue(ZteF609Client.is_public_ipv4("36.1.2.3"))
        for address in (
            "10.0.0.1",
            "100.64.0.1",
            "127.0.0.1",
            "169.254.1.1",
            "192.168.1.1",
            "224.0.0.1",
            "255.255.255.255",
            "0.0.0.0",
            "invalid",
            "2001:db8::1",
        ):
            self.assertFalse(ZteF609Client.is_public_ipv4(address), address)

    def test_login_reports_missing_firmware_token(self) -> None:
        client = ZteF609Client("192.168.1.1", "user", "secret")
        client.session.cookies.set("session", "stale")
        client.is_logged_in = Mock(return_value=False)
        response = Mock(status_code=200, text="<html>unexpected page</html>")
        response.raise_for_status.return_value = None
        client._send = Mock(return_value=response)

        with self.assertRaisesRegex(ScrapingError, "Frm_Logintoken"):
            client.login()
        self.assertEqual(client.session.cookies.get_dict(), {})

    def test_reboot_disconnect_is_accepted_and_session_is_cleared(self) -> None:
        client = ZteF609Client("192.168.1.1", "user", "secret")
        client._get = Mock(return_value='<script>session_token = "token";</script>')
        client.session.cookies.set("session", "stale")
        client.session.post = Mock(side_effect=requests.exceptions.ConnectionError)

        client.reboot()

        self.assertEqual(client.session.cookies.get_dict(), {})


if __name__ == "__main__":
    unittest.main()
