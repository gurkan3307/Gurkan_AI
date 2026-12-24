"""Modul 13: B2B Teklif & Müşteri Takip Paneli
Yerel JSON kaydı ile Mini CRM: Müşteri ekle, durum güncelle [Bekliyor/Onaylandı/Revize],
ve tek tıkla AI takip mesajı üret.
"""

import streamlit as st
import json
import os
from pathlib import Path
from datetime import datetime


CRM_FILE = Path("gurkan_ai_crm.json")


def _veriyi_yukle() -> list:
    """JSON dosyasından CRM verilerini yükle; yoksa boş liste döndür."""
    if CRM_FILE.exists():
        try:
            with open(CRM_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []
    return []


def _veriyi_kaydet(veriler: list):
    """CRM verilerini JSON dosyaya kaydet."""
    with open(CRM_FILE, "w", encoding="utf-8") as f:
        json.dump(veriler, f, ensure_ascii=False, indent=2)


def musteri_listele() -> list:
    """Tüm kayıtlı müşterileri döndür."""
    return _veriyi_yukle()


def musteri_ekle(firma_adi: str, ilgi_kişi: str, telefon: str = "", email: str = "") -> dict:
    """Yeni müşteri kaydı ekle."""
    musteriler = _veriyi_yukle()
    yeni = {
        "id": max([m.get("id", 0) for m in musteriler] + [0]) + 1,
        "firma_adi": firma_adi,
        "ilgi_kişi": ilgi_kişi,
        "telefon": telefon,
        "email": email,
        "tarih": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "durum": "Bekliyor",
    }
    musteriler.append(yeni)
    _veriyi_kaydet(musteriler)
    return yeni


def durum_guncelle(musteri_id: int, yeni_durum: str) -> dict:
    """Müşteri durumunu güncelle."""
    valid = {"Bekliyor", "Onaylandı", "Revize"}
    if yeni_durum not in valid:
        raise ValueError(f"Geçersiz durum: {yeni_durum}. {valid} kullanılıyor.")
    musteriler = _veriyi_yukle()
    for m in musteriler:
        if m["id"] == musteri_id:
            m["durum"] = yeni_durum
            m["guncelleme_tarihi"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            _veriyi_kaydet(musteriler)
            return m
    raise ValueError(f"ID {musteri_id} bulunamadı.")


def ai_takip_mesaji_uret(musteri: dict) -> str:
    """Müşteriye yönelik AI takip mesajı üret (basit template)."""
    return f"""
🤖 **AI Takip Mesajı**
{firma_adi} ({musteri.get('ilgi_kişi', '')}) için:
- Durum: {musteri.get('durum', 'Bekliyor')}
- Takip tarihi: {datetime.now().strftime('%Y-%m-%d')}
- Önerilen içerik: Şu anki ihtiyaçlarınızı değerlendiriyoruz ve size en uygun çözümü sunmak için hazırlıklıyız.
"""


def main():
    st.title("💼 B2B Takip Paneli")
    sayfa = st.sidebar.radio("Sayfa", ["Müşteri Listele", "Müşteri Ekle", "Durum Güncelle", "AI Mesajı"])

    if sayfa == "Müşteri Listele":
        st.subheader("Kayıtlı Müşteriler")
        musteriler = musteri_listele()
        if not musteriler:
            st.info("Kayıtlı müşteri yok.")
        else:
            for m in musteriler:
                with st.expander(f"{m['firma_adi']} - {m['durum']}"):
                    st.write(f"**İlgili Kişi:** {m.get('ilgi_kişi', '')}")
                    st.write(f"**Telefon:** {m.get('telefon', '')}")
                    st.write(f"**E-posta:** {m.get('email', '')}")
                    st.write(f"**Tarih:** {m.get('tarih', '')}")
                    st.write(f"**Durum:** {m.get('durum', 'Bekliyor')}")

    elif sayfa == "Müşteri Ekle":
        st.subheader("Yeni Müşteri Ekle")
        firma = st.text_input("Firma Adı")
        kisi = st.text_input("İlgili Kişi")
        telefon = st.text_input("Telefon (Opsiyonel)")
        email = st.text_input("E-posta (Opsiyonel)")
        if st.button("Kaydet") and firma and kisi:
            kayit = musteri_ekle(firma, kisi, telefon, email)
            st.success(f"✅ {kayit['firma_adi']} kaydedildi. Durum: {kayit['durum']}")

    elif sayfa == "Durum Güncelle":
        st.subheader("Müşteri Durum Güncelle")
        musteriler = musteri_listele()
        if not musteriler:
            st.info("Kayıtlı müşteri yok.")
        else:
            ids = [m["id"] for m in musteriler]
            secilen_id = st.selectbox("Müşteri ID", ids)
            yeni_durum = st.selectbox("Yeni Durum", ["Bekliyor", "Onaylandı", "Revize"])
            if st.button("Güncelle"):
                try:
                    m = durum_guncelle(secilen_id, yeni_durum)
                    st.success(f"✅ {m['firma_adi']} durumu {m['durum']} olarak güncellendi.")
                except ValueError as e:
                    st.error(str(e))

    elif sayfa == "AI Mesajı":
        st.subheader("AI Takip Mesajı Üret")
        musteriler = musteri_listele()
        if not musteriler:
            st.info("Kayıtlı müşteri yok.")
        else:
            ids = [m["id"] for m in musteriler]
            secilen_id = st.selectbox("Müşteri ID", ids)
            if st.button("Mesaj Üret"):
                musteri = [m for m in musteriler if m["id"] == secilen_id][0]
                mesaj = ai_takip_mesaji_uret(musteri)
                st.code(mesaj, language="markdown")
                st.download_button("Mesajı Kaydet", mesaj, file_name="takip_mesaji.txt")


if __name__ == "__main__":
    main()