"""Modul 12: Kurumsal Markalı Teklif & Rapor Paketleyici
Firma adı, başlık, metin/tablo alarak şık, yazdırılabilir profesyonel HTML raporu üretip indirir.
"""

import streamlit as st
import pandas as pd
import json
from pathlib import Path
import base64
from datetime import datetime


def html_raporu_olustur(firma_adi: str, baslik: str, icerik: str, tablo_df: pd.DataFrame = None) -> str:
    """Firma bilgilerine dayalı şık bir HTML raporu oluştur."""
    sure = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    html_template = f"""
    <!DOCTYPE html>
    <html lang="tr">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{baslik} - {firma_adi}</title>
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 40px; color: #333; line-height: 1.6; }}
            .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px; text-align: center; margin: -40px -40px 30px; }}
            .header h1 {{ margin: 0; font-size: 2.5em; }}
            .header p {{ margin: 10px 0 0; font-size: 1.2em; opacity: 0.9; }}
            .container {{ background: #f9f9f9; border: 1px solid #e1e1e1; border-radius: 8px; padding: 20px; }}
            .footer {{ margin-top: 40px; font-size: 0.9em; color: #666; text-align: center; border-top: 1px solid #e1e1e1; padding-top: 20px; }}
            table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
            th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
            th {{ background-color: #f2f2f2; }}
            .logo {{ width: 100px; height: auto; margin: 0 auto 20px; display: block; }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>📄 {baslik}</h1>
            <p>{firma_adi} - Profesyonel Rapor</p>
        </div>

        <div class="container">
            <p><strong>Rapor Tarihi:</strong> {sure}</p>
            {icerik}
        </div>

        {tablo_html(tablo_df) if tablo_df is not None and not tablo_df.empty else ""}

        <div class="footer">
            <p>GURKAN AI · Otomatik Oluşturulmuş Rapor | {sure}</p>
        </div>
    </body>
    </html>
    """
    return html_template


def tablo_html(df: pd.DataFrame) -> str:
    """DataFrame'i HTML tabloya dönüştür."""
    return f"""
    <h3>Kayıtlı Veriler</h3>
    <table>
        <tr>
            <th>Sütun</th>
            <th>Değerler</th>
        </tr>
    """
    for col in df.columns:
        values = "; ".join(map(str, df[col].dropna().unique()[:5]))
        html_template += f"<tr><td>{col}</td><td>{values}</td></tr>"
    return html_template + "</table>"


def indir_linki(icerik: str, dosya_adi: str) -> str:
    """HTML içeriği için indirme linki oluştur."""
    b64 = base64.b64encode(icerik.encode("utf-8")).decode("utf-8")
    return f'<a href="data:text/html;base64,{b64}" download="{dosya_adi}">📥 PDF/HTML olarak indir</a>'


def main():
    st.title("📦 Kurumsal Paketleyici")
    firma_adi = st.text_input("Firma Adı", placeholder="Örn: ABC Ltd.")
    baslik = st.text_input("Rapor Başlığı", placeholder="Yeni TeKlif / Analiz Raporu")
    icerik = st.text_area("Rapor İçeriği", placeholder="Buraya rapor metinini yapıştırın...")

    tablo_df = None
    with st.expander("Veri Tablosu Ekle (Opsiyonel)"):
        uploaded = st.file_uploader("CSV/XLSX yükle", type=["csv", "xlsx"])
        if uploaded:
            tablo_df = pd.read_csv(uploaded) if uploaded.name.endswith(".csv") else pd.read_excel(uploaded)
            st.dataframe(tablo_df)

    if st.button("Şık HTML Rapor Üret", type="primary") and firma_adi and baslik:
        with st.spinner("Rapor hazırlanıyor..."):
            html = html_raporu_olustur(firma_adi, baslik, icerik, tablo_df)
            st.components.v1.html(html, height=600, scrolling=True)
            link = indir_linki(html, f"{firma_adi}_{baslik.replace(' ', '_')}.html")
            st.markdown(link, unsafe_allow_html=True)


if __name__ == "__main__":
    main()