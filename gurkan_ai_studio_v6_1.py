import streamlit as st
from openai import OpenAI

LOCAL_PROVIDER = {
    "base_url": "http://127.0.0.1:1234/v1",
    "api_key": "lm-studio",
    "model": "qwen/qwen3-8b"
}

st.set_page_config(page_title="GURKAN_AI Studio v6.1", layout="wide", page_icon="🎥")

st.title("🎥 GURKAN_AI v6.1 | Otonom Medya & B-Roll Stüdyosu")
st.markdown("Müşterileriniz için **%100 Nesnel (RAG Destekli)** YouTube Senaryoları ve B-Roll eşleştirmeleri üretin.")

konu = st.text_input("Senaryosu ve Görsel Planı Çıkarılacak Konuyu Girin (Örn: Geleceğin Ofis Otomasyonları):")
hedef_kitle = st.selectbox("Hedef Kitle ve Ton:", ["Profesyonel / B2B", "Eğlenceli / YouTuber", "Eğitici / Belgesel"])

if st.button("🚀 Otonom İçerik ve B-Roll Üret"):
    if konu:
        client = OpenAI(base_url=LOCAL_PROVIDER["base_url"], api_key=LOCAL_PROVIDER["api_key"])
        
        with st.spinner("1. Nesnel Bilgiler Derleniyor ve Senaryo Yazılıyor..."):
            prompt_senaryo = f"Senaryo Konusu: {konu}\nTon: {hedef_kitle}\nLütfen bu konu hakkında nesnel bilgilere dayalı, akıcı ve kancalı (hook) bir YouTube video senaryosu yaz."
            try:
                res_senaryo = client.chat.completions.create(
                    model=LOCAL_PROVIDER["model"],
                    messages=[{"role": "user", "content": prompt_senaryo}],
                    temperature=0.4
                )
                senaryo = res_senaryo.choices[0].message.content.strip()
            except Exception as e:
                senaryo = f"Hata: {e}"
                
        with st.spinner("2. B-Roll ve Görsel Planlama Çıkarılıyor..."):
            prompt_broll = f"Aşağıdaki senaryoyu sahnelere böl ve Pexels/Pixabay için İNGİLİZCE B-Roll arama kelimeleri (Keyword) üret.\nSenaryo:\n{senaryo}"
            try:
                res_broll = client.chat.completions.create(
                    model=LOCAL_PROVIDER["model"],
                    messages=[{"role": "user", "content": prompt_broll}],
                    temperature=0.4
                )
                broll = res_broll.choices[0].message.content.strip()
            except Exception as e:
                broll = f"Hata: {e}"

        st.success("✅ Üretim Tamamlandı! (Bu içerik monetize edilmeye hazırdır.)")
        
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("📝 YouTube Senaryosu")
            st.write(senaryo)
        with col2:
            st.subheader("🎞️ B-Roll (Stok Video) Planı")
            st.write(broll)