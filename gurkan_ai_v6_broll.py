"""
GURKAN_AI v6.0 - Otonom B-Roll ve Görsel Eşleştirme Ajanı
Video senaryolarını analiz eder, sahnelere böler ve stok video arama anahtar kelimeleri üretir.
"""

import os
from openai import OpenAI

LOCAL_PROVIDER = {
    "base_url": "http://127.0.0.1:1234/v1",
    "api_key": "lm-studio",
    "model": "qwen/qwen3-8b"
}

def generate_broll_cues(scenario_text):
    client = OpenAI(base_url=LOCAL_PROVIDER["base_url"], api_key=LOCAL_PROVIDER["api_key"])
    
    prompt = f"""Sen uzman bir video kurgucu ve sanat yönetmenisin.
Aşağıdaki video senaryosunu analiz et. Metni mantıklı sahnelere (yaklaşık 5-7 saniyelik) böl.
Her sahne için arka planda gösterilecek etkileyici bir stok video (B-Roll) fikri bul ve Pexels/Pixabay gibi sitelerde aratmak üzere İNGİLİZCE kısa bir arama kelimesi (Search Keyword) ver.

Senaryo:
{scenario_text}

Lütfen sadece şu formatta çıktı ver:
[Sahne 1] (Söylenen Metin) -> Öneri: [Türkçe Görsel Fikri] | Keyword: [İngilizce Arama Kelimesi]
[Sahne 2] ...
"""
    print("🎬 GURKAN_AI v6.0 Senaryoyu Analiz Ediyor ve Görselleri Seçiyor...")
    
    try:
        response = client.chat.completions.create(
            model=LOCAL_PROVIDER["model"],
            messages=[
                {"role": "system", "content": "Sen yaratıcı bir görsel yönetmensin."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.6,
            max_tokens=800
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"Hata oluştu: {e}"

if __name__ == "__main__":
    print("="*60)
    print("🎥 GURKAN_AI v6.0 - OTONOM B-ROLL AJANI")
    print("="*60)
    
    ornek_senaryo = input("Lütfen analiz edilecek senaryoyu (veya kısa bir cümleyi) yapıştırın:\n> ")
    
    if ornek_senaryo.strip():
        sonuc = generate_broll_cues(ornek_senaryo)
        print("\n" + "="*60)
        print("📽️ YÖNETMENİN B-ROLL / GÖRSEL PLANI:")
        print("="*60)
        print(sonuc)
        print("="*60)