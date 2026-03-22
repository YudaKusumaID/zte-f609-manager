# client/exceptions.py

class ZteClientError(Exception):
    """Kelas dasar untuk semua exception yang terkait dengan ZteClient."""
    pass

class DeviceUnreachableError(ZteClientError):
    """Dilemparkan ketika router tidak dapat dijangkau (misalnya, timeout, koneksi ditolak)."""
    def __init__(self, message="Router tidak dapat dijangkau. Periksa alamat IP dan koneksi jaringan."):
        self.message = message
        super().__init__(self.message)

class LoginError(ZteClientError):
    """Dilemparkan ketika proses login gagal (misalnya, username/password salah)."""
    def __init__(self, message="Login gagal. Periksa kembali username dan password Anda."):
        self.message = message
        super().__init__(self.message)

class ScrapingError(ZteClientError):
    """Dilemparkan ketika gagal mem-parsing atau menemukan data yang diharapkan dari halaman HTML."""
    def __init__(self, page_name: str, details: str):
        self.message = f"Gagal mengambil data dari halaman '{page_name}': {details}"
        super().__init__(self.message)