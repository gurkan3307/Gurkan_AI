"""Modul 15: Sektörel Chatbot Stüdyö
Sektör seçimi [Klinik, E-Ticaret, Emlak, Kurumsal B2B], işletme bilgi/fiyat metni girişi,
canlı `st.chat_message` sohbet testi ve sistem promptu/JSON dışa aktarma.
"""

import streamlit as st
import json
from pathlib import Path
from datetime import datetime


# === Sektör Seçenekleri ===
SEKTORLER = {
    "Klinik": "klinik",
    "E-Ticaret": "e_ticaret",
    "Emlak": "emlak",
    "Kurumsal B2B": "kurumsal_b2b",
}


# === Sohbet Geçmişi (lokal JSON) ===
SOVET_FILE = Path("gurkan_ai_chat_history.json")


def sohbeti_yukle() -> list:
    """Lokal sohbet geçmişini JSON dosyasından yükle."""
    if SOVET_FILE.exists():
        try:
            with open(SOVET_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []
    return []


def sohbeti_kaydet(yonetici_adi: str, mesaj: str):
    """Sohbet geçmişine yeni mesaj ekle."""
    sohbetler = sohbeti_yukle()
    girdi = {
        "zaman": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "yonetici": yonetici_adi,
        "mesaj": mesaj,
    }
    sohbetler.append(girdi)
    with open(SOVET_FILE, "w", encoding="utf-8") as f:
        json.dump(sohbetler, f, ensure_ascii=False, indent=2)


# === Sektörel Sistem Promptu ===
def sektoral_prompt_olustur(sekctor: str, firma_bilgisi: str = "") -> str:
    """Seçilen sektöre göre özelleştirilmiş sistem promptu oluştur."""
    temel = """
    Sen GURKAN AI'asın, sektörel uzman chatbot. Kullanıcının sektörüne göre
    professionel, doğru ve işe yarar bilgiler ver. Türkçe yanıt ver.
    """
    sektör_kip = {
        "klinik": "Sağlık çalışanları, doktorlar ve Hasta için hasta dokuzluğunda olmadan",
        "e_ticaret": "Online satış, ürünlistedeki fiyat optimizasyonu ve müşteri deneyimi",
        "emlak": "Emlak arbitrajı, konut/commercial işlem ve mülkiyet süreçleri",
        "kurumsal_b2b": "B2B ilişkileri, teklif yazma ve kurumsal karar mekanizmaları",
    }
    kip = sektör_kip.get(sekctor, "")
    return f"{temel}\nSektör Kip: {kip}\nFirma bilgi: {firma_bilgisi}" if firma_bilgisi else f"{temel}\nSektör Kip: {kip}"


# === Ana Uygulama ===
def main():
    st.title("💬 Sektörel Chatbot Stüdyo")
    st.caption("Sektörü seçin, şirket bilgisini girin ve canlı sohbet başlatın.")

    # Sektör seçimi
    secilen_sektor = st.selectbox("Sektör", list(SEKTORLER.keys()))
    firma_bilgisi = st.text_input("Şirket/Bilgi (Opsiyonel)", placeholder="Örn: ACME Holding")

    # Sistemin promptu göster
    with st.exp("Sistem Promptu Görüntüle"):
        prompt = sektoral_prompt_olustur(secinen_sektor, firma_bilgisi)
        st.code(prompt, language="markdown")

    # Sohbet alanını canlı olarak göster
    st.subheader("Sohbet Historiaları")
    sohbetler = sohbeti_yukle()
    if sohbetler:
        for entry in sohbetler[-10:]:  # Son 10 mesajı göster
            with st.chat_message("user"):
                st.markdown(f"*{entry['yonetici']}*")
            with st.chat_message("assistant"):
                st.markdown(entry["mesaj"])
    else:
        st.info("Henüz sohbet geçmişi yok.")

    # Kullanıcı mesajı girişi
    kullanici_mesaji = st.chat_input("Mesajınızı yazın...")
    if kullanici_mesaji:
        # Kullanıcı mesajını göster
        with st.chat_message("user"):
            st.markdown(kullanici_mesaji)
        sohbeti_kaydet("Kullanıcı", kullanici_mesaji)

        # Sektörel asistan yanıtı (RAG entegrasyonu için placeholder)
        prompt = sektoral_prompt_olustur(secinen_sektor, firma_bilgisi)
        assistant_yaniti = f"""
🤖 **Sektörel Asistan ( {secinen_sektor} )**
Sistem Promptu Uygulanıyor: {prompt[:80]}...
---
Bu bir placeholder yanıttır. Gerçek uygulamada buraya RAG/ai client çağrılır.
        """
        with st.chat_message("assistant"):
            st.markdown(assistant_yaniti)
        sohbeti_kaydet("Asistan", assistant_yaniti)

        # JSON dışa aktarma
        if st.checkbox("Sohbet JSON'ı dışa aktar"):
            json_str = json.dumps(sohbetler, ensure_ascii=False, indent=2)
            st.download_button(
                "JSON İndir",
                json_str,
                file_name=f"sohbet_{secinen_sektor}.json",
            )


if __name__ == "__main__":
    main()