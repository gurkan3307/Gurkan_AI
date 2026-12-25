import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.request
import urllib.error
from collections import Counter

# Windows'ta Türkçe karakter desteini sagla
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from gurkan_ai_core import get_ai_client, get_model_name, get_provider_status
from gurkan_ai_state import (add_memory, list_memories, save_checkpoint, list_checkpoints, set_setting, get_setting, get_state_summary)

# Proje kökü: uygulama hangi klasörden başlatılırsa başlatılsın dosyalar
# bu Python dosyasının bulunduğu klasöre göre çözülür.
BASE_DIR = Path(__file__).resolve().parent

# ============================================================================
# MODÜL 1: B2B MÜŞTERİ ANALİZİ & TEKLİF MOTORU (v7.0'dan adaptasyon)
# ============================================================================

def musteri_veri_yukle(dosya_yolu: str) -> pd.DataFrame:
    """CSV veya Excel dosyasından müşteri verisini yükle ve temizle."""
    path = Path(dosya_yolu)
    if not path.exists():
        raise FileNotFoundError(f"Dosya bulunamadı: {dosya_yolu}")

    if path.suffix.lower() == '.csv':
        df = pd.read_csv(path)
    else:
        df = pd.read_excel(path)

    df = df.fillna({
        "Şirket": "",
        "Bölüm": "",
        "İlgili Kişi": "",
        "Puan": 0,
        "Potansiyel": "Bilinmiyor",
    })

    if "Puan" in df.columns:
        df["Puan"] = pd.to_numeric(df["Puan"], errors="coerce").fillna(0).astype(int)
    if "Potansiyel" in df.columns:
        df["Potansiyel"] = pd.to_numeric(df["Potansiyel"], errors="coerce")

    for col in df.columns:
        if "tarih" in col.lower() or "tarih" in col:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    return df


def musteri_segmentle(df: pd.DataFrame, puan_entrance: int = 0) -> dict:
    """Müşterileri puana ve potansiyele göre segmentlere ayır."""
    segments = {"Yüksek": [], "Orta": [], "Düşük": []}

    for _, row in df.iterrows():
        puan = row.get("Puan", 0)
        potansiyel = row.get("Potansiyel", 0) or 0

        if puan >= puan_entrance and potansiyel >= 8:
            segments["Yüksek"].append(row.to_dict())
        elif puan >= puan_entrance and potansiyel >= 4:
            segments["Orta"].append(row.to_dict())
        elif puan >= puan_entrance:
            segments["Düşük"].append(row.to_dict())

    return segments


def teklif_olustur(musteri: dict, hizmet_tipi: str = "Standart Hizmet") -> dict:
    """Bir müşteriye özel teklif metni ve detayları oluştur."""
    firma_adi = musteri.get("Şirket", "Bilinmiş Firma")
    ilgili_kisi = musteri.get("İlgili Kişi", "Yetkili")
    puan = musteri.get("Puan", 0)
    potansiyel = musteri.get("Potansiyel", 0)

    teklif = {
        "firma_adi": firma_adi,
        "ili_g_kisi": ilgili_kisi,
        "hizmet_tipi": hizmet_tipi,
        "puan": puan,
        "potansiyel": potansiyel,
        "olusturma_tarihi": datetime.now().strftime("%Y-%m-%d"),
        "teslim_tarihi": (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d"),
        "metin": f"""\
📋 {firma_adi} için Özelleştirilmiş Teklif

Sayın {ilgili_kisi or "Yetkili"},

{hesaplama_metni(puan, potansiyel, hizmet_tipi)}

Bu teklif için teslim tarihimiz {datetime.now().strftime('%d.%m.%Y')} tarihinden itibaren 30 gün içinde geçerlidir.

En iyi sonuçlar için:
- İhtiyaçlarınızı detaylandırmak için 15 dk toplantı
- Hızlı uygulama için ekip ayrımı
- Sonuçları 2 haftada gözden geçirme

Saygılarımızla,
GURKAN AI Ekibi
""",
    }
    return teklif


def hesaplama_metni(puan: int, potansiyel: float, hizmet_tipi: str) -> str:
    """Puan ve potansiyele göre kişiselleştirilmiş hesaplama metni."""
    puan_metni = f"Müşteri puanı: {puan}/100" if puan > 0 else "Yeterli veri yok"

    if potansiyel >= 8:
        potansiyel_metni = "Yüksek potansiyel - Öncelikli proje"
    elif potansiyel >= 4:
        potansiyel_metni = "Orta potansiyel - Gelecek değerlendirme"
    else:
        potansiyel_metni = "Düşük potansiyel - İzlenecek"

    return f"""{puan_metni}
Potansiyel durumu: {potansiyel_metni}
Önerilen hizmet: {hizmet_tipi}
Öneri: Müşteri ihtiyaçlarını ve bütçesini determinasyonla değerlendirin.
"""


def rapor_olustur(df: pd.DataFrame, rapor_tipi: str = "genel", puan_entrance: int = 0) -> dict:
    """Müşteri verilerine dayanarak istatistiksel rapor oluştur."""
    if df.empty:
        return {"hata": "Boş veri çerçevesi, rapor üretilemiyor."}

    toplam_musteri = len(df)
    ortalama_puan = df["Puan"].mean() if "Puan" in df.columns else 0
    segmentler = musteri_segmentle(df, puan_entrance=puan_entrance)

    if "Bölüm" in df.columns:
        bolum_dagilimi = df["Bölüm"].value_counts().to_dict()
    else:
        bolum_dagilimi = {}

    if "Potansiyel" in df.columns:
        potansiyel_dagilimi = df["Potansiyel"].value_counts(dropna=False).to_dict()
    else:
        potansiyel_dagilimi = {}

    rapor = {
        "rapor_tipi": rapor_tipi,
        "olusturma_tarihi": datetime.now().isoformat(),
        "toplam_musteri": toplam_musteri,
        "ortalama_puan": round(ortalama_puan, 2) if isinstance(ortalama_puan, float) else ortalama_puan,
        "segment_dagilimi": {
            "Yüksek": len(segmentler["Yüksek"]),
            "Orta": len(segmentler["Orta"]),
            "Düşük": len(segmentler["Düşük"]),
        },
        "bolum_dagilimi": bolum_dagilimi,
        "potansiyel_dagilimi": potansiyel_dagilimi,
        "kpis": {
            "aktif_proje_sayisi": len(segmentler["Yüksek"]),
            "potansiyel_toplam_puan": sum(m.get("Puan", 0) for m in segmentler["Yüksek"]),
            "ortalama_potansiyel": round(
                df["Potansiyel"].mean() if "Potansiyel" in df.columns else 0, 2
            ),
        },
    }
    return rapor


def raporu_yazdir(rapor: dict, dosya_adi: str = None) -> Path:
    """Raporu JSON formatında dosyaya yaz."""
    path = Path(dosya_adi) if dosya_adi else Path(
        f"rapor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    path.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def hub_ana_dongu(excel_dosyasi: str = None, output_klasoru: str = "./hub_output", df: pd.DataFrame = None, puan_entrance: int = 5) -> dict:
    """Hub modülünün ana iş akışı: veri yükleme → segmentasyon → rapor/teklif üretimi."""
    output_path = Path(output_klasoru)
    output_path.mkdir(parents=True, exist_ok=True)

    if df is not None:
        df = df.copy()
    elif excel_dosyasi:
        df = musteri_veri_yukle(excel_dosyasi)
    else:
        df = pd.DataFrame({
            "Şirket": ["A Ltd", "B GmbH", "C Inc", "D Co", "E A.Ş."],
            "Bölüm": ["Yazılım", "Muhasebe", "Yazılım", "Pazarlama", "Muhasebe"],
            "İlgili Kişi": ["Ali Veli", "Ayşe K.", "Mehmet H.", "Fatma T.", "Kerem S."],
            "Puan": [9, 5, 7, 3, 6],
            "Potansiyel": [9.5, 4.5, 8.0, 2.0, 5.5],
        })

    segmentler = musteri_segmentle(df, puan_entrance=puan_entrance)
    rapor = rapor_olustur(df, rapor_tipi="b2b_analizi", puan_entrance=puan_entrance)
    rapor_dosyasi = raporu_yazdir(rapor, output_path / "b2b_rapor.json")

    teklifler = []
    for musteri in segmentler["Yüksek"]:
        teklif = teklif_olustur(musteri, hizmet_tipi="Yazılım Danışmanlığı")
        teklif_dosyasi = raporu_yazdir(teklif, output_path / f"teklif_{musteri['Şirket']}.json")
        teklifler.append({
            "firma": musteri["Şirket"],
            "teklif_dosyasi": str(teklif_dosyasi),
        })

    return {
        "toplam_musteri": len(df),
        "puan_esigi": puan_entrance,
        "segment_dagilimi": {k: len(v) for k, v in segmentler.items()},
        "rapor_dosyasi": str(rapor_dosyasi),
        "teklif_sayisi": len(teklifler),
        "teklifler": teklifler,
    }


def teklifleri_goster():
    """hub_output klasöründeki teklif_*.json dosyalarını Streamlit expander'larında gösterir."""
    output_klasoru = Path("./hub_output")

    if not output_klasoru.is_dir():
        st.error("hub_output klasörü bulunamadı.")
        return

    teklif_dosyaları = sorted(output_klasoru.glob("teklif_*.json"))

    if not teklif_dosyaları:
        st.info("Henüz oluşturulmuş teklif dosyası yok.")
        return

    st.subheader(f"Toplam {len(teklif_dosyaları)} teklif")

    for teklif_dosyası in teklif_dosyaları:
        try:
            with open(teklif_dosyası, encoding="utf-8") as f:
                teklif = json.load(f)

            with st.expander(f"{teklif.get('firma_adi', 'Bilinmeyen Firma')} - {teklif.get('hizmet_tipi', 'Standart Hizmet')}"):
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**Hizmet Türü:** {teklif.get('hizmet_tipi', 'N/A')}")
                    st.write(f"**Puan:** {teklif.get('puan', 0)}")
                    st.write(f"**Potansiyel:** {teklif.get('potansiyel', 0)}")
                with col2:
                    st.write(f"**Oluşturulma Tarihi:** {teklif.get('olusturma_tarihi', 'N/A')}")
                    st.write(f"**Teslim Tarihi:** {teklif.get('teslim_tarihi', 'N/A')}")
                st.write(f"**Müşteri:** {teklif.get('ili_g_kisi', 'N/A')}")
                st.write("**Teklif Metni:**")
                st.write(teklif.get('metin', 'Metin yok'))

                # İndirme butonları
                col_dl1, col_dl2 = st.columns(2)
                with col_dl1:
                    txt_content = teklif.get('metin', '')
                    st.download_button(
                        label="📥 .txt indir",
                        data=txt_content,
                        file_name=f"teklif_{teklif.get('firma_adi', 'firma')}.txt",
                        mime="text/plain",
                        key=f"dl_txt_{teklif_dosyası.name}"
                    )
                with col_dl2:
                    md_content = f"# {teklif.get('firma_adi', 'Firma')} Teklifi\n\n{teklif.get('metin', '')}"
                    st.download_button(
                        label="📥 .md indir",
                        data=md_content,
                        file_name=f"teklif_{teklif.get('firma_adi', 'firma')}.md",
                        mime="text/markdown",
                        key=f"dl_md_{teklif_dosyası.name}"
                    )
        except Exception as e:
            st.error(f"{teklif_dosyası} okunurken hata: {e}")


# ============================================================================
# MODÜL 2: MEDYA & YOUTUBE STÜDYOSU (v6.2'den adaptasyon)
# ============================================================================

def veritabani_baglan():
    """jarvis_vectors.db bağlantısı kur."""
    db_path = BASE_DIR / "jarvis_vectors.db"
    if not db_path.exists():
        st.error("❌ Veritabanı bulunamadı: jarvis_vectors.db")
        return None
    try:
        baglanti = sqlite3.connect(str(db_path))
        baglanti.row_factory = sqlite3.Row
        return baglanti
    except Exception as e:
        st.error(f"❌ Veritabanı bağlantı hatası: {e}")
        return None


def veritabani_kaynak_cek(topic, baglanti):
    """Lokal RAG veritabanından konu ile ilgili nesnel kaynakları çeker."""
    if baglanti is None:
        return ""

    cursor = baglanti.cursor()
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
        if row['content'] and len(row['content'].strip()) > 20:
            kaynaklar.append({
                'title': row['title'] or 'Bilinmeyen Kaynak',
                'source': row['source'] or '',
                'content': row['content']
            })

    return "\n\n".join([f"[{k['title']}] {k['content']}" for k in kaynaklar])


def cift_asamali_senaryo_uret(topic, baglanti):
    """Çift aşamalı (Outline + Flow) halüsinasyon öncesi senaryo üretimi."""
    kaynaklar = veritabani_kaynak_cek(topic, baglanti)

    if not kaynaklar:
        st.warning(f"⚠️ '{topic}' konusu için veritabanında ilgili nesnel kaynak bulunamadı.")
        return None, None, None

    try:
        client = get_ai_client()
    except Exception as e:
        st.error(f"LM Studio bağlantı hatası: {e}")
        return None, None, None

    # 1. Aşama: Özet (Outline)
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
        res = client.chat.completions.create(
            model=get_model_name(),
            messages=[{"role": "user", "content": outline_prompt}],
            temperature=0.3,
            max_tokens=800
        )
        outline = res.choices[0].message.content.strip()
    except Exception as e:
        st.error(f"Outline üretim hatası: {e}")
        return None, None, None

    # 2. Aşama: Akıcı editoryal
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
            model=get_model_name(),
            messages=[{"role": "user", "content": flow_prompt}],
            temperature=0.3,
            max_tokens=1200
        )
        flow = res.choices[0].message.content.strip()
    except Exception as e:
        st.error(f"Akıcı editoryal üretim hatası: {e}")
        return None, None, None

    return outline, flow, kaynaklar


def b_roll_kelimeleri_cikar(senaryo_text):
    """Senaryoyu sahnelere böler ve Pexels/Pixabay için İngilizce B-Roll arama kelimeleri çıkar."""
    try:
        client = get_ai_client()
    except Exception as e:
        st.error(f"LM Studio bağlantı hatası: {e}")
        return None

    prompt = f"""Sen bir video kurgucusun. Aşağıdaki YouTube senaryosunu analiz et ve her sahne için Pexels/Pixabay'de aratmak üzere İngilizce B-Roll search keyword'i üret.

KURALLAR:
- Her sahne için 1-2 kısa İngilizce kelime/ifade ver (max 3 kelime)
- Türkçe açıklamayı İngilizce anahtara çevir
- Sadece şu formatta çıktı ver:

[Sahne 1] Ana Metin -> Keyword: [ingilizce_kelime_1] [ingilizce_kelime_2]
[Sahne 2] Ana Metin -> Keyword: [ingilizce_kelime_1]

SENARYO:
{senaryo_text}"""

    try:
        res = client.chat.completions.create(
            model=get_model_name(),
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=800
        )
        broll_text = res.choices[0].message.content.strip()
        return broll_text
    except Exception as e:
        st.error(f"B-Roll keyword çıkarma hatası: {e}")
        return None


def edge_tts_konusma_ve_srt_olustur(metin_text, dil_secimi="tr-TR-AhmetNeural"):
    """Metni edge-tts ile MP3'ye çevir ve SRT altyazı dosyası oluştur."""
    mp3_path = Path(f"temp_konusma_{datetime.now().strftime('%H%M%S')}.mp3")
    srt_path = Path(f"temp_altyazi_{datetime.now().strftime('%H%M%S')}.srt")

    voice_map = {
        "tr-TR-AhmetNeural": "tr-TR-AhmetNeural",
        "tr-TR-EmelNeural": "tr-TR-EmelNeural"
    }

    selected_voice = voice_map.get(dil_secimi, "tr-TR-AhmetNeural")

    try:
        subprocess.run([
            "python", "-m", "edge_tts",
            "--text", metin_text,
            "--voice", selected_voice,
            "--write-media", str(mp3_path),
            "--write-subtitle", str(srt_path)
        ], check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")

        return str(mp3_path), str(srt_path)
    except Exception as e:
        st.error(f"edge-tts hatası: {e}")
        return None, None


def dosyalari_kaydet(topic, senaryo_md, b_roll_txt, ses_mp3, srt_txt):
    """Üretilen dosyaları 'Youtube içerik taslakları' klasörüne dated subfolder ile kaydet."""
    base_folder = BASE_DIR / "Youtube içerik taslakları"
    base_folder.mkdir(exist_ok=True)

    tarih_str = datetime.now().strftime("%Y-%m-%d")
    topic_klasor_adi = re.sub(r'[\\/*?:"<>|]', "", topic)[:50]
    dated_klasor = base_folder / f"{topic_klasor_adi}_{tarih_str}"
    dated_klasor.mkdir(exist_ok=True)

    files_created = {}

    if senaryo_md:
        senaryo_path = dated_klasor / f"{topic_klasor_adi}_Senaryo.md"
        senaryo_path.write_text(senaryo_md, encoding="utf-8")
        files_created["senaryo"] = str(senaryo_path)

    if b_roll_txt:
        b_roll_path = dated_klasor / f"{topic_klasor_adi}_B-Roll_Planı.txt"
        b_roll_path.write_text(b_roll_txt, encoding="utf-8")
        files_created["b_roll"] = str(b_roll_path)

    if ses_mp3 and os.path.exists(ses_mp3):
        import shutil
        ses_kaynak = Path(ses_mp3)
        ses_target = dated_klasor / f"{topic_klasor_adi}_Ses.mp3"
        shutil.copy2(ses_kaynak, ses_target)
        files_created["ses"] = str(ses_target)

    if srt_txt and os.path.exists(srt_txt):
        import shutil
        srt_kaynak = Path(srt_txt)
        srt_target = dated_klasor / f"{topic_klasor_adi}_Altyazı.srt"
        shutil.copy2(srt_kaynak, srt_target)
        files_created["altyazi"] = str(srt_target)

    return dated_klasor, files_created


def generate_srt_from_text(text):
    """Metinden basit bir SRT dosyası oluşturur."""
    cumleler = re.split(r'[.!?]+', text)
    cumleler = [c.strip() for c in cumleler if c.strip()]

    srt_lines = []
    for i, cumle in enumerate(cumleler):
        baslangic_saniye = i * 3
        bitis_saniye = baslangic_saniye + 3
        baslangic = format_srt_timestamp(baslangic_saniye)
        bitis = format_srt_timestamp(bitis_saniye)

        srt_lines.append(str(i + 1))
        srt_lines.append(f"{baslangic} --> {bitis}")
        srt_lines.append(cumle.strip() + ".")
        srt_lines.append("")

    return "\n".join(srt_lines)


def format_srt_timestamp(saniye):
    """Saniyeyi SRT timestamp formatına çevirir (HH:MM:SS,mmm)."""
    saat = int(saniye // 3600)
    dakika = int((saniye % 3600) // 60)
    saniye = int(saniye % 60)
    milisaniye = 0
    return f"{saat:02d}:{dakika:02d}:{saniye:02d},{milisaniye:03d}"


# ============================================================================
# MODÜL 3: BİLGİ BANKASI & RAG MERKEZİ (gurkan_bilgi.py import)
# ============================================================================

@st.cache_resource
def get_bilgi_bankasi_stats():
    """Bilgi bankası istatistiklerini önbellekli olarak getir."""
    try:
        meta_path = BASE_DIR / "indeks" / "meta.json"
        if meta_path.exists():
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
            return len(meta)
    except Exception:
        pass
    return 0


def sektorel_kategori_ilerlemesi(kasa: Path | None = None, hedef: int = 25) -> dict[str, dict[str, int]]:
    """Read-only count of generated sector Markdown notes, grouped by category."""
    categories = (
        "kvkk_mevzuat", "eticaret_pazaryeri", "finans_muhasebe",
        "b2b_satis_otomasyon", "yazilim_ai_saas",
        "saglik_klinik_otomasyon", "siber_guvenlik_ai_denetim", "lojistik_tedarik_uretim",
        "ik_ise_alim_operasyon", "pazarlama_medya_ugc", "enerji_muhendislik",
    )
    root = Path(kasa) if kasa is not None else BASE_DIR.parent / "GURKAN_AI_Bilgi_Bankasi"
    sector_root = root / "Sektorel_Bilgi_Bankasi"
    result: dict[str, dict[str, int]] = {}
    for category in categories:
        folder = sector_root / category
        count = 0
        try:
            if folder.is_dir() and not folder.is_symlink():
                count = sum(1 for path in folder.rglob("*.md") if path.is_file() and not path.is_symlink())
        except OSError:
            count = 0
        result[category] = {"mevcut": count, "hedef": hedef, "kalan": max(0, hedef - count)}
    return result


def bilgi_bankasi_sor(soru: str, k: int = 5):
    """gurkan_bilgi.py fonksiyonlarını kullanarak kaynaklı soru-cevap yap."""
    try:
        from gurkan_bilgi import ara, cevapla
        kaynaklar = ara(soru, k)
        sonuc = cevapla(soru, k)
        return sonuc["cevap"], sonuc["kaynaklar"], sonuc.get("hata")
    except Exception as e:
        return None, [], str(e)




def rag_kalite_denetimi(meta_path=None):
    """RAG meta verisini salt-okunur biçimde denetler; dosya/indeks değiştirmez."""
    meta_path = Path(meta_path) if meta_path else BASE_DIR / "indeks" / "meta.json"
    rapor = {
        "meta_yolu": str(meta_path),
        "meta_var": meta_path.is_file(),
        "kayit_sayisi": 0,
        "alan_eksigi": 0,
        "url_olan": 0,
        "url_olmayan": 0,
        "dosya_yolu_olan": 0,
        "dosyasi_bulunan": 0,
        "dosyasi_olmayan": 0,
        "muhtemel_tekrar_yol": 0,
        "hatalar": [],
        "uyarilar": [],
    }
    if not meta_path.is_file():
        rapor["hatalar"].append("indeks/meta.json bulunamadı.")
        return rapor

    try:
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
    except Exception as exc:
        rapor["hatalar"].append(f"JSON okunamadı: {type(exc).__name__}: {exc}")
        return rapor

    if isinstance(meta, dict):
        records = list(meta.values())
    elif isinstance(meta, list):
        records = meta
    else:
        rapor["hatalar"].append("Meta kökü liste veya sözlük değil.")
        return rapor

    rapor["kayit_sayisi"] = len(records)
    yollar = []
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            rapor["alan_eksigi"] += 1
            rapor["uyarilar"].append(f"{idx+1}. kayıt sözlük biçiminde değil.")
            continue

        title = rec.get("baslik") or rec.get("title") or rec.get("name")
        if not title:
            rapor["alan_eksigi"] += 1

        url = rec.get("url") or rec.get("source_url") or rec.get("kaynak")
        if isinstance(url, str) and url.strip().lower().startswith(("http://", "https://")):
            rapor["url_olan"] += 1
        else:
            rapor["url_olmayan"] += 1

        raw_path = rec.get("yol") or rec.get("path") or rec.get("dosya") or rec.get("file")
        if raw_path:
            rapor["dosya_yolu_olan"] += 1
            candidate = Path(str(raw_path))
            if not candidate.is_absolute():
                candidate = BASE_DIR / candidate
            try:
                candidate.resolve().relative_to(BASE_DIR.resolve())
                if candidate.is_file():
                    rapor["dosyasi_bulunan"] += 1
                else:
                    rapor["dosyasi_olmayan"] += 1
            except Exception:
                rapor["dosyasi_olmayan"] += 1
                rapor["uyarilar"].append(f"Kök klasör dışında veya geçersiz yol: {raw_path}")
            yollar.append(str(raw_path).casefold())
    rapor["muhtemel_tekrar_yol"] = len(yollar) - len(set(yollar))
    if rapor["kayit_sayisi"] == 0:
        rapor["uyarilar"].append("Meta dosyası boş; indeksin gerçek kapsamı doğrulanamadı.")
    if rapor["url_olmayan"]:
        rapor["uyarilar"].append("URL alanı olmayan kayıtlar var; bu tek başına bilginin yanlış olduğunu göstermez.")
    if rapor["dosya_yolu_olan"] == 0:
        rapor["uyarilar"].append("Meta şemasında tanınan dosya yolu alanı bulunamadı; dosya varlığı kontrolü sınırlı.")
    return rapor


# ============================================================================
# ANA STREAMLIT UYGULAMASI
# v7.6.9: Bilgi/RAG ekranı ikonlu, tek çatı altında açılır-kapanır araç paneli.
# ============================================================================

APP_VERSION = "v8.2"
ORCHESTRATOR_TAB = f"0️⃣ {APP_VERSION} Akıllı Orkestratör (Otomatik Yönlendirici)"

def lm_studio_durumunu_kontrol_et(timeout: float = 1.5) -> dict:
    """Geriye dönük fonksiyon adı korunur; kontrol GURKAN AI Core üzerinden yapılır."""
    return get_provider_status(timeout=timeout)



THEME_PRESETS = {
    # Modern / glass themes
    "Aurora Aero": {"bg1":"#071522", "bg2":"#10172b", "side":"#0c1d2d", "accent":"#55dce5", "secondary":"#9b8cff", "text":"#eafaff", "glass":"rgba(83,205,213,.14)"},
    "Frutiger Aero": {"bg1":"#063b55", "bg2":"#16a6a0", "side":"#07516a", "accent":"#8df7ef", "secondary":"#8cc8ff", "text":"#f1ffff", "glass":"rgba(151,242,255,.22)"},
    "Ocean Glass": {"bg1":"#052b42", "bg2":"#075d78", "side":"#062f48", "accent":"#52d7ff", "secondary":"#49e0c2", "text":"#effcff", "glass":"rgba(82,215,255,.16)"},
    "Midnight Graphite": {"bg1":"#101318", "bg2":"#252b35", "side":"#151a22", "accent":"#b4c4d8", "secondary":"#778ba8", "text":"#f2f5f9", "glass":"rgba(180,196,216,.10)"},
    "Light Glass": {"bg1":"#dcecf3", "bg2":"#f4f8fb", "side":"#d3e6ef", "accent":"#087f9b", "secondary":"#526bb2", "text":"#102b3b", "glass":"rgba(255,255,255,.58)"},
    "Cyber Neon": {"bg1":"#100b24", "bg2":"#21113c", "side":"#160d2c", "accent":"#00f5d4", "secondary":"#ff4fd8", "text":"#f8f2ff", "glass":"rgba(0,245,212,.12)"},
    "Arctic Aurora": {"bg1":"#102b42", "bg2":"#426b83", "side":"#18384f", "accent":"#b8f3ff", "secondary":"#a6c9ff", "text":"#f2fbff", "glass":"rgba(190,235,255,.18)"},
    "Sakura Mist": {"bg1":"#352538", "bg2":"#76566d", "side":"#402d43", "accent":"#ffc4d6", "secondary":"#d8b5ff", "text":"#fff5fa", "glass":"rgba(255,205,225,.14)"},
    "Forest Glass": {"bg1":"#102b25", "bg2":"#285a49", "side":"#16382f", "accent":"#a7efc0", "secondary":"#d1d68a", "text":"#f1fff5", "glass":"rgba(167,239,192,.14)"},
    "Solar Dusk": {"bg1":"#2c1c35", "bg2":"#74434d", "side":"#3a263c", "accent":"#ffc078", "secondary":"#ff8f9d", "text":"#fff5e9", "glass":"rgba(255,190,120,.14)"},

    # Turkish / Central Asian historical inspirations
    "Göktürk — Gök ve Demir": {"bg1":"#101e2d", "bg2":"#244c66", "side":"#142b3e", "accent":"#8bd7e8", "secondary":"#c08a55", "text":"#f1f7f8", "glass":"rgba(139,215,232,.13)"},
    "Orhun — Taş Yazıt": {"bg1":"#20272b", "bg2":"#454b4b", "side":"#292f32", "accent":"#d5c6a1", "secondary":"#8eaaad", "text":"#f4f0e6", "glass":"rgba(213,198,161,.12)"},
    "Bozkır — At ve Ufuk": {"bg1":"#252d25", "bg2":"#596345", "side":"#303b2c", "accent":"#d7c58a", "secondary":"#9db9bd", "text":"#f8f5e8", "glass":"rgba(215,197,138,.13)"},
    "Uygur — İpek Yolu": {"bg1":"#3a2028", "bg2":"#89513f", "side":"#4a2930", "accent":"#f0c27b", "secondary":"#79c5bd", "text":"#fff5e8", "glass":"rgba(240,194,123,.15)"},
    "Karahanlı — Turkuaz Mirası": {"bg1":"#123b43", "bg2":"#267d78", "side":"#174b50", "accent":"#a7eee0", "secondary":"#d7b978", "text":"#effffb", "glass":"rgba(167,238,224,.16)"},
    "Selçuklu — Çift Başlı Kartal": {"bg1":"#172b45", "bg2":"#315b79", "side":"#1c3856", "accent":"#e0c27a", "secondary":"#70c9c1", "text":"#f8f5eb", "glass":"rgba(224,194,122,.14)"},
    "Anadolu Selçuklu — Çini": {"bg1":"#073d50", "bg2":"#087b83", "side":"#0b4c5c", "accent":"#8de0d2", "secondary":"#e5b96c", "text":"#f1fffb", "glass":"rgba(141,224,210,.16)"},
    "Timurlu — Semerkant": {"bg1":"#172d58", "bg2":"#315f91", "side":"#203b6b", "accent":"#e6c978", "secondary":"#79d0d0", "text":"#f7f5ee", "glass":"rgba(230,201,120,.14)"},

    # Turkish-Islamic art, architecture and manuscript inspirations
    "Osmanlı — Klasik Saray": {"bg1":"#202a35", "bg2":"#3d4b57", "side":"#263642", "accent":"#d6b56d", "secondary":"#8bb7a1", "text":"#f7f2e8", "glass":"rgba(214,181,109,.13)"},
    "Osmanlı — İznik Çinisi": {"bg1":"#123c58", "bg2":"#1d6875", "side":"#19475f", "accent":"#f0eee0", "secondary":"#d96f69", "text":"#f7fbf7", "glass":"rgba(240,238,224,.16)"},
    "Lale Devri — Zarif Bahçe": {"bg1":"#253b3b", "bg2":"#647b69", "side":"#304b45", "accent":"#f1c5a7", "secondary":"#d9a7bd", "text":"#fff7ef", "glass":"rgba(241,197,167,.15)"},
    "Anadolu — Kilim Dokusu": {"bg1":"#3a2523", "bg2":"#704334", "side":"#492d29", "accent":"#e6b66c", "secondary":"#b95f4c", "text":"#fff4e6", "glass":"rgba(230,182,108,.14)"},
    "Mimar Sinan — Taş ve Kubbe": {"bg1":"#30343b", "bg2":"#626b72", "side":"#3b444b", "accent":"#d8c8a7", "secondary":"#8cb7b0", "text":"#f7f5ef", "glass":"rgba(216,200,167,.13)"},
    "Hat Sanatı — Mürekkep": {"bg1":"#171d1b", "bg2":"#35443a", "side":"#202b25", "accent":"#d7c18b", "secondary":"#9bb7a0", "text":"#f6f2e6", "glass":"rgba(215,193,139,.12)"},
    "Tezhip — Altın Varak": {"bg1":"#282018", "bg2":"#55412a", "side":"#34291d", "accent":"#e5c36e", "secondary":"#b78a50", "text":"#fff6df", "glass":"rgba(229,195,110,.14)"},
    "Geometrik — Girih Desenleri": {"bg1":"#182b35", "bg2":"#31515a", "side":"#203a44", "accent":"#d5b875", "secondary":"#7dc5bd", "text":"#f3f8f3", "glass":"rgba(213,184,117,.13)"},
    "Endülüs — Elhamra": {"bg1":"#263c35", "bg2":"#76503d", "side":"#314b40", "accent":"#e7c98a", "secondary":"#a6c8a2", "text":"#fff8eb", "glass":"rgba(231,201,138,.14)"},
    "Ramazan — Kandil Işığı": {"bg1":"#111d38", "bg2":"#263c65", "side":"#19294a", "accent":"#f2d58a", "secondary":"#9ec8d5", "text":"#f7f5ec", "glass":"rgba(242,213,138,.13)"},
    "Ebru — Su ve Renk": {"bg1":"#173d4b", "bg2":"#356f78", "side":"#1e4b57", "accent":"#f0c2a4", "secondary":"#b6d8d0", "text":"#f7fffc", "glass":"rgba(182,216,208,.16)"},
    # Business / enterprise themes: restrained contrast, clear hierarchy, subtle accents
    "Aurora Business": {"bg1":"#0b1422", "bg2":"#17263a", "side":"#101d2e", "accent":"#65d6d0", "secondary":"#8fa9d8", "text":"#edf4fb", "glass":"rgba(101,214,208,.08)"},
    "Ottoman Executive": {"bg1":"#171f2b", "bg2":"#293747", "side":"#1c2936", "accent":"#c9a96e", "secondary":"#91aaa0", "text":"#f4f0e7", "glass":"rgba(201,169,110,.08)"},
    "Nordic Office": {"bg1":"#e9eff3", "bg2":"#f7f9fb", "side":"#dce6ed", "accent":"#286b83", "secondary":"#7189aa", "text":"#172b3a", "glass":"rgba(255,255,255,.58)"},
    "Emerald Professional": {"bg1":"#101d1b", "bg2":"#1e3832", "side":"#142823", "accent":"#77c9a5", "secondary":"#b3b879", "text":"#eef7f1", "glass":"rgba(119,201,165,.08)"},
    "Obsidian Boardroom": {"bg1":"#111318", "bg2":"#202630", "side":"#171c24", "accent":"#c5ccd6", "secondary":"#788da7", "text":"#f1f4f8", "glass":"rgba(197,204,214,.07)"},
    "Sapphire Finance": {"bg1":"#0b1830", "bg2":"#1c3154", "side":"#10213d", "accent":"#7eb6ee", "secondary":"#a7b8d8", "text":"#f0f5ff", "glass":"rgba(126,182,238,.08)"},
    "Warm Studio": {"bg1":"#292522", "bg2":"#443a34", "side":"#332d29", "accent":"#dfb98a", "secondary":"#b9a39b", "text":"#faf4ed", "glass":"rgba(223,185,138,.08)"},
    "Clean Slate": {"bg1":"#202a33", "bg2":"#35434f", "side":"#26343e", "accent":"#9bc6d8", "secondary":"#b4c3ce", "text":"#f2f6f8", "glass":"rgba(155,198,216,.08)"},
}

def _hex_ok(value, fallback):
    value = str(value or "").strip()
    return value if re.fullmatch(r"#[0-9a-fA-F]{6}", value) else fallback

def _theme_css(theme_name):
    p = dict(THEME_PRESETS.get(theme_name, THEME_PRESETS["Aurora Aero"]))
    if theme_name == "Özel Tasarım":
        p.update({
            "bg1": _hex_ok(get_setting("custom_bg", "#071522"), "#071522"),
            "bg2": _hex_ok(get_setting("custom_bg2", "#18263a"), "#18263a"),
            "side": _hex_ok(get_setting("custom_side", "#0c1d2d"), "#0c1d2d"),
            "accent": _hex_ok(get_setting("custom_accent", "#55dce5"), "#55dce5"),
            "secondary": _hex_ok(get_setting("custom_secondary", "#9b8cff"), "#9b8cff"),
            "text": _hex_ok(get_setting("custom_text", "#eafaff"), "#eafaff"),
            "glass": "rgba(255,255,255,.10)"
        })
    radius = get_setting("ui_radius", "Orta")
    radius_px = {"Keskin": "7px", "Orta": "14px", "Yumuşak": "21px"}.get(radius, "14px")
    shadow_mode = get_setting("ui_shadow", "Hafif")
    shadow = {"Kapalı": "none", "Hafif": "0 8px 24px rgba(0,0,0,.12)", "Belirgin": "0 12px 32px rgba(0,0,0,.22)"}.get(shadow_mode, "0 8px 24px rgba(0,0,0,.12)")
    motion = get_setting("ui_motion", "Açık") == "Açık"
    transition = "all .18s ease" if motion else "none"
    blur_mode = get_setting("ui_glass", "Dengeli")
    blur_px = {"Kapalı": "0px", "Dengeli": "10px", "Cam Efekti": "18px"}.get(blur_mode, "10px")
    font_choice = get_setting("ui_font", "Sistem")
    font_stack = {
        "Sistem": "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
        "Inter": "Inter, system-ui, sans-serif",
        "Georgia": "Georgia, serif",
        "Arial": "Arial, sans-serif"
    }.get(font_choice, "system-ui, sans-serif")
    return f"""
    <style>
    :root {{ --ga-accent:{p['accent']}; --ga-secondary:{p['secondary']}; --ga-text:{p['text']}; --ga-radius:{radius_px}; }}
    html, body, [class*="css"] {{ font-family:{font_stack}; }}
    .stApp {{ background: radial-gradient(ellipse at 12% 8%, {p['glass']}, transparent 35%), radial-gradient(ellipse at 88% 14%, {p['secondary']}18, transparent 34%), linear-gradient(135deg,{p['bg1']} 0%,{p['bg2']} 100%); color:{p['text']}; }}
    [data-testid="stSidebar"] {{ background:linear-gradient(180deg,{p['side']}f5,{p['bg1']}f5); border-right:1px solid {p['accent']}33; }}
    [data-testid="stMetric"] {{ background:linear-gradient(145deg,{p['glass']},{p['secondary']}12); border:1px solid {p['accent']}33; border-radius:var(--ga-radius); padding:14px 16px; box-shadow:{shadow}; }}
    .aurora-card {{ min-height:126px; padding:17px 18px; border-radius:var(--ga-radius); background:linear-gradient(135deg,{p['glass']},{p['secondary']}18); border:1px solid {p['accent']}44; box-shadow:{shadow}; backdrop-filter:blur({blur_px}); }}
    div.stButton > button, div[data-testid="stDownloadButton"] > button {{ border-radius:var(--ga-radius); border:1px solid {p['accent']}55; background:linear-gradient(110deg,{p['accent']}18,{p['secondary']}20); color:{p['text']}; transition:{transition}; }}
    div.stButton > button:hover {{ border-color:{p['accent']}; color:{p['text']}; box-shadow:0 0 14px {p['accent']}22; }}
    .aurora-kicker {{ color:{p['accent']}; letter-spacing:.16em; font-size:.76rem; font-weight:700; }}
    </style>
    """

def main():
    st.set_page_config(page_title=f"GURKAN AI Hub {APP_VERSION}", page_icon="🤖", layout="wide", initial_sidebar_state="expanded")

    active_theme = get_setting("theme_label", "Aurora Business")
    if active_theme not in list(THEME_PRESETS) + ["Özel Tasarım"]:
        active_theme = "Aurora Business"
    st.markdown(_theme_css(active_theme), unsafe_allow_html=True)

    HOME = "🏠 Genel Kontrol Paneli"
    MODULES = [
        ("🤝 B2B Müşteri Analizi", "Müşteri verisi, segmentasyon, teklif ve raporlar.", "1️⃣ B2B Müşteri Analizi & Teklif Motoru"),
        ("🎥 Medya & YouTube Stüdyosu", "Kaynak destekli senaryo ve medya içerikleri.", "2️⃣ Medya & YouTube Stüdyosu"),
        ("🧠 Bilgi Bankası & RAG", "Bilgi notları ve yerel arama altyapısı.", "3️⃣ Bilgi Bankası & RAG Merkezi"),
        ("🛍️ E-Ticaret Katalog Ajanı", "Ürün kataloğu ve içerik iş akışları.", "4️⃣ E-Ticaret Katalog Ajanı"),
        ("📋 Resmî Gazete Ajanı", "Mevzuat takibi ve kayıt araçları.", "5️⃣ Resmî Gazete Ajanı"),
        ("💬 WhatsApp & Müşteri İletişimi", "Müşteri mesajı analizi ve yanıt taslakları.", "6️⃣ WhatsApp & Müşteri İletişim Ajanı"),
        ("📄 Sözleşme & Fatura Analizi", "Belge metni ve OCR analiz araçları.", "7️⃣ Sözleşme & Fatura Analiz Ajanı"),
        ("📦 Stok & Azalan Ürün Uyarısı", "Stok seviyesi ve aksiyon önerileri.", "8️⃣ Stok & Azalan Ürün Uyarısı"),
        ("📱 Sosyal Medya Planlayıcısı", "Platforma göre içerik ve hashtag taslakları.", "9️⃣ Sosyal Medya Planlayıcısı"),
        ("📊 B2B Rakip & Fiyatlandırma", "Rakip fiyatlarını karşılaştır, maliyet ve hedef marja göre fiyat stratejisi oluştur.", "🔟 B2B Rakip & Fiyatlandırma Stratejisi Ajanı"),
        ("💰 Finans & Anomali", "Excel/CSV finans verisi, temel istatistik + sapma/anomali tespiti, grafik ve AI raporu.", "1️⃣ Finans & Anomali Analizi"),
        ("📦 Kurumsal Paketleyici", "Firma adı, başlık, metin/tablo alıp şık profesyonel HTML raporu üretip indir.", "2️⃣ Kurumsal Paketleyici"),
        ("🤖 Mini CRM", "B2B teklif ve müşteri takip paneli: Müşteri ekle, durum güncelle, AI takip mesajı.", "3️⃣ Mini CRM"),
        ("🧙 Uzman Ajanlar", "Hukuk/Sözleşme, Finans/Muhasebe, E-Ticaret, Enerji/Mevzuat, Yazılım Mimarı + RAG yanıt.", "4️⃣ Uzman Ajanlar Merkezi"),
        ("🗣️ Sektörel Chatbot", "Sektör seçimi [Klinik, E-Ticaret, Emlak, Kurumsal B2B], canlı sohbet testi ve JSON dışa aktarma.", "5️⃣ Sektörel Chatbot Stüdyosu"),
    ]
    if "aktif_modul" not in st.session_state:
        st.session_state.aktif_modul = HOME

    # --- Sade sol panel: modül listesi yok, yalnızca ana sayfa ve bilgi bankası ---
    with st.sidebar:
        st.markdown("<div class='aurora-kicker'>GURKAN AI · AURORA CORE</div>", unsafe_allow_html=True)
        st.markdown("## 🌌 GURKAN AI")
        if st.button(ORCHESTRATOR_TAB, use_container_width=True, key="nav_v80_orchestrator"):
            st.session_state.aktif_modul = ORCHESTRATOR_TAB
            st.rerun()
        if st.button("🛡️ KVKK & Abonelik Merkezi", use_container_width=True, key="nav_v80_saas_kvkk"):
            st.session_state.aktif_modul = "🛡️ KVKK & Abonelik Merkezi"
            st.rerun()
        if st.button("🔄 Bilgi Artırma & Tazelik Merkezi", use_container_width=True, key="nav_v80_freshness"):
            st.session_state.aktif_modul = "🔄 Bilgi Artırma & Tazelik Merkezi"
            st.rerun()
        if st.button("🔎 Sektörel RAG Arama", use_container_width=True, key="nav_v80_sector_rag"):
            st.session_state.aktif_modul = "🔎 Sektörel RAG Arama"
            st.rerun()
        from modules import saas_tenant

        if "saas_tenant_id" not in st.session_state:
            st.session_state.saas_tenant_id = "demo-tenant"
        if "saas_tenant_candidate" not in st.session_state:
            st.session_state.saas_tenant_candidate = st.session_state.saas_tenant_id
        active_tenant_id = st.session_state.saas_tenant_id
        active_tenant_summary = None
        if active_tenant_id:
            try:
                saas_tenant.tenant_olustur(active_tenant_id, "Starter")
                active_tenant_summary = saas_tenant.plan_ozeti(active_tenant_id)
            except Exception as exc:
                st.sidebar.error(f"Tenant yüklenemedi: {exc}")
        st.text_input("Müşteri (Tenant ID)", key="saas_tenant_candidate", placeholder="tenant-123")
        if st.button("Tenant'ı Aç / Oluştur", use_container_width=True, key="open_saas_tenant"):
            try:
                candidate = st.session_state.saas_tenant_candidate.strip()
                saas_tenant.tenant_olustur(candidate, "Starter")
                st.session_state.saas_tenant_id = candidate
                st.rerun()
            except Exception as exc:
                st.error(f"Tenant açılamadı: {exc}")
        if active_tenant_summary:
            st.caption(f"Aktif tenant: `{active_tenant_id}`")
            st.caption(f"Paket/Kota: {active_tenant_summary['paket']} · {active_tenant_summary['kredi_kalan']:,} / {active_tenant_summary['kredi_toplam']:,} kredi")
        else:
            st.caption("Aktif tenant yok. Bir Tenant ID girip açın.")
        if st.button("⌂  Merkezi Kontrol Paneli", use_container_width=True, key="nav_home"):
            st.session_state.aktif_modul = HOME
            st.rerun()
        if st.button("⚙️  Sistem Ayarları & Ortak Hafıza", use_container_width=True, key="nav_settings"):
            st.session_state.aktif_modul = "⚙️ Sistem Ayarları & Ortak Hafıza"
            st.rerun()
        st.markdown("---")
        st.subheader("📚 Bilgi Bankası Durumu")
        not_sayisi = get_bilgi_bankasi_stats()
        hedef = 33000
        ilerleme = min(not_sayisi / hedef, 1.0)
        st.progress(ilerleme, text=f"{not_sayisi:,} / {hedef:,} not ({ilerleme*100:.1f}%)")
        st.markdown("**Sektörel İlerleme · 25 not hedefi**")
        if st.button("🔄 Durumu Yenile", key="refresh_sector_progress", use_container_width=True):
            st.session_state.sector_progress_checked_at = datetime.now().strftime("%H:%M:%S")
        sector_progress = sektorel_kategori_ilerlemesi()
        for category, progress in sector_progress.items():
            st.caption(f"{category} · {progress['mevcut']} / 25 · kalan {progress['kalan']}")
            st.progress(min(progress["mevcut"] / 25, 1.0))
        if st.session_state.get("sector_progress_checked_at"):
            st.caption(f"Sektörel durum kontrolü: {st.session_state.sector_progress_checked_at}")
        st.caption(f"Güncelleme: {datetime.now().strftime('%H:%M:%S')}")
        st.markdown("---")
        st.caption(f"Uygulama {APP_VERSION}")
        st.caption(f"🎨 Tema: {get_setting('theme_label', 'Aurora Aero')}")

    modül = st.session_state.aktif_modul
    if modül != HOME:
        if st.button("← Modül Merkezi / Ana panele dön", key="back_to_home"):
            st.session_state.aktif_modul = HOME
            st.rerun()
        st.markdown(" ")

    # ========================================================================
    # AKILLI ORKESTRATÖR
    # ========================================================================
    if modül == ORCHESTRATOR_TAB:
        from gurkan_ai_orchestrator_v8_0 import orchestrate, model_summary

        st.markdown(f"<div class='aurora-kicker'>GURKAN AI · {APP_VERSION} ORCHESTRATOR</div>", unsafe_allow_html=True)
        st.title(f"0️⃣ {APP_VERSION} Akıllı Orkestratör")
        st.caption("Görevini yaz; orkestratör Kodlama, Araştırma, İçerik ve Analiz uzmanlarına yönlendirsin.")

        if "v80_prompt" not in st.session_state:
            st.session_state.v80_prompt = ""
        if "v80_result" not in st.session_state:
            st.session_state.v80_result = None
        mode_labels = {
            "Otomatik Hibrit (Yerel LM Studio → Ücretsiz Bulut)": "hibrit",
            "Sadece Yerel (LM Studio 127.0.0.1:1234)": "yerel",
            "Ücretsiz Bulut API (Groq / Gemini / OpenRouter)": "bulut",
            "Yerel 8085 Proxy (Opsiyonel)": "proxy_8085",
        }
        mode_label = st.selectbox("Model Modu", list(mode_labels), key="v80_provider_mode")
        provider_mode = mode_labels[mode_label]
        kvkk_toggle = st.toggle("🛡️ KVKK PII Maskeleme Aktif", value=True, key="v80_kvkk_maskele")
        cloud_mask_forced = provider_mode == "bulut" or (
            provider_mode == "hibrit" and bool(os.getenv("GURKAN_CLOUD_API_KEY", "").strip())
        )
        kvkk_maskele = bool(kvkk_toggle or cloud_mask_forced)
        if cloud_mask_forced:
            st.info("Bulut sağlayıcı seçili veya hibrit bulut geçişi hazır: KVKK PII maskeleme zorunlu olarak açık.")

        st.markdown("#### Hızlı görevler")
        quick_tasks = [
            "Finansal anomali analizi + yönetici özeti",
            "Python test kodu üret",
            "Bilgi bankasında araştır",
        ]
        quick_cols = st.columns(len(quick_tasks))
        for col, quick_task in zip(quick_cols, quick_tasks):
            with col:
                if st.button(quick_task, use_container_width=True, key="quick_v80_" + str(quick_tasks.index(quick_task))):
                    st.session_state.v80_prompt = quick_task
                    st.session_state.v80_result = None
                    st.rerun()

        prompt = st.text_area(
            "Göreviniz",
            key="v80_prompt",
            height=130,
            placeholder="Örn. Hem finansal anomalileri analiz et hem yönetici özeti yaz.",
        )
        if st.button("🚀 Orkestratörü Çalıştır", type="primary", use_container_width=True, key="run_v80_orchestrator"):
            if not prompt.strip():
                st.warning("Önce çalıştırılacak görevi yazın veya hızlı görevlerden birini seçin.")
            elif not active_tenant_id or not active_tenant_summary:
                st.warning("Önce geçerli bir Tenant ID seçin.")
            else:
                kredi_dusuldu = False
                rerun_after_orchestrator = False
                try:
                    quota = saas_tenant.kota_kontrol(active_tenant_id, 1)
                    if not quota["izin_var"]:
                        st.warning("Abonelik kotası doldu. Paket yükseltilmeden yeni istek başlatılamaz.")
                    else:
                        saas_tenant.kullanim_kaydet(active_tenant_id, 1)
                        kredi_dusuldu = True
                        with st.spinner("Görev uzman kollara yönlendiriliyor..."):
                            result = orchestrate(
                                prompt,
                                kvkk_maskele=kvkk_maskele,
                                provider_mode=provider_mode,
                            )
                        statuses = [task.get("status") for task in result.get("tasks", [])]
                        all_failed = not statuses or all(status in {"fallback", "error"} for status in statuses)
                        if all_failed:
                            saas_tenant.kredi_iade_et(active_tenant_id, 1)
                            result["credit_refunded"] = True
                        st.session_state.v80_result = result
                        rerun_after_orchestrator = True
                except Exception:
                    refund_succeeded = False
                    if kredi_dusuldu:
                        try:
                            saas_tenant.kredi_iade_et(active_tenant_id, 1)
                            refund_succeeded = True
                        except Exception:
                            pass
                    st.session_state.v80_result = {
                        "answer": "Orkestratör yanıt üretemedi.",
                        "tasks": [],
                        "trace": [{"task_id": "orchestrator", "specialist": "sistem", "status": "error", "duration_ms": 0, "error": "İşlem tamamlanamadı."}],
                        "credit_refunded": refund_succeeded,
                    }
                if rerun_after_orchestrator:
                    st.rerun()

        result = st.session_state.v80_result
        if result:
            st.caption(model_summary(result.get("trace", [])))
            st.markdown("#### Yönlendirilen uzman kollar")
            if result.get("tasks"):
                labels = {
                    "kodlama": "💻 Kodlama",
                    "arastirma": "🔎 Araştırma",
                    "icerik": "✍️ İçerik",
                    "analiz": "📊 Analiz",
                }
                st.markdown(" · ".join(f"`{labels.get(task['specialist'], task['specialist'])}`" for task in result["tasks"]))
            else:
                st.warning("Uzman kol görevi oluşturulamadı.")
            if any(task.get("status") == "fallback" for task in result.get("tasks", [])):
                st.warning("Bir veya daha fazla uzman görevi için yanıt alınamadı.")
            elif any(item.get("status") == "error" for item in result.get("trace", [])):
                st.warning("Orkestratör hatası oluştu; trace ayrıntılarını inceleyin.")
            if result.get("credit_refunded"):
                st.info("Model yanıt veremediği için krediniz iade edildi")
            if any(task.get("provider_used") == "bulut_api" for task in result.get("trace", [])):
                st.info("Ücretsiz bulut sağlayıcı kullanıldı; KVKK PII maskeleme zorunlu olarak uygulandı.")

            st.markdown("#### Denetçiden geçmiş nihai yanıt")
            st.markdown(result.get("answer", "Yanıt üretilemedi."))
            with st.expander("🔍 Çalışma İzi (Trace JSON)"):
                st.json(result.get("trace", []))

    # ========================================================================
    # KATEGORİ FİLTRELİ SEKTÖREL RAG
    # ========================================================================
    elif modül == "🔎 Sektörel RAG Arama":
        from modules.sektorel_rag import (
            CATEGORIES as SECTOR_RAG_CATEGORIES,
            aksiyon_plani_uret,
            not_icerigini_guvenli_oku,
            sektorel_rag_ara,
        )

        st.markdown("<div class='aurora-kicker'>GURKAN AI · SECTOR RAG</div>", unsafe_allow_html=True)
        st.title("🔎 Sektörel RAG Arama")
        st.caption("Mevcut indeks vektörlerini ve metadata kayıtlarını kullanarak kategori filtreli kaynak araması yapın.")
        labels = {
            "tumu": "Tüm kategoriler", "kvkk_mevzuat": "KVKK / Mevzuat",
            "finans_muhasebe": "Finans / Muhasebe", "eticaret_pazaryeri": "E-Ticaret / Pazaryeri",
            "b2b_satis_otomasyon": "B2B Satış / Otomasyon", "yazilim_ai_saas": "Yazılım / AI / SaaS",
            "saglik_klinik_otomasyon": "Sağlık / Klinik Otomasyon",
            "siber_guvenlik_ai_denetim": "Siber Güvenlik / AI Denetim",
            "lojistik_tedarik_uretim": "Lojistik / Tedarik / Üretim",
            "ik_ise_alim_operasyon": "İK / İşe Alım Operasyon",
            "pazarlama_medya_ugc": "Pazarlama / Medya / UGC",
            "enerji_muhendislik": "Enerji / Mühendislik",
        }
        category = st.selectbox("Kategori", ["tumu", *SECTOR_RAG_CATEGORIES], format_func=lambda value: labels[value], key="sector_rag_category")
        query = st.text_input("Arama", placeholder="Örn. müşteri verisi için saklama ve erişim kontrolleri", key="sector_rag_query")
        rag_limit = st.slider("Sonuç sayısı", min_value=1, max_value=20, value=5, key="sector_rag_limit")
        if st.button("🔍 Sektörel kaynaklarda ara", key="sector_rag_search"):
            if not query.strip():
                st.warning("Aramak için bir sorgu yazın.")
            else:
                try:
                    st.session_state.sector_rag_result = sektorel_rag_ara(
                        query, indeks_dir=BASE_DIR / "indeks", kategori=category, limit=int(rag_limit)
                    )
                    st.session_state.pop("sector_rag_action_plan", None)
                except Exception as exc:
                    st.session_state.sector_rag_result = {"durum": "hata", "uyari": f"Arama yapılamadı: {type(exc).__name__}: {exc}", "sonuclar": []}
        rag_result = st.session_state.get("sector_rag_result")
        if rag_result:
            if rag_result.get("uyari"):
                st.warning(rag_result["uyari"])
            plan_sources = []
            vault_root = BASE_DIR.parent / "GURKAN_AI_Bilgi_Bankasi"
            for result in rag_result.get("sonuclar", []):
                st.markdown(f"**{result['baslik']}** · skor `{result['skor']:.4f}`")
                st.caption(f"Kaynak dosya: `{result['yol']}` · Kategori: {labels.get(result['kategori'], result['kategori'])}")
                if result.get("url"):
                    st.caption(f"Kaynak URL: {result['url']}")
                preview = not_icerigini_guvenli_oku(result["yol"], vault_root)
                with st.expander("Not içeriğini önizle", key=f"sector_rag_preview_{len(plan_sources)}"):
                    if preview["durum"] == "ok":
                        st.markdown(preview["icerik"])
                        plan_sources.append({**result, "icerik": preview["icerik"]})
                    else:
                        st.caption(preview["uyari"] or "Not önizlemesi kullanılamıyor.")
            if rag_result.get("sonuclar"):
                if st.button("Bulunan Kaynaklardan Aksiyon Planı Üret (Qwen)", key="sector_rag_action_plan_btn"):
                    with st.spinner("Yerel LM Studio kaynakları değerlendiriyor..."):
                        st.session_state.sector_rag_action_plan = aksiyon_plani_uret(plan_sources[:5])
                plan = st.session_state.get("sector_rag_action_plan")
                if plan:
                    if plan.get("durum") == "ok":
                        st.markdown(plan["markdown"])
                        st.download_button(
                            "📥 Aksiyon Planını Markdown olarak indir",
                            data=plan["markdown"].encode("utf-8"),
                            file_name="sektorel_aksiyon_plani.md",
                            mime="text/markdown",
                            key="download_sector_rag_action_plan",
                        )
                    else:
                        st.warning(plan.get("uyari", "Aksiyon planı üretilemedi."))

    # ========================================================================
    # BİLGİ ARTIRMA & TAZELİK MERKEZİ
    # ========================================================================
    elif modül == "🔄 Bilgi Artırma & Tazelik Merkezi":
        from modules.bilgi_tazelik import bayat_notlari_bul, md_notu_say, zamanlayici_komutu_uret
        from gurkan_ai_bilgi_guncelle_v8_0 import kasa_guncelle

        vault = BASE_DIR.parent / "GURKAN_AI_Bilgi_Bankasi"
        st.markdown("<div class='aurora-kicker'>GURKAN AI · KNOWLEDGE FRESHNESS</div>", unsafe_allow_html=True)
        st.title("🔄 Bilgi Artırma & Tazelik Merkezi")
        st.caption("Önizleme salt okunurdur. Gerçek güncelleme model taslağı üretir ve önce eski notu yedekler; içerikleri uygulamadan önce doğrulayın.")
        count_col, indexed_col = st.columns(2)
        count_col.metric("Mevcut Markdown notu", f"{md_notu_say(vault):,} / 33.000")
        indexed_col.metric("RAG indeks kaydı", f"{get_bilgi_bankasi_stats():,}")
        day_limit = st.number_input("Bayatlık eşiği (gün)", min_value=0, value=90, step=1, key="freshness_days")
        update_limit = st.slider("Güncelleme limiti", min_value=1, max_value=100, value=20, key="freshness_limit")

        if st.button("🔎 Bayat Notları Tara (Dry Run)", key="freshness_scan"):
            st.session_state.freshness_preview = bayat_notlari_bul(vault, gun=int(day_limit))
        preview = st.session_state.get("freshness_preview")
        if preview is not None:
            st.markdown(f"**Bayat/öncelikli not:** {len(preview):,} · Önizleme disk içeriğini değiştirmedi.")
            if preview:
                st.dataframe(preview[:update_limit], use_container_width=True, hide_index=True)
            else:
                st.success("Bayat veya öncelikli not bulunamadı.")

        if st.button("📝 Seçili Limitle Güncelle", type="primary", key="freshness_apply"):
            with st.spinner("Notlar hibrit modelle gözden geçiriliyor ve yedekleniyor..."):
                st.session_state.freshness_result = kasa_guncelle(
                    vault, gun=int(day_limit), limit=int(update_limit), dry_run=False
                )
            st.rerun()
        if st.session_state.get("freshness_result"):
            st.json(st.session_state.freshness_result)

        st.markdown("#### Windows Görev Zamanlayıcı komutu")
        schedule = st.selectbox("Sıklık", ["haftalik", "aylik"], key="freshness_schedule")
        command = zamanlayici_komutu_uret(
            BASE_DIR / "gurkan_ai_bilgi_guncelle_v8_0.py", vault,
            siklik=schedule, gun=int(day_limit), limit=int(update_limit),
        )
        st.code(command, language="powershell")

    # ========================================================================
    # KVKK & ABONELİK MERKEZİ
    # ========================================================================
    elif modül == "🛡️ KVKK & Abonelik Merkezi":
        from modules.kvkk_uyum import uyum_raporu_uret

        st.markdown("<div class='aurora-kicker'>GURKAN AI · TENANT PRIVACY & PLAN</div>", unsafe_allow_html=True)
        st.title("🛡️ KVKK & Abonelik Merkezi")
        if not active_tenant_id or not active_tenant_summary:
            st.warning("Merkezi kullanmak için önce sol menüden bir Tenant ID açın.")
        else:
            st.caption(f"Aktif tenant: `{active_tenant_id}`")
            current_plan = saas_tenant.plan_ozeti(active_tenant_id)
            st.markdown("#### Aydınlatma ve açık rıza kayıtları")
            consent_state = current_plan.get("rizalar", {})
            consent_revision = st.session_state.setdefault("tenant_consent_revision", 0)
            with st.form("tenant_consent_form"):
                notice_ack = st.checkbox(
                    "Aydınlatma Metni'ni okudum ve bilgilendirildim.",
                    value=bool(consent_state.get("aydinlatma_metni", {}).get("accepted", False)),
                    key=f"tenant_notice_ack_{consent_revision}",
                )
                explicit_consent = st.checkbox(
                    "Açık Rıza veriyorum (isteğe bağlı, önceden işaretli değildir).",
                    value=False,
                    key=f"tenant_explicit_consent_{consent_revision}",
                )
                save_consents = st.form_submit_button("Rıza tercihlerini kaydet")
            if save_consents:
                try:
                    saas_tenant.tenant_rizalarini_guncelle(
                        active_tenant_id,
                        aydinlatma_onaylandi=notice_ack,
                        acik_riza_onaylandi=explicit_consent,
                    )
                    st.success("Aydınlatma ve açık rıza tercihleri ayrı kayıtlar olarak işlendi.")
                    st.session_state.tenant_consent_revision = consent_revision + 1
                    st.rerun()
                except Exception as exc:
                    st.error(f"Rıza kaydı oluşturulamadı: {exc}")

            st.markdown("#### Paket ve kota")
            c1, c2, c3 = st.columns(3)
            c1.metric("Aktif paket", current_plan["paket"])
            c2.metric("Kalan kredi", f"{current_plan['kredi_kalan']:,}")
            c3.metric("Kullanılan kredi", f"{current_plan['kredi_kullanilan']:,} / {current_plan['kredi_toplam']:,}")
            report = uyum_raporu_uret("yerel proxy")
            st.markdown("#### KVKK teknik durum")
            st.table([
                {"Kontrol": "Çalışma modu", "Durum": report["calisma_modu"]},
                {"Kontrol": "KVKK Md. 9", "Durum": report["kvkk_md_9_uyarisi"]},
                {"Kontrol": "Aktif teknik korumalar", "Durum": ", ".join(report["aktif_korumalar"])},
                {"Kontrol": "Hukuki uyum beyanı", "Durum": "Yok; teknik araçlar uyum garantisi değildir."},
            ])

            st.markdown("#### Tenant verisi imhası")
            delete_revision = st.session_state.setdefault("tenant_delete_revision", 0)
            deletion_confirmed = st.checkbox(
                f"`{active_tenant_id}` tenant verilerinin kalıcı olarak silinmesini onaylıyorum.",
                value=False,
                key=f"tenant_delete_confirm_{active_tenant_id}_{delete_revision}",
            )
            if st.button("Verilerimi İmha Et (Unutulma Hakkı)", disabled=not deletion_confirmed, key="destroy_tenant_account"):
                try:
                    deletion_result = saas_tenant.tenant_hesabini_imha_et(active_tenant_id)
                    st.session_state.saas_tenant_id = ""
                    st.session_state.saas_tenant_candidate = ""
                    st.session_state.v80_result = None
                    st.session_state.tenant_delete_revision = delete_revision + 1
                    st.success(f"Tenant klasörü imha edildi: {deletion_result}")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Tenant imha edilemedi: {exc}")

    # ========================================================================
    # SİSTEM AYARLARI & ORTAK HAFIZA
    # ========================================================================
    elif modül == "⚙️ Sistem Ayarları & Ortak Hafıza":
        st.markdown("<div class='aurora-kicker'>AURORA CORE · PERSISTENT STATE</div>", unsafe_allow_html=True)
        st.title(f"⚙️ GURKAN AI {APP_VERSION}")
        st.subheader("Sistem Ayarları & Ortak Hafıza")
        st.caption("Bu alan, modüllerin ileride ortak kullanacağı kalıcı hafıza ve görev kontrol noktalarının ilk sürümüdür.")

        summary = get_state_summary()
        a, b, c = st.columns(3)
        a.metric("Ortak hafıza kaydı", summary["memory_count"])
        b.metric("Takip edilen görev", summary["task_count"])
        c.metric("Kaydedilen kontrol noktası", summary["checkpoint_count"])

        st.markdown("---")
        tab_mem, tab_task, tab_pref, tab_layout = st.tabs(["🧠 Ortak Hafıza", "📌 Görev Kontrol Noktaları", "🔧 Tercihler", "🧩 Kişisel Panel Tasarımı"])

        with tab_mem:
            st.markdown("#### Yeni hafıza kaydı")
            with st.form("shared_memory_form", clear_on_submit=True):
                mem_category = st.selectbox("Kategori", ["Genel", "Proje Kararı", "Kullanıcı Tercihi", "Teknik Bilgi", "İş Akışı"])
                mem_content = st.text_area("Kaydedilecek bilgi", placeholder="Örn. GURKAN AI'nin varsayılan yerel model sağlayıcısı LM Studio'dur.")
                mem_source = st.text_input("Kaynak / not", value="Kullanıcı")
                mem_submit = st.form_submit_button("Hafızaya kaydet", use_container_width=True)
                if mem_submit:
                    if mem_content.strip():
                        add_memory(mem_content, mem_category, mem_source)
                        st.success("Kayıt kalıcı hafızaya eklendi.")
                        st.rerun()
                    else:
                        st.warning("Önce kaydedilecek bilgiyi yaz.")
            st.markdown("#### Son hafıza kayıtları")
            memories = list_memories(30)
            if memories:
                for item in memories:
                    with st.container(border=True):
                        st.caption(f"{item['category']} · {item['created_at']} · {item['source']}")
                        st.write(item["content"])
            else:
                st.info("Henüz ortak hafıza kaydı yok. İlk kayıtlarını burada oluşturabilirsin.")

        with tab_task:
            st.markdown("#### Görev için kontrol noktası kaydet")
            st.caption("Bir AI sağlayıcısı değiştiğinde yeni modelin kaldığı yerden devam edebilmesi için görev özeti ve sonraki adım burada saklanır. Otomatik model devri henüz etkin değildir.")
            with st.form("task_checkpoint_form", clear_on_submit=True):
                task_id = st.text_input("Görev kimliği", placeholder="örn. knowledge-bank-audit-001")
                task_title = st.text_input("Görev adı", placeholder="Bilgi bankası kalite denetimi")
                checkpoint = st.text_area("Şu ana kadar yapılanlar", placeholder="Tamamlanan işler, kararlar, önemli bağlam...")
                next_step = st.text_area("Sıradaki adım", placeholder="Bir sonraki modelin/oturumun yapacağı iş...")
                status = st.selectbox("Durum", ["devam_ediyor", "beklemede", "tamamlandı", "engellendi"])
                provider = st.text_input("Sağlayıcı (isteğe bağlı)", value=get_setting("provider_label", "LM Studio"))
                model = st.text_input("Model (isteğe bağlı)", value=get_setting("model_label", "qwen/qwen3-8b"))
                task_submit = st.form_submit_button("Kontrol noktasını kaydet", use_container_width=True)
                if task_submit:
                    if task_id.strip() and task_title.strip() and checkpoint.strip():
                        save_checkpoint(task_id, task_title, checkpoint, next_step, status, provider, model)
                        st.success("Görev kontrol noktası kalıcı olarak kaydedildi.")
                        st.rerun()
                    else:
                        st.warning("Görev kimliği, görev adı ve yapılanlar alanları zorunludur.")
            st.markdown("#### Son kontrol noktaları")
            checkpoints = list_checkpoints(20)
            if checkpoints:
                for item in checkpoints:
                    with st.container(border=True):
                        st.markdown(f"**{item['title']}** · `{item['task_id']}`")
                        st.caption(f"{item['status']} · {item['updated_at']} · {item['provider']} / {item['model']}")
                        st.write("**Yapılanlar:** " + item["checkpoint"])
                        if item["next_step"]:
                            st.write("**Sıradaki adım:** " + item["next_step"])
            else:
                st.info("Henüz görev kontrol noktası kaydedilmedi.")

        with tab_pref:
            st.markdown("#### Varsayılan AI bağlantı profili")
            st.info("Bu sürümde bu alan tercihleri kaydeder. Gerçek sağlayıcı/model değiştirme ve otomatik failover sonraki aşamada bağlanacak; mevcut çalışan LM Studio bağlantısı değiştirilmez.")
            with st.form("ai_preferences_form"):
                provider_options = ["LM Studio", "OpenAI uyumlu yerel sunucu", "Bulut API (ileride)"]
                current_provider = get_setting("provider_label", "LM Studio")
                provider_label = st.selectbox("Tercih edilen sağlayıcı", provider_options, index=provider_options.index(current_provider) if current_provider in provider_options else 0)
                model_label = st.text_input("Tercih edilen model etiketi", value=get_setting("model_label", "qwen/qwen3-8b"))
                theme_options = list(THEME_PRESETS) + ["Özel Tasarım"]
                current_theme = get_setting("theme_label", "Aurora Business")
                theme_label = st.selectbox("Arayüz teması", theme_options, index=theme_options.index(current_theme) if current_theme in theme_options else 0)
                st.caption(f"{len(THEME_PRESETS)} hazır tema + Özel Tasarım. Business temaları ölçülü vurgu, okunabilirlik ve uzun süreli kullanım için tasarlandı.")
                st.caption("Özel Tasarım seçersen renkleri ve görünüm ayrıntılarını kendin belirleyebilirsin.")
                c1, c2, c3 = st.columns(3)
                custom_bg = c1.color_picker("Ana arka plan", get_setting("custom_bg", "#071522"))
                custom_bg2 = c2.color_picker("İkincil arka plan", get_setting("custom_bg2", "#18263a"))
                custom_side = c3.color_picker("Yan panel", get_setting("custom_side", "#0c1d2d"))
                c4, c5, c6 = st.columns(3)
                custom_accent = c4.color_picker("Vurgu rengi", get_setting("custom_accent", "#55dce5"))
                custom_secondary = c5.color_picker("İkincil renk", get_setting("custom_secondary", "#9b8cff"))
                custom_text = c6.color_picker("Metin rengi", get_setting("custom_text", "#eafaff"))
                st.markdown("##### Görünüm ayrıntıları")
                u1, u2, u3, u4 = st.columns(4)
                ui_radius = u1.selectbox("Köşe biçimi", ["Keskin", "Orta", "Yumuşak"], index=["Keskin", "Orta", "Yumuşak"].index(get_setting("ui_radius", "Orta")) if get_setting("ui_radius", "Orta") in ["Keskin", "Orta", "Yumuşak"] else 1)
                ui_shadow = u2.selectbox("Gölge", ["Kapalı", "Hafif", "Belirgin"], index=["Kapalı", "Hafif", "Belirgin"].index(get_setting("ui_shadow", "Hafif")) if get_setting("ui_shadow", "Hafif") in ["Kapalı", "Hafif", "Belirgin"] else 1)
                ui_glass = u3.selectbox("Cam efekti", ["Kapalı", "Dengeli", "Cam Efekti"], index=["Kapalı", "Dengeli", "Cam Efekti"].index(get_setting("ui_glass", "Dengeli")) if get_setting("ui_glass", "Dengeli") in ["Kapalı", "Dengeli", "Cam Efekti"] else 1)
                ui_motion = u4.selectbox("Animasyon", ["Kapalı", "Açık"], index=["Kapalı", "Açık"].index(get_setting("ui_motion", "Açık")) if get_setting("ui_motion", "Açık") in ["Kapalı", "Açık"] else 1)
                ui_font = st.selectbox("Yazı tipi", ["Sistem", "Inter", "Georgia", "Arial"], index=["Sistem", "Inter", "Georgia", "Arial"].index(get_setting("ui_font", "Sistem")) if get_setting("ui_font", "Sistem") in ["Sistem", "Inter", "Georgia", "Arial"] else 0)
                pref_submit = st.form_submit_button("Tercihleri kaydet ve temayı uygula", use_container_width=True)
                if pref_submit:
                    set_setting("provider_label", provider_label)
                    set_setting("model_label", model_label)
                    set_setting("theme_label", theme_label)
                    for key, value in [
                        ("custom_bg",custom_bg),("custom_bg2",custom_bg2),("custom_side",custom_side),
                        ("custom_accent",custom_accent),("custom_secondary",custom_secondary),("custom_text",custom_text),
                        ("ui_radius",ui_radius),("ui_shadow",ui_shadow),("ui_glass",ui_glass),("ui_motion",ui_motion),("ui_font",ui_font)
                    ]:
                        set_setting(key, value)
                    st.success("Görünüm tercihleri kaydedildi. Tema uygulanıyor; AI bağlantısı değiştirilmedi.")
                    st.rerun()
            # Theme profile portability: export/import a small JSON settings profile.
            st.markdown("#### Tema profili")
            profile_keys = ["theme_label","custom_bg","custom_bg2","custom_side","custom_accent","custom_secondary","custom_text","ui_radius","ui_shadow","ui_glass","ui_motion","ui_font"]
            profile = {key: get_setting(key, None) for key in profile_keys if get_setting(key, None) is not None}
            st.download_button("🎨 Tema profilini dışa aktar (.json)", data=json.dumps(profile, ensure_ascii=False, indent=2), file_name="gurkan_ai_tema_profili.json", mime="application/json", use_container_width=True)
            uploaded_profile = st.file_uploader("Tema profili içe aktar", type=["json"], key="theme_profile_upload")
            if uploaded_profile is not None:
                try:
                    incoming = json.loads(uploaded_profile.getvalue().decode("utf-8"))
                    allowed = set(profile_keys)
                    if not isinstance(incoming, dict) or not set(incoming).issubset(allowed):
                        st.error("Tema dosyası beklenen profil biçiminde değil.")
                    elif st.button("İçe aktarılan temayı kaydet ve uygula", key="apply_theme_profile"):
                        for key, value in incoming.items():
                            if key.startswith("custom_") and key in profile_keys:
                                value = _hex_ok(value, get_setting(key, "#071522"))
                            set_setting(key, value)
                        st.success("Tema profili içe aktarıldı.")
                        st.rerun()
                except Exception as exc:
                    st.error(f"Tema profili okunamadı: {exc}")
            st.markdown("#### Veri konumu")
            st.code(summary["db_path"], language="text")
            st.caption("Veriler SQLite veritabanında, uygulama klasöründeki gurkan_ai_data dizininde tutulur. Yedekleme için uygulama kapalıyken bu dizini kopyala.")

        with tab_layout:
            st.markdown("#### Kendi kontrol panelini oluştur")
            st.caption("Ana panelde hangi modüllerin görüneceğini ve kartların sırasını belirle. Tercihlerin SQLite veritabanına kaydedilir.")
            module_titles = [item[0] for item in MODULES]
            preset_layouts = {
                "Dengeli (varsayılan)": module_titles,
                "Satış ve müşteri": ["🤝 B2B Müşteri Analizi", "💬 WhatsApp & Müşteri İletişimi", "🛍️ E-Ticaret Katalog Ajanı", "📦 Stok & Azalan Ürün Uyarısı", "🧠 Bilgi Bankası & RAG", "📄 Sözleşme & Fatura Analizi", "🎥 Medya & YouTube Stüdyosu", "📋 Resmî Gazete Ajanı", "📱 Sosyal Medya Planlayıcısı", "📊 B2B Rakip & Fiyatlandırma"],
                "İçerik üretimi": ["🎥 Medya & YouTube Stüdyosu", "📱 Sosyal Medya Planlayıcısı", "🧠 Bilgi Bankası & RAG", "🤝 B2B Müşteri Analizi", "💬 WhatsApp & Müşteri İletişimi", "🛍️ E-Ticaret Katalog Ajanı", "📦 Stok & Azalan Ürün Uyarısı", "📄 Sözleşme & Fatura Analizi", "📋 Resmî Gazete Ajanı", "📊 B2B Rakip & Fiyatlandırma"],
                "Operasyon": ["📦 Stok & Azalan Ürün Uyarısı", "📄 Sözleşme & Fatura Analizi", "📋 Resmî Gazete Ajanı", "🤝 B2B Müşteri Analizi", "🛍️ E-Ticaret Katalog Ajanı", "💬 WhatsApp & Müşteri İletişimi", "🧠 Bilgi Bankası & RAG", "🎥 Medya & YouTube Stüdyosu", "📱 Sosyal Medya Planlayıcısı", "📊 B2B Rakip & Fiyatlandırma"]
            }
            try:
                saved_layout = json.loads(get_setting("dashboard_layout", "{}"))
                if not isinstance(saved_layout, dict): saved_layout = {}
            except Exception:
                saved_layout = {}
            saved_order = [x for x in saved_layout.get("order", module_titles) if x in module_titles]
            saved_order += [x for x in module_titles if x not in saved_order]
            saved_visible = [x for x in saved_layout.get("visible", module_titles) if x in module_titles]
            preset_name = st.selectbox("Hazır yerleşim", list(preset_layouts), key="dashboard_preset_choice")
            chosen_order = st.multiselect("Kart sırası (yukarıdan aşağıya / soldan sağa)", module_titles, default=saved_order, key="dashboard_order_editor")
            chosen_visible = st.multiselect("Ana panelde gösterilecek modüller", module_titles, default=saved_visible or module_titles, key="dashboard_visible_editor")
            grid_cols = st.select_slider("Kart sütun sayısı", options=[2, 3, 4], value=int(saved_layout.get("columns", 3)), key="dashboard_columns_editor")
            p1, p2 = st.columns(2)
            if p1.button("Hazır yerleşimi uygula", key="apply_dashboard_preset", use_container_width=True):
                preset_order = preset_layouts[preset_name]
                set_setting("dashboard_layout", json.dumps({"order": preset_order, "visible": module_titles, "columns": 3}, ensure_ascii=False))
                st.success("Hazır yerleşim kaydedildi.")
                st.rerun()
            if p2.button("Kişisel paneli kaydet", key="save_dashboard_layout", use_container_width=True):
                if not chosen_order:
                    st.warning("En az bir modül kartı seçmelisin.")
                elif not chosen_visible:
                    st.warning("Ana panelde en az bir modül görünür olmalı.")
                else:
                    final_order = [x for x in chosen_order if x in module_titles]
                    final_order += [x for x in module_titles if x not in final_order]
                    set_setting("dashboard_layout", json.dumps({"order": final_order, "visible": chosen_visible, "columns": int(grid_cols)}, ensure_ascii=False))
                    st.success("Kişisel kontrol panelin kaydedildi.")
                    st.rerun()
            st.info("Bu ilk tasarımcı sürümünde kartlar listeden sıralanır. Gerçek fareyle sürükle-bırak etkileşimi sonraki geliştirme aşamasına bırakıldı.")

    # ========================================================================
    # GENEL KONTROL PANELİ
    # ========================================================================
    elif modül == "🏠 Genel Kontrol Paneli":
        st.markdown("<div class='aurora-kicker'>INTELLIGENT SYSTEM · AURORA EDITION</div>", unsafe_allow_html=True)
        st.title(f"🌌 GURKAN AI Hub {APP_VERSION}")
        st.markdown("### Merkezi Kontrol Paneli")
        st.caption("Tek merkez. Akıllı modüller. Kesintisiz gelişim.")
        state_summary = get_state_summary()

        bilgi_sayisi = get_bilgi_bankasi_stats()
        hedef_sayi = 33000
        ilerleme_orani = min(bilgi_sayisi / hedef_sayi, 1.0) if hedef_sayi else 0

        # Yerel servis durumu gerçek HTTP yanıtıyla ölçülür; model listesi /v1/models üzerinden alınır.
        lm_durum = lm_studio_durumunu_kontrol_et()
        rag_meta = BASE_DIR / "indeks" / "meta.json"
        rag_durum = rag_meta.exists()

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("📚 Bilgi Bankası", f"{bilgi_sayisi:,}", f"Hedef {hedef_sayi:,}")
        with c2:
            st.metric("🧩 Modül Sayısı", str(len(MODULES)), "Kayıtlı modül")
        with c3:
            st.metric("🔌 LM Studio", lm_durum["durum"], f"{lm_durum['model_sayisi']} model")
        with c4:
            st.metric("🏷️ Uygulama Sürümü", APP_VERSION, "Merkezi sürüm")

        st.progress(ilerleme_orani, text=f"Bilgi bankası ilerlemesi: {ilerleme_orani * 100:.1f}%")

        st.markdown("---")
        st.subheader("🩺 Sistem Sağlığı")
        saglik1, saglik2 = st.columns(2)
        with saglik1:
            if lm_durum["bagli"]:
                st.success(f"LM Studio erişilebilir · {lm_durum['model_sayisi']} model bulundu")
                if lm_durum["modeller"]:
                    st.caption("Modeller: " + ", ".join(lm_durum["modeller"][:5]))
                else:
                    st.warning("Sunucu yanıt verdi ancak model listesi boş.")
            else:
                st.error("LM Studio bağlantısı kurulamadı. LM Studio Local Server açık mı?")
                st.caption(lm_durum["hata"] or "Ayrıntı yok")
        with saglik2:
            if rag_durum:
                st.success("RAG meta.json dosyası bulundu")
            else:
                st.warning("RAG meta.json dosyası bulunamadı")
            st.caption(f"Kontrol edilen konum: {rag_meta}")

        st.markdown("---")
        st.subheader("🧠 Ortak Hafıza & Görev Durumu")
        sm1, sm2, sm3 = st.columns(3)
        sm1.metric("Hafıza kayıtları", state_summary["memory_count"])
        sm2.metric("Görevler", state_summary["task_count"])
        sm3.metric("Kontrol noktaları", state_summary["checkpoint_count"])
        if st.button("Ortak hafıza ve ayarları aç  →", key="open_shared_state", use_container_width=True):
            st.session_state.aktif_modul = "⚙️ Sistem Ayarları & Ortak Hafıza"
            st.rerun()

        st.markdown("---")
        st.subheader("🧭 Modül Merkezi")
        st.caption("İstediğin modülün kartına bir kez tıklayarak doğrudan aç.")
        try:
            dashboard_cfg = json.loads(get_setting("dashboard_layout", "{}"))
            if not isinstance(dashboard_cfg, dict): dashboard_cfg = {}
        except Exception:
            dashboard_cfg = {}
        module_map = {item[0]: item for item in MODULES}
        saved_order = [x for x in dashboard_cfg.get("order", [m[0] for m in MODULES]) if x in module_map]
        saved_order += [m[0] for m in MODULES if m[0] not in saved_order]
        visible_titles = set(x for x in dashboard_cfg.get("visible", [m[0] for m in MODULES]) if x in module_map)
        visible_cards = [module_map[x] for x in saved_order if x in visible_titles]
        column_count = dashboard_cfg.get("columns", 3)
        if column_count not in (2, 3, 4): column_count = 3
        for start_idx in range(0, len(visible_cards), column_count):
            cols = st.columns(column_count, gap="medium")
            for col, card in zip(cols, visible_cards[start_idx:start_idx + column_count]):
                title, description, target = card
                with col:
                    with st.container(border=True):
                        st.markdown(f"<div class='aurora-card'><div style='font-size:1.04rem;font-weight:700'>{title}</div><div style='color:#a9bacb;margin-top:9px;min-height:42px'>{description}</div></div>", unsafe_allow_html=True)
                        if st.button("Modülü aç  →", key="open_" + target, use_container_width=True):
                            st.session_state.aktif_modul = target
                            st.rerun()
        if not visible_cards:
            st.info("Henüz görünür modül seçilmemiş. Sistem Ayarları > Kişisel Panel Tasarımı bölümünden modül seç.")

        st.markdown("---")
        st.caption("LM Studio kontrolü yerel /v1/models uç noktasından yapılır. RAG kontrolü yalnızca meta.json dosyasının varlığını doğrular; içerik kalitesini veya sorgu başarısını ölçmez.")

    # ========================================================================
    # MODÜL 1: B2B MÜŞTERİ ANALİZİ & TEKLİF MOTORU
    # ========================================================================
    elif modül == "1️⃣ B2B Müşteri Analizi & Teklif Motoru":
        st.title(f"🤝 GURKAN AI Hub {APP_VERSION} - B2B Müşteri Analizi & Teklif Motoru")

        # Session state için veri saklama
        if "b2b_df" not in st.session_state:
            st.session_state.b2b_df = None
        if "b2b_sonuc" not in st.session_state:
            st.session_state.b2b_sonuc = None

        sayfa = st.sidebar.selectbox(
            "📄 Sayfa",
            ["Ana Sayfa", "Teklifler", "Raporlar", "Segmentasyon"],
            key="b2b_sayfa"
        )

        # CSV Yükleme ve Analizi Yenile (tüm sayfalarda üstte)
        with st.sidebar.expander("📁 Veri Yükleme", expanded=True):
            yuklenen_dosya = st.file_uploader(
                "CSV/Excel dosyası yükle",
                type=["csv", "xlsx", "xls"],
                key="b2b_uploader"
            )
            if yuklenen_dosya is not None:
                try:
                    # Geçici dosya olarak kaydet
                    temp_path = Path(f"temp_{yuklenen_dosya.name}")
                    temp_path.write_bytes(yuklenen_dosya.getvalue())
                    df = musteri_veri_yukle(str(temp_path))
                    st.session_state.b2b_df = df
                    st.success(f"✅ {len(df)} müşteri yüklendi")
                    temp_path.unlink(missing_ok=True)
                except Exception as e:
                    st.error(f"Yükleme hatası: {e}")

            if st.button("🔄 Analizi Yenile", type="primary", use_container_width=True):
                if st.session_state.b2b_df is not None:
                    with st.spinner("Analiz yapılıyor..."):
                        st.session_state.b2b_sonuc = hub_ana_dongu(
                            output_klasoru="./hub_output",
                            df=st.session_state.b2b_df,
                            puan_entrance=5
                        )
                    st.success("✅ Analiz tamamlandı!")
                    st.rerun()
                else:
                    st.warning("Önce bir dosya yükleyin.")

        if sayfa == "Ana Sayfa":
            st.write(f"""
            ## GURKAN AI Hub {APP_VERSION} - B2B Modülü
            Müşteri veri analizi, segmentasyon ve otomasyonlu teklip/rapor üretim modülü.

            **Özellikler:**
            - 📊 CSV/Excel yükleme ve anlık analiz
            - 🎯 Otomatik segmentasyon (Yüksek/Orta/Düşük)
            - 📝 Teklif otomasyonu (.txt/.md indirme)
            - 📈 KPI raporları ve görselleştirme
            """)

            if st.session_state.b2b_sonuc:
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Toplam Müşteri", st.session_state.b2b_sonuc["toplam_musteri"])
                with col2:
                    st.metric("Yüksek Segment", st.session_state.b2b_sonuc["segment_dagilimi"]["Yüksek"])
                with col3:
                    st.metric("Orta Segment", st.session_state.b2b_sonuc["segment_dagilimi"]["Orta"])
                with col4:
                    st.metric("Oluşturulan Teklif", st.session_state.b2b_sonuc["teklif_sayisi"])

        elif sayfa == "Teklifler":
            st.header("📋 Oluşturulan Teklifler")
            teklifleri_goster()

        elif sayfa == "Raporlar":
            st.header("📊 Raporlar")
            if st.session_state.b2b_sonuc and "rapor_dosyasi" in st.session_state.b2b_sonuc:
                rapor_path = Path(st.session_state.b2b_sonuc["rapor_dosyasi"])
                if rapor_path.exists():
                    with open(rapor_path, encoding="utf-8") as f:
                        rapor = json.load(f)

                    col1, col2 = st.columns(2)
                    with col1:
                        st.metric("Toplam Müşteri", rapor.get("toplam_musteri", 0))
                        st.metric("Ortalama Puan", rapor.get("ortalama_puan", 0))
                    with col2:
                        st.metric("Aktif Proje", rapor.get("kpis", {}).get("aktif_proje_sayisi", 0))
                        st.metric("Ort. Potansiyel", rapor.get("kpis", {}).get("ortalama_potansiyel", 0))

                    st.subheader("Segment Dağılımı")
                    seg_df = pd.DataFrame(list(rapor.get("segment_dagilimi", {}).items()), columns=["Segment", "Sayı"])
                    st.bar_chart(seg_df.set_index("Segment"))

                    st.subheader("Bölüm Dağılımı")
                    if rapor.get("bolum_dagilimi"):
                        bolum_df = pd.DataFrame(list(rapor["bolum_dagilimi"].items()), columns=["Bölüm", "Sayı"])
                        st.bar_chart(bolum_df.set_index("Bölüm"))

                    with st.expander("📄 Ham JSON Raporu"):
                        st.json(rapor)
                else:
                    st.info("Rapor dosyası bulunamadı. Önce 'Analizi Yenile' butonuna basın.")
            else:
                st.info("Henüz rapor oluşturulmadı. Sol menüden veri yükleyip 'Analizi Yenile' butonuna basın.")

        elif sayfa == "Segmentasyon":
            st.header("🎯 Müşteri Segmentasyonu")
            if st.session_state.b2b_df is not None:
                df = st.session_state.b2b_df
                puan_entrance = st.slider("Minimum Puan Eşiği", 0, 100, 5)

                segmentler = musteri_segmentle(df, puan_entrance=puan_entrance)

                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("🔴 Yüksek", len(segmentler["Yüksek"]))
                    if segmentler["Yüksek"]:
                        st.dataframe(pd.DataFrame(segmentler["Yüksek"])[["Şirket", "Bölüm", "Puan", "Potansiyel"]])
                with col2:
                    st.metric("🟡 Orta", len(segmentler["Orta"]))
                    if segmentler["Orta"]:
                        st.dataframe(pd.DataFrame(segmentler["Orta"])[["Şirket", "Bölüm", "Puan", "Potansiyel"]])
                with col3:
                    st.metric("🟢 Düşük", len(segmentler["Düşük"]))
                    if segmentler["Düşük"]:
                        st.dataframe(pd.DataFrame(segmentler["Düşük"])[["Şirket", "Bölüm", "Puan", "Potansiyel"]])
            else:
                st.info("Önce sol menüden CSV/Excel dosyası yükleyin.")

    # ========================================================================
    # MODÜL 2: MEDYA & YOUTUBE STÜDYOSU
    # ========================================================================
    elif modül == "2️⃣ Medya & YouTube Stüdyosu":
        st.title("🎥 GURKAN AI Studio v6.2 - Medya & YouTube Stüdyosu")
        st.markdown("**%100 Nesnel (RAG Destekli)** YouTube Senaryoları, B-Roll, Ses ve Altyazı üretimi.")

        baglanti = veritabani_baglan()

        konu = st.text_input(
            "Senaryosu ve Görsel Planı Çıkarılacak Konuyu Girin",
            placeholder="Örn: Geleceğin Ofis Otomasyonları",
            key="studio_konu"
        )

        col1, col2 = st.columns(2)
        with col1:
            ses_secimi = st.selectbox("Ses Dil/Türü:", ["tr-TR-AhmetNeural", "tr-TR-EmelNeural"], key="studio_ses")
        with col2:
            hedef_kitle = st.selectbox("Hedef Kitle ve Ton:", ["Profesyonel / B2B", "Eğlenceli / YouTuber", "Eğitici / Belgesel"], key="studio_kitle")

        if st.button("🚀 Otonom İçerik ve B-Roll Üret", type="primary", use_container_width=True):
            if konu and baglanti:
                with st.spinner("1. Nesnel bilgiler derleniyor..."):
                    outline, flow, kaynaklar = cift_asamali_senaryo_uret(konu, baglanti)

                if outline and flow:
                    st.success("✅ Senaryo üretimi tamamlandı!")

                    with st.expander("📝 Özet (Outline)", expanded=False):
                        st.write(outline)

                    with st.expander("📜 Akıcı Editoryal Senaryo", expanded=True):
                        st.write(flow)

                    with st.expander("🔢 Nesnel Kaynaklar", expanded=False):
                        st.write(f"Toplam {len(kaynaklar) if kaynaklar else 0} nesnel kaynak bulundu.")
                        if kaynaklar:
                            for k in kaynaklar[:5]:
                                st.caption(f"📄 {k['title']}")

                    with st.spinner("2. B-Roll kelimeleri çıkarılıyor..."):
                        broll_kelimeleri = b_roll_kelimeleri_cikar(outline)
                        if broll_kelimeleri:
                            st.subheader("🎞️ B-Roll Planı (Keyword'ler)")
                            st.write(broll_kelimeleri)

                    # Ses ve altyazı üretimi
                    with st.spinner("3. Ses ve altyazı üretimi başlıyor..."):
                        full_script = f"{outline if outline else ''}\n\n{flow if flow else ''}"
                        srt_content = generate_srt_from_text(full_script)
                        srt_path = Path(f"temp_altyazi_{datetime.now().strftime('%H%M%S')}.srt")
                        srt_path.write_text(srt_content, encoding="utf-8")

                        metin_text = flow if flow else ""
                        ses_mp3, _ = edge_tts_konusma_ve_srt_olustur(metin_text, ses_secimi)

                    # Dosyaları kaydet
                    with st.spinner("4. Dosyalar kaydediliyor..."):
                        senaryo_md = f"# YouTube Senaryosu: {konu}\n\n## Özet (Outline)\n{outline if outline else 'Yok'}\n\n## Akıcı Editoryal\n{flow if flow else 'Yok'}\n\n## B-Roll Planı\n{ broll_kelimeleri if broll_kelimeleri else 'B-Roll keywordler çıkarılamadı' }\n\n---\n*Otoleştirilmiştir: GURKAN AI Hub {APP_VERSION}*"

                        dated_klasor, files_created = dosyalari_kaydet(
                            konu, senaryo_md, broll_kelimeleri, ses_mp3, srt_path
                        )

                        if files_created:
                            st.success(f"✅ Tüm dosyalar '{dated_klasor}' klasörüne kaydedildi!")

                            # İndirme butonları
                            st.markdown("### 📥 İndirme Linkleri")
                            for tip, path in files_created.items():
                                if os.path.exists(path):
                                    with open(path, "rb") as f:
                                        data = f.read()
                                    ext = path.split('.')[-1]
                                    st.download_button(
                                        label=f"{tip.title()} (.{ext})",
                                        data=data,
                                        file_name=Path(path).name,
                                        mime=f"application/{ext}",
                                        key=f"dl_{tip}_{Path(path).stem}"
                                    )
                        else:
                            st.warning("Uyarı: Hiçbir dosya kaydedilemedi.")

                baglanti.close() if baglanti else None
            elif not konu:
                st.error("Lütfen bir konu girin.")
            else:
                st.error("Veritabanı bağlantısı kurulamadı.")

    # ========================================================================
    # MODÜL 3: BİLGİ BANKASI & RAG MERKEZİ
    # ========================================================================
    elif modül == "3️⃣ Bilgi Bankası & RAG Merkezi":
        st.title(f"🧠 GURKAN AI Hub {APP_VERSION} - Bilgi ve RAG Merkezi")
        st.markdown("Araştırma, doğrulama, üretim ve RAG araçları tek merkezde; her bölüm ikonlu ve açılır-kapanır biçimde düzenlendi.")
        st.markdown("#### 🧭 Bilgi Bankası Çalışma Alanı")
        st.caption("İhtiyacın olan aracı aç; diğer bölümler kapalı kalarak ekranı sade tutar.")

        not_sayisi = get_bilgi_bankasi_stats()

        # İstatistik Kartları
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Toplam Not", f"{not_sayisi:,}")
        with col2:
            st.metric("Hedef", "33.000+")
        with col3:
            yuzde = (not_sayisi / 33000 * 100) if not_sayisi > 0 else 0
            st.metric("İlerleme", f"%{yuzde:.1f}")

        st.progress(min(not_sayisi / 33000, 1.0))


        # v7.6.2: salt-okunur RAG indeks kalite denetimi
        with st.expander("🔎  İndeks ve kalite denetimi", expanded=False):
            st.caption("Bu kontrol meta.json dosyasını salt-okunur inceler. Notları, indeksi veya veritabanını değiştirmez; içeriklerin doğruluğunu otomatik olarak kanıtlamaz.")
            if st.button("🔎 İndeksi denetle", key="rag_kalite_denetle"):
                with st.spinner("Meta veriler kontrol ediliyor..."):
                    rag_rapor = rag_kalite_denetimi()
                st.session_state["rag_kalite_rapor"] = rag_rapor

            rag_rapor = st.session_state.get("rag_kalite_rapor")
            if rag_rapor:
                st.write(f"**Meta dosyası:** {'Bulundu' if rag_rapor['meta_var'] else 'Bulunamadı'}")
                st.metric("Meta kayıt sayısı", f"{rag_rapor['kayit_sayisi']:,}")
                a, b, c = st.columns(3)
                a.metric("URL bulunan", f"{rag_rapor['url_olan']:,}")
                b.metric("Dosyası bulunan", f"{rag_rapor['dosyasi_bulunan']:,}")
                c.metric("Muhtemel tekrar yolları", f"{rag_rapor['muhtemel_tekrar_yol']:,}")
                st.write(f"**Eksik başlık/alan:** {rag_rapor['alan_eksigi']}")
                st.write(f"**Dosyası bulunamayan:** {rag_rapor['dosyasi_olmayan']}")
                for item in rag_rapor["hatalar"]:
                    st.error(item)
                for item in rag_rapor["uyarilar"]:
                    st.warning(item)
                st.download_button(
                    "📥 Denetim raporunu indir (JSON)",
                    data=json.dumps(rag_rapor, ensure_ascii=False, indent=2),
                    file_name=f"gurkan_ai_rag_denetim_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json",
                    key="rag_kalite_rapor_indir"
                )

        # v7.6.3: Kontrollü Bilgi Üretim Merkezi (hazırlık/önizleme; otomatik yazma yok)
        with st.expander("🧭  Konu havuzu ve üretim ayarları", expanded=False):
            st.caption("Paket, hedef klasör ve üretim tercihlerini burada belirle. Bu ayar alanı tek başına not yazmaz.")
            pcol1, pcol2, pcol3 = st.columns(3)
            with pcol1:
                paket_boyutu = st.selectbox("Paket büyüklüğü", [100, 150, 200, 250], index=0, key="uretim_paket_boyutu")
            with pcol2:
                uretim_modu = st.selectbox("Çalışma modu", ["Önizleme (güvenli)", "Gerçek üretim (manuel onay gerekir)"], index=0, key="uretim_modu")
            with pcol3:
                llm_aktif = st.checkbox("LM Studio / Qwen kullan", value=True, key="uretim_llm")

            vault_yolu = st.text_input(
                "Obsidian bilgi bankası klasörü",
                value=r"D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi",
                key="uretim_vault_yolu"
            )
            not_yolu = st.text_input("Notların kaydedileceği alt klasör", value="Bilgi", key="uretim_not_yolu")
            hedef_not = st.number_input("Toplam hedef not", min_value=1, max_value=1000000, value=33000, step=500, key="uretim_hedef_not")
            mevcut_not = int(not_sayisi or 0)
            kalan_not = max(0, int(hedef_not) - mevcut_not)
            st.info(f"Mevcut: {mevcut_not:,} · Hedefe kalan: {kalan_not:,} · Bu paketin tahmini katkısı: {min(int(paket_boyutu), kalan_not):,} not")

            st.warning("Önemli: Önizleme modu not üretmez. Gerçek üretim seçeneği yalnızca yapılandırma dosyası hazırlar; üretimi başlatmak için dosyayı ayrıca inceleyip manuel çalıştırman gerekir.")

            if st.button("📦 Üretim paketi ayarlarını hazırla", type="primary", use_container_width=True, key="uretim_paketi_hazirla"):
                cfg = {
                    "app_version": APP_VERSION,
                    "created_at": datetime.now().isoformat(timespec="seconds"),
                    "vault_path": vault_yolu.strip(),
                    "notes_subfolder": not_yolu.strip(),
                    "target_notes": int(hedef_not),
                    "current_notes_at_creation": mevcut_not,
                    "remaining_notes_at_creation": kalan_not,
                    "batch_size": int(paket_boyutu),
                    "llm_enabled": bool(llm_aktif),
                    "mode": "preview" if uretim_modu.startswith("Önizleme") else "manual_production_review_required",
                    "safety": {
                        "writes_to_vault_from_dashboard": False,
                        "deletes_existing_notes": False,
                        "overwrites_existing_notes": False,
                        "requires_manual_review_before_real_run": True
                    }
                }
                st.session_state["bilgi_uretim_cfg"] = cfg

            cfg = st.session_state.get("bilgi_uretim_cfg")
            if cfg:
                st.success("Üretim ayar dosyası hazır. Henüz hiçbir not oluşturulmadı veya değiştirilmedi.")
                cfg_bytes = json.dumps(cfg, ensure_ascii=False, indent=2).encode("utf-8")
                st.download_button(
                    "⬇️ Üretim ayarlarını JSON indir",
                    data=cfg_bytes,
                    file_name="GURKAN_AI_bilgi_uretim_ayarlari_v7_6_3.json",
                    mime="application/json",
                    key="bilgi_uretim_cfg_download"
                )
                st.code(
                    "1) JSON ayarlarını indir ve kontrol et.\n"
                    "2) Üretici betiğinde VAULT / NOT_KLASORU / HEDEF_NOT değerlerini bu ayarlara göre eşleştir.\n"
                    "3) Önce ONIZLEME_MODU = True ile konu listesini denetle.\n"
                    "4) Yalnızca konu listesi ve hedef klasör doğruysa ONIZLEME_MODU = False yapıp manuel başlat.\n"
                    "5) İlk çalıştırmayı 100 notluk paketle sınırla; sonuçları kalite denetiminden geçir.",
                    language="text"
                )

        with st.expander("🚀  Bilgi üretimini başlat / durdur / izle", expanded=True):
            # v7.6.4: Üretim motoru v4.3'ün sınırlı ve güvenli arayüz entegrasyonu
            st.caption("v4.3 hibrit üretim motoru doğrudan bu çalışma alanından yönetilir. Paket sınırı uygulanır; mevcut notlar atlanır, üzerine yazılmaz. Kaynak erişim hataları kalıcı başarısız listesine eklenmez.")
            runner_path = BASE_DIR / "gurkan_ai_bilgi_uret_v7_7_1.py"
            topic_path = BASE_DIR / "konular.txt"
            log_path = BASE_DIR / "bilgi_uret_v7_7_0.log"
            process_meta_path = BASE_DIR / "bilgi_uret_v7_7_0_process.json"

            def _v766_pid_alive(pid):
                """F5/session yenilemesinden bağımsız olarak Windows PID durumunu kontrol et."""
                import subprocess
                try:
                    result = subprocess.run(
                        ["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"],
                        capture_output=True, text=True, timeout=5,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    )
                    output = (result.stdout or "") + (result.stderr or "")
                    return str(int(pid)) in output and "No tasks are running" not in output
                except Exception:
                    return False

            def _v766_read_process_meta():
                try:
                    data = json.loads(process_meta_path.read_text(encoding="utf-8"))
                    pid = int(data.get("pid", 0))
                    if pid > 0 and _v766_pid_alive(pid):
                        return data
                except Exception:
                    pass
                return None

            active_meta = _v766_read_process_meta()

            if not runner_path.exists():
                st.error("v7.7.0 üretim motoru bulunamadı. Paket içindeki gurkan_ai_bilgi_uret_v7_7_1.py dosyası uygulamayla aynı klasörde olmalı.")
            if not topic_path.exists():
                st.error("konular.txt bulunamadı. Paket içindeki konular.txt dosyası uygulamayla aynı klasörde olmalı.")

            with st.expander("🧠 Üretim motoru bağlantısı", expanded=False):
                st.caption("v4.3 hibrit motoru kullanılır: öncelikli başlıklar Qwen, diğer başlıklar kaynak metninden hızlı özet. Ağ hatalarında konu kalıcı başarısız olarak işaretlenmez.")
                st.text_input("LM Studio model API adı", value="qwen/qwen3-8b", key="uretim_lm_model")
                st.selectbox("Kaynak modu", ["api", "offline"], index=0,
                             format_func=lambda x: "Canlı Vikipedi API" if x == "api" else "Çevrimdışı arşiv",
                             key="uretim_source_mode")
                st.caption("Çevrimdışı arşiv ilk kullanımda büyük indirme gerektirebilir. İlk 10 notluk test için canlı API seçili bırakılabilir.")

            paket_secimi = st.selectbox(
                "Bu çalıştırmada üretilecek not sayısı",
                [10, 100, 250, 500, 750, 1000, 1500, 2000, 3000, 5000],
                index=0,
                format_func=lambda n: f"{n:,} not",
                key="v765_uretim_paket_secimi"
            )
            kalan_hedef = max(0, 33000 - int(not_sayisi or 0))
            gercek_paket = min(int(paket_secimi), kalan_hedef)
            st.info(f"Seçilen paket: {paket_secimi:,} · Hedefe kalan: {kalan_hedef:,} · Bu çalıştırmada üst sınır: {gercek_paket:,} not")
            c_start, c_status, c_stop = st.columns(3)
            with c_start:
                if st.button(f"▶️ Seçtiğim {paket_secimi:,} Notu Üret", type="primary", use_container_width=True,
                             disabled=(not runner_path.exists() or not topic_path.exists() or gercek_paket <= 0),
                             key="v765_start_generation"):
                    import subprocess
                    if st.session_state.get("v764_proc") and st.session_state["v764_proc"].poll() is None:
                        st.warning("Üretim zaten çalışıyor.")
                    else:
                        log_handle = open(log_path, "a", encoding="utf-8")
                        run_env = os.environ.copy()
                        run_env["GURKAN_VAULT"] = str(Path(st.session_state.get("uretim_vault_yolu", r"D:\\GURKANUS27 Yapay Zeka\\GURKAN_AI_Bilgi_Bankasi")).expanduser())
                        run_env["GURKAN_NOT_SUBFOLDER"] = str(st.session_state.get("uretim_not_yolu", "Bilgi")).strip() or "Bilgi"
                        run_env["GURKAN_LM_MODEL"] = str(st.session_state.get("uretim_lm_model", "qwen/qwen3-8b"))
                        run_env["GURKAN_SOURCE_MODE"] = str(st.session_state.get("uretim_source_mode", "api"))
                        proc = subprocess.Popen(
                            [sys.executable, "-u", str(runner_path), str(gercek_paket)],
                            cwd=str(BASE_DIR),
                            env=run_env,
                            stdout=log_handle,
                            stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                        )
                        st.session_state["v764_proc"] = proc
                        st.session_state["v764_log_handle"] = log_handle
                        process_meta_path.write_text(
                            json.dumps({"pid": proc.pid, "started_at": datetime.now().isoformat(),
                                        "package_size": gercek_paket}, ensure_ascii=False, indent=2),
                            encoding="utf-8"
                        )
                        st.success(f"Üretim başlatıldı. İşlem kimliği: {proc.pid}")
            with c_status:
                if st.button("🔄 Durumu / Logu Yenile", use_container_width=True, key="v767_refresh"):
                    st.rerun()
            with c_stop:
                aktif_proc = st.session_state.get("v764_proc")
                meta_pid = active_meta.get("pid") if active_meta else None
                process_is_running = (
                    (aktif_proc is not None and aktif_proc.poll() is None)
                    or (meta_pid is not None and _v766_pid_alive(meta_pid))
                )
                if st.button("⏹ Üretimi Durdur", use_container_width=True,
                             disabled=not process_is_running,
                             key="v767_stop_generation"):
                    try:
                        import subprocess
                        stop_pid = int(meta_pid or aktif_proc.pid)
                        result = subprocess.run(
                            ["taskkill", "/PID", str(stop_pid), "/T", "/F"],
                            capture_output=True, text=True, timeout=15,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                        )
                        if result.returncode == 0:
                            st.warning("Üretim durduruldu. Tamamlanmış notlar korunur.")
                        else:
                            st.error((result.stdout or "") + (result.stderr or "Durdurma komutu başarısız."))
                    except Exception as exc:
                        st.error(f"Durdurma işlemi başarısız: {exc}")
                    handle = st.session_state.pop("v764_log_handle", None)
                    if handle:
                        try:
                            handle.close()
                        except Exception:
                            pass
                    st.session_state["v764_proc"] = None
                    try:
                        process_meta_path.unlink(missing_ok=True)
                    except Exception:
                        pass
                    st.rerun()

            proc = st.session_state.get("v764_proc")
            if proc is not None and proc.poll() is None:
                st.info(f"Üretim sürüyor (PID {proc.pid}). F5 sonrası da PID dosyasından takip edilir.")
            elif active_meta:
                st.info(f"Üretim sürüyor (PID {active_meta['pid']}). Sayfayı yenilesen de işlem takibi korunur.")
            elif proc is not None:
                rc = proc.poll()
                if rc == 0:
                    st.success("Üretim işlemi tamamlandı.")
                else:
                    st.error(f"Üretim işlemi hata koduyla kapandı: {rc}.")
                handle = st.session_state.pop("v764_log_handle", None)
                if handle:
                    try:
                        handle.close()
                    except Exception:
                        pass
                st.session_state["v764_proc"] = None
                try:
                    process_meta_path.unlink(missing_ok=True)
                except Exception:
                    pass
            else:
                st.caption("Şu anda aktif üretim işlemi bulunamadı.")

            if log_path.exists():
                try:
                    log_text = log_path.read_text(encoding="utf-8", errors="replace")
                    st.text_area("Üretim günlüğü (son 12.000 karakter)", value=log_text[-12000:],
                                 height=260, key="v764_log_view")
                    st.download_button("📥 Üretim günlüğünü indir", data=log_text,
                                       file_name="bilgi_uret_v7_6_7.log", key="v764_log_download")
                except Exception as exc:
                    st.warning(f"Log okunamadı: {exc}")

        with st.expander("📝  Mevcut notları iyileştir", expanded=False):
            st.caption("Düzenleme önerisi ayrı dosyaya kaydedilir; orijinal not korunur.")
            vault_notes = Path(r"D:\\GURKANUS27 Yapay Zeka\\GURKAN_AI_Bilgi_Bankasi") / "Bilgi"
            note_files = sorted(vault_notes.glob("*.md")) if vault_notes.exists() else []
            if note_files:
                selected_note = st.selectbox("İncelenecek not", note_files, format_func=lambda p: p.stem,
                                             key="v764_note_select")
                original = selected_note.read_text(encoding="utf-8", errors="replace")
                revised = st.text_area("Düzenlenmiş taslak (orijinal korunur)", value=original,
                                       height=220, key="v764_note_draft")
                if st.button("💾 Öneriyi ayrı dosya olarak kaydet", key="v764_save_proposal"):
                    proposal = selected_note.with_name(selected_note.stem + ".review-proposal.md")
                    if proposal.exists():
                        st.error("Öneri dosyası zaten var; üzerine yazılmadı.")
                    else:
                        proposal.write_text(revised, encoding="utf-8")
                        st.success(f"Ayrı öneri dosyası kaydedildi: {proposal.name}")
            else:
                st.info("Not düzenleme alanı için bilgi bankası klasöründe .md notu bulunamadı veya klasör yolu erişilemiyor.")

        with st.expander("💬  Bilgi bankasına sor (kaynaklı cevap)", expanded=False):
            soru = st.text_input(
                "Bilgi bankasından kaynaklı cevap almak için sorunuzu yazın:",
                placeholder="Örn: Teknisyen kaç kW'a kadar proje hazırlayabilir?",
                key="rag_soru"
            )

            k_degeri = st.slider("Kaç kaynak kullanılsın? (K)", 1, 10, 5, key="rag_k")

            if st.button("🔍 Cevapla", type="primary", use_container_width=True):
                if soru:
                    with st.spinner("Bilgi bankası taranıyor ve cevap üretiliyor..."):
                        cevap, kaynaklar, hata = bilgi_bankasi_sor(soru, k_degeri)

                    if hata:
                        st.error(f"❌ Hata: {hata}")
                        if kaynaklar:
                            st.info("Kaynaklar yine de bulundu:")
                    elif cevap:
                        st.success("✅ Cevap üretildi")
                        st.markdown("### 💬 Cevap")
                        st.write(cevap)

                        if kaynaklar:
                            st.markdown("### 📚 Kaynaklar")
                            for i, k in enumerate(kaynaklar, 1):
                                with st.expander(f"{i}. [{k['klasor']}] {k['baslik']} (Benzerlik: {k['skor']:.2f})"):
                                    st.write(f"**URL:** {k['url']}")
                                    st.write(f"**Yol:** {k['yol']}")
                                    st.write(f"**İçerik Önizleme:** {k.get('govde', '')[:300]}...")
                    else:
                        st.warning("⚠️ Bilgi bankasında bu konuda yeterli bilgi bulunamadı.")
                        if kaynaklar:
                            st.info("En yakın kaynaklar:")
                            for i, k in enumerate(kaynaklar, 1):
                                st.caption(f"{i}. [{k['klasor']}] {k['baslik']} ({k['skor']:.2f})")
                else:
                    st.warning("Lütfen bir soru yazın.")

        with st.expander("⚙️  RAG ve model altyapısı", expanded=False):
            st.caption("İndeks ve model bağlantısı özeti")

            col1, col2 = st.columns(2)
            with col1:
                st.metric("İndeks Durumu", "Hazır" if not_sayisi > 0 else "Yok")
                st.metric("Son Güncelleme", datetime.now().strftime("%d.%m.%Y %H:%M"))
            with col2:
                st.metric("Model", "sentence-transformers (lokal)")
                st.metric("LLM", "LM Studio (qwen3-8b)")




    # ========================================================================
    # MODÜL 4: E-TICARET KATALOG Ajanı
    # ========================================================================
    elif modül == "4️⃣ E-Ticaret Katalog Ajanı":
        st.title(f"🛍️ GURKAN AI Hub {APP_VERSION} - E-Ticaret Katalog Ajanı")
        st.markdown("Ürün özelliklerini alıp SEO uyumlu açıklama üreten arayüz.")

        # Ürün bilgileri girişi
        col1, col2 = st.columns(2)
        with col1:
            urun_adi = st.text_input("Ürün Adı", placeholder="Örn: Laptop XYZ 15 inch")
        with col2:
            urun_ozellikleri = st.text_area("Ürün Özellikleri", placeholder="Örn: 15 inch ekran, Intel i7, 16GB RAM")

        col3 = st.columns(1)[0]
        with col3:
            hedef_kitle_platform = st.selectbox("Hedef Kitle/Platform (Trendyol/Instagram vb.)", ["Trendyol", "Instagram", "Amazon", "Etsy", "Sahibinden"], key="etiket_platform")

        if st.button("🚀 İçeriği Üret", type="primary"):
            if urun_adi:
                with st.spinner("Yapıma hazırlanıyor ve modelden yanıt alınıyor..."):
                    try:
                        client = get_ai_client()

                        prompt = f"""
Sen GURKAN AI Hub'un E-Ticaret Katalog Ajanısın. Aşağıdaki ürün bilgilerine dayanarak, SEO uyumlu, dikkat çekici, hashtag ve emoji içeren satış metni üret.

KURALLAR:
- Sadece verilen bilgilere dayan, yeni bilgi üretme
- Satış metninde en az 3 hashtag ve en az 1 emoji kullan
- Metin Türkçe olmalı
- Alıcıyı immédik eden bir "hook" (ilgi çekici başlangıç) içermeli
- Product name, features ve target platform/hedef kitaba odaklan

ÜRÜN BİLGİLERİ:
- Ürün Adı: {urun_adi}
- Ürün Özellikleri: {urun_ozellikleri if urun_ozellikleri else 'Belirtilmemiş'}
- Hedef Kitle/Platform: {hedef_kitle_platform}

SEO AÇIKLAMA:
"""

                        res = client.chat.completions.create(
                            model=get_model_name(),
                            messages=[{"role": "user", "content": prompt}],
                            temperature=0.3,
                            max_tokens=1200
                        )

                        generated_text = res.choices[0].message.content.strip()

                        st.success("✅ İçerik üretildi!")
                        st.markdown(generated_text)

                        # İndirme seçeneği
                        st.download_button(
                            label="📥 Metni .txt olarak indir",
                            data=generated_text,
                            file_name=f"katalog_metni_{urun_adi.replace(' ', '_')}.txt",
                            mime="text/plain",
                        )
                    except Exception as e:
                        st.error(f"❌ Model bağlantı hatası: {str(e)}")
                        st.info("LM Studio'nun açılıp çalıştığından emin olun.")
            else:
                st.error("Lütfen ürün adını girin.")

    # ========================================================================
    # MODÜL 5: RESMİ GAZETE Ajanı
    # ========================================================================
    elif modül == "5️⃣ Resmî Gazete Ajanı":
        st.title(f"📋 GURKAN AI Hub {APP_VERSION} - Resmî Gazete Ajanı")
        st.markdown("Mevzuat takibi, kayıt logu ve taslak erişimi.")

        # --- Sol üst: rg_takip_log.csv tablosu ---
        st.subheader("📝 rg_takip_log.csv - Son Kayıtlar")
        log_path = Path("rg_takip_log.csv")
        if log_path.exists():
            df_log = pd.read_csv(log_path, sep=";", encoding="utf-8-sig")
            # Tarih sütunını düzgün göster
            if "tarih" in df_log.columns:
                df_log["tarih"] = pd.to_datetime(df_log["tarih"], errors="coerce").dt.strftime("%d.%m.%Y")
            st.dataframe(df_log[["tarih", "rg_sayi", "baslik", "url", "anahtarlar", "taslak_dosya"]].dropna(how="all"), height=200)
        else:
            st.info("rg_takip_log.csv bulunamadı.")

        # --- Orta: rg_taslaklar/ozet .md dosyaları ---
        st.subheader("📄 rg_taslaklar/ozet - Özet Dosyaları")
        ozet_dir = Path("rg_taslaklar/ozet")
        if ozet_dir.is_dir():
            md_files = sorted(ozet_dir.glob("*.md"))
            if md_files:
                dosya_adi = st.selectbox("Özet dosyası seçin:", [f.name for f in md_files], key="ozet_select")
                selected_path = ozet_dir / dosya_adi
                if selected_path:
                    with open(selected_path, encoding="utf-8") as f:
                        content = f.read()
                    st.text_area("Özet içeriği", content, height=300, key="ozet_content")
                    col_md, col_txt = st.columns(2)
                    with col_md:
                        with open(selected_path, "rb") as f:
                            st.download_button("📥 .md indir", data=f, file_name=dosya_adi, mime="text/markdown", key="dl_md_ozet")
                    with col_txt:
                        txt_name = dosya_adi.replace(".md", ".txt")
                        with open(selected_path, "rb") as f:
                            st.download_button("📥 .txt indir", data=f, file_name=txt_name, mime="text/plain", key="dl_txt_ozet")
            else:
                st.info("Özet dosyası (.md) bulunamadı.")
        else:
            st.info("rg_taslaklar/ozet klasörü bulunamadı.")

        # --- Alt kısım: Anahtar kelime + rg_takip.py çalıştırma ---
        st.subheader("🔍 Resmî Gazete Kontrolü")
        filter_kelime = st.text_input("Filtre kelime (opsiyonel):", placeholder="Örn: elektrik", key="rg_filter")
        if st.button("🔍 Şimdi Resmî Gazete Kontrolü Yap (rg_takip.py)", type="primary"):
            with st.spinner("rg_takip.py çalıştırılıyor..."):
                try:
                    result = subprocess.run(
                        [sys.executable, str(BASE_DIR / "rg_takip.py")],
                        capture_output=True,
                        text=True,
                        cwd=str(BASE_DIR),
                        timeout=300
                    )
                    output_area = st.container()
                    with output_area:
                        if result.returncode == 0:
                            st.success("✅ rg_takip.py başarıyla tamamlandı!")
                            # Çıktıyı satır satır göster
                            for line in result.stdout.split("\n"):
                                if line.strip():
                                    st.text(line)
                            # Log CSV'i güncellendiğini varsayalım ve tabloyu yenileyelim
                            st.rerun()
                        else:
                            st.error("❌ rg_takip.py hata verdi.")
                            for line in result.stderr.split("\n"):
                                if line.strip():
                                    st.text(f"HATA: {line}")
                except Exception as e:
                    st.error(f"❌ subprocess hatası: {str(e)}")

        # Eski mevzuat arama (koruma altı)
        st.markdown("---")
        arama_kelimesi = st.text_input("Arama Kelimesi", placeholder="Örn: karma yarar veya tedbirler", key="resmi_arama_2")
        tarih_araligi = st.date_input("Tarih Aralığı", value=(datetime.now() - timedelta(days=30), datetime.now()), key="resmi_tarih_2")

        if st.button("🔍 Mevzuat Ara", type="primary"):
            if arama_kelimesi:
                with st.spinner("Mevzuat bilgileri deneniyor..."):
                    sonuclar = f"""
# Mevzuat Arama Sonuçları

**Aranan Kelime:** {arama_kelimesi}
**Tarih Aralığı:** {tarih_araligi[0].strftime('%d.%m.%Y')} - {tarih_araligi[1].strftime('%d.%m.%Y')}

## Bulunan Kayıtlar

1. [Karya 1] Karma Yarar Principles - 2023/2024 Yılı
   - Tarih: 15.01.2024
   - Durum: Aktif
   - Özet: ... (özet metni)

2. [Karya 2] Tedbirler Yönetmeliliği
   - Tarih: 20.03.2024
   - Durum: Aktif
   - Özet: ... (özet metni)

3. [Karya 3] İlgili Gazete Hatırlatması
   - Tarih: 05.05.2024
   - Durum: Eski
   - Özet: ... (özet metni)

*Otoleştirilmiştir: GURKAN AI Hub {APP_VERSION}*
"""
                st.info(f"'{arama_kelimesi}' için sonuç bulundu.")
                st.markdown(sonuclar)
                st.download_button(
                    label="📥 Sonuçları .txt olarak indir",
                    data=sonuclar,
                    file_name="mevzuat_sonuçları.txt",
                    mime="text/plain",
                )
            else:
                st.error("Lütfen arama kelimesi girin.")


# ========================================================================
    # MODÜL 6: WHATSAPP & MÜŞTERİ İLETİŞIM Ajanı
    # ========================================================================
    elif modül == "6️⃣ WhatsApp & Müşteri İletişim Ajanı":
        st.markdown("Müşteriden gelen mesaj/şikayet analiz ve ikna edici yanıt generation.")

        # Mesaj girişi
        with st.expander("📝 Mesaj / Şikayet Metni", expanded=True):
            message_text = st.text_area(
                "Müşteriden gelen mesajı veya şikayeti buraya yapıştırın:",
                placeholder="Örn: ürün gelmedi, hizmet kalitesiz, iade istiyorum...",
                key="whatsapp_msg"
            )

        # Sektör ve Ton seçimi
        col1, col2 = st.columns(2)
        with col1:
            sektor = st.selectbox(
                "Sektör Seçin:",
                ["Klinik/Diş", "E-Ticaret", "Emlak", "Kurumsal B2B"],
                key="whatsapp_sektor"
            )
        with col2:
            ton = st.selectbox(
                "Yanıp Tonu:",
                ["İşbirlikçi", "Katı", "Empatik", "Urgente"],
                key="whatsapp_ton"
            )

        if st.button("🚀 İkna Edici Yanıt Üret", type="primary", use_container_width=True):
            if not message_text:
                st.error("Lütfen bir mesaj/şikayet metni girin.")
            else:
                try:
                    client = get_ai_client()

                    tone_descriptions = {
                        "İşbirlikçi": "profesyonel ve işbirlikçi bir ton",
                        "Katı": "kıdt andaki ve net bir ton",
                        "Empatik": "empatik ve anlayışlı bir ton",
                        "Urgente": "urgent and direct tone",
                    }

                    prompt = f"""
    GURKAN AI olarak, aşağıdaki müşteri mesajına {tone_descriptions[ton]} olarak yanıt ver.

    SEKTÖR: {sektor}
    MESAJ: {message_text}

    KURALLAR:
    - Sadece müşteri mesajına yanıt ver, ekstra analiz yapma
    - Müşterinin sorununu kabul et ve çözüm öner
    - İkna edici ve profesyonel dil kullan
    - LM Studio'nun qwen/qwen3-8b modeliyle üret
    - Cevabı sadece metin olarak ver, markdown formatting ekleme

    YANIT:
    """

                    res = client.chat.completions.create(
                        model=get_model_name(),
                        messages=[{"role": "user", "content": prompt}],
                        temperature=0.3,
                        max_tokens=800
                    )

                    generated_response = res.choices[0].message.content.strip()

                    st.success("✅ Yanıt üretildi!")
                    st.markdown("### 📤 Önerilen Yanıt:")
                    st.write(generated_response)

                    # .txt indirme butonu
                    st.download_button(
                        label="📥 Yanıtı .txt olarak indir",
                        data=generated_response,
                        file_name=f"whatsapp_yanit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                        mime="text/plain",
                    )

                except Exception as e:
                    st.error(f"❌ Model bağlantı hatası: {str(e)}")
                    st.info("LM Studio'nun açılıp çalıştığından emin olun.")

    # ========================================================================
    # MODÜL 7: SÖZLEŞME & FATURA ANALİZ Ajanı
    # ========================================================================
    elif modül == "7️⃣ Sözleşme & Fatura Analiz Ajanı":
        st.title(f"📄 GURKAN AI Hub {APP_VERSION} - Sözleşme & Fatura Analiz Ajanı")
        st.markdown("Yapıştırabileceğiniz sözleşme/fatura metni veya görsel yükleme alanı.")

        # Metin girişi alanı
        with st.expander("📝 Metin Girişi", expanded=True):
            contract_text = st.text_area(
                "Sözleşme veya fatura metnini buraya yapıştırın:",
                placeholder="Sözleşme metni, fatura detayları veya ilgili metin buraya gelecek...",
                key="contract_text_input"
            )

        # Görsel/upload girişi
        with st.expander("📤 Görsel Yükle (OCR)", expanded=False):
            uploaded_file = st.file_uploader(
                "Sözleşme/fatura görselini yükle (.png, .jpg):",
                type=["png", "jpg", "jpeg"],
                key="contract_image_upload"
            )

            ocr_available = False
            try:
                import rapidocr_onnxruntime
                ocr_available = True
                st.success("✅ rapidocr_onnxruntime mevcut")
            except ImportError:
                st.info("ℹ️ rapidocr_onnxruntime bulunamadı, sadece metin girişi kullanılacak")

        if st.button("🚀 Analiz Başlat", type="primary", use_container_width=True):
            # Metni çıkar
            full_text = ""

            if contract_text:
                full_text = contract_text

            if uploaded_file and ocr_available:
                try:
                    from rapidocr_onnxruntime import RapidOCR
                    result = RapidOCR()(uploaded_file)
                    # result formatı: (text, score, box)
                    if result and len(result) > 0:
                        extracted_text = result[0][0] if isinstance(result[0], tuple) else str(result[0])
                        full_text = extracted_text if extracted_text else full_text
                        st.success(f"✅ OCR ile {len(extracted_text)} karakter çıkarıldı")
                except Exception as e:
                    st.warning(f"⚠️ OCR hatası: {str(e)}, metin girişi kullanılıyor")

            if not full_text:
                st.error("Lütfen metin girin veya görsel yükleyin.")
            else:
                try:
                    client = get_ai_client()

                    prompt = f"""
    Sen GURKAN AI olarak, aşağıdaki sözleşme/fatura metnini analiz et.

    KURALLAR:
    - Sadece verilen metne dayan, yeni bilgi üretme
    - Aşağıdaki üç başlık altında çıktı ver:

    a) BELGE ÖZETİ: Metnin temel amacını ve türünü (sözleşme/fatura) 2-3 cümleyle özetle.

    b) RİSKLİ MADDELER / DİKAT EDİLECEKLER: Metin içindeki riskli koşullar, yükümlülükler veya dikkat edilmesi gereken noktaları madde madde listele. Eğer riskli içerik yoksa "Riskli içerik bulunamadı" yaz.

    c) ÖNEMLİ TARİHLER ve TUTARLAR: Metin içinde geçen kritik tarihler (son teslim, ödeme sonları vb.) veNumeric (miktar, fiyat, indirim vb.) bilgileri. Formatı: "Tarih: GG.AA.YYYY - Açıklama" ve "Tutar: XXX TL - Açıklama". Eğer ilgili info yoksa "Bulunamadı" yaz.

    Metin:
    {full_text}

    ÇIKTI FORMATI:
    ---
    a) BELGE ÖZETİ:
    [özet metni]

    b) RİSKLİ MADDELER / DİKAT EDİLECEKLER:
    - [riskli madde 1]
    - [riskli madde 2]
    - ...

    c) ÖNEMLİ TARİHLER ve TUTARLAR:
    Tarih: [tarih] - [açıklama]
    Tutar: [tutar] - [açıklama]
    ---

    Not: Eğer bir bölümde ilgili içerik yoksa tamamen o başlığının altına "Bulunamadı" yaz.
    """

                    res = client.chat.completions.create(
                        model=get_model_name(),
                        messages=[{"role": "user", "content": prompt}],
                        temperature=0.3,
                        max_tokens=1500
                    )

                    analysis_result = res.choices[0].message.content.strip()

                    st.success("✅ Analiz tamamlandı!")
                    st.markdown("### 📊 Analiz Sonuçları:")
                    st.markdown(analysis_result)

                    # .md ve .txt indirme butonları
                    col_md, col_txt = st.columns(2)
                    with col_md:
                        st.download_button(
                            label="📥 .md olarak indir",
                            data=analysis_result,
                            file_name=f"sozlesme_analizi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                            mime="text/markdown",
                        )
                    with col_txt:
                        st.download_button(
                            label="📥 .txt olarak indir",
                            data=analysis_result,
                            file_name=f"sozlesme_analizi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                            mime="text/plain",
                        )

                except Exception as e:
                    st.error(f"❌ Model bağlantı hatası: {str(e)}")
                    st.info("LM Studio'nun açılıp çalıştığından emin olun.")


    # ========================================================================
    # MODÜL 8: STOK & AZALAN ÜRÜN UYARISI
    # ========================================================================
    elif modül == "8️⃣ Stok & Azalan Ürün Uyarısı":
        st.title(f"📦 GURKAN AI Hub {APP_VERSION} - Stok & Azalan Ürün Uyarısı")
        st.markdown("Ürün stok seviyesini takip ve azalan stok uyarıları oluşturan älâ.")

        # Ürün girişi
        col1, col2 = st.columns(2)
        with col1:
            urun_adi = st.text_input("Ürün Adı", placeholder="Örn: Laptop XYZ")
        with col2:
            stok_adedi = st.number_input("Mevcut Stok Adedi", min_value=0, value=10, step=1)

        # Uyarı eşiği
        esik_degeri = st.number_input("Azalan Stok Eşik Değeri", min_value=0, value=5, step=1)

        if st.button("📊 Stok Stratejisi Üret", type="primary"):
            if urun_adi:
                with st.spinner("Qwen3 ile stok analizi ve strateji üretiliyor..."):
                    try:
                        client = get_ai_client()

                        prompt = f"""
Sen GURKAN AI Hub'un Stok Yönetimi Asistanısın. Aşağıdaki ürün stok bilgilerine dayanarak, stok stratejisi ve acil durum planı üret.

KURALLAR:
- Sadece verilen stok bilgilerine dayan, yeni ürün bilgisi üretme
- Stoğun kritik seviyede olup olmadığını belirle (stok <= {esik_degeri})
- Eğer stok azalan ise: 3 adet acil durum eylemi ve öncelik sırasını ver
- Eğer stok yeterliyse: bakım önerisi ve kontrol tarihini ver
- Turkish dilinde, professional ton kullan
- Sonuçları yapılandırılmış bir liste halinde ver

ÜRÜN BİLGİLERİ:
- Ürün Adı: {urun_adi}
- Mevcut Stok Adedi: {stok_adedi}
- Azalan Stok Eşik Değeri: {esik_degeri}

STOK ANALİZİ:
"""

                        res = client.chat.completions.create(
                            model=get_model_name(),
                            messages=[{"role": "user", "content": prompt}],
                            temperature=0.3,
                            max_tokens=800
                        )

                        analysis_result = res.choices[0].message.content.strip()

                        st.success("✅ Stok analizi tamamlandı!")
                        st.markdown("### 📊 Stok Analizi Sonuçları:")
                        st.markdown(analysis_result)

                        # İndirme seçeneği
                        st.download_button(
                            label="📥 Stratejiyi .txt olarak indir",
                            data=analysis_result,
                            file_name=f"stok_strategisi_{urun_adi.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                            mime="text/plain",
                        )
                    except Exception as e:
                        st.error(f"❌ Model bağlantı hatası: {str(e)}")
                        st.info("LM Studio'nun açılıp çalıştığından emin olun.")
            else:
                st.error("Lütfen ürün adını girin.")


    # ========================================================================
    # MODÜL 9: SOSYAL MEDYA PLANLAYICI
    # ========================================================================
    elif modül == "9️⃣ Sosyal Medya Planlayıcısı":
        st.title(f"📱 GURKAN AI Hub {APP_VERSION} - Sosyal Medya Planlayıcısı")
        st.markdown("Ürün/konu ve platform seçimine göre viral içerikli sosyal medya metni ve hashtagler üreten älâ.")

        # Girişler
        col1, col2 = st.columns(2)
        with col1:
            urun_konu = st.text_input("Ürün Adı / Konu", placeholder="Örn: Laptop XYZ veya Teknoloji güncellemesi")
        with col2:
            platform = st.selectbox("Platform Seçin", ["Twitter/X", "LinkedIn", "Instagram", "Facebook", "TikTok"], key="social_platform")

        if st.button("🚀 İçerik Üret", type="primary"):
            if urun_konu:
                with st.spinner("Qwen3 ile viral içerik üretiliyor..."):
                    try:
                        client = get_ai_client()

                        prompt = f"""
Sen GURKAN AI Hub'un Sosyal Medya Uzmanısın. Aşağıdaki ürün/konu ve platform bilgisine dayanarak, o platforma özgü viral, ilgi çekici sosyal medya metni ve hashtagler üret.

KURALLAR:
- Sadece verilen ürün/konuya dayan, yeni fikir üretme
- Platformun standart formatına ve kısıtlamalarına uyulmalı
- Metin Kusursuz Türkiye Türkçesi kullan, 'işletmeninizi' gibi ek tekrarları yapma ve çıktıya asla [METIN] gibi köşeli parantez etiketleri koyma
- En az 3 hashtag ve en az 1 emoji kullan
- Alıcıyı immediate eden bir "hook" (ilgi çekici başlangıç) içermeli
- Engagement (interaction) teşvik eden bir CTA (Call to Action) ekle
- Sonuçları yapılandırılmış olarak ver: [METIN] ve [HASHTAGLER] etiketlerini Python ile temizle

ÜRÜN/KONU BİLGİSİ:
- Ürün/Konu: {urun_konu}
- Platform: {platform}

SOSYAL MEDYA ÇIKTI:
"""

                        res = client.chat.completions.create(
                            model=get_model_name(),
                            messages=[{"role": "user", "content": prompt}],
                            temperature=0.3,
                            max_tokens=1000
                        )

                        result = res.choices[0].message.content.strip()

                        # Sonucu metin ve hashtaglere ayır
                        if "[HASHTAGLER]" in result:
                            parts = result.split("[HASHTAGLER]")
                            metin = parts[0].strip()
                            hashtagler = parts[1].strip()
                        else:
                            metin = result
                            hashtagler = ""

                        # Python ile temizlik: [METİN] kaldır ve "işletmeninizi/İşletmenizi" düzelt
                        metin = metin.replace("[METIN]", "").strip()
                        metin = metin.replace("İşletmeninizi", "İşletmenizi").replace("işletmeninizi", "işletmenizi")

                        st.success("✅ Sosyal medya içeriği üretildi!")
                        st.markdown("### 📝 Yazılacak Metin:")
                        st.write(metin)
                        st.markdown("### # Hashtagler:")
                        st.write(hashtagler)

                        # İndirme seçeneği
                        tam_metin = f"{metin}\n\n{hashtagler}"
                        st.download_button(
                            label="📥 İçeriği .txt olarak indir",
                            data=tam_metin,
                            file_name=f"sosyal_media_{urun_konu.replace(' ', '_')}_{platform.lower().replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                            mime="text/plain",
                        )
                    except Exception as e:
                        st.error(f"❌ Model bağlantı hatası: {str(e)}")
                        st.info("LM Studio'nun açılıp çalıştığından emin olun.")
            else:
                st.error("Lütfen ürün/ad konu girin.")


    # ========================================================================
    # MODÜL 10: B2B RAKİP & FİYATLANDIRMA STRATEJİSİ AJANI
    # ========================================================================
    elif modül == "🔟 B2B Rakip & Fiyatlandırma Stratejisi Ajanı":
        st.title(f"📊 GURKAN AI Hub {APP_VERSION} - B2B Rakip & Fiyatlandırma Stratejisi")
        st.markdown(
            "Rakiplerden topladığın gerçek fiyatları, kendi maliyetini ve hedef marjını "
            "karşılaştırarak şeffaf bir fiyatlandırma taslağı oluştur."
        )
        st.info(
            "Bu modül otomatik piyasa taraması yapmaz. Rakip fiyatlarını sen girersin; "
            "sistem yalnızca girilen veriler üzerinden hesaplama yapar."
        )

        col_a, col_b = st.columns(2)
        with col_a:
            urun_hizmet = st.text_input("Ürün / hizmet adı", placeholder="Örn. Aylık sosyal medya yönetimi")
            maliyet = st.number_input("Birim hizmet maliyeti (₺)", min_value=0.0, value=1000.0, step=100.0)
            hedef_marj = st.slider("Hedef brüt kâr marjı (%)", min_value=0, max_value=90, value=35, step=1)
        with col_b:
            fiyatlandirma_modeli = st.selectbox(
                "Fiyatlandırma yaklaşımı",
                ["Değer odaklı", "Rekabetçi", "Penetrasyon (pazara giriş)", "Premium"]
            )
            pazar_notu = st.text_area(
                "Hedef müşteri / pazar notu",
                placeholder="Örn. 5-20 çalışanlı yerel işletmeler; hızlı destek bekliyorlar."
            )
            para_birimi = st.selectbox("Para birimi", ["₺ TRY", "$ USD", "€ EUR"])

        st.subheader("Rakip fiyatları")
        rakipler = []
        for i in range(1, 4):
            with st.expander(f"Rakip {i}", expanded=(i == 1)):
                c1, c2, c3 = st.columns([1.2, 1, 1])
                with c1:
                    ad = st.text_input(f"Rakip / firma adı {i}", key=f"rakip_ad_{i}")
                with c2:
                    fiyat = st.number_input(
                        f"Karşılaştırılabilir fiyat {i}", min_value=0.0, value=0.0,
                        step=100.0, key=f"rakip_fiyat_{i}"
                    )
                with c3:
                    kapsam = st.text_input(
                        f"Fiyatın kapsamı {i}", key=f"rakip_kapsam_{i}",
                        placeholder="Aylık / proje / adet"
                    )
                if ad.strip() and fiyat > 0:
                    rakipler.append({"Rakip": ad.strip(), "Fiyat": float(fiyat), "Kapsam": kapsam.strip()})

        hesapla = st.button("🧮 Fiyatlandırmayı Hesapla", type="primary", use_container_width=True)
        if hesapla:
            if not urun_hizmet.strip():
                st.error("Önce ürün veya hizmet adını gir.")
            elif hedef_marj >= 100:
                st.error("Hedef marj geçersiz.")
            else:
                maliyet_fiyat = maliyet / (1 - hedef_marj / 100) if hedef_marj < 100 else 0
                rakip_fiyatlar = [r["Fiyat"] for r in rakipler]
                rakip_ort = float(np.mean(rakip_fiyatlar)) if rakip_fiyatlar else None
                rakip_min = min(rakip_fiyatlar) if rakip_fiyatlar else None
                rakip_max = max(rakip_fiyatlar) if rakip_fiyatlar else None

                m1, m2, m3 = st.columns(3)
                m1.metric("Hedef marjı sağlayan taban fiyat", f"{para_birimi} {maliyet_fiyat:,.2f}")
                m2.metric("Girilen rakip sayısı", len(rakipler))
                m3.metric(
                    "Rakip fiyat ortalaması",
                    f"{para_birimi} {rakip_ort:,.2f}" if rakip_ort is not None else "Veri yok"
                )

                if rakipler:
                    st.dataframe(pd.DataFrame(rakipler), use_container_width=True, hide_index=True)
                    st.caption(
                        f"Rakip fiyat aralığı: {para_birimi} {rakip_min:,.2f} – "
                        f"{para_birimi} {rakip_max:,.2f}. Karşılaştırmanın geçerli olması için "
                        "paket kapsamı ve fiyat dönemleri aynı olmalı."
                    )
                else:
                    st.warning("Rakip fiyatı girilmedi. Şimdilik yalnızca maliyet ve hedef marj hesabı yapıldı.")

                onerilen = maliyet_fiyat
                gerekce = "Öneri yalnızca maliyet ve hedef brüt marj üzerinden hesaplandı."
                if rakip_ort is not None:
                    if fiyatlandirma_modeli == "Rekabetçi":
                        onerilen = max(maliyet_fiyat, rakip_ort * 0.98)
                        gerekce = "Rekabetçi yaklaşım: rakip ortalamasına yakın, ancak hedef marj tabanının altına inmeyen fiyat."
                    elif fiyatlandirma_modeli == "Penetrasyon (pazara giriş)":
                        onerilen = max(maliyet_fiyat, rakip_ort * 0.90)
                        gerekce = "Pazara giriş yaklaşımı: rakip ortalamasının yaklaşık %10 altı hedeflendi; maliyet-marj tabanı korunuyor."
                    elif fiyatlandirma_modeli == "Premium":
                        onerilen = max(maliyet_fiyat, rakip_ort * 1.10)
                        gerekce = "Premium yaklaşım: rakip ortalamasının yaklaşık %10 üzeri hedeflendi; yüksek fiyatı destekleyen değer kanıtı gerekir."
                    else:
                        onerilen = max(maliyet_fiyat, rakip_ort)
                        gerekce = "Değer odaklı yaklaşım: rakip ortalaması referans alındı; fiyatın müşteri değerine göre doğrulanması gerekir."

                st.subheader("Önerilen fiyat taslağı")
                st.metric("Önerilen birim fiyat", f"{para_birimi} {onerilen:,.2f}")
                st.write(gerekce)
                st.caption(
                    "Bu sonuç otomatik piyasa gerçeği veya kesin ticari tavsiye değildir. "
                    "Vergi, komisyon, operasyonel gider, kapasite, ödeme vadesi ve paket kapsamı ayrıca değerlendirilmelidir."
                )

                rapor_satirlari = [
                    f"# B2B Fiyatlandırma Raporu",
                    f"- Ürün/hizmet: {urun_hizmet}",
                    f"- Yaklaşım: {fiyatlandirma_modeli}",
                    f"- Maliyet: {para_birimi} {maliyet:,.2f}",
                    f"- Hedef brüt marj: %{hedef_marj}",
                    f"- Marj taban fiyatı: {para_birimi} {maliyet_fiyat:,.2f}",
                    f"- Önerilen fiyat: {para_birimi} {onerilen:,.2f}",
                    f"- Rakip ortalaması: {para_birimi} {rakip_ort:,.2f}" if rakip_ort is not None else "- Rakip ortalaması: Veri yok",
                    f"- Gerekçe: {gerekce}",
                    f"- Pazar notu: {pazar_notu or 'Belirtilmedi'}",
                    "",
                    "## Girilen rakip verileri",
                ]
                for r in rakipler:
                    rapor_satirlari.append(f"- {r['Rakip']}: {para_birimi} {r['Fiyat']:,.2f} ({r['Kapsam'] or 'Kapsam belirtilmedi'})")
                rapor_satirlari.extend([
                    "",
                    "Not: Rapor yalnızca kullanıcı tarafından girilen verilere dayanır; fiyatlar doğrulanmış piyasa verisi olarak sunulmaz."
                ])
                rapor = "\n".join(rapor_satirlari)
                st.download_button(
                    "📥 Fiyatlandırma raporunu indir",
                    data=rapor,
                    file_name=f"b2b_fiyatlandirma_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                    mime="text/markdown"
                )


if __name__ == "__main__":
    main()

