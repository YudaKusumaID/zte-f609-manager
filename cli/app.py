# cli/app.py

from rich.console import Console
from rich.prompt import Prompt, Confirm

# Impor komponen-komponen dari modul lain
from client.zte_client import ZteF609Client
from client.exceptions import ZteClientError
from core import config, ip_changer
from . import views

class ZteCLI:
    """
    Kelas orkestrator untuk antarmuka baris perintah.
    Mengelola state aplikasi, input pengguna, dan memanggil logika backend.
    """
    def __init__(self):
        self.console = Console()
        self.config = config.load_config()
        self.client: ZteF609Client | None = None

    def _initialize_client(self) -> bool:
        """
        Menginisialisasi atau memastikan klien sudah terhubung dan login.
        Mengembalikan True jika berhasil, False jika gagal.
        """
        if self.client and self.client.is_logged_in():
            return True
        
        self.client = ZteF609Client(self.config.ip, self.config.username, self.config.password)
        
        try:
            with self.console.status("[cyan]Menghubungi router dan melakukan login...", spinner="dots"):
                self.client.login()
            views.show_success_view("Berhasil terhubung dan login ke router.")
            return True
        except ZteClientError as e:
            views.show_error_view(str(e))
            self.client = None # Reset klien jika login gagal
            return False

    def run(self):
        """Menjalankan loop utama aplikasi CLI."""
        while True:
            views.show_header()
            views.show_main_menu()
            # choice = Prompt.ask("\n[bold]Pilih menu[/bold]", choices=["0", "1", "2", "3", "4", "5", "6"], default="0")
            choice = Prompt.ask("\n[bold]Pilih menu[/bold]", choices=["0", "1", "2", "3", "4", "5", "6", "7"], default="0")
            
            if choice == "0":
                self.console.print("\n[bold bright_blue]👋 Terima kasih telah menggunakan aplikasi ini![/bold bright_blue]")
                break
            
            if choice in ["1", "2", "3", "4", "5", "6"]:
                if not self._initialize_client():
                    self._wait_for_enter()
                    continue

            # Routing ke metode yang sesuai
            action = getattr(self, f"_action_{choice}", None)
            if action:
                action()
            
            if choice != "0":
                self._wait_for_enter()

    def _action_1(self): # Device Information
        try:
            with self.console.status("[cyan]Mengambil informasi perangkat...", spinner="dots"):
                info = self.client.get_device_information()
            views.show_device_info_view(info)
        except ZteClientError as e:
            views.show_error_view(str(e))

    def _action_2(self): # PON Information
        try:
            with self.console.status("[cyan]Mengambil informasi PON...", spinner="dots"):
                info = self.client.get_pon_information()
            views.show_pon_info_view(info)
        except ZteClientError as e:
            views.show_error_view(str(e))
            
    def _action_3(self): # WAN Connection
        try:
            with self.console.status("[cyan]Mengambil informasi WAN...", spinner="dots"):
                info = self.client.get_wan_connection_info()
            views.show_wan_info_view(info)
        except ZteClientError as e:
            views.show_error_view(str(e))

    def _action_4(self): # Connected Devices (BARU)
        try:
            with self.console.status("[cyan]Mengambil daftar perangkat terhubung...", spinner="dots"):
                devices = self.client.get_connected_devices()
            views.show_connected_devices_view(devices)
        except ZteClientError as e:
            views.show_error_view(str(e))


    def _action_5(self): # Reboot Router
        if Confirm.ask("[yellow]Apakah Anda yakin ingin me-restart router?"):
            try:
                with self.console.status("[red]Mengirim perintah reboot...", spinner="dots"):
                    self.client.reboot()
                views.show_success_view("Perintah reboot berhasil dikirim. Router akan restart.")
            except ZteClientError as e:
                views.show_error_view(str(e))

    def _action_6(self): # Public IP Changer
        self._run_ip_changer_workflow()

    def _action_7(self): # Settings
        views.show_settings_view(self.config)
        if Confirm.ask("\n[yellow]Apakah Anda ingin mengubah konfigurasi?"):
            new_ip = Prompt.ask("[bold]IP Router[/bold]", default=self.config.ip)
            new_user = Prompt.ask("[bold]Username[/bold]", default=self.config.username)
            new_pass = Prompt.ask("[bold]Password[/bold]", password=True, default=self.config.password)
            
            self.config.ip = new_ip
            self.config.username = new_user
            self.config.password = new_pass
            
            config.save_config(self.config)
            self.client = None # Reset client agar menggunakan config baru
            views.show_success_view("Konfigurasi berhasil disimpan. Akan digunakan pada koneksi berikutnya.")

    def _run_ip_changer_workflow(self):
        """Mengelola UI untuk fitur IP Changer."""
        # Tampilkan IP saat ini
        try:
            current_wan_info = self.client.get_wan_connection_info()
            current_ip = current_wan_info.ip_v4_address
            self.console.print(f"[bold green]📍 IP Publik Saat Ini: {current_ip or 'Tidak Diketahui'}[/bold green]\n")
        except ZteClientError as e:
            views.show_error_view(f"Tidak dapat mengambil IP saat ini: {e}")
            return
            
        # Dapatkan input dari pengguna
        mode_choice = Prompt.ask("Pilih Mode", choices=["whitelist", "blacklist"], default="whitelist")
        prefixes_str = Prompt.ask(f"Masukkan prefix IP yang akan di-'{mode_choice}' (pisahkan dengan koma, cth: 36,110)")
        prefixes = [p.strip() for p in prefixes_str.split(',') if p.strip()]

        if not prefixes:
            views.show_error_view("Tidak ada prefix yang dimasukkan. Proses dibatalkan.")
            return

        if not Confirm.ask(f"\n[bold red]Mulai proses IP Changer dengan mode '{mode_choice}' dan prefix {prefixes}?[/bold red]"):
            self.console.print("[dim]Proses dibatalkan.[/dim]")
            return

        # Panggil logika inti dari core, berikan callback view kita
        new_ip = ip_changer.change_public_ip(
            client=self.client,
            mode=mode_choice,
            prefixes=prefixes,
            max_attempts=20,
            progress_callback=views.show_ip_changer_progress # <-- Injeksi callback
        )

        # Tampilkan hasil akhir
        self.console.print()
        if new_ip:
            views.show_success_view(f"IP publik berhasil diubah ke: {new_ip}")
        else:
            views.show_error_view("Gagal mendapatkan IP yang sesuai setelah semua percobaan.")

    def _wait_for_enter(self):
        """Jeda dan tunggu pengguna menekan Enter."""
        self.console.print()
        Prompt.ask("[dim]Tekan Enter untuk kembali ke menu utama...")