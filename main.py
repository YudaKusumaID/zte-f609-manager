# main.py

import sys
from cli.app import ZteCLI

def main():
    """Titik masuk utama aplikasi."""
    try:
        app = ZteCLI()
        app.run()
    except KeyboardInterrupt:
        print("\n\nProgram dihentikan oleh pengguna. Sampai jumpa!")
        sys.exit(0)
    except Exception as e:
        # Menangkap error tak terduga yang mungkin luput
        print(f"\n[ERROR FATAL]: Terjadi kesalahan tak terduga: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()