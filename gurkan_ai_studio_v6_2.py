"""
GURKAN_AI Studio v6.2 - Tam Otonom Monetizasyon Paketi
Streamlit arayüzü ile %100 Nesnel (RAG Destekli) YouTube Senaryoları ve B-Roll üretimi.

YENİLIKLER v6.2:
- Sol menüde canlı "26.000 Nesnel Bilgi Bankası Sayacı" ve sürüm notları (v6.0 -> v6.1 -> v6.2)
- Çift Aşamalı senaryo üretimi (Özet + Akıcı Editoryal)
- B-Roll kelime çıkarımları
- edge-ttS ile TR ses dosyası ve SRT altyazı üretimi
- Otomatik dosya kaydetme with dated klasör yapısı
"""

import streamlit as st
import os
import re
import sqlite3
import subprocess
import json
from datetime import datetime
from pathlib import Path
from collections import Counter

# --- Veritabanı yardımcı fonksiyonları ---
def veritabani_baglan():
    """jarvis_vectors.db bağlantısı Establish connection to the RAG database."""
    db_path = Path(r"D:\GURKANUS27 Yapay Zeka\GURKAN_AI\jarvis_vectors.db")
    if not db_path.exists():
        st.error("❌ veritabanı bulunamadı: jarvis_vectors.db")
        return None
    try:
        baglanti = sqlite3.connect(str(db_path))
        baglanti.row_factory = sqlite3.Row
        return baglanti
    except Exception as e:
        st.error(f"❌ Veritabanı bağlantı hatası: {e}")
        return None

def veritabani_kaynak_cek(topic, baglanti):
    """Lokal RAG veritabanından konu ile ilgili nesnel kaynakları çeker.
    Halüsinasyon görmeden kaynaklara dayalı bilgiler toplar."""
    if baglanti is None:
        return ""

    cursor = baglanti.cursor()
    # Vektör verilerinden konuyle ilgili en ilgili kayıtları bul
    query = """
    SELECT content, source, title FROM vetkayitlar
    WHERE content LIKE ? OR title LIKE ?
    LIMIT 10
    """
    like_topic = f"%{topic}%"
    cursor.execute(query, (like_topic, like_topic))
    records = cursor.fetchall()

    kaynaklar = []
    for row in records:
        # Sadece gerçek/nesnel kaynakları al (boş içerik veya placeholderleri atla)
        if row['content'] and len(row['content'].strip()) > 20:
            kaynaklar.append({
                'title': row['title'] or 'Bilinmeyen Kaynak',
                'source': row['source'] or '',
                'content': row['content']
            })

    return "\n\n".join([f"[{k['title']}] {k['content']}" for k in kaynaklar])

# --- Senaryo üretimi fonksiyonları ---

def çift_amalı_senaryo_uret(topic, baglanti):
    """Çift aşamalı (Outline + Flow) halüsinasyon öncesi senaryo üretimi.
    1. Özet aşaması: Nesnel kaynaklardan özet
    2. Akı şefer aşaması: Akıcı editoryal oluştur"""

    # 1. Nesnel kaynakları çek
    kaynaklar = veritabani_kaynak_cek(topic, baglanti)

    if not kaynaklar:
        # Kaynak yoksa uyarı ver ama boş dönme
        st.warning(f"⚠️ '{topic}' konusu için veritabanında ilgili nesnel kaynak bulunamadı.")
        return None, None, None

    # 1. Aşama: Özet (Outline) - Nesnel bilgilerden temel yapı
    outline_prompt = f"""
    Aşağıdaki nesnel kaynakları kullanarak, '{topic}' konusu için bir YouTube videosu özeti (outline) oluştur.

    KURALLAR:
    - Sadece kaynaklardaki bilgilere dayan, yeni bilgiler üretme
    - En az 5 madde, en fazla 8 madde olsun
    - Her madde için 2-3 cümlelik açıklama ver
    - Kaynakları her maddenin sonunda parantez içine ekle: [(kaynakadı)]
    - Cevabı sadece outline ver, ekstra metin ekme

    KAYNAKLAR:
    {kaynaklar}
    """

    try:
        from openai import OpenAI
        client = OpenAI(
            base_url="http://127.0.0.1:1234/v1",
            api_key="lm-studio",
            model="qwen/qwen3-8b"
        )

        res = client.chat.completions.create(
            model="qwen/qwen3-8b",
            messages=[{"role": "user", "content": outline_prompt}],
            temperature=0.3,
            max_tokens=800
        )
        outline = res.choices[0].message.content.strip()
    except Exception as e:
        st.error(f"Outline üretim hatası: {e}")
        return None, None, None

    # 2. Aşama: Akıcı editoryal - Outline'dan akıcı senaryo
    flow_prompt = f"""
    Aşağıdaki outline'i kullanarak, '{topic}' konusu için akıcı ve kancalı (hook) bir YouTube video senaryosu yaz.

    KURALLAR:
    - Sadece outline'daki bilgilere dayan, fikirleri değiştirme veya yeni ekleme
    - 3-5 saniyelik sahnelere böl
    - Her sahne söylenecek metni ve B-Roll notlarını içere
    - Video boyunca tutucu kal, başlangıçta "hook" (ilgi çekici başlangıç) ekle
    - Tüm kaynak referanslarını koru, yeni atma
    - Cevabı sadece senaryo metni ver, analiz veya kommentar ekme

    OUTLINE:
    {outline}
    """

    try:
        res = client.chat.completions.create(
            model="qwen/qwen3-8b",
            messages=[{"role": "user", "content": flow_prompt}],
            temperature=0.3,
            max_tokens=1200
        )
        flow = res.choices[0].message.content.strip()
    except Exception as e:
        st.error(f"Akıcı editoryal üretim hatası: {e}")
        return None, None, None

    return outline, flow, kaynaklar

def b_roll_kelimeleri_çıkar(senaryo_text):
    """Senaryoyu sahnelere böler ve Pexels/Pixabay için İngilizce B-Roll arama kelimeleri çıkar."""
    client = OpenAI(
        base_url="http://127.0.0.1:1234/v1",
        api_key="lm-studio",
        model="qwen/qwen3-8b"
    )

    prompt = f"""Sen bir video kurgucusun. Aşağıdaki YouTube senaryosunu analiz et ve her sahne için Pexels/Pixabay'de aratmak üzere İngilizce B-Roll search keyword'i üret.

SENİRLER:
- Her sahne için 1-2 kısa İngilizce kelime/ifade ver (max 3 kelime)
- Türkçe açıklamayı İngilizce anahtara çevir
- Sadece şu formatta çıktı ver:

[Sahne 1] Ana Metin -> Keyword: [ingilizce_kelime_1] [ingilizce_kelime_2]
[Sahne 2] Ana Metin -> Keyword: [ingilizce_kelime_1]

SENARYO:
{senaryo_text}"""

    try:
        res = client.chat.completions.create(
            model="qwen/qwen3-8b",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=800
        )
        broll_text = res.choices[0].message.content.strip()
        return broll_text
    except Exception as e:
        st.error(f"B-Roll keyword çıkarma hatası: {e}")
        return None

def edge_tts_konusma_ve_srt_olustur(mets_text, dil_seçimi="tr-TR-AhmetNeural"):
    """Metni edge-tts ile MP3'ye çevir ve SRT altyazı dosyası oluştur."""
    # edge-tts ile MP3 üret
    mp3_path = Path(rf"temp_konusma_{datetime.now().strftime('%H%M%S')}.mp3")
    srt_path = Path(rf"temp_altýzı_{datetime.now().strftime('%H%M%S')}.srt")

    voice_map = {
        "tr-TR-AhmetNeural": "tr-TR-AhmetNeural",
        "tr-TR-EmelNeural": "tr-TR-EmelNeural"
    }

    selected_voice = voice_map.get(dil_seçimi, "tr-TR-AhmetNeural")

    try:
        # edge-tts komutunu çalıştır
        subprocess.run([
            "python", "-m", "edge_tts",
            "--text", mets_text,
            "--voice", selected_voice,
            "--write-media", str(mp3_path),
            "--write-subtitle", str(srt_path)
        ], check=True, capture_output=True)

        return str(mp3_path), str(srt_path)
    except Exception as e:
        st.error(f"edge-tts hatası: {e}")
        # Fallback: sadece metin döndür
        return None, None

# --- Dosya kaydetme fonksiyonları ---

def dosyaları_kaydet(topic, senaryo_md, b_roll_txt, ses_mp3, srt_txt):
    """Üretilen dosyaları 'Youtube içerik taslakları' klasörüne dated subfolder ile kaydet."""
    # Ana klasör oluştur
    base_folder = Path(r"Youtube içerik taslakları")
    base_folder.mkdir(exist_ok=True)

    # Tarihli alt klasör oluştur (YYYY-MM-DD formatı)
    tarih_str = datetime.now().strftime("%Y-%m-%d")
    topic_klasör_adi = re.sub(r'[\\/*?:"<>|]', "", topic)[:50]  # Karakterleri temizle, max 50
    dated_klasör = base_folder / f"{topic_klasör_adi}_{tarih_str}"
    dated_klasör.mkdir(exist_ok=True)

    # dosyaları kaydet
    files_created = {}

    # Senaryo (.md)
    if senario_md:
        senario_path = dated_klasör / f"{topic_klasör_adi}_Senaryo.md"
        senario_path.write_text(senaryo_md, encoding="utf-8")
        files_created["senaryo"] = str(senario_path)

    # B-Roll Planı (.txt)
    if b_roll_txt:
        b_roll_path = dated_klasör / f"{topic_klasör_adi}_B-Roll_Planı.txt"
        b_roll_path.write_text(b_roll_txt, encoding="utf-8")
        files_created["b_roll"] = str(b_roll_path)

    # Ses (.mp3)
    if ses_mp3 and os.path.exists(ses_mp3):
        ses_kaynak = Path(ses_mp3)
        ses_target = dated_klasör / f"{topic_klasör_adi}_Ses.mp3"
        import shutil
        shutil.copy2(ses_kaynak, ses_target)
        files_created["ses"] = str(ses_target)

    # Altyazı (.srt)
    if srt_txt and os.path.exists(srt_txt):
        srt_kaynak = Path(srt_txt)
        srt_target = dated_klasör / f"{topic_klasör_adi}_Altyazı.srt"
        import shutil
        shutil.copy2(srt_kaynak, srt_target)
        files_created["altyazi"] = str(srt_target)

    return dated_klasör, files_created

# --- Ana Streamlit Uygulaması ---

st.set_page_config(page_title="GURKAN_AI Studio v6.2", layout="wide", page_icon="🎥")

st.sidebar.title("🎯 GURKAN_AI Studio v6.2")
st.sidebar.header("26.000 Nesnel Bilgi Bankası Sayacı")

# Sürüm bilgisini sidebar'a ekle
st.sidebar.markdown("### Sürüm Geçmişi")
st.sidebar.markdown("- **v6.0**: B-Roll ve Görsel Eşleştirme Ajanı - İlk sürüm")
st.sidebar.markdown("- **v6.1**: Otonom Medya & B-Roll Stüdyosu - Senaryo ve B-Roll üretimi")
st.sidebar.markdown("- **v6.2**: Tam Otonom Monetizasyon Paketi - Çift aşamalı senaryo, ses ve altyazı")

# Veritabanı bağlan
baglanti = veritabani_baglan()

# Ana içerik
st.title("🎥 GURKAN_AI v6.2 | Otonom Medya & B-Roll Stüdyosu")
st.markdown("**%100 Nesnel (RAG Destekli)** YouTube Senaryoları, B-Roll, Ses ve Altyazı üretimi.")

konu = st.text_input("Senaryosu ve Görsel Planı Çıkarılacak Konuyu Girin (Örn: Geleceğin Ofis Otomasyonları):")

col1, col2 = st.columns(2)
with col1:
    ses_seçimi = st.selectbox("Ses Dil/Türü:", ["tr-TR-AhmetNeural", "tr-TR-EmelNeural"])
with col2:
    hedef_kitle = st.selectbox("Hedef Kitle ve Ton:", ["Profesyonel / B2B", "Eğlenceli / YouTuber", "Eğitici / Belgesel"])

if st.button("🚀 Otonom İçerik ve B-Roll Üret"):
    if konu:
        with st.spinner("1. Bağlantı kuruluyor ve nesnel bilgiler derleniyor..."):
            baglanti = veritabani_baglan()

            if baglanti is None:
                st.error("Veritabanı bağlantısı kurulamadı. Lütfen jarvis_vectors.db mevcut olduğundan emin olun.")
            else:
                with st.spinner("2. Çift aşamalı senaryo üretimi başlıyor..."):
                    outline, flow, kaynaklar = çift_amalı_senaryo_uret(konu, baglanti)

                if outline and flow:
                    st.success("✅ Senaryo üretimi tamamlandı!")

                    with st.expander("📝 Özet (Outline)", expanded=False):
                        st.write(outline if outline else "Özet oluşturulamadı")

                    with st.expander("📜 Akıcı Editoryal Senaryo", expanded=True):
                        st.write(flow if flow else "Senaryo oluşturulamadı")

                    with st.expander("🔢 Nesnel Kaynaklar", expanded=False):
                        st.write(f"Toplam {len(kaynaklar) if kaynaklar else 0} nesnel kaynak bulundu.")
                        if kaynaklar:
                            for k in kaynaklar[:3]:
                                st.caption(k['title'])

                with st.spinner("3. B-Roll kelimeleri çıkarılıyor..."):
                    if outline:
                        broll_kelimeleri = b_roll_kelimeleri_çıkar(outline)
                        if broll_kelimeleri:
                            st.subheader("🎞️ B-Roll Planı (Keyword'ler)")
                            st.write(broll_kelimeleri)

                    # Senaryoyu sahnelere bölme ve kaydetme
                    if flow:
                        # Senaryoyu temizle ve dosyaya hazırla
                        senaryo_md = f"# YouTube Senaryosu: {konu}\n\n## Özet (Outline)\n{outline if outline else 'Yok'}\n\n## Akıcı Editoryal\n{flow if flow else 'Yok'}\n\n## B-Roll Planı\n{ broll_kelimeleri if broll_kelimeleri else 'B-Roll keyword'ler çıkarılamadı' }\n\n---\n*Otoleştirilmiştir: GURKAN_AI Studio v6.2*"

                        # Ses ve altyazı üretimi
                        with st.spinner("4. Ses ve altyazı üretimi başlıyor..."):
                            # Metni SRT formatına çevir (basit format)
                            # Önce outline + flow birimi al
                            full_script = f"{outline if outline else ''}\n\n{flow if flow else ''}"

                            # SRT oluştur - basit satır bazlı approach
                            srt_content = generate_srt_from_text(full_script)
                            srt_path = Path(rf"temp_altýzı_{datetime.now().strftime('%H%M%S')}.srt")
                            srt_path.write_text(srt_content, encoding="utf-8")

                            # edge-tts ile ses üret
                            mets_text = flow if flow else ""
                            ses_mp3, _ = edge_tts_konusma_ve_srt_olustur(mets_text, ses_seçimi)

                        # Dosyaları kaydet
                        with st.spinner("5. Dosyalar kaydediliyor..."):
                            dated_klasör, files_created = dosyaları_kaydet(
                                konu,
                                senaryo_md,
                                broll_kelimeleri,
                                ses_mp3,
                                srt_path
                            )

                            if files_created:
                                st.success(f"✅ Tüm dosyalar '{dated_klasör}' klasörüne kaydedildi!")

                                # Oluşan dosyaları göster
                                for tip, path in files_created.items():
                                    st.info(f"📄 {tip}: `{path}`")

                                # İndirme linkerleri
                                st.markdown("### İndirme Linkleri")

                                for tip, path in files_created.items():
                                    if os.path.exists(path):
                                        with open(path, "rb") as f:
                                            dados = f.read()
                                        st.download_button(
                                            label=f"{tip.title()} (.{path.split('.')[-1]})",
                                            data=dados,
                                            file_path=path,
                                            mime=f"application/{tip}"
                                        )
                            else:
                                st.warning("Uyarı: Hiçbir dosya kaydedilemedi.")

        baglanti.close() if baglanti else None
    else:
        st.error("Lütfen bir konu girin.")


def generate_srt_from_text(text):
    """Metinden basit bir SRT dosyası oluşturur."""
    # Metni parçalara böl (cümle bazlı)
    cümleler = re.split(r'[.!?]+', text)
    cümleler = [c.strip() for c in cümleler if c.strip()]

    srt_lines = []
    for i, cümle in enumerate(cümleler):
        # Her cümle için zaman damgası (sahne süresi tahmini: 3 saniye başlangıç)
        baslangic_saniye = i * 3
        bitis_saniye = baslangic_saniye + 3

        # SRT formatı: saat:dakika:saniye,milisaniye
        baslangic = format_srt_timestamp(baslangic_saniye)
        bitis = format_srt_timestamp(bitis_saniye)

        srt_lines.append(str(i + 1))
        srt_lines.append(f"{baslangic} --> {bitis}")
        srt_lines.append(cümle.strip() + ".")
        srt_lines.append("")  # Boş satır

    return "\n".join(srt_lines)


def format_srt_timestamp(saniye):
    """Saniyeyi SRT timestamp formatına çevirir (HH:MM:SS,mmm)."""
    saat = int(saniye // 3600)
    dakika = int((saniye % 3600) // 60)
    saniye = int(saniye % 60)
    milisaniye = 0  # Basitlik için 0

    return f"{saat:02d}:{dakika:02d}:{saniye:02d},{milisaniye:03d}"