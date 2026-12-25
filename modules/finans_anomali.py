"""Modul 11: Finans & Anomali Analiz Motoru
CSV/XLSX dosyalarını yükleyerek temel istatistikler, sapma tespiti yapar ve AI yönetici raporu üretir.
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import json
import warnings
warnings.filterwarnings("ignore")


def dosya_yukle() -> pd.DataFrame:
    """CSV veya Excel dosyasından veri yükle."""
    uploaded = st.file_uploader("Finans veri dosyası yükle (CSV/XLSX)", type=["csv", "xlsx"])
    if uploaded is None:
        raise FileNotFoundError("Dosya yüklenmedi.")
    df = pd.read_csv(uploaded) if uploaded.name.endswith(".csv") else pd.read_excel(uploaded)
    return df


def temel_istatistikler(df: pd.DataFrame) -> dict:
    """Veri seti üzerinde temel istatistik hesapla."""
    sayi_sutunları = df.select_dtypes(include=[np.number]).columns
    istatistik = {
        "satır_sayısı": df.shape[0],
        "sütun_sayısı": df.shape[1],
        "sayısal_sütun_sayısı": len(sayi_sutunları),
        "ortalama": df[sayi_sutunları].mean().mean() if len(sayi_sutunları) > 0 else 0,
        "medyan": df[sayi_sutunları].median().mean() if len(sayi_sutunları) > 0 else 0,
        "standart_sapma": df[sayi_sutunları].std().mean() if len(sayi_sutunları) > 0 else 0,
    }
    return istatistik


def anomali_tespiti(df: pd.DataFrame, z_ebkigi: float = 2.0) -> pd.DataFrame:
    """Z-score kullanarak sayısal sütunlardaki anomali/aykırı değerleri tespit et."""
    sayi_df = df.select_dtypes(include=[np.number])
    if sayi_df.empty:
        return pd.DataFrame()
    z = (sayi_df - sayi_df.mean()) / sayi_df.std()
    aykiri = (z.abs() > z_ebkigi).any(axis=1)
    return df[aykiri]


def grafik_ciz(df: pd.DataFrame, sutun: str):
    """Basit bir çizgi grafik (Streamlit'de gösterilmek üzere)."""
    st.line_chart(df[sutun])


def rapor_olustur(istatistik: dict, anomali_sayisi: int) -> str:
    """AI yöneticisine gönderilecek özet raporu metni."""
    zaman = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rapor = f"""
📊 **Finans & Anomali Analiz Raporu**
**Oluşturulma:** {zaman}

**Veri Özeti:**
- Toplam İşlem: {istatistik.get('satır_sayısı', 0)} kayıt
- Sayısal Sütun Sayısı: {istatistik.get('sayısal_sütun_sayısı', 0)}
- Ortalama Değer: {istatistik.get('ortalama', 0):.2f}
- Medyan: {istatistik.get('medyan', 0):.2f}

**Anomali Tespiti:**
- Tespit Edilen Aykırı Değer: {anomali_sayisi} işlem

**Öneriler:**
- Aykırı değerlerin kaynağı araştırılmalı.
- Risk faktörleri değerlendirilmelidir.
"""
    return rapor.strip()


def main():
    st.title("📈 Finans & Anomali Analiz Motoru")
    try:
        df = dosya_yukle()
        st.subheader("Yüklü Veri Özeti")
        st.dataframe(df.head())

        istatistik = temel_istatistikler(df)
        st.write("Temel İstatistikler:", istatistik)

        st.subheader("🔍 Anomali Tespiti")
        z = st.slider("Z-Skoru Eşiği", 1.0, 4.0, 2.0)
        anomali = anomali_tespiti(df, z_ebkigi=z)
        st.write(f"Tespit edilen anomali sayısı: {len(anomali)}")
        if not anomali.empty:
            st.dataframe(anomali)

        st.subheader("📊 Veri Grafikleri")
        sayi_sutunları = df.select_dtypes(include=[np.number]).columns.tolist()
        if sayi_sutunları:
            seçilen = st.selectbox("Grafiklemek istediğiniz sütun", sayi_sutunları)
            grafik_ciz(df, seçilen)

        st.subheader("🤖 AI Yönetici Raporu")
        if st.button("Raporu Oluştur"):
            rapor = rapor_olustur(istatistik, len(anomali))
            st.code(rapor, language="markdown")
            st.download_button("Raporu Kaydet", rapor, file_name="finans_raporu.txt")

    except FileNotFoundError as e:
        st.warning(str(e))
    except Exception as e:
        st.error(f"Hata: {e}")


if __name__ == "__main__":
    main()