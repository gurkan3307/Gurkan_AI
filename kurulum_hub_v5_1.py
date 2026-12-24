import os
import subprocess
import sys

def run_command(command):
    try:
        subprocess.check_call(command, shell=True)
    except subprocess.CalledProcessError as e:
        print(f"Hata oluştu: {e}")
        sys.exit(1)

def main():
    print("GURKAN_AI Hub v5.1 ve Gerekli Kütüphaneler Kuruluyor...")
    
    # Kütüphaneleri kur
    print("1. Kütüphaneler kuruluyor (pandas, openpyxl, streamlit, openai)...")
    run_command("pip install pandas openpyxl streamlit openai duckduckgo-search rapidocr-onnxruntime")
    
    print("2. Kurulum tamamlandı. Hub'ı başlatmak için şu komutu çalıştırın:")
    print("python -m streamlit run gurkan_ai_hub_v5_1.py")

if __name__ == "__main__":
    main()
