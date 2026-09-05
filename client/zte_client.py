import ast
import hashlib
import ipaddress
import random
import re
from collections.abc import Mapping

import requests
from bs4 import BeautifulSoup
from requests import Response

from .exceptions import (
    DeviceUnreachableError,
    LoginError,
    RequestFailedError,
    ScrapingError,
    ZteClientError,
)
from .models import ConnectedDevice, DeviceInformation, DnsInfo, PonInformation, WanConnectionInfo

REQUEST_TIMEOUT = 10
STATUS_TIMEOUT = 5
REACHABILITY_TIMEOUT = 3
REBOOT_RESPONSE_TIMEOUT = 0.5


def _find_between(content: str, start: str, end: str) -> str | None:
    match = re.search(re.escape(start) + "(.*?)" + re.escape(end), content, re.DOTALL)
    return match.group(1) if match else None


def _required_text(soup: BeautifulSoup, element_id: str, page_name: str) -> str:
    element = soup.find("td", id=element_id)
    if element is None:
        raise ScrapingError(page_name, f"expected element #{element_id} is missing")
    return element.get_text(strip=True)


def parse_device_information(content: str) -> DeviceInformation:
    """Parse the firmware's device-information table and PON serial value."""
    soup = BeautifulSoup(content, "html.parser")
    table = soup.find("table", id="TABLE_DEV")
    if table is None:
        raise ScrapingError("Device Information", "expected table #TABLE_DEV is missing")

    data: dict[str, str] = {}
    for row in table.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) == 2:
            key = cells[0].get_text(strip=True).lower().replace(" ", "_").replace(":", "")
            data[key] = cells[1].get_text(strip=True)

    return DeviceInformation(
        model=data.get("model"),
        serial_number=data.get("serial_number"),
        hardware_version=data.get("hardware_version"),
        software_version=data.get("software_version"),
        boot_loader_version=data.get("boot_loader_version"),
        pon_serial_number=_find_between(content, 'var sn = "', '";'),
    )


def parse_pon_information(content: str) -> PonInformation:
    """Parse PON status values embedded in the firmware HTML and JavaScript."""
    page_name = "PON Information"
    reg_status = _find_between(content, 'var RegStatus = "', '"')
    rx_raw = _find_between(content, 'RxPower = "', '"')
    tx_raw = _find_between(content, 'TxPower = "', '"')
    missing = [
        name
        for name, value in (("RegStatus", reg_status), ("RxPower", rx_raw), ("TxPower", tx_raw))
        if value is None
    ]
    if missing:
        raise ScrapingError(
            page_name, f"expected JavaScript value is missing: {', '.join(missing)}"
        )

    try:
        rx_power = f"{float(rx_raw) / 10000:.2f} dBm"
        tx_power = f"{float(tx_raw) / 10000:.2f} dBm"
    except (TypeError, ValueError) as error:
        raise ScrapingError(page_name, "RxPower or TxPower is not numeric") from error

    soup = BeautifulSoup(content, "html.parser")
    status_map = {"5": "Operation State (O5)", "7": "Emergency Stop State (O7)"}
    return PonInformation(
        gpon_state=status_map.get(reg_status, f"Unknown State ({reg_status})"),
        optical_module_input_power=rx_power,
        optical_module_output_power=tx_power,
        optical_module_supply_voltage=f"{_required_text(soup, 'Frm_Volt', page_name)} uV",
        optical_transmitter_bias_current=f"{_required_text(soup, 'Frm_Current', page_name)} uA",
        optical_temperature_of_optical_mode=f"{_required_text(soup, 'Frm_Temp', page_name)} C",
    )


def parse_wan_connection(content: str) -> WanConnectionInfo:
    """Parse the firmware's WAN status table."""
    soup = BeautifulSoup(content, "html.parser")
    table = soup.find("table", id="TestContent0")
    if table is None:
        raise ScrapingError("WAN Connection", "expected table #TestContent0 is missing")

    raw_data: dict[str, str] = {}
    dns_v4_servers: list[str] = []
    dns_v6_servers: list[str] = []
    parsing_ipv6 = False
    for row in table.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) != 2:
            continue
        key = cells[0].get_text(strip=True)
        input_tag = cells[1].find("input")
        value = (
            str(input_tag.get("value", "")).strip() if input_tag else cells[1].get_text(strip=True)
        )
        if key == "DNS":
            servers = [server for server in value.split("/") if server and server != "0.0.0.0"]
            (dns_v6_servers if parsing_ipv6 else dns_v4_servers).extend(servers)
        else:
            raw_data[key] = value
        if key == "LLA":
            parsing_ipv6 = True

    return WanConnectionInfo(
        status=raw_data.get("IPv4 Connection Status"),
        connection_type=raw_data.get("Type"),
        nat=raw_data.get("NAT"),
        vlan_id=raw_data.get("VLAN ID"),
        ip_version=raw_data.get("IP Version"),
        ip_v4_address=raw_data.get("IP"),
        ip_v6_gua=raw_data.get("GUA"),
        ip_v6_lla=raw_data.get("LLA"),
        subnet_mask=raw_data.get("Subnet Mask"),
        gateway=raw_data.get("Gateway"),
        dns_v4=DnsInfo(dns_v4_servers),
        dns_v6=DnsInfo(dns_v6_servers),
        mac_address=raw_data.get("WAN MAC"),
        disconnect_reason=raw_data.get("Disconnect Reason"),
    )


def _js_value(content: str, key: str) -> str | None:
    pattern = rf"Transfer_meaning\(\s*'{re.escape(key)}'\s*,\s*'((?:\\.|[^'\\])*)'\s*\);"
    match = re.search(pattern, content)
    if match is None:
        return None
    try:
        return ast.literal_eval(f"'{match.group(1)}'")
    except (SyntaxError, ValueError) as error:
        raise ValueError(f"invalid escaped string for {key}") from error


def _parse_rate(value: str | None) -> float | None:
    try:
        rate = float(value) if value not in (None, "") else None
        return round(rate / 1000, 2) if rate is not None and rate >= 0 else None
    except ValueError:
        return None


def _parse_rssi(value: str | None) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


def parse_connected_devices(content: str) -> list[ConnectedDevice]:
    """Parse WLAN client records from the firmware's Transfer_meaning calls."""
    count_match = re.search(r"Transfer_meaning\(\s*'IF_INSTNUM'\s*,\s*'(\d+)'\s*\);", content)
    if count_match is None:
        raise ScrapingError(
            "Connected Devices", "expected IF_INSTNUM value is missing or malformed"
        )

    devices: list[ConnectedDevice] = []
    for index in range(int(count_match.group(1))):
        try:
            mac_address = _js_value(content, f"ADMACAddress{index}")
            if not mac_address:
                continue
            devices.append(
                ConnectedDevice(
                    mac_address=mac_address,
                    ip_address=_js_value(content, f"ADIPAddress{index}"),
                    hostname=_js_value(content, f"DeviceName{index}"),
                    rssi=_parse_rssi(_js_value(content, f"RSSI{index}")),
                    tx_rate_mbps=_parse_rate(_js_value(content, f"TXRate{index}")),
                    rx_rate_mbps=_parse_rate(_js_value(content, f"RXRate{index}")),
                    sta_mode=_js_value(content, f"CurrentMode{index}"),
                    mcs=_js_value(content, f"MCS{index}"),
                )
            )
        except ValueError:
            continue
    return devices


class ZteF609Client:
    """HTTP client for the firmware-specific ZTE F609 administration flow."""

    _URL_PARAM = "/getpage.gch?pid=1002&nextpage="
    _URLS = {
        "TEMPLATE": "/template.gch",
        "DEVICE_INFORMATION": _URL_PARAM + "status_dev_info_t.gch",
        "REBOOT": _URL_PARAM + "manager_dev_conf_t.gch",
        "PON_INFORMATION": _URL_PARAM + "pon_status_link_info_t.gch",
        "WAN_CONNECTION": _URL_PARAM + "IPv46_status_wan2_if_t.gch",
        "ASSOCIATED_DEVICES": _URL_PARAM + "net_wlanm_assoc1_t.gch",
    }

    def __init__(
        self,
        router_ip: str,
        username: str,
        password: str,
        proxy: Mapping[str, str] | None = None,
    ) -> None:
        self.modem_url = f"http://{router_ip.strip().rstrip('/')}"
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }
        )
        if proxy:
            self.session.proxies.update(proxy)

    def _send(self, method: str, url: str, action: str, **kwargs: object) -> Response:
        try:
            return self.session.request(method, url, **kwargs)
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as error:
            raise DeviceUnreachableError(f"The router is unreachable while {action}.") from error
        except requests.exceptions.RequestException as error:
            raise RequestFailedError(f"The router request failed while {action}.") from error

    @staticmethod
    def _require_success(response: Response, action: str) -> None:
        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as error:
            raise RequestFailedError(
                f"The router returned HTTP {response.status_code} while {action}."
            ) from error

    def _get(self, path: str, page_name: str) -> str:
        if not self.is_logged_in():
            self.login()
        response = self._send(
            "GET",
            self.modem_url + path,
            f"loading the {page_name} page",
            timeout=REQUEST_TIMEOUT,
        )
        self._require_success(response, f"loading the {page_name} page")
        if "Frm_Logintoken" in response.text:
            self.clear_session()
            raise LoginError("The router session expired. Authenticate again and retry.")
        return response.text

    def clear_session(self) -> None:
        """Discard cookies that belong to the current router session."""
        self.session.cookies.clear()

    def is_logged_in(self) -> bool:
        """Check the firmware template page for its known login form marker."""
        try:
            response = self._send(
                "GET",
                self.modem_url + self._URLS["TEMPLATE"],
                "checking the login session",
                timeout=STATUS_TIMEOUT,
            )
            self._require_success(response, "checking the login session")
            return bool(response.text.strip()) and "Frm_Logintoken" not in response.text
        except ZteClientError:
            return False

    def login(self) -> None:
        """Authenticate using the token and password hash expected by the firmware."""
        if self.is_logged_in():
            return

        self.clear_session()
        login_page = self._send(
            "GET", self.modem_url, "loading the login page", timeout=REQUEST_TIMEOUT
        )
        self._require_success(login_page, "loading the login page")
        token = _find_between(login_page.text, 'Frm_Logintoken", "', '"')
        if not token:
            raise ScrapingError("Login", "expected Frm_Logintoken value is missing")

        random_number = random.randint(10000000, 99999999)
        hashed_password = hashlib.sha256(f"{self.password}{random_number}".encode()).hexdigest()
        payload = {
            "action": "login",
            "Username": self.username,
            "Password": hashed_password,
            "Frm_Logintoken": token,
            "UserRandomNum": random_number,
        }
        response = self._send(
            "POST",
            self.modem_url,
            "submitting the login request",
            data=payload,
            timeout=REQUEST_TIMEOUT,
        )
        if response.status_code in (401, 403):
            raise LoginError()
        self._require_success(response, "submitting the login request")
        if not self.is_logged_in():
            raise LoginError()

    def reboot(self) -> None:
        """Submit a reboot request without claiming that the router confirmed it."""
        page_content = self._get(self._URLS["REBOOT"], "Reboot")
        token = _find_between(page_content, 'session_token = "', '";')
        if not token:
            raise ScrapingError("Reboot", "expected session_token value is missing")

        payload = {"IF_ACTION": "devrestart", "_SESSION_TOKEN": token}
        try:
            response = self.session.post(
                self.modem_url + self._URLS["REBOOT"],
                data=payload,
                timeout=REBOOT_RESPONSE_TIMEOUT,
            )
            self._require_success(response, "submitting the reboot request")
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError):
            # The F609 may stop responding as soon as it accepts the reboot command.
            pass
        except requests.exceptions.RequestException as error:
            raise RequestFailedError(
                "The reboot request failed before a response arrived."
            ) from error
        finally:
            self.clear_session()

    def get_device_information(self) -> DeviceInformation:
        return parse_device_information(
            self._get(self._URLS["DEVICE_INFORMATION"], "Device Information")
        )

    def get_pon_information(self) -> PonInformation:
        return parse_pon_information(self._get(self._URLS["PON_INFORMATION"], "PON Information"))

    def get_wan_connection_info(self) -> WanConnectionInfo:
        return parse_wan_connection(self._get(self._URLS["WAN_CONNECTION"], "WAN Connection"))

    def get_connected_devices(self) -> list[ConnectedDevice]:
        return parse_connected_devices(
            self._get(self._URLS["ASSOCIATED_DEVICES"], "Connected Devices")
        )

    @staticmethod
    def is_public_ipv4(address: str | None) -> bool:
        """Return whether an address is a globally routable unicast IPv4 address."""
        try:
            parsed = ipaddress.ip_address(address)
            return (
                isinstance(parsed, ipaddress.IPv4Address)
                and parsed.is_global
                and not parsed.is_multicast
                and not parsed.is_reserved
                and not parsed.is_unspecified
            )
        except (TypeError, ValueError):
            return False

    def is_reachable(self) -> bool:
        """Return whether the router web server answers a short HTTP request."""
        try:
            response = self.session.head(self.modem_url, timeout=REACHABILITY_TIMEOUT)
            return response.status_code < 500
        except requests.exceptions.RequestException:
            return False
