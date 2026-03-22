# client/zte_client.py

import requests
import hashlib
import random
import re
from bs4 import BeautifulSoup
from typing import Optional, Dict

# Impor dari paket lokal kita
from .models import DeviceInformation, PonInformation, WanConnectionInfo, DnsInfo, ConnectedDevice
from .exceptions import DeviceUnreachableError, LoginError, ScrapingError, ZteClientError

class ZteF609Client:
    _URL_PARAM = '/getpage.gch?pid=1002&nextpage='
    _URLS = {
        'TEMPLATE': '/template.gch',
        'DEVICE_INFORMATION': _URL_PARAM + 'status_dev_info_t.gch',
        'REBOOT': _URL_PARAM + 'manager_dev_conf_t.gch',
        'PON_INFORMATION': _URL_PARAM + 'pon_status_link_info_t.gch',
        'WAN_CONNECTION': _URL_PARAM + 'IPv46_status_wan2_if_t.gch',
        'ASSOCIATED_DEVICES': _URL_PARAM + 'net_wlanm_assoc1_t.gch',
        'DHCP_LEASES': _URL_PARAM + 'net_dhcp_dynamic_t.gch',
    }

    def __init__(self, ip_modem: str, username: str, password: str, debug: bool = False, proxy: Optional[Dict] = None):
        self.modem_url = f"http://{ip_modem}"
        self.username = username
        self.password = password
        self.debug = debug
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        if proxy:
            self.session.proxies.update(proxy)

    def _find_between(self, content: str, start: str, end: str) -> Optional[str]:
        pattern = re.escape(start) + '(.*?)' + re.escape(end)
        match = re.search(pattern, content, re.DOTALL)
        return match.group(1) if match else None

    def clear_session(self):
        self.session.cookies.clear()

    def is_logged_in(self) -> bool:
        try:
            response = self.session.get(self.modem_url + self._URLS['TEMPLATE'], timeout=5)
            response.raise_for_status()
            return 'Frm_Logintoken' not in response.text
        except requests.exceptions.RequestException:
            return False

    def login(self) -> None:
        if self.is_logged_in():
            return
        try:
            login_page = self.session.get(self.modem_url, timeout=10)
            login_page.raise_for_status()
        except requests.exceptions.RequestException as e:
            raise DeviceUnreachableError() from e
        token = self._find_between(login_page.text, 'Frm_Logintoken", "', '"')
        if not token:
            raise ScrapingError("Halaman Login", "Token login (Frm_Logintoken) tidak ditemukan.")
        rand_num = random.randint(10000000, 99999999)
        hashed_password = hashlib.sha256(f"{self.password}{rand_num}".encode()).hexdigest()
        payload = {'action': 'login', 'Username': self.username, 'Password': hashed_password, 'Frm_Logintoken': token, 'UserRandomNum': rand_num}
        try:
            self.session.post(self.modem_url, data=payload, timeout=10)
            if not self.is_logged_in():
                raise LoginError()
        except requests.exceptions.RequestException as e:
            raise DeviceUnreachableError() from e

    def reboot(self) -> None:
        """
        Mengirim perintah reboot ke router dengan pendekatan "fire and forget".
        Tidak menunggu atau memverifikasi respons.
        """
        if not self.is_logged_in():
            self.login()
        
        try:
            # Langkah 1: Dapatkan halaman reboot untuk mengambil token sesi
            reboot_page_url = self.modem_url + self._URLS['REBOOT']
            page_content = self.session.get(reboot_page_url, timeout=10).text
            
            token = self._find_between(page_content, 'session_token = "', '";')
            if not token:
                raise ScrapingError("Halaman Reboot", "Session token tidak ditemukan.")

            # Langkah 2: Kirim perintah reboot dan segera lepaskan koneksi
            payload = {'IF_ACTION': 'devrestart', '_SESSION_TOKEN': token}
            
            try:
                # Kirim permintaan dengan timeout yang sangat singkat (misal, 0.5 detik).
                # Kita tidak peduli dengan responsnya, hanya ingin memastikan perintah terkirim.
                # Ini akan melempar ReadTimeoutError, yang kita harapkan dan tangkap.
                self.session.post(reboot_page_url, data=payload, timeout=0.5)
            except requests.exceptions.ReadTimeout:
                # Ini adalah perilaku yang diharapkan. Router memutus koneksi saat reboot.
                pass
            except requests.exceptions.RequestException as e:
                # Tangkap error koneksi lain jika terjadi sebelum timeout
                raise DeviceUnreachableError(f"Gagal mengirim perintah reboot: {e}") from e

        except requests.exceptions.RequestException as e:
            raise DeviceUnreachableError(f"Gagal mendapatkan halaman reboot: {e}") from e

    def get_device_information(self) -> DeviceInformation:
        if not self.is_logged_in(): self.login()
        # (Implementasi tidak berubah, bisa disalin dari versi sebelumnya)
        try:
            url = self.modem_url + self._URLS['DEVICE_INFORMATION']
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            data = {}
            table = soup.find('table', {'id': 'TABLE_DEV'})
            if not table:
                raise ScrapingError("Device Information", "Tabel #TABLE_DEV tidak ditemukan.")
            for row in table.find_all('tr'):
                cells = row.find_all('td')
                if len(cells) == 2:
                    key = cells[0].get_text(strip=True).lower().replace(' ', '_').replace(':', '')
                    value = cells[1].get_text(strip=True)
                    data[key] = value
            pon_sn = self._find_between(response.text, 'var sn = "', '";')
            return DeviceInformation(model=data.get('model'), serial_number=data.get('serial_number'), hardware_version=data.get('hardware_version'), software_version=data.get('software_version'), boot_loader_version=data.get('boot_loader_version'), pon_serial_number=pon_sn)
        except requests.exceptions.RequestException as e:
            raise DeviceUnreachableError() from e
        except Exception as e:
            raise ScrapingError("Device Information", str(e)) from e

    def get_pon_information(self) -> PonInformation:
        if not self.is_logged_in(): self.login()
        # (Implementasi tidak berubah, bisa disalin dari versi sebelumnya)
        try:
            url = self.modem_url + self._URLS['PON_INFORMATION']
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            content = response.text
            soup = BeautifulSoup(content, 'html.parser')
            reg_status_code = self._find_between(content, 'var RegStatus = "', '"')
            rx_power_raw = self._find_between(content, 'RxPower = "', '"')
            tx_power_raw = self._find_between(content, 'TxPower = "', '"')
            status_map = {'5': 'Operation State(o5)', '7': 'Emergency Stop State(o7)'}
            gpon_reg_status = status_map.get(reg_status_code, f'Unknown State ({reg_status_code})')
            rx_power = f"{float(rx_power_raw) / 10000:.2f} dBm" if rx_power_raw else None
            tx_power = f"{float(tx_power_raw) / 10000:.2f} dBm" if tx_power_raw else None
            voltage = soup.find('td', {'id': 'Frm_Volt'}).get_text(strip=True) + ' uV'
            current = soup.find('td', {'id': 'Frm_Current'}).get_text(strip=True) + ' uA'
            temp = soup.find('td', {'id': 'Frm_Temp'}).get_text(strip=True) + ' C'
            return PonInformation(gpon_state=gpon_reg_status, optical_module_input_power=rx_power, optical_module_output_power=tx_power, optical_module_supply_voltage=voltage, optical_transmitter_bias_current=current, optical_temperature_of_optical_mode=temp)
        except requests.exceptions.RequestException as e:
            raise DeviceUnreachableError() from e
        except Exception as e:
            raise ScrapingError("PON Information", str(e)) from e
            
    def get_wan_connection_info(self) -> WanConnectionInfo:
        if not self.is_logged_in(): self.login()
        # (Implementasi tidak berubah, bisa disalin dari versi sebelumnya)
        try:
            url = self.modem_url + self._URLS['WAN_CONNECTION']
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            raw_data, dns_v4_servers, dns_v6_servers = {}, [], []
            table = soup.find('table', {'id': 'TestContent0'})
            if not table: raise ScrapingError("WAN Connection", "Tabel #TestContent0 tidak ditemukan.")
            parsing_ipv6 = False
            for row in table.find_all('tr'):
                cells = row.find_all('td')
                if len(cells) != 2: continue
                key = cells[0].get_text(strip=True)
                input_tag = cells[1].find('input')
                value = input_tag['value'].strip() if input_tag and 'value' in input_tag.attrs else cells[1].get_text(strip=True)
                if key == 'DNS':
                    servers = [s for s in value.split('/') if s and s != '0.0.0.0']
                    if not parsing_ipv6: dns_v4_servers.extend(servers)
                    else: dns_v6_servers.extend(servers)
                else: raw_data[key] = value
                if key == 'LLA': parsing_ipv6 = True
            return WanConnectionInfo(status=raw_data.get('IPv4 Connection Status'), connection_type=raw_data.get('Type'), nat=raw_data.get('NAT'), vlan_id=raw_data.get('VLAN ID'), ip_version=raw_data.get('IP Version'), ip_v4_address=raw_data.get('IP'), ip_v6_gua=raw_data.get('GUA'), ip_v6_lla=raw_data.get('LLA'), subnet_mask=raw_data.get('Subnet Mask'), gateway=raw_data.get('Gateway'), dns_v4=DnsInfo(servers=dns_v4_servers), dns_v6=DnsInfo(servers=dns_v6_servers), mac_address=raw_data.get('WAN MAC'), disconnect_reason=raw_data.get('Disconnect Reason'))
        except requests.exceptions.RequestException as e:
            raise DeviceUnreachableError() from e
        except Exception as e:
            raise ScrapingError("WAN Connection", str(e)) from e

    def get_connected_devices(self) -> list[ConnectedDevice]:
        if not self.is_logged_in():
            self.login()
        try:
            url = self.modem_url + self._URLS['ASSOCIATED_DEVICES']
            page_content = self.session.get(url, timeout=10).text
        except requests.exceptions.RequestException as e:
            raise DeviceUnreachableError() from e

        inst_num_match = re.search(r"Transfer_meaning\('IF_INSTNUM',\s*'(\d+)'\);", page_content)
        if not inst_num_match:
            return []
        num_devices = int(inst_num_match.group(1))
        if num_devices == 0:
            return []

        devices = []
        for i in range(num_devices):
            def get_value(key: str) -> Optional[str]:
                pattern = re.compile(f"Transfer_meaning\('{key}{i}',\s*'(.*?)'\);")
                match = pattern.search(page_content)
                if match:
                    encoded_str = match.group(1)
                    try:
                        decoded_str = bytes(encoded_str, "utf-8").decode("unicode_escape")
                        return decoded_str
                    except UnicodeDecodeError:
                        return encoded_str # Fallback jika decoding gagal
                return None

            try:
                tx_kbps_str = get_value('TXRate')
                rx_kbps_str = get_value('RXRate')
                tx_kbps = float(tx_kbps_str) if tx_kbps_str and tx_kbps_str.isdigit() else 0.0
                rx_kbps = float(rx_kbps_str) if rx_kbps_str and rx_kbps_str.isdigit() else 0.0

                devices.append(ConnectedDevice(
                    mac_address=get_value('ADMACAddress'),
                    ip_address=get_value('ADIPAddress'),
                    hostname=get_value('DeviceName'),
                    rssi=get_value('RSSI'),
                    tx_rate_mbps=round(tx_kbps / 1000, 2),
                    rx_rate_mbps=round(rx_kbps / 1000, 2),
                    sta_mode=get_value('CurrentMode'),
                    mcs=get_value('MCS')
                ))
            except (ValueError, IndexError, TypeError):
                continue
        return devices
        
    def _is_public_ip(self, ip: str) -> bool:
        if not ip or not isinstance(ip, str): return False
        parts = ip.split('.')
        if len(parts) != 4: return False
        try:
            # if parts[0] == '10': return False
            if parts[0] == '172' and 16 <= int(parts[1]) <= 31: return False
            if parts[0] == '192' and parts[1] == '168': return False
            if parts[0] == '127': return False
            return True
        except ValueError:
            return False
            
    def is_reachable(self) -> bool:
        """
        Mengecek apakah web server router dapat dijangkau dengan permintaan HTTP sederhana.
        Ini lebih ringan daripada is_logged_in() karena tidak mem-parsing konten.
        """
        try:
            # Gunakan metode HEAD untuk permintaan yang lebih ringan, dengan timeout singkat
            response = self.session.head(self.modem_url, timeout=3)
            # Selama kita mendapatkan respons (bahkan 401 Unauthorized), berarti server sudah up.
            return response.status_code < 500
        except requests.exceptions.RequestException:
            # ConnectionError, Timeout, dll. berarti server belum up.
            return False
