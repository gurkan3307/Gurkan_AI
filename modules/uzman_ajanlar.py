"""Modul 14: Alanında Uzman Ajanlar Merkezi
Hukuk/Sözleşme, Finans/Muhasebe, E-Ticaret, Enerji/Mevzuat, Yazılım Mimarı seçenekleri.
Mevcut `gurkan_bilgi.py` RAG destekli yanıt entegrasyonu yapar.
"""

import streamlit as st
import json
from pathlib import Path
from datetime import datetime


# === Uzman Ajansı Türleri ===
UZMAN_TIPLERI = {
    "Hukuk & Sözleşme": "hukuk",
    "Finans & Muhasebe": "finans",
    "E-Ticaret": "e_ticaret",
    "Enerji & Mevzuat": "enerji",
    "Yazılım Mimarisi": "yazilim_mimari",
}


# === Bilgi Bankası Bağlantısı (gurkan_bilgi.py üzerinden RAG) ===
def bilgi_bankasi_sor(query: str, kategori: str = None) -> str:
    """RAG destekli yanıt için bilgi bankasını sorgula."""
    # guvenli_merkez.py'den alınan benzer fonksiyon yapısı
    from gurkan_ai_bilgi_yoneticisi import bilgi_sor as _bs
    return _bs(query, kategori=kategori) if _bs else f"RAG yanıt bulunamadı: {query}"


# === Seçilen Uzman için Yanıt ===
def uzman_yanit_uret(uzman_tipi: str, soru: str) -> dict:
    """Seçilen uzman alanına göre RAG + yapay cevap döndür."""
    kategori = UZMAN_TIPLERI.get(uzman_tipi)
    cevap = bilgi_bankasi_sor(soru, kategori=kategori)
    return {
        "uzman_tipi": uzman_tipi,
        "kategori": kategori,
        "soru": soru,
        "cevap": cevap,
        "zaman": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def main():
    st.title("🧠 Uzman Ajanlar Merkezi")
    st.caption("Gerekli alan seçin ve sorunuzu sorun - RAG destekli uzman ajanslar size yanıt verir.")

    # Kategori seçimi
    secilen_tipi = st.selectbox("Uzman Ajansı Türü", list(UZMAN_TIPLI.keys()))
    soru = st.text_area("Sorunuz nedir?", placeholder="Örn: Sattığım faturanın vergi etkilerini nasıl azaltabilirim?")

    if st.button("� Cevap Al") and soru:
        with st.spinner("Uzman ajanı düşünüyor..."):
            result = uzman_yanit_uret(secilen_tipi, soru)
            st.success(f"**{result['uzman_tipi']}** yanıtı:")
            st.markdown(result["cevap"])
            st.caption(f"⏱ Sorgu süresi: {result['zaman']}")

            # JSON dışa aktarma
            if st.button("JSON olarak dışa aktar"):
                st.download_button(
                    "JSON İndir",
                    json.dumps(result, ensure_ascii=False, indent=2),
                    file_name="uzman_cevabi.json",
                )


if __name__ == "__main__":
    main()