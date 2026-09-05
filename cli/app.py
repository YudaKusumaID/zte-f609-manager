from rich.console import Console
from rich.prompt import Confirm, Prompt

from client.exceptions import ZteClientError
from client.zte_client import ZteF609Client
from core import config, ip_changer

from . import views


class ZteCLI:
    """Coordinate user input, router operations, and terminal rendering."""

    def __init__(self) -> None:
        self.console = Console()
        self.config = config.load_config()
        self.client: ZteF609Client | None = None

    def _initialize_client(self) -> bool:
        if self.client and self.client.is_logged_in():
            return True
        if not self.config.username or not self.config.password:
            views.show_error_view("Router credentials are not configured. Open Settings first.")
            return False

        self.client = ZteF609Client(self.config.ip, self.config.username, self.config.password)
        try:
            with self.console.status("[cyan]Connecting to the router and authenticating..."):
                self.client.login()
            views.show_success_view("Connected and authenticated.")
            return True
        except ZteClientError as error:
            views.show_error_view(str(error))
            self.client = None
            return False

    def run(self) -> None:
        """Run the main interactive menu loop."""
        while True:
            views.show_header()
            views.show_main_menu()
            choice = Prompt.ask(
                "\n[bold]Select an option[/bold]",
                choices=["0", "1", "2", "3", "4", "5", "6", "7"],
                default="0",
            )
            if choice == "0":
                self.console.print("\n[bold bright_blue]Goodbye.[/bold bright_blue]")
                return

            if choice in {"1", "2", "3", "4", "5", "6"} and not self._initialize_client():
                self._wait_for_enter()
                continue

            action = getattr(self, f"_action_{choice}", None)
            if action:
                action()
            self._wait_for_enter()

    def _action_1(self) -> None:
        try:
            with self.console.status("[cyan]Loading device information..."):
                info = self.client.get_device_information()
            views.show_device_info_view(info)
        except ZteClientError as error:
            views.show_error_view(str(error))

    def _action_2(self) -> None:
        try:
            with self.console.status("[cyan]Loading PON information..."):
                info = self.client.get_pon_information()
            views.show_pon_info_view(info)
        except ZteClientError as error:
            views.show_error_view(str(error))

    def _action_3(self) -> None:
        try:
            with self.console.status("[cyan]Loading WAN information..."):
                info = self.client.get_wan_connection_info()
            views.show_wan_info_view(info)
        except ZteClientError as error:
            views.show_error_view(str(error))

    def _action_4(self) -> None:
        try:
            with self.console.status("[cyan]Loading connected WLAN clients..."):
                devices = self.client.get_connected_devices()
            views.show_connected_devices_view(devices)
        except ZteClientError as error:
            views.show_error_view(str(error))

    def _action_5(self) -> None:
        if not Confirm.ask("[yellow]Reboot the router?"):
            return
        try:
            with self.console.status("[red]Submitting the reboot request..."):
                self.client.reboot()
            views.show_success_view(
                "Reboot request submitted. The router may disconnect without confirming it."
            )
        except ZteClientError as error:
            views.show_error_view(str(error))

    def _action_6(self) -> None:
        self._run_ip_changer_workflow()

    def _action_7(self) -> None:
        views.show_settings_view(self.config)
        if not Confirm.ask("\n[yellow]Change these settings?"):
            return

        self.config.ip = Prompt.ask("[bold]Router IP[/bold]", default=self.config.ip)
        self.config.username = Prompt.ask("[bold]Username[/bold]", default=self.config.username)
        self.config.password = Prompt.ask(
            "[bold]Password[/bold]", password=True, default=self.config.password
        )
        config.save_config(self.config)
        self.client = None
        views.show_success_view("Configuration saved for the next connection.")

    def _run_ip_changer_workflow(self) -> None:
        try:
            current_ip = self.client.get_wan_connection_info().ip_v4_address
            self.console.print(
                f"[bold green]Current WAN IPv4: {current_ip or 'not assigned'}[/bold green]\n"
            )
        except ZteClientError as error:
            views.show_error_view(f"Could not read the current WAN IPv4: {error}")
            return

        mode = Prompt.ask("Rule mode", choices=["whitelist", "blacklist"], default="whitelist")
        raw_octets = Prompt.ask(
            f"First IPv4 octets for the {mode} (comma-separated, for example: 36,110)"
        )
        try:
            first_octets = ip_changer.normalize_first_octets(raw_octets.split(","))
        except ValueError as error:
            views.show_error_view(str(error))
            return

        if not Confirm.ask(
            f"\n[bold red]Start the IP changer in {mode} mode for {sorted(first_octets)}?[/bold red]"
        ):
            self.console.print("[dim]Cancelled.[/dim]")
            return

        new_ip = ip_changer.change_public_ip(
            client=self.client,
            mode=mode,
            first_octets=first_octets,
            progress_callback=views.show_ip_changer_progress,
        )
        self.console.print()
        if new_ip:
            views.show_success_view(f"Accepted public IPv4: {new_ip}")
        else:
            views.show_error_view("No acceptable public IPv4 was found.")

    def _wait_for_enter(self) -> None:
        self.console.print()
        Prompt.ask("[dim]Press Enter to return to the main menu[/dim]")
