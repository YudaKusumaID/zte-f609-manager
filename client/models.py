from dataclasses import dataclass, field


@dataclass(frozen=True)
class DnsInfo:
    """DNS servers reported for one IP version."""

    servers: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DeviceInformation:
    """Basic information reported by the router."""

    model: str | None
    serial_number: str | None
    hardware_version: str | None
    software_version: str | None
    boot_loader_version: str | None
    pon_serial_number: str | None


@dataclass(frozen=True)
class PonInformation:
    """PON link and optical-module information."""

    gpon_state: str | None
    optical_module_input_power: str | None
    optical_module_output_power: str | None
    optical_module_supply_voltage: str | None
    optical_transmitter_bias_current: str | None
    optical_temperature_of_optical_mode: str | None


@dataclass(frozen=True)
class WanConnectionInfo:
    """WAN connection information reported by the router."""

    status: str | None
    connection_type: str | None
    nat: str | None
    vlan_id: str | None
    ip_version: str | None
    ip_v4_address: str | None
    ip_v6_gua: str | None
    ip_v6_lla: str | None
    subnet_mask: str | None
    gateway: str | None
    dns_v4: DnsInfo
    dns_v6: DnsInfo
    mac_address: str | None
    disconnect_reason: str | None


@dataclass(frozen=True)
class ConnectedDevice:
    """One WLAN client extracted from the router's JavaScript data."""

    mac_address: str
    ip_address: str | None
    hostname: str | None
    rssi: int | None
    tx_rate_mbps: float | None
    rx_rate_mbps: float | None
    sta_mode: str | None
    mcs: str | None
