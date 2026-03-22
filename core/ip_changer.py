# core/ip_changer.py

import time
import logging
from typing import List, Callable, Optional

from client.zte_client import ZteF609Client
from client.exceptions import ZteClientError, DeviceUnreachableError

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str], None]

def _default_progress_callback(message: str):
    logger.info(message)

def _wait_for_router_online(client: ZteF609Client, progress_callback: ProgressCallback, timeout: int = 120) -> bool:
    """Fase 1: Menunggu hingga web server router merespon."""
    progress_callback("   - Menunggu router untuk kembali online...")
    start_time = time.time()
    while time.time() - start_time < timeout:
        if client.is_reachable():
            progress_callback("   - ✅ Router sudah online!")
            return True
        time.sleep(3)
    return False

def _poll_for_valid_ip(client: ZteF609Client, progress_callback: ProgressCallback, timeout: int = 180) -> Optional[str]:
    """Fase 2: Setelah router online, menunggu IP publik yang valid dari ISP."""
    progress_callback("   - Mencoba login dan menunggu IP valid dari ISP...")
    start_time = time.time()
    last_ip_seen = "belum ada"
    
    while time.time() - start_time < timeout:
        try:
            client.login()
            wan_info = client.get_wan_connection_info()
            current_ip = wan_info.ip_v4_address if wan_info else None
            
            if current_ip != last_ip_seen:
                progress_callback(f"   - ⏳ Status IP saat ini dari ISP: {current_ip or 'belum ada'}")
                last_ip_seen = current_ip

            if current_ip and current_ip != '0.0.0.0' and client._is_public_ip(current_ip):
                return current_ip
            
            time.sleep(5)
        except ZteClientError:
            time.sleep(5)
            
    progress_callback("   - ⚠️ Gagal mendapatkan IP dari ISP dalam batas waktu.")
    return None

def change_public_ip(
    client: ZteF609Client,
    mode: str,
    prefixes: List[str],
    max_attempts: int,
    progress_callback: ProgressCallback = _default_progress_callback
) -> Optional[str]:
    """
    Mengelola alur kerja lengkap untuk mengubah alamat IP publik dengan alur yang lebih robust.
    """
    for attempt in range(1, max_attempts + 1):
        progress_callback(f"🔄 Memulai Percobaan #{attempt}/{max_attempts}")
        try:
            # Langkah 1: Reboot
            progress_callback("   - Mengirim perintah reboot...")
            client.reboot()
            client.clear_session()
            progress_callback("   - Perintah reboot berhasil. Jeda singkat sebelum memulai polling...")
            time.sleep(15)

            # Langkah 2: Tunggu hingga router kembali online
            if not _wait_for_router_online(client, progress_callback):
                progress_callback("   - ⚠️ Timeout! Router tidak kembali online. Melanjutkan ke percobaan berikutnya.")
                continue

            # Langkah 3: Setelah online, tunggu IP yang valid
            new_ip = _poll_for_valid_ip(client, progress_callback)

            if not new_ip:
                progress_callback("   - ⚠️ Timeout! Tidak mendapatkan IP valid dari ISP. Melanjutkan ke percobaan berikutnya.")
                continue

            progress_callback(f"   - ✅ IP Publik Baru Diterima: {new_ip}")

            # Langkah 4: Validasi IP
            if _is_ip_valid(new_ip, mode, prefixes):
                progress_callback(f"   - 🎉 BERHASIL! IP {new_ip} sesuai dengan kriteria.")
                return new_ip
            else:
                reason = f"prefix '{new_ip.split('.')[0]}' tidak ada dalam whitelist" if mode == "whitelist" else "ada dalam blacklist"
                progress_callback(f"   - ⚠️ IP {new_ip} tidak memenuhi kriteria ({reason}).")

        except ZteClientError as e:
            progress_callback(f"   - ❌ Terjadi error pada klien: {e}. Melanjutkan ke percobaan berikutnya.")
            client.clear_session()
            time.sleep(5)

    progress_callback(f"❌ Gagal mendapatkan IP yang sesuai setelah {max_attempts} percobaan.")
    return None

def _is_ip_valid(ip: str, mode: str, prefixes: List[str]) -> bool:
    if not ip: return False
    ip_prefix = ip.split('.')[0]
    if mode == "whitelist":
        return ip_prefix in prefixes
    elif mode == "blacklist":
        return ip_prefix not in prefixes
    return False