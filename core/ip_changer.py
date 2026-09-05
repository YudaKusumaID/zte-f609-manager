import ipaddress
import logging
import time
from collections.abc import Callable, Iterable

from client.exceptions import ZteClientError
from client.zte_client import ZteF609Client

MAX_ATTEMPTS = 20
REBOOT_SETTLE_SECONDS = 15
ROUTER_ONLINE_TIMEOUT = 120
ROUTER_POLL_INTERVAL = 3
WAN_IP_TIMEOUT = 180
WAN_POLL_INTERVAL = 5
ERROR_RETRY_DELAY = 5

ProgressCallback = Callable[[str], None]
logger = logging.getLogger(__name__)


def _default_progress_callback(message: str) -> None:
    logger.info(message)


def normalize_first_octets(first_octets: Iterable[str]) -> frozenset[str]:
    """Validate first-octet values without turning them into CIDR rules."""
    normalized: set[str] = set()
    for value in first_octets:
        if not isinstance(value, str):
            raise ValueError(f"Invalid first IPv4 octet: {value!r}")
        value = value.strip()
        if not value:
            continue
        if not value.isdigit() or str(int(value)) != value or not 0 <= int(value) <= 255:
            raise ValueError(f"Invalid first IPv4 octet: {value!r}")
        normalized.add(value)
    if not normalized:
        raise ValueError("At least one first IPv4 octet is required.")
    return frozenset(normalized)


def is_first_octet_allowed(ip: str | None, mode: str, first_octets: Iterable[str]) -> bool:
    """Apply whitelist or blacklist semantics to an IPv4 address's first octet."""
    if mode not in {"whitelist", "blacklist"}:
        raise ValueError("Mode must be 'whitelist' or 'blacklist'.")
    octets = normalize_first_octets(first_octets)
    try:
        first_octet = str(ipaddress.IPv4Address(ip)).split(".", 1)[0]
    except (ipaddress.AddressValueError, TypeError):
        return False
    return first_octet in octets if mode == "whitelist" else first_octet not in octets


def _wait_for_router_online(
    client: ZteF609Client,
    progress_callback: ProgressCallback,
    timeout: int = ROUTER_ONLINE_TIMEOUT,
    interval: int = ROUTER_POLL_INTERVAL,
) -> bool:
    progress_callback("Waiting for the router web interface...")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if client.is_reachable():
            progress_callback("The router web interface is reachable.")
            return True
        time.sleep(interval)
    return False


def _poll_for_public_ipv4(
    client: ZteF609Client,
    progress_callback: ProgressCallback,
    timeout: int = WAN_IP_TIMEOUT,
    interval: int = WAN_POLL_INTERVAL,
) -> str | None:
    progress_callback("Authenticating and waiting for a public WAN IPv4 address...")
    deadline = time.monotonic() + timeout
    last_status: str | None = None

    while time.monotonic() < deadline:
        try:
            client.login()
            current_ip = client.get_wan_connection_info().ip_v4_address
            status = current_ip or "not assigned"
            if status != last_status:
                progress_callback(f"Current WAN IPv4: {status}")
                last_status = status
            if client.is_public_ipv4(current_ip):
                return current_ip
        except ZteClientError as error:
            status = str(error)
            if status != last_status:
                progress_callback(f"Router not ready: {status}")
                last_status = status
        time.sleep(interval)

    progress_callback("Timed out waiting for a public WAN IPv4 address.")
    return None


def change_public_ip(
    client: ZteF609Client,
    mode: str,
    first_octets: Iterable[str],
    max_attempts: int = MAX_ATTEMPTS,
    progress_callback: ProgressCallback = _default_progress_callback,
) -> str | None:
    """Reboot until the ISP assigns a public IPv4 accepted by the first-octet rule."""
    if mode not in {"whitelist", "blacklist"}:
        raise ValueError("Mode must be 'whitelist' or 'blacklist'.")
    accepted_octets = normalize_first_octets(first_octets)
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1.")

    for attempt in range(1, max_attempts + 1):
        progress_callback(f"Attempt {attempt}/{max_attempts}")
        try:
            progress_callback("Submitting the reboot request...")
            client.reboot()
            progress_callback("Reboot request submitted; the router response was not confirmed.")
            time.sleep(REBOOT_SETTLE_SECONDS)

            if not _wait_for_router_online(client, progress_callback):
                progress_callback("Timed out waiting for the router web interface.")
                continue

            new_ip = _poll_for_public_ipv4(client, progress_callback)
            if not new_ip:
                continue

            progress_callback(f"Received public WAN IPv4: {new_ip}")
            if is_first_octet_allowed(new_ip, mode, accepted_octets):
                progress_callback(f"Accepted {new_ip}.")
                return new_ip

            first_octet = new_ip.split(".", 1)[0]
            reason = (
                f"first octet {first_octet} is not in the whitelist"
                if mode == "whitelist"
                else f"first octet {first_octet} is in the blacklist"
            )
            progress_callback(f"Rejected {new_ip}: {reason}.")
        except ZteClientError as error:
            progress_callback(f"Router operation failed: {error}")
            client.clear_session()
            time.sleep(ERROR_RETRY_DELAY)

    progress_callback(f"No acceptable public IPv4 was found after {max_attempts} attempts.")
    return None
