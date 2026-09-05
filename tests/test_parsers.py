import unittest

from client.exceptions import ScrapingError
from client.zte_client import (
    parse_connected_devices,
    parse_device_information,
    parse_pon_information,
    parse_wan_connection,
)


class RouterParserTests(unittest.TestCase):
    def test_device_information(self) -> None:
        content = """
            <table id="TABLE_DEV">
              <tr><td>Model:</td><td>F609</td></tr>
              <tr><td>Serial Number:</td><td>REDACTED</td></tr>
              <tr><td>Software Version:</td><td>V1</td></tr>
            </table>
            <script>var sn = "ZTEG00000000";</script>
        """

        info = parse_device_information(content)

        self.assertEqual(info.model, "F609")
        self.assertEqual(info.serial_number, "REDACTED")
        self.assertEqual(info.pon_serial_number, "ZTEG00000000")

    def test_device_information_requires_expected_table(self) -> None:
        with self.assertRaisesRegex(ScrapingError, "TABLE_DEV"):
            parse_device_information("<html></html>")

    def test_pon_information_and_malformed_numeric_value(self) -> None:
        content = """
            <script>
              var RegStatus = "5";
              var RxPower = "-231234";
              var TxPower = "12345";
            </script>
            <table>
              <tr><td id="Frm_Volt">3300000</td></tr>
              <tr><td id="Frm_Current">15000</td></tr>
              <tr><td id="Frm_Temp">42</td></tr>
            </table>
        """
        info = parse_pon_information(content)
        self.assertEqual(info.gpon_state, "Operation State (O5)")
        self.assertEqual(info.optical_module_input_power, "-23.12 dBm")

        with self.assertRaisesRegex(ScrapingError, "not numeric"):
            parse_pon_information(content.replace("-231234", "not-a-number"))

    def test_wan_connection(self) -> None:
        content = """
            <table id="TestContent0">
              <tr><td>IPv4 Connection Status</td><td>Connected</td></tr>
              <tr><td>IP</td><td><input value="36.1.2.3"></td></tr>
              <tr><td>DNS</td><td>1.1.1.1/0.0.0.0/8.8.8.8</td></tr>
              <tr><td>LLA</td><td>fe80::1</td></tr>
              <tr><td>GUA</td><td>2001:db8::1</td></tr>
              <tr><td>DNS</td><td>2001:4860:4860::8888</td></tr>
            </table>
        """

        info = parse_wan_connection(content)

        self.assertEqual(info.ip_v4_address, "36.1.2.3")
        self.assertEqual(info.dns_v4.servers, ["1.1.1.1", "8.8.8.8"])
        self.assertEqual(info.dns_v6.servers, ["2001:4860:4860::8888"])

    def test_wan_connection_requires_expected_table(self) -> None:
        with self.assertRaisesRegex(ScrapingError, "TestContent0"):
            parse_wan_connection("<html></html>")

    def test_connected_devices_empty(self) -> None:
        self.assertEqual(parse_connected_devices("Transfer_meaning('IF_INSTNUM', '0');"), [])

    def test_connected_devices_skip_bad_record_and_keep_malformed_rates(self) -> None:
        content = r"""
            Transfer_meaning('IF_INSTNUM', '3');
            Transfer_meaning('ADMACAddress0', 'AA:BB:CC:DD:EE:00');
            Transfer_meaning('ADIPAddress0', '192.168.1.2');
            Transfer_meaning('DeviceName0', 'Desk\'s PC');
            Transfer_meaning('RSSI0', '-55');
            Transfer_meaning('TXRate0', '65000');
            Transfer_meaning('RXRate0', '72000');
            Transfer_meaning('CurrentMode0', '802.11n');
            Transfer_meaning('MCS0', '7');

            Transfer_meaning('DeviceName1', 'Missing MAC');

            Transfer_meaning('ADMACAddress2', 'AA:BB:CC:DD:EE:02');
            Transfer_meaning('DeviceName2', 'Phone');
            Transfer_meaning('RSSI2', 'bad');
            Transfer_meaning('TXRate2', 'bad');
            Transfer_meaning('RXRate2', '1000.5');
        """

        devices = parse_connected_devices(content)

        self.assertEqual(len(devices), 2)
        self.assertEqual(devices[0].hostname, "Desk's PC")
        self.assertEqual(devices[0].tx_rate_mbps, 65.0)
        self.assertIsNone(devices[1].rssi)
        self.assertIsNone(devices[1].tx_rate_mbps)
        self.assertEqual(devices[1].rx_rate_mbps, 1.0)

    def test_connected_devices_requires_count(self) -> None:
        with self.assertRaisesRegex(ScrapingError, "IF_INSTNUM"):
            parse_connected_devices("<html></html>")


if __name__ == "__main__":
    unittest.main()
