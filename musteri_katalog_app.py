"""
MÜŞTERİ UYGULAMASI: E-Ticaret / Katalog Üreticisi
GURKAN AI Merkez Üssü'ne bağlı, müşteriye teslim edilecek sade arayüz.
"""

import streamlit as st
from openai import OpenAI
import time

# --- AYARLAR ---
# Bu ayar, GURKAN AI merkezindeki yerel veya bulut modele bağlanır.
LOCAL_PROVIDER = {
    "base_url": "http://127.0.0.1:1234/v1",
    "api_key": "lm-studio",
    "model": "qwen/qwen3-8b"
}

st.set_page_config(page_title="E-Ticaret İçerik Asistanı", page_icon="🛒", layout="centered")

st.title("🛒 Akıllı E-Ticaret İçerik Üreticisi")
st.markdown("Sadece ürün adını ve temel özelliklerini girin, SEO uyumlu satış metniniz saniyeler içinde hazır olsun.")

# Müşteri Girdi Alanı
urun_adi = st.text_input("Ürün Adı (Örn: Siyah Deri Ceket)")
ozellikler = st.text_area("Ürün Özellikleri (Renk, Kumaş, Kullanım Alanı vb.)", height=100)
hedef_kitle = st.selectbox("Hedef Kitle / Platform", ["Instagram (Samimi, Emojili)", "Trendyol / Hepsiburada (SEO Odaklı, Resmi)", "Kendi Web Sitem (Premium, Detaylı)"])

if st.button("🚀 İçeriği Üret", type="primary"):
    if not urun_adi:
        st.warning("Lütfen bir ürün adı girin.")
    else:
        with st.spinner("İçerik üretiliyor..."):
            client = OpenAI(base_url=LOCAL_PROVIDER["base_url"], api_key=LOCAL_PROVIDER["api_key"])
            
            prompt = f"""
            Sen uzman bir e-ticaret metin yazarısın. Aşağıdaki ürünü satmak için harika bir açıklama yaz.
            
            Ürün Adı: {urun_adi}
            Özellikler: {ozellikler}
            Platform/Dil: {hedef_kitle}
            
            Lütfen şunları içer:
            1. Dikkat çekici bir başlık
            2. Müşterinin neden bu ürünü alması gerektiğini anlatan vurucu bir paragraf
            3. Madde işaretli ürün özellikleri
            4. Satış platformuna uygun 5 adet hashtag
            """
            
            try:
                response = client.chat.completions.create(
                    model=LOCAL_PROVIDER["model"],
                    messages=[
                        {"role": "system", "content": "Sen e-ticaret dönüşüm oranlarını artıran usta bir metin yazarısın."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7
                )
                sonuc = response.choices[0].message.content.strip()
                
                st.success("İçerik Başarıyla Üretildi!")
                st.markdown("### 📝 Satış Metniniz:")
                st.info(sonuc)
                
                # Panoya Kopyalama Seçeneği (Streamlit arayüzünde manuel seçilebilir)
                st.download_button(
                    label="📄 Metni İndir (.txt)",
                    data=sonuc,
                    file_name=f"{urun_adi.replace(' ', '_')}_Aciklama.txt",
                    mime="text/plain"
                )
                
            except Exception as e:
                st.error(f"Sunucuya bağlanılamadı. Hata: {e}")
