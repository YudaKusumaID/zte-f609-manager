# cli/views.py

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.align import Align
from rich import box
from typing import List

# Impor model dan config kita
from client.models import DeviceInformation, PonInformation, WanConnectionInfo, ConnectedDevice
from core.config import AppConfig

# Inisialisasi konsol Rich untuk digunakan di semua view
console = Console()

def show_header():
    """Menampilkan header aplikasi."""
    console.clear()
    header_text = Text("ZTE F609 Router Manager", style="bold bright_blue")
    header_panel = Panel(Align.center(header_text), box=box.DOUBLE_EDGE, style="bright_blue")
    console.print(header_panel)
    console.print()

def show_main_menu():
    """Menampilkan menu utama."""
    menu_table = Table(show_header=False, box=box.ROUNDED, style="cyan")
    menu_table.add_column("No", style="bold yellow", width=4)
    menu_table.add_column("Menu", style="bright_white")
    menu_table.add_column("Deskripsi", style="dim white")
    
    menu_items = [
        ("1", "Device Information", "Lihat informasi dasar perangkat"),
        ("2", "PON Information", "Lihat status koneksi optik (redaman)"),
        ("3", "WAN Connection", "Lihat informasi IP Publik dan koneksi"),
        ("4", "Connected Devices", "Lihat daftar perangkat terhubung ke WLAN"),
        ("5", "Reboot Router", "Mulai ulang router"),
        ("6", "Public IP Changer", "Ganti IP publik dengan kriteria"),
        ("7", "Settings", "Ubah konfigurasi IP, username, password"),
        ("0", "Exit", "Keluar dari aplikasi")
    ]

    for item in menu_items:
        menu_table.add_row(*item)
    
    console.print(Panel(menu_table, title="[bold bright_green]📋 Main Menu[/bold bright_green]", border_style="green"))

def show_device_info_view(info: DeviceInformation):
    """Menampilkan data DeviceInformation dalam tabel."""
    table = Table(title="[bold yellow]📱 Device Information[/bold yellow]", box=box.ROUNDED, show_header=False)
    table.add_column("Parameter", style="bold cyan", width=25)
    table.add_column("Value", style="bright_white")
    
    table.add_row("Model", info.model or "N/A")
    table.add_row("Serial Number", info.serial_number or "N/A")
    table.add_row("Hardware Version", info.hardware_version or "N/A")
    table.add_row("Software Version", info.software_version or "N/A")
    table.add_row("Boot Loader Version", info.boot_loader_version or "N/A")
    table.add_row("PON Serial Number", info.pon_serial_number or "N/A")
    
    console.print(table)

def show_pon_info_view(info: PonInformation):
    """Menampilkan data PonInformation dalam tabel."""
    table = Table(title="[bold yellow]🌐 PON Information[/bold yellow]", box=box.ROUNDED, show_header=False)
    table.add_column("Parameter", style="bold magenta", width=35)
    table.add_column("Value", style="bright_white")

    table.add_row("GPON State", info.gpon_state or "N/A")
    table.add_row("Optical Module Input Power (Rx)", info.optical_module_input_power or "N/A")
    table.add_row("Optical Module Output Power (Tx)", info.optical_module_output_power or "N/A")
    table.add_row("Module Supply Voltage", info.optical_module_supply_voltage or "N/A")
    table.add_row("Transmitter Bias Current", info.optical_transmitter_bias_current or "N/A")
    table.add_row("Optical Module Temperature", info.optical_temperature_of_optical_mode or "N/A")
    
    console.print(table)

def show_wan_info_view(info: WanConnectionInfo):
    """Menampilkan data WanConnectionInfo dalam tabel."""
    table = Table(title="[bold yellow]🌍 WAN Connection Information[/bold yellow]", box=box.ROUNDED, show_header=False)
    table.add_column("Parameter", style="bold green", width=25)
    table.add_column("Value", style="bright_white")
    
    ip_address_v4 = f"[bold bright_green]{info.ip_v4_address}[/bold bright_green]" if info.ip_v4_address else "N/A"

    table.add_row("Status", info.status or "N/A")
    table.add_row("Connection Type", info.connection_type or "N/A")
    table.add_row("MAC Address", info.mac_address or "N/A")
    table.add_row("NAT", info.nat or "N/A")
    table.add_row("Disconnect Reason", info.disconnect_reason or "N/A")
    table.add_row("", "") # Separator

    table.add_row("[bold]IPv4 Details[/bold]", "")
    table.add_row("  IP Address", ip_address_v4)
    table.add_row("  Subnet Mask", info.subnet_mask or "N/A")
    table.add_row("  Default Gateway", info.gateway or "N/A")
    table.add_row("  DNS Servers (IPv4)", ", ".join(info.dns_v4.servers) if info.dns_v4.servers else "N/A")
    table.add_row("", "") # Separator

    table.add_row("[bold]IPv6 Details[/bold]", "")
    table.add_row("  Link-Local Address (LLA)", info.ip_v6_lla or "N/A")
    table.add_row("  Global Address (GUA)", info.ip_v6_gua or "N/A")
    table.add_row("  DNS Servers (IPv6)", ", ".join(info.dns_v6.servers) if info.dns_v6.servers else "N/A")

    console.print(table)

# SATU-SATUNYA VERSI YANG BENAR DARI FUNGSI INI
def show_connected_devices_view(devices: list[ConnectedDevice]):
    """Menampilkan daftar perangkat terhubung dalam tabel yang rapi."""
    table = Table(title="[bold yellow]📡 Perangkat Terhubung (WLAN)[/bold yellow]", box=box.ROUNDED)
    table.add_column("Hostname", style="bright_white", no_wrap=True)
    table.add_column("IP Address", style="cyan")
    table.add_column("MAC Address", style="dim white")
    table.add_column("RSSI", style="bold")
    table.add_column("Tx Rate", style="green")
    table.add_column("Rx Rate", style="green")
    table.add_column("Mode", style="magenta")

    if not devices:
        console.print("[dim]Tidak ada perangkat yang terhubung ditemukan.[/dim]")
        return

    for dev in devices:
        rssi_val = int(dev.rssi) if dev.rssi and dev.rssi.lstrip('-').isdigit() else -100
        if rssi_val > -67: rssi_style = "bright_green"
        elif rssi_val > -75: rssi_style = "yellow"
        else: rssi_style = "red"

        table.add_row(
            dev.hostname or "[dim]N/A[/dim]",
            dev.ip_address or "N/A",
            dev.mac_address or "N/A",
            f"[{rssi_style}]{dev.rssi} dBm[/]" if dev.rssi else "N/A",
            f"{dev.tx_rate_mbps:.2f} Mbps" if dev.tx_rate_mbps is not None else "N/A",
            f"{dev.rx_rate_mbps:.2f} Mbps" if dev.rx_rate_mbps is not None else "N/A",
            dev.sta_mode or "N/A"
        )
    console.print(table)

def show_settings_view(config: AppConfig):
    """Menampilkan konfigurasi saat ini."""
    table = Table(title="[bold]Konfigurasi Saat Ini[/bold]", box=box.ROUNDED, show_header=False, border_style="blue")
    table.add_column("Parameter", style="bold cyan", width=15)
    table.add_column("Value", style="bright_white")
    
    table.add_row("IP Router", config.ip)
    table.add_row("Username", config.username)
    table.add_row("Password", "*" * len(config.password))
    
    console.print(table)
    
def show_error_view(message: str):
    """Menampilkan panel error yang konsisten."""
    console.print(Panel(f"❌ {message}", title="[bold red]Error[/bold red]", border_style="red"))

def show_success_view(message: str):
    """Menampilkan panel sukses yang konsisten."""
    console.print(Panel(f"✅ {message}", title="[bold green]Success[/bold green]", border_style="green"))

def show_ip_changer_progress(message: str):
    """Callback untuk menampilkan progres dari IP Changer."""
    console.print(f"[dim cyan]>[/dim cyan] {message}")