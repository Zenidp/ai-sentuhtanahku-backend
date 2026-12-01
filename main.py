"""Entry point — `uvicorn main:app`.

Kode aplikasi ada di paket `app/`. File ini dipertahankan supaya Start Command
di Render (`uvicorn main:app ...`) dan perintah lama tetap jalan tanpa diubah.
"""

from app.main import app  # noqa: F401
