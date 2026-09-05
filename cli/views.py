from rich import box
from rich.align import Align
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from client.models import ConnectedDevice, DeviceInformation, PonInformation, WanConnectionInfo
from core.config import AppConfig

console = Console()


def show_header() -> None:
    console.clear()
    header = Text("ZTE F609 Router Manager", style="bold bright_blue")
    console.print(Panel(Align.center(header), box=box.DOUBLE_EDGE, style="bright_blue"))
    console.print()


def show_main_menu() -> None:
    table = Table(show_header=False, box=box.ROUNDED, style="cyan")
    table.add_column("No.", style="bold yellow", width=4)
    table.add_column("Menu", style="bright_white")
    table.add_column("Description", style="dim white")
    for item in (
        ("1", "Device Information", "Show basic router information"),
        ("2", "PON Information", "Show optical connection status"),
        ("3", "WAN Connection", "Show WAN addresses and connection details"),
        ("4", "Connected Devices", "Show connected WLAN clients"),
        ("5", "Reboot Router", "Submit a router reboot request"),
        ("6", "Public IP Changer", "Reboot until a first-octet rule matches"),
        ("7", "Settings", "Change router address and credentials"),
        ("0", "Exit", "Close the application"),
    ):
        table.add_row(*item)
    console.print(Panel(table, title="[bold bright_green]Main Menu[/bold bright_green]"))


def show_device_info_view(info: DeviceInformation) -> None:
    table = Table(title="Device Information", box=box.ROUNDED, show_header=False)
    table.add_column("Parameter", style="bold cyan", width=25)
    table.add_column("Value", style="bright_white")
    table.add_row("Model", info.model or "N/A")
    table.add_row("Serial Number", info.serial_number or "N/A")
    table.add_row("Hardware Version", info.hardware_version or "N/A")
    table.add_row("Software Version", info.software_version or "N/A")
    table.add_row("Boot Loader Version", info.boot_loader_version or "N/A")
    table.add_row("PON Serial Number", info.pon_serial_number or "N/A")
    console.print(table)


def show_pon_info_view(info: PonInformation) -> None:
    table = Table(title="PON Information", box=box.ROUNDED, show_header=False)
    table.add_column("Parameter", style="bold magenta", width=35)
    table.add_column("Value", style="bright_white")
    table.add_row("GPON State", info.gpon_state or "N/A")
    table.add_row("Optical Module Input Power (Rx)", info.optical_module_input_power or "N/A")
    table.add_row("Optical Module Output Power (Tx)", info.optical_module_output_power or "N/A")
    table.add_row("Module Supply Voltage", info.optical_module_supply_voltage or "N/A")
    table.add_row("Transmitter Bias Current", info.optical_transmitter_bias_current or "N/A")
    table.add_row("Optical Module Temperature", info.optical_temperature_of_optical_mode or "N/A")
    console.print(table)


def show_wan_info_view(info: WanConnectionInfo) -> None:
    table = Table(title="WAN Connection Information", box=box.ROUNDED, show_header=False)
    table.add_column("Parameter", style="bold green", width=25)
    table.add_column("Value", style="bright_white")
    ipv4 = f"[bold bright_green]{info.ip_v4_address}[/]" if info.ip_v4_address else "N/A"
    table.add_row("Status", info.status or "N/A")
    table.add_row("Connection Type", info.connection_type or "N/A")
    table.add_row("MAC Address", info.mac_address or "N/A")
    table.add_row("NAT", info.nat or "N/A")
    table.add_row("Disconnect Reason", info.disconnect_reason or "N/A")
    table.add_row("", "")
    table.add_row("[bold]IPv4 Details[/bold]", "")
    table.add_row("  IP Address", ipv4)
    table.add_row("  Subnet Mask", info.subnet_mask or "N/A")
    table.add_row("  Default Gateway", info.gateway or "N/A")
    table.add_row("  DNS Servers", ", ".join(info.dns_v4.servers) or "N/A")
    table.add_row("", "")
    table.add_row("[bold]IPv6 Details[/bold]", "")
    table.add_row("  Link-Local Address (LLA)", info.ip_v6_lla or "N/A")
    table.add_row("  Global Address (GUA)", info.ip_v6_gua or "N/A")
    table.add_row("  DNS Servers", ", ".join(info.dns_v6.servers) or "N/A")
    console.print(table)


def show_connected_devices_view(devices: list[ConnectedDevice]) -> None:
    if not devices:
        console.print("[dim]No connected WLAN clients were found.[/dim]")
        return

    table = Table(title="Connected WLAN Clients", box=box.ROUNDED)
    table.add_column("Hostname", style="bright_white", no_wrap=True)
    table.add_column("IP Address", style="cyan")
    table.add_column("MAC Address", style="dim white")
    table.add_column("RSSI", style="bold")
    table.add_column("Tx Rate", style="green")
    table.add_column("Rx Rate", style="green")
    table.add_column("Mode", style="magenta")
    for device in devices:
        rssi_style = (
            "bright_green"
            if device.rssi is not None and device.rssi > -67
            else "yellow"
            if device.rssi is not None and device.rssi > -75
            else "red"
        )
        table.add_row(
            device.hostname or "N/A",
            device.ip_address or "N/A",
            device.mac_address,
            f"[{rssi_style}]{device.rssi} dBm[/]" if device.rssi is not None else "N/A",
            f"{device.tx_rate_mbps:.2f} Mbps" if device.tx_rate_mbps is not None else "N/A",
            f"{device.rx_rate_mbps:.2f} Mbps" if device.rx_rate_mbps is not None else "N/A",
            device.sta_mode or "N/A",
        )
    console.print(table)


def show_settings_view(config: AppConfig) -> None:
    table = Table(title="Current Configuration", box=box.ROUNDED, show_header=False)
    table.add_column("Parameter", style="bold cyan", width=15)
    table.add_column("Value", style="bright_white")
    table.add_row("Router IP", config.ip)
    table.add_row("Username", config.username or "Not configured")
    table.add_row("Password", "*" * len(config.password) if config.password else "Not configured")
    console.print(table)


def show_error_view(message: str) -> None:
    console.print(Panel(message, title="[bold red]Error[/bold red]", border_style="red"))


def show_success_view(message: str) -> None:
    console.print(Panel(message, title="[bold green]Success[/bold green]", border_style="green"))


def show_ip_changer_progress(message: str) -> None:
    console.print(f"[dim cyan]>[/dim cyan] {message}")
