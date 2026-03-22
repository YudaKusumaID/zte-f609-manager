# client/models.py

from dataclasses import dataclass, field
from typing import Optional, List

@dataclass(frozen=True)
class DnsInfo:
    """Mewakili sekelompok server DNS untuk satu versi IP."""
    servers: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class DeviceInformation:
    """Mewakili informasi dasar perangkat."""
    model: Optional[str]
    serial_number: Optional[str]
    hardware_version: Optional[str]
    software_version: Optional[str]
    boot_loader_version: Optional[str]
    pon_serial_number: Optional[str]

@dataclass(frozen=True)
class PonInformation:
    """Mewakili informasi status link PON."""
    gpon_state: Optional[str]
    optical_module_input_power: Optional[str] # Rx Power
    optical_module_output_power: Optional[str] # Tx Power
    optical_module_supply_voltage: Optional[str]
    optical_transmitter_bias_current: Optional[str]
    optical_temperature_of_optical_mode: Optional[str]

@dataclass(frozen=True)
class WanConnectionInfo:
    """Mewakili informasi koneksi WAN dengan detail DNS yang lebih baik."""
    status: Optional[str]
    connection_type: Optional[str]
    nat: Optional[str]
    vlan_id: Optional[str]
    ip_version: Optional[str]
    ip_v4_address: Optional[str]
    ip_v6_gua: Optional[str] # Global Unicast Address
    ip_v6_lla: Optional[str] # Link-Local Address
    subnet_mask: Optional[str]
    gateway: Optional[str]
    dns_v4: DnsInfo
    dns_v6: DnsInfo
    mac_address: Optional[str]
    disconnect_reason: Optional[str]

@dataclass(frozen=True)
class ConnectedDevice:
    """Mewakili satu perangkat yang terhubung, dengan data yang diekstrak dari JS."""
    mac_address: str
    ip_address: Optional[str]
    hostname: Optional[str]
    rssi: Optional[str]
    tx_rate_mbps: Optional[float]
    rx_rate_mbps: Optional[float]
    sta_mode: Optional[str]
    mcs: Optional[str]
