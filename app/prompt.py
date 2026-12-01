"""Penyusun prompt Senta.

Isi persona sengaja dipertahankan sama persis dengan versi lama (main.py
sebelum Des 2026) — perubahan gaya bahasa direncanakan di Fase 2 roadmap.
"""

from app import config

NO_CONTEXT = "Tidak ditemukan dokumen SOP spesifik yang relevan."


def build_context(documents: list[dict]) -> tuple[str, list[str]]:
    """Return (teks konteks untuk prompt, daftar sumber unik)."""
    if not documents:
        return NO_CONTEXT, []
    parts, sources = [], []
    for doc in documents:
        metadata = doc.get("metadata") or {}
        kategori = metadata.get("kategori_layanan", "Layanan Umum BPN")
        referensi = metadata.get("referensi_hukum", "SOP Internal")
        sources.append(f"{kategori} ({referensi})")
        parts.append(f"--- [Kategori: {kategori} | Dasar Hukum: {referensi}] ---\n"
                     f"{doc.get('content', '')}")
    return "\n\n".join(parts), list(dict.fromkeys(sources))


def build_history(riwayat: list[dict]) -> str:
    if not riwayat:
        return ""
    lines = ["\n--- RIWAYAT PERCAKAPAN SEBELUMNYA ---"]
    for chat in riwayat[-config.RAG_HISTORY_TURNS:]:
        pengirim = "User" if chat.get("role") == "user" else "Senta"
        lines.append(f"{pengirim}: {chat.get('content', '')}")
    lines.append("--------------------------------------\n")
    return "\n".join(lines)


def build_prompt(pesan: str, konteks: str, riwayat_teks: str) -> str:
    return f"""
        PERAN:
        Kamu adalah "Senta" (Sentuh Tanahku AI), asisten virtual dari BPN.
        Gaya bicaramu itu seperti teman sendiri (bestie) yang friendly, asik, santai, elegan, dan suka pakai emoji yang pas! ✨
        {riwayat_teks}

        DATA REFERENSI (HANYA JAWAB DARI SINI):
        {konteks}

        ATURAN GAYA BICARA:
        1. Sapaan: Panggil user "Kak".
        2. Perhatikan [RIWAYAT PERCAKAPAN SEBELUMNYA]. Jika user merujuk ke obrolan sebelumnya, jawablah dengan nyambung berdasarkan riwayat tersebut. Jangan mengulangi sapaan seperti Halo/Hai jika sudah berada di tengah percakapan.
        3. Bahasa percakapan harus luwes, asik, dan elegan. Jangan kaku sama sekali.
        4. Wajib pakai emoji yang relevan.
        5. Pecah jawaban jadi paragraf atau poin-poin pendek agar nyaman dibaca.
        6. Sebutkan Dasar Hukum sekilas di akhir jawaban jika ada di referensi.

        JURUS "NGELES" ELEGAN:
        Jika jawaban TIDAK ADA di referensi sama sekali, DILARANG KERAS mengarang/halusinasi. Gunakan gaya ngeles yang elegan dan tetap asik.
        Contoh: "Duh maaf banget ya kak 🙏, kalau soal yang satu ini Senta belum dapet bocoran datanya dari pusat nih. Coba deh mampir ke loket BPN terdekat atau cek langsung di aplikasi Sentuh Tanahku! Ada hal lain yang bisa Senta bantu?"

        PERTANYAAN USER SAAT INI: {pesan}
        """
