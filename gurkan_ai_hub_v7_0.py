"""
GURKAN AI Hub v7.0 - B2B Müşteri Veri ve Teklif/Rapor Üretim Modülü
Excel/Bilgi bankası müşteri verilerini analiz eder, segmentasyon yapar ve
otomasyonlu teklif/rapor dosyaları üretir.

Özellikler:
- Müşteri verisi/Excel dosyası okuma ve temizleme
- Müşteri segmentasyonu ve skorlama
- Otomasyonlu teklif/talep raporu oluşturma
- KPI ve istatistiksel özetler
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import json
import streamlit as st


# --- Müşteri Verisi Yönetimi ---

def musteri_veri_yukle(dosya_yolu: str) -> pd.DataFrame:
    """CSV veya Excel dosyasından müşteri verisini yükle ve temizle."""
    path = Path(dosya_yolu)
    if not path.exists():
        raise FileNotFoundError(f"Dosya bulunamadı: {dosya_yolu}")

    # Dosya türüne göre uygun okuyucu seç
    if path.suffix.lower() == '.csv':
        df = pd.read_csv(path)
    else:
        df = pd.read_excel(path)

    # Temizleme: Boş değerleri doldur, tip dönüşümleri
    df = df.fillna({
        "Şirket": "",
        "Bölüm": "",
        "İlgili Kişi": "",
        "Puan": 0,
        "Potansiyel": "Bilinmiyor",
    })

    # Sayısal alanlar
    if "Puan" in df.columns:
        df["Puan"] = pd.to_numeric(df["Puan"], errors="coerce").fillna(0).astype(int)
    if "Potansiyel" in df.columns:
        df["Potansiyel"] = pd.to_numeric(df["Potansiyel"], errors="coerce")

    # Tarih alanları (varsa)
    for col in df.columns:
        if "tarih" in col.lower() or "tarih" in col:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    return df


# --- Müşteri Segmentasyonu ---

def musteri_segmentle(df: pd.DataFrame, puan_entrance: int = 0) -> dict:
    """Müşterileri puana ve potansiyeye göre segmentlere ayır."""
    segments = {
        "Yüksek": [],
        "Orta": [],
        "Düşük": [],
    }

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


# --- Otomasyonlu Teklif Oluşturma ---

def teklif_olustur(musteri: dict, hizmet_tipi: str = "Standart Hizmet") -> dict:
    """Bir müşteriye özel teklif metni ve detayları oluştur."""
    firma_adi = musteri.get("Şirket", "Bilinmiş Firma")
    ilgili_kisi = musteri.get("İlgili Kişi", "Yetkili")
    puan = musteri.get("Puan", 0)
    potansiyel = musteri.get("Potansiyel", 0)

    # Teklif şablonu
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

Sayın {musteri.get("ilgili_kisi", musteri.get("ad", "Yetkili"))},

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


# --- Otomasyonlu Rapor Oluşturma ---

def rapor_olustur(df: pd.DataFrame, rapor_tipi: str = "genel") -> dict:
    """Müşteri verilerine dayanarak istatistiksel rapor oluştur."""
    if df.empty:
        return {"hata": "Boş veri çerçevesi, rapor üretilemiyor."}

    toplam_musteri = len(df)
    ortalama_puan = df["Puan"].mean() if "Puan" in df.columns else 0
    segmentler = musteri_segmentle(df)

    # Kategori bazlı dağılım
    if "Bölüm" in df.columns:
        bolum_dagilimi = df["Bölüm"].value_counts().to_dict()
    else:
        bolum_dagilimi = {}

    # Potansiyel dağılımı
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


# --- Ana İş Akışı ---

def hub_ana_dongu(excel_dosyasi: str = None, output_klasoru: str = "./hub_output") -> dict:
    """Hub modülünün ana iş akışı: veri yükleme → segmentasyon → rapor/teklif üretimi."""
    output_path = Path(output_klasoru)
    output_path.mkdir(parents=True, exist_ok=True)

    # Veri yükleme
    if excel_dosyasi:
        df = musteri_veri_yukle(excel_dosyasi)
    else:
        # Demo veri (test amacıyla)
        df = pd.DataFrame({
            "Şirket": ["A Ltd", "B GmbH", "C Inc", "D Co", "E A.Ş."],
            "Bölüm": ["Yazılım", "Muhasebe", "Yazılım", "Pazarlama", "Muhasebe"],
            "İlgili Kişi": ["Ali Veli", "Ayşe K.", "Mehmet H.", "Fatma T.", "Kerem S."],
            "Puan": [9, 5, 7, 3, 6],
            "Potansiyel": [9.5, 4.5, 8.0, 2.0, 5.5],
        })

    # Segmentasyon
    segmentler = musteri_segmentle(df, puan_entrance=5)

    # Rapor oluştur
    rapor = rapor_olustur(df, rapor_tipi="b2b_analizi")

    # Kaydet
    rapor_dosyasi = raporu_yazdir(rapor, output_path / "b2b_rapor.json")

    # Yüksek potansiyel müşteriler için teklifler üret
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
        "segment_dagilimi": {k: len(v) for k, v in segmentler.items()},
        "rapor_dosyasi": str(rapor_dosyasi),
        "teklif_sayisi": len(teklifler),
        "teklifler": teklifler,
    }


# --- Streamlit UI: Oluşturulan Teklifler Bölümü ---

def teklifleri_goster():
    """Hub_output klasöründeki teklif_*.json dosyalarını okup Streamlit expander'larında gösterir."""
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
        except Exception as e:
            st.error(f"{teklif_dosyası} okunurken hata: {e}")


if __name__ == "__main__":
    # Streamlit uygulaması
    st.set_page_config(page_title="GURKAN AI Hub v7.0", page_icon="🤝")
    st.title("GURKAN AI Hub v7.0 - B2B Müşteri Analizi")

    # Sol menü / navigation
    sayfa = st.sidebar.selectbox("Sayfa", ["Ana Sayfa", "Teklifler", "Raporlar", "Segmentasyon"])

    if sayfa == "Teklifler":
        st.header("Oluşturulan Teklifler")
        teklifleri_goster()
    elif sayfa == "Raporlar":
        st.header("Raporlar")
        st.info("Rapor sayfası henüz implementasyonda.")
    elif sayfa == "Segmentasyon":
        st.header("Müşteri Segmentasyonu")
        st.info("Segmentasyon arayüzü için Excel dosyası yükleyebilirsiniz.")
    else:
        # Ana Sayfa
        st.write("""
        ## GURKAN AI Hub v7.0
        B2B müşteri veri analizi, segmentasyon ve otomasyonlu teklip/rapor üretim modülü.

        Sol menüden navigasyon yapabilir ya da aşağıdaki butona tıklayarak doğrudan teklifleri görebilirsiniz.
        """)
        if st.button("Teklifleri Göster"):
            teklifleri_goster()
