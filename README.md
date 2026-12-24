# GURKAN AI

## Proje Özeti
GURKAN_AI, yerel birden çok AI modülü ve kaynaklı RAG (Retrieval-Augmented Generation) yetenekleri içeren kapsamlı bir AI hub platformudur. Uygulama, LM Studio'nda yerel Qwen3-8B modeli, WIKIPEDIA arşivi ve kendi bilgi bankası üzerinden çalışır. Proje, B2B müşteri analizi, içerik üretimi, bilgi sorgulaması ve çeşitli otomatik araçlar sunar.

## Temel Dosyalar ve Modüller
Proje kökünde bulunan ve çalıştırılabilen dosyalar:
- `gurkan_ai_hub_v7_7_1_BILGI_RAG_MERKEZ.py`
- `gurkan_ai_core.py`
- `gurkan_bilgi.py`
- `indeksle_v2.py`
- `kaynak_cek.py`
- `url_topla.py`
- `rg_takip.py`
- `gurkan_ai_bilgi_uret_v7_7_2.py`
- `requirements.txt`

## Kurulum
1. Sanal ortam oluşturun ve aktif edin:

   ```bash
   python -m venv venv
.env\Scriptsctivate.ps1  # Windows PowerShell
# source venv/bin/activate  # Linux/macOS
```

2. Bağımlılıkları yükleyin:

   ```bash
   pip install -r requirements.txt
   ```

   Gerekli paketler: `requests`, `streamlit`, `pandas`, `pyarrow`, `huggingface_hub`, `sentence-transformers`, `trafilatura`, `edge-tts`, `pillow`, `SpeechRecognition`

   Opsiyonel paketler: `openai` (try/except ile denetlenir), `rapidocr_onnxruntime` (varsa çalışır)

3. LM Studio'yu başlatın ve `qwen/qwen3-8b` modelini yükleyin.

## Çalıştırma
Ana hub uygulamayı Streamlit ile başlatın:

```bash
python -m streamlit run gurkan_ai_hub_v7_7_1_BILGI_RAG_MERKEZ.py
```

Uygulama tarayıcınızda `http://localhost:8501` adresine açılacaktak.

### GURKAN AI Hub v8.0

v8.0 hub, mevcut 15 modüle ek olarak sol menüdeki **0️⃣ v8.0 Akıllı Orkestratör** sekmesini sunar. Uygulamayı başlatmak için:

```bash
python -m streamlit run gurkan_ai_hub_v8_0.py
```

Orkestratör varsayılan olarak `http://127.0.0.1:8085/v1` OpenAI uyumlu proxy'sini kullanır. Adres ve model `GURKAN_AI_BASE_URL` ile `GURKAN_AI_MODEL` ortam değişkenleriyle değiştirilebilir. Proxy kapalıysa arayüz fallback çıktısını ve çalışma izini gösterir.

### Temel CLI Araçları

- `python rg_takip.py --tarih 2026-10-19` — Resmi Gazete takibi

- `python gurkan_ai_bilgi_uret_v7_7_2.py` — Bilgi üretim merkezi (hızlı mod: LLM'siz, hibrid: Qwen ile)

## Notlar

- Uygulama **yerel model/proxy** gerektirir: LM Studio yerel sunucu (`http://localhost:1234`) üzerinden çalışmalıdır.

- `openai` ve `rapidocr_onnxruntime` paketleri **isteğe bağlı**dır; `try/except ImportError` ile import edilirse hata vermez, bulunmazsa özellik sınırlı olur.

- Bilgi bankası (`gurkan_ai_bilgi_uret_v7_7_2.py`) ilk çalıştırmada `indeksle_v2.py` ile índeks oluşturulmalıdır.

- `.env` dosyası oluşturulmamışsa varsayılan ayarlar LM Studio'a bağlanır (`http://127.0.0.1:1234`).

- Oluşan notlar `GURKAN_AI_Bilgi_Bankasi` klasörüne, taslaklar ise `rg_taslaklar/` klasörüne yazılır.

- Veritabanı dosyaları (`*.db`, `*.sqlite*`) ve loglar (`*.log`, `*_log.txt`) `.gitignore` ile version kontrol dışı tutulur.
